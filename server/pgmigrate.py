# XDC Control - (c) 2026 X Delta Core - XDC-SIG:6465dabc65f77ae2 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Assistente de migração MariaDB → PostgreSQL, uma base de cada vez.

O que faz (numa operação com registo):
  1. lê a estrutura da base MariaDB (information_schema) e calcula a tradução de cada coluna;
  2. cria a base PostgreSQL nova com uma conta dona só dela (privilégios mínimos, CONNECT retirado a PUBLIC);
  3. cria as tabelas e copia os dados tabela a tabela: `mariadb --batch --raw` escreve as linhas já no formato de texto do
     `COPY` e o `psql` lê-as da entrada padrão (nada passa por ficheiros, nada fica em pastas de root);
  4. só depois dos dados: chaves primárias, índices únicos e normais, CHECK dos ENUM, chaves estrangeiras e as sequências das
     colunas automáticas acertadas para continuar depois do maior valor (e nunca abaixo do AUTO_INCREMENT da origem);
  5. conta as linhas de cada tabela nos dois lados e mostra as diferenças.

A base MariaDB de origem só é lida: nunca é alterada nem apagada. Se a cópia falhar a meio, a base PostgreSQL nova (e a conta, se
foi criada agora) é apagada para se poder tentar outra vez; se acabar com diferenças de linhas, fica para ser inspecionada.

Tradução dos tipos (exata, sem adivinhar intenções):
  TINYINT/SMALLINT → smallint · MEDIUMINT/INT → integer · BIGINT → bigint (UNSIGNED sobe um tamanho; BIGINT UNSIGNED → numeric(20))
  DECIMAL(p,s) → numeric(p,s) · FLOAT → real · DOUBLE → double precision · BIT(n) → bit(n) · YEAR → smallint
  CHAR(n)/VARCHAR(n) → varchar(n) · TEXT (todas) → text · JSON → jsonb · BLOB/BINARY (todas) → bytea
  DATE → date · DATETIME(p)/TIMESTAMP(p) → timestamp(p) (sem fuso, os valores tal como a aplicação os via) · TIME → interval
  ENUM → text com CHECK dos valores · SET → text · UUID → uuid · INET4/INET6 → inet · AUTO_INCREMENT → identity
Datas «zero» (0000-00-00) não existem no PostgreSQL: passam a NULL (ou 0001-01-01 em colunas obrigatórias) e o relatório avisa."""
import json
import re
import shutil
import subprocess
import tempfile
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import projectdb, store, system

router = APIRouter(prefix='/api/dbhub/migrate')    # /api/dbhub: só administradores
SYSTEM = {'mysql', 'information_schema', 'performance_schema', 'sys'}
MY_NAME = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_$-]{0,63}')
BS = 'CHAR(92 USING utf8mb4)'
INTEGERS = {'tinyint': ('smallint', 'smallint'), 'smallint': ('smallint', 'integer'), 'mediumint': ('integer', 'integer'),
            'int': ('integer', 'bigint'), 'integer': ('integer', 'bigint'), 'bigint': ('bigint', 'numeric(20,0)')}
BINARY = {'binary', 'varbinary', 'tinyblob', 'blob', 'mediumblob', 'longblob'}
TEXTS = {'tinytext', 'text', 'mediumtext', 'longtext'}
GEOMETRY = {'geometry', 'point', 'linestring', 'polygon', 'multipoint', 'multilinestring', 'multipolygon', 'geometrycollection'}
NOTE = ('As aplicações com SQL próprio do MariaDB (crases `…`, LIMIT a,b, IFNULL, ON DUPLICATE KEY, funções de datas do MySQL) '
        'têm de estar prontas para PostgreSQL antes de mudarem de base.')


def _core():
    from . import app
    return app


def qi(name):
    """Identificador PostgreSQL entre aspas (mantém maiúsculas e minúsculas tal como no MariaDB)."""
    return '"' + str(name).replace('"', '""') + '"'


def qm(name):
    return '`' + str(name).replace('`', '``') + '`'


def lit(value):
    return "'" + str(value).replace("'", "''") + "'"


def my_lit(value):
    return "'" + str(value).replace('\\', '\\\\').replace("'", "''") + "'"


def short(name, taken):
    """Nome PostgreSQL (máx. 63 bytes) sem repetir: os índices têm de ser únicos em todo o esquema."""
    base = name.encode()[:63].decode(errors='ignore')
    candidate, n = base, 1
    while candidate.lower() in taken:
        n += 1
        tail = f'_{n}'
        candidate = base.encode()[:63 - len(tail)].decode(errors='ignore') + tail
    taken.add(candidate.lower())
    return candidate


# ---------------------------------------------------------------- acesso aos dois motores
class Engines:
    """Como chegar aos motores. No servidor: o cliente MariaDB como root (socket) e o psql como postgres (peer).
    Nos testes passam-se os binários e a ligação explícitos."""

    def __init__(self, mysql=None, psql=None):
        self.mysql = list(mysql or [shutil.which('mariadb') or shutil.which('mysql') or 'mariadb'])
        self.pg = list(psql or ['runuser', '-u', 'postgres', '--', 'psql'])

    def my_command(self):
        return self.mysql + ['--batch', '--raw', '--skip-column-names', '--quick', '--default-character-set=utf8mb4']

    def my_lines(self, sql, timeout=600):
        result = subprocess.run(self.my_command(), input=('SET NAMES utf8mb4;\n' + sql).encode(), capture_output=True, timeout=timeout)
        if result.returncode:
            raise RuntimeError('MariaDB: ' + result.stderr.decode(errors='replace').strip()[-800:])
        return [l for l in result.stdout.decode('utf-8', errors='replace').splitlines() if l.strip()]

    def my_json(self, sql, timeout=600):
        return [json.loads(l) for l in self.my_lines(sql, timeout)]

    def psql(self, db, *extra):
        return self.pg + ['-X', '-v', 'ON_ERROR_STOP=1', '-d', db, *extra]

    def pg_run(self, db, sql, timeout=600, role=None):
        """Executa SQL (pela entrada padrão, numa só transação); devolve a saída."""
        head = "SET client_encoding TO 'UTF8';\n" + (f'SET ROLE {qi(role)};\n' if role else '')
        result = subprocess.run(self.psql(db, '-q', '-At', '--single-transaction'), input=(head + sql).encode(), capture_output=True, timeout=timeout)
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors='replace').strip()[-800:])
        return result.stdout.decode('utf-8', errors='replace')

    def pg_admin(self, sql, timeout=120):
        """Instruções que não podem correr numa transação (CREATE/DROP DATABASE), uma a uma, na base postgres."""
        result = subprocess.run(self.psql('postgres', '-q', '-At'), input=sql.encode(), capture_output=True, timeout=timeout)
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors='replace').strip()[-800:])
        return result.stdout.decode('utf-8', errors='replace')


# ---------------------------------------------------------------- ler a estrutura da origem
def read_schema(eng, db):
    if not MY_NAME.fullmatch(db or '') or db in SYSTEM:
        raise ValueError('Base de dados de origem inválida.')
    s = my_lit(db)
    version = eng.my_lines('SELECT VERSION();')[0]
    mariadb = 'mariadb' in version.lower()
    tables = eng.my_json(f"SELECT JSON_OBJECT('name', TABLE_NAME, 'auto', AUTO_INCREMENT, 'kind', TABLE_TYPE) FROM information_schema.TABLES "
                         f"WHERE TABLE_SCHEMA = {s} ORDER BY TABLE_NAME;")
    columns = eng.my_json("SELECT JSON_OBJECT('table', TABLE_NAME, 'name', COLUMN_NAME, 'data_type', DATA_TYPE, 'column_type', COLUMN_TYPE, "
                          "'nullable', IS_NULLABLE, 'default', COLUMN_DEFAULT, 'extra', EXTRA, 'length', CHARACTER_MAXIMUM_LENGTH, "
                          "'precision', NUMERIC_PRECISION, 'scale', NUMERIC_SCALE, 'dt_precision', DATETIME_PRECISION) "
                          f"FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = {s} ORDER BY TABLE_NAME, ORDINAL_POSITION;")
    indexes = eng.my_json("SELECT JSON_OBJECT('table', TABLE_NAME, 'index', INDEX_NAME, 'non_unique', NON_UNIQUE, 'seq', SEQ_IN_INDEX, "
                          "'column', COLUMN_NAME, 'sub_part', SUB_PART, 'type', INDEX_TYPE) FROM information_schema.STATISTICS "
                          f"WHERE TABLE_SCHEMA = {s} ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX;")
    fks = eng.my_json("SELECT JSON_OBJECT('table', k.TABLE_NAME, 'name', k.CONSTRAINT_NAME, 'column', k.COLUMN_NAME, 'ref_table', k.REFERENCED_TABLE_NAME, "
                      "'ref_column', k.REFERENCED_COLUMN_NAME, 'seq', k.ORDINAL_POSITION, 'on_update', r.UPDATE_RULE, 'on_delete', r.DELETE_RULE) "
                      "FROM information_schema.KEY_COLUMN_USAGE k JOIN information_schema.REFERENTIAL_CONSTRAINTS r ON r.CONSTRAINT_SCHEMA = k.CONSTRAINT_SCHEMA "
                      f"AND r.CONSTRAINT_NAME = k.CONSTRAINT_NAME AND r.TABLE_NAME = k.TABLE_NAME WHERE k.TABLE_SCHEMA = {s} "
                      f"AND k.REFERENCED_TABLE_SCHEMA = {s} ORDER BY k.TABLE_NAME, k.CONSTRAINT_NAME, k.ORDINAL_POSITION;")
    json_columns = set()
    if mariadb:
        try:
            for c in eng.my_json(f"SELECT JSON_OBJECT('table', TABLE_NAME, 'clause', CHECK_CLAUSE) FROM information_schema.CHECK_CONSTRAINTS WHERE CONSTRAINT_SCHEMA = {s};"):
                m = re.fullmatch(r'\s*json_valid\(`((?:[^`]|``)+)`\)\s*', c.get('clause') or '', re.I)
                if m:
                    json_columns.add((c['table'], m[1].replace('``', '`')))
        except RuntimeError:
            pass
    routines = eng.my_lines(f"SELECT CONCAT(COUNT(*), '') FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA = {s};")
    triggers = eng.my_lines(f"SELECT CONCAT(COUNT(*), '') FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = {s};")
    return {'database': db, 'version': version, 'mariadb': mariadb, 'tables': tables, 'columns': columns, 'indexes': indexes, 'fks': fks,
            'json_columns': sorted(json_columns), 'routines': int(routines[0]) if routines else 0, 'triggers': int(triggers[0]) if triggers else 0}


# ---------------------------------------------------------------- traduzir
def enum_values(column_type):
    inner = column_type[column_type.find('(') + 1:column_type.rfind(')')]
    return [v.replace("''", "'").replace('\\\\', '\\') for v in re.findall(r"'((?:[^'\\]|''|\\.)*)'", inner)]


def map_type(c, is_json=False):
    """(tipo PostgreSQL, como ler o valor na origem, aviso ou None)."""
    dt, ct = (c.get('data_type') or '').lower(), (c.get('column_type') or '').lower()
    unsigned, auto = 'unsigned' in ct, 'auto_increment' in (c.get('extra') or '').lower()
    if dt in INTEGERS:
        pg = INTEGERS[dt][1 if unsigned else 0]
        if auto and pg.startswith('numeric'):
            pg = 'bigint'
        return pg, 'number', None
    if dt in ('decimal', 'numeric'):
        return f"numeric({int(c.get('precision') or 10)},{int(c.get('scale') or 0)})", 'number', None
    if dt == 'float':
        return 'real', 'number', None
    if dt in ('double', 'real', 'double precision'):
        return 'double precision', 'number', None
    if dt == 'bit':
        m = re.search(r'\((\d+)\)', ct)
        return f"bit({int(m[1]) if m else 1})", 'bit', None
    if dt in ('char', 'varchar'):
        return f"varchar({int(c.get('length') or 255)})", 'text', None
    if dt in TEXTS:
        return ('jsonb', 'text', None) if is_json else ('text', 'text', None)
    if dt == 'json':
        return 'jsonb', 'text', None
    if dt in BINARY:
        return 'bytea', 'binary', None
    if dt == 'date':
        return 'date', 'date', None
    if dt in ('datetime', 'timestamp'):
        return f"timestamp({min(6, int(c.get('dt_precision') or 0))})", 'datetime', None
    if dt == 'time':
        return 'interval', 'text', None
    if dt == 'year':
        return 'smallint', 'number', None
    if dt == 'enum':
        return 'text', 'text', None
    if dt == 'set':
        return 'text', 'text', None
    if dt == 'uuid':
        return 'uuid', 'text', None
    if dt in ('inet4', 'inet6'):
        return 'inet', 'text', None
    if dt in GEOMETRY:
        return 'text', 'geometry', f"{c['table']}.{c['name']}: {dt} passa a texto WKT (para PostGIS converte-o depois)"
    return 'text', 'text', f"{c['table']}.{c['name']}: tipo {ct or dt} sem equivalente direto, copiado como texto"


def _text(expr):
    return f'CAST({expr} AS CHAR CHARACTER SET utf8mb4) COLLATE utf8mb4_bin'


def _escaped(expr):
    """Texto no formato do COPY: \\ → \\\\, tabulação, mudança de linha e CR como \\t \\n \\r; o carácter nulo (que o PostgreSQL não
    aceita em texto) é retirado."""
    out = _text(expr)
    for char, code in ((92, f'CONCAT({BS},{BS})'), (9, f"CONCAT({BS},'t')"), (10, f"CONCAT({BS},'n')"), (13, f"CONCAT({BS},'r')"), (0, "''")):
        out = f'REPLACE({out}, CHAR({char} USING utf8mb4), {code})'
    return out


def select_expr(column, kind, nullable, pg_type):
    ref = qm(column)
    if kind == 'number':
        value = _text(ref)
    elif kind == 'bit':
        n = re.search(r'\((\d+)\)', pg_type)
        value = f"LPAD(BIN({ref}), {n[1] if n else 1}, '0')"
    elif kind == 'binary':
        value = f"CONCAT({BS}, {BS}, 'x', HEX({ref}))"
    elif kind in ('date', 'datetime'):
        zero = 'NULL' if nullable else ("'0001-01-01'" if kind == 'date' else "'0001-01-01 00:00:00'")
        as_text = _text(ref)
        value = f"IF(LEFT({as_text}, 4) = '0000' OR LEFT({as_text}, 10) LIKE '%-00%', {zero}, {as_text})"
    elif kind == 'geometry':
        value = _escaped(f'ST_AsText({ref})')
    else:
        value = _escaped(ref)
    return f"IFNULL({value}, CONCAT({BS}, 'N'))"


def pg_default(c, pg_type, mariadb):
    """Valor por omissão traduzido (ou None) e um aviso quando não dá para traduzir."""
    raw, extra = c.get('default'), (c.get('extra') or '').lower()
    if raw is None or 'auto_increment' in extra or 'generated' in extra and 'default_generated' not in extra:
        return None, None
    text = str(raw).strip()
    low = text.lower()
    if mariadb and low == 'null':
        return None, None
    where = f"{c['table']}.{c['name']}"
    if re.fullmatch(r'(current_timestamp|now|localtimestamp|localtime)(\(\d*\))?', low):
        return ('CURRENT_DATE' if pg_type == 'date' else 'CURRENT_TIMESTAMP'), None
    if re.fullmatch(r'(curdate|current_date)(\(\))?', low):
        return 'CURRENT_DATE', None
    if mariadb:
        if len(text) >= 2 and text[0] == "'" and text[-1] == "'":
            value = text[1:-1].replace("''", "'").replace('\\\\', '\\')
        elif re.fullmatch(r"b'[01]*'", low):
            return f"B'{text[2:-1]}'", None
        elif re.fullmatch(r'-?\d+(\.\d+)?(e[-+]?\d+)?', low):
            value = text
        else:
            return None, f'{where}: valor por omissão «{text}» é uma expressão do MariaDB e não foi traduzido'
    else:
        if 'default_generated' in extra:
            return None, f'{where}: valor por omissão «{text}» é uma expressão do MySQL e não foi traduzido'
        value = text
    if pg_type in ('date',) or pg_type.startswith('timestamp'):
        if value.startswith('0000') or value[:10].find('-00') >= 0:
            return None, f'{where}: valor por omissão «{value}» (data zero) não existe no PostgreSQL e foi retirado'
    if pg_type == 'bytea':
        return None, f'{where}: valor por omissão binário não foi copiado'
    if pg_type.startswith('bit('):
        bits = value if re.fullmatch(r'[01]+', value) else bin(int(value))[2:] if value.isdigit() else None
        return (f"B'{bits}'", None) if bits is not None else (None, f'{where}: valor por omissão «{value}» não foi traduzido')
    if re.fullmatch(r'smallint|integer|bigint|real|double precision|numeric\(\d+,\d+\)', pg_type) and re.fullmatch(r'-?\d+(\.\d+)?(e[-+]?\d+)?', value.lower()):
        return value, None
    return lit(value), None


def build_plan(schema):
    """Tudo o que a migração vai fazer, sem tocar em nada: para mostrar antes e para executar depois."""
    mariadb, warnings = schema['mariadb'], []
    json_columns = {tuple(x) for x in schema['json_columns']}
    by_table = {}
    for c in schema['columns']:
        by_table.setdefault(c['table'], []).append(c)
    base = [t for t in schema['tables'] if t.get('kind') == 'BASE TABLE']
    views = [t['name'] for t in schema['tables'] if t.get('kind') != 'BASE TABLE']
    if views:
        warnings.append(f"Vistas não copiadas ({len(views)}): {', '.join(views[:10])}. Recria-as em SQL do PostgreSQL.")
    if schema.get('routines'):
        warnings.append(f"{schema['routines']} procedimento(s)/função(ões) do MariaDB não são copiados (a linguagem é diferente).")
    if schema.get('triggers'):
        warnings.append(f"{schema['triggers']} trigger(s) do MariaDB não são copiados: recria-os em PL/pgSQL se a aplicação depender deles.")
    index_names, tables, zero_dates = set(), [], []
    indexes = {}
    for i in schema['indexes']:
        indexes.setdefault((i['table'], i['index']), []).append(i)
    fks = {}
    for f in schema['fks']:
        fks.setdefault((f['table'], f['name']), []).append(f)
    for t in base:
        name, cols, out_cols, checks = t['name'], by_table.get(t['name'], []), [], []
        if len(name.encode()) > 63:
            warnings.append(f'{name}: nome com mais de 63 bytes, o PostgreSQL corta-o')
        for c in cols:
            pg_type, kind, note = map_type(c, (name, c['name']) in json_columns)
            if note:
                warnings.append(note)
            nullable = c.get('nullable') == 'YES'
            extra = (c.get('extra') or '').lower()
            identity = 'auto_increment' in extra
            default, note = pg_default(c, pg_type, mariadb)
            if note:
                warnings.append(note)
            if 'on update' in extra:
                warnings.append(f"{name}.{c['name']}: ON UPDATE CURRENT_TIMESTAMP não existe no PostgreSQL (a aplicação ou um trigger têm de o atualizar)")
            if 'generated' in extra and 'default_generated' not in extra:
                warnings.append(f"{name}.{c['name']}: coluna calculada no MariaDB, copiada como coluna normal com os valores atuais")
            if kind in ('date', 'datetime') and not nullable:
                zero_dates.append(f"{name}.{c['name']}")
            if (c.get('data_type') or '').lower() == 'enum':
                values = enum_values(c.get('column_type') or '')
                checks.append({'name': short(f"{name}_{c['name']}_check", index_names), 'column': c['name'],
                               'sql': f"{qi(c['name'])} IN ({', '.join(lit(v) for v in values)})"})
            definition = f"{qi(c['name'])} {pg_type}" + (' GENERATED BY DEFAULT AS IDENTITY' if identity else '') + ('' if nullable else ' NOT NULL') \
                + (f' DEFAULT {default}' if default is not None else '')
            out_cols.append({'name': c['name'], 'source': c.get('column_type'), 'type': pg_type, 'nullable': nullable, 'identity': identity,
                             'default': default, 'definition': definition, 'select': select_expr(c['name'], kind, nullable, pg_type)})
        primary, uniques, plain = None, [], []
        for (table, index), parts in indexes.items():
            if table != name:
                continue
            columns = [p['column'] for p in parts]
            kind = (parts[0].get('type') or '').upper()
            if any(c is None for c in columns):
                warnings.append(f'{name}.{index}: índice sobre expressões não copiado')
                continue
            if kind in ('FULLTEXT', 'SPATIAL'):
                warnings.append(f'{name}.{index}: índice {kind} não copiado (no PostgreSQL usa-se GIN com tsvector ou PostGIS)')
                continue
            if any(p.get('sub_part') for p in parts) and index != 'PRIMARY':
                warnings.append(f'{name}.{index}: índice por prefixo de texto passa a índice da coluna inteira')
            if index == 'PRIMARY':
                primary = columns
            elif str(parts[0].get('non_unique')) in ('0', 'False', 'false'):
                uniques.append((index, columns))
            else:
                plain.append((index, columns))
        post = []
        if primary:
            post.append(f"ALTER TABLE {qi(name)} ADD CONSTRAINT {qi(short(name + '_pkey', index_names))} PRIMARY KEY ({', '.join(qi(c) for c in primary)})")
        for index, columns in uniques:
            post.append(f"CREATE UNIQUE INDEX {qi(short(f'{name}_{index}', index_names))} ON {qi(name)} ({', '.join(qi(c) for c in columns)})")
        for index, columns in plain:
            post.append(f"CREATE INDEX {qi(short(f'{name}_{index}', index_names))} ON {qi(name)} ({', '.join(qi(c) for c in columns)})")
        sequences = []
        for c in out_cols:
            if c['identity']:
                floor = int(t.get('auto') or 1)
                sequences.append(f"SELECT setval(pg_get_serial_sequence({lit(qi(name))}, {lit(c['name'])}), GREATEST(COALESCE(MAX({qi(c['name'])}), 0) + 1, {floor}), false) FROM {qi(name)}")
        foreign = []
        for (table, fk), parts in fks.items():
            if table != name:
                continue
            rules = ''.join(f" ON {what} {(parts[0].get(key) or 'RESTRICT').upper()}" for what, key in (('DELETE', 'on_delete'), ('UPDATE', 'on_update'))
                            if (parts[0].get(key) or 'RESTRICT').upper() in ('CASCADE', 'SET NULL', 'NO ACTION', 'RESTRICT', 'SET DEFAULT'))
            foreign.append({'name': fk, 'sql': f"ALTER TABLE {qi(name)} ADD CONSTRAINT {qi(fk.encode()[:63].decode(errors='ignore'))} FOREIGN KEY "
                                               f"({', '.join(qi(p['column']) for p in parts)}) REFERENCES {qi(parts[0]['ref_table'])} "
                                               f"({', '.join(qi(p['ref_column']) for p in parts)}){rules}"})
        if not primary:
            warnings.append(f'{name}: sem chave primária (o EF Core e o explorador do painel precisam de uma para alterar linhas)')
        tables.append({'name': name, 'columns': out_cols, 'create': f"CREATE TABLE {qi(name)} (\n  " + ',\n  '.join(c['definition'] for c in out_cols) + '\n)',
                       'post': post, 'sequences': sequences, 'checks': [{**k, 'sql': f"ALTER TABLE {qi(name)} ADD CONSTRAINT {qi(k['name'])} CHECK ({k['sql']})"} for k in checks],
                       'foreign': foreign, 'primary': primary or []})
    if zero_dates:
        warnings.append(f"Datas obrigatórias ({len(zero_dates)}: {', '.join(zero_dates[:6])}{'…' if len(zero_dates) > 6 else ''}): se houver datas zero "
                        "(0000-00-00) passam a 0001-01-01; nas colunas opcionais passam a NULL.")
    return {'database': schema['database'], 'version': schema['version'], 'tables': tables, 'warnings': warnings, 'views': views}


def summary(plan):
    """O plano para o navegador: tabelas, tradução de cada coluna e o SQL que será executado."""
    return {'database': plan['database'], 'version': plan['version'], 'warnings': plan['warnings'], 'note': NOTE,
            'tables': [{'name': t['name'], 'primary': t['primary'], 'indexes': len(t['post']), 'foreign_keys': len(t['foreign']),
                        'columns': [{'name': c['name'], 'source': c['source'], 'type': c['type'], 'identity': c['identity'], 'nullable': c['nullable'],
                                     'default': c['default']} for c in t['columns']]} for t in plan['tables']],
            'sql': '\n\n'.join([t['create'] + ';' for t in plan['tables']] + [s + ';' for t in plan['tables'] for s in t['post'] + [k['sql'] for k in t['checks']]]
                               + [f['sql'] + ';' for t in plan['tables'] for f in t['foreign']])}


# ---------------------------------------------------------------- copiar e verificar
def copy_table(eng, source, target, owner, table, timeout=6 * 3600):
    """Linhas de uma tabela, da origem para o COPY do psql, por um tubo. Devolve o número de linhas copiadas."""
    columns = table['columns']
    sql = (f"SET SESSION net_write_timeout = 3600;\nSELECT {', '.join(c['select'] for c in columns)} FROM {qm(source)}.{qm(table['name'])};\n")
    copy = f"COPY {qi(table['name'])} ({', '.join(qi(c['name']) for c in columns)}) FROM STDIN"
    with tempfile.TemporaryFile() as my_err:
        reader = subprocess.Popen(eng.my_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=my_err)
        writer = subprocess.Popen(eng.psql(target, '-c', "SET client_encoding TO 'UTF8'", '-c', f'SET ROLE {qi(owner)}', '-c', copy),
                                  stdin=reader.stdout, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        reader.stdout.close()
        try:
            reader.stdin.write(('SET NAMES utf8mb4;\n' + sql).encode())
            reader.stdin.close()
        except BrokenPipeError:
            pass
        try:
            out, err = writer.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            writer.kill()
            reader.kill()
            raise RuntimeError(f"{table['name']}: a cópia excedeu o tempo limite.")
        reader.wait(timeout=60)
        my_err.seek(0)
        problem = my_err.read().decode(errors='replace').strip()
    if reader.returncode:
        raise RuntimeError(f"{table['name']}: o MariaDB parou a leitura: {problem[-600:]}")
    if writer.returncode:
        raise RuntimeError(f"{table['name']}: o PostgreSQL recusou os dados: {err.decode(errors='replace').strip()[-800:]}")
    m = re.search(r'COPY (\d+)', out.decode(errors='replace'))
    return int(m[1]) if m else None


def count_source(eng, db, names):
    out = {}
    for i in range(0, len(names), 50):
        sql = ' UNION ALL '.join(f"SELECT JSON_OBJECT('t', {my_lit(n)}, 'n', COUNT(*)) FROM {qm(db)}.{qm(n)}" for n in names[i:i + 50])
        for row in eng.my_json(sql + ';', timeout=3600):
            out[row['t']] = int(row['n'])
    return out


def count_target(eng, db, names):
    out = {}
    for i in range(0, len(names), 50):
        sql = ' UNION ALL '.join(f"SELECT json_build_object('t', {lit(n)}, 'n', count(*))::text FROM {qi(n)}" for n in names[i:i + 50])
        for line in eng.pg_run(db, sql + ';', timeout=3600).splitlines():
            if line.strip():
                row = json.loads(line)
                out[row['t']] = int(row['n'])
    return out


def compare(source, target):
    rows = []
    for name in sorted(set(source) | set(target)):
        a, b = source.get(name), target.get(name)
        rows.append({'table': name, 'source': a, 'target': b, 'ok': a == b})
    return rows


def pg_exists(eng, kind, name):
    table = 'pg_database WHERE datname' if kind == 'database' else 'pg_roles WHERE rolname'
    return eng.pg_admin(f'SELECT 1 FROM {table} = {lit(name)};\n').strip() == '1'


def migrate(eng, source, target, owner, password, log=print):
    """A migração completa. Devolve o relatório. A origem só é lida."""
    if not projectdb.NAME.fullmatch(target) or not projectdb.NAME.fullmatch(owner):
        raise ValueError('Nome da base PostgreSQL inválido: minúsculas, algarismos e _ (2 a 31 caracteres).')
    started = time.time()
    log(f'A ler a estrutura de «{source}» no MariaDB…')
    plan = build_plan(read_schema(eng, source))
    log(f"✓ {len(plan['tables'])} tabelas · {sum(len(t['columns']) for t in plan['tables'])} colunas · {plan['version']}")
    for w in plan['warnings']:
        log(f'  ! {w}')
    if pg_exists(eng, 'database', target):
        raise RuntimeError(f'Já existe uma base PostgreSQL chamada «{target}». Escolhe outro nome (a migração nunca escreve numa base existente).')
    new_role = not pg_exists(eng, 'role', owner)
    created = False
    report = {'source': source, 'target': target, 'owner': owner, 'started': started, 'warnings': plan['warnings'], 'tables': [], 'problems': []}
    try:
        for sql in projectdb.statements('postgresql', target, owner, password):
            try:
                eng.pg_admin(sql + '\n')
            except RuntimeError as exc:
                raise RuntimeError(str(exc).replace(password, '••••')) from None
            created = True
        log(f'✓ Base PostgreSQL «{target}» criada, dona «{owner}» (só esta base; CONNECT retirado a PUBLIC).')
        if plan['tables']:
            eng.pg_run(target, ';\n'.join(t['create'] for t in plan['tables']) + ';\n', role=owner)
        log('✓ Tabelas criadas. A copiar os dados…')
        for t in plan['tables']:
            began = time.monotonic()
            copied = copy_table(eng, source, target, owner, t)
            log(f"  ✓ {t['name']}: {copied if copied is not None else '?'} linhas ({time.monotonic() - began:.1f} s)")
    except BaseException:
        if created:
            log('A cópia falhou: a apagar a base PostgreSQL nova (a origem MariaDB não foi tocada)…')
            try:
                eng.pg_admin(f'DROP DATABASE IF EXISTS {qi(target)} WITH (FORCE);\n')
                if new_role:
                    eng.pg_admin(f'DROP ROLE IF EXISTS {qi(owner)};\n')
            except RuntimeError as exc:
                log(f'Aviso: não consegui apagar «{target}»: {exc}')
        raise
    log('A criar chaves primárias, índices, restrições e sequências…')
    for t in plan['tables']:
        for sql in t['post'] + t['sequences']:
            try:
                eng.pg_run(target, sql + ';\n', timeout=6 * 3600, role=owner)
            except RuntimeError as exc:
                report['problems'].append(f"{t['name']}: {sql.split(' ON ')[0][:120]} falhou: {str(exc)[-300:]}")
        for check in t['checks']:
            try:
                eng.pg_run(target, check['sql'] + ';\n', role=owner)
            except RuntimeError:
                eng.pg_run(target, check['sql'] + ' NOT VALID;\n', role=owner)
                report['problems'].append(f"{t['name']}.{check['column']}: há valores fora da lista do ENUM; a restrição ficou só para linhas novas (NOT VALID)")
    for t in plan['tables']:
        for fk in t['foreign']:
            try:
                eng.pg_run(target, fk['sql'] + ';\n', timeout=6 * 3600, role=owner)
            except RuntimeError as exc:
                try:
                    eng.pg_run(target, fk['sql'] + ' NOT VALID;\n', role=owner)
                    report['problems'].append(f"{t['name']}.{fk['name']}: linhas órfãs na origem; a chave estrangeira ficou só para linhas novas (NOT VALID)")
                except RuntimeError:
                    report['problems'].append(f"{t['name']}.{fk['name']}: chave estrangeira não criada: {str(exc)[-300:]}")
    try:
        eng.pg_run(target, 'ANALYZE;\n', timeout=3600)
    except RuntimeError:
        pass
    log('A contar as linhas nos dois lados…')
    names = [t['name'] for t in plan['tables']]
    report['tables'] = compare(count_source(eng, source, names), count_target(eng, target, names))
    report.update(finished=time.time(), ok=all(r['ok'] for r in report['tables']),
                  rows=sum(r['target'] or 0 for r in report['tables']), differences=[r for r in report['tables'] if not r['ok']])
    for r in report['tables']:
        log(f"  {'✓' if r['ok'] else '✗'} {r['table']}: MariaDB {r['source']} · PostgreSQL {r['target']}")
    for p in report['problems']:
        log(f'  ! {p}')
    return report


# ---------------------------------------------------------------- API
def _source_ok(db):
    if not MY_NAME.fullmatch(db or '') or db in SYSTEM:
        raise HTTPException(400, 'Escolhe uma base MariaDB de uma aplicação.')
    if not system.LINUX:
        raise HTTPException(400, 'A migração corre no servidor Linux.')
    found = [d for d in system.databases() if not d.get('error') and not d.get('container') and str(d.get('engine', '')).lower().startswith('maria') and d.get('name') == db]
    if not found:
        raise HTTPException(404, 'Base MariaDB não encontrada neste servidor (as bases dentro de containers não se migram por aqui).')


@router.get('/plan')
def plan_api(db: str):
    _source_ok(db)
    try:
        return summary(build_plan(read_schema(Engines(), db)))
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(400, str(exc))


@router.get('/last')
def last_api(db: str):
    return store.setting(f'pgmigrate:{db}') or {}


class MigrateIn(BaseModel):
    source: str = Field(max_length=64)
    target: str = Field(pattern=r'^[a-z][a-z0-9_]{1,30}$')
    site: str = Field(default='', max_length=64)
    prefix: str = Field(default='PG_', max_length=22)
    restart: bool = False


@router.post('')
def start(data: MigrateIn):
    _source_ok(data.source)
    from . import deploy, pgserver
    if not pgserver.installed():
        raise HTTPException(409, 'Instala primeiro o PostgreSQL (Bases de dados → PostgreSQL → Instalar).')
    if data.target in {'postgres', 'template0', 'template1'}:
        raise HTTPException(400, 'Esse nome é reservado pelo PostgreSQL.')
    site = None
    if data.site:
        site = store.site(data.site)
        if not site:
            raise HTTPException(404, 'Projeto não encontrado.')
        if not projectdb.PREFIX.fullmatch(data.prefix):
            raise HTTPException(400, 'Prefixo inválido: maiúsculas e algarismos terminados em _ (ex.: PG_) ou vazio.')
        taken = [k for k in (data.prefix + 'DB_NAME', data.prefix + 'DB_PASSWORD') if k in deploy.environment(site)]
        if taken:
            raise HTTPException(409, f"O projeto já tem {', '.join(taken)}. Usa outro prefixo (ex.: PG_): a ligação MariaDB atual fica como está.")

    def perform(log):
        import secrets
        system.require_linux()
        password = secrets.token_urlsafe(24)
        log('A origem MariaDB só é lida: não é alterada nem apagada.')
        report = migrate(Engines(), data.source, data.target, data.target, password, log)
        store.set_setting(f'pgmigrate:{data.source}', report)
        from . import dbexplorer, dbhub
        dbexplorer.forget()
        dbhub.forget_overview()
        if site and report['ok']:
            values = projectdb.variables('postgresql', data.target, data.target, password, data.prefix)
            deploy.save_environment(site, values, mode='merge')
            log('✓ Ligação PostgreSQL escrita no .env de ' + site['name'] + ': ' + ', '.join(values))
            if data.restart and site.get('deployed_at'):
                deploy.restart(site, log)
        elif site:
            log('O .env do projeto não foi alterado porque há diferenças a rever.')
        else:
            log(f'Para obter a palavra-passe de «{data.target}», usa Utilizadores → Repor palavra-passe na base nova, ou liga-a a um projeto.')
        if not report['ok']:
            raise RuntimeError(f"Migração terminada com diferenças em {len(report['differences'])} tabela(s): a base «{data.target}» ficou para inspeção.")
        log(f"✓ Migração concluída: {len(report['tables'])} tabelas, {report['rows']} linhas, contagens iguais. {NOTE}")

    store.audit('db.migrate.pg', f'mariadb/{data.source} → postgresql/{data.target}' + (f' · {data.site} {data.prefix}' if data.site else ''))
    return _core().enqueue(f'db.migrate.{data.source}', perform, unique=True)
