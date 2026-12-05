# XDC Control - (c) 2026 X Delta Core - XDC-SIG:751027c7135cdf50 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Centro de bases de dados: ver todas as bases com o projeto a que estão ligadas, ligar uma base a um site (escrevendo a
ligação no `.env` dele), desligar, importar um dump com dados (por exemplo o export do phpMyAdmin de outro alojamento) e
exportar.

Importar
  O ficheiro chega aos bocados (1,5 MB cada, abaixo do limite de corpo do Nginx do painel e da Cloudflare), é analisado antes
  de importar (tabelas, motor de origem, `CREATE DATABASE`/`USE`, `DEFINER=`, collations do MySQL 8) e só depois corre numa
  operação com registo: cópia de segurança da base, limpeza do dump linha a linha e, no fim, as linhas de cada tabela.

Limpeza de um dump MySQL/MariaDB
  - `USE`, `CREATE/DROP DATABASE`: ignorados, o dump entra sempre na base escolhida;
  - `DEFINER=`utilizador`@`host``: retirado (o utilizador do alojamento antigo não existe aqui e o MariaDB recusava);
  - `utf8mb4_0900_ai_ci` e as outras collations `_0900_` do MySQL 8: trocadas por `utf8mb4_unicode_ci`, que o MariaDB conhece;
  - `CREATE USER`, `GRANT`, `REVOKE`: ignorados (contas e permissões geridas pelo painel).
Um dump PostgreSQL só entra numa base PostgreSQL; um dump MySQL nunca é convertido para PostgreSQL."""
import gzip
import json
import os
import re
import secrets
import shutil
import subprocess
import time
import zipfile
import zlib
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from . import accounts, backups, dbexplorer, deploy, projectdb, store, system

router = APIRouter(prefix='/api/dbhub')
CHUNK = 1536 * 1024                    # cada pedido de envio; o Nginx do painel aceita 2 MB por pedido
MAX_UPLOAD = 2 * 1024 ** 3
MAX_PLAIN = 8 * 1024 ** 3
UPLOAD_ID = re.compile(r'[a-f0-9]{24}')
DB_NAME = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_$-]{0,63}')
TABLE = re.compile(r'[A-Za-z0-9_$-]{1,64}')
SYSTEM_DBS = {'mysql', 'information_schema', 'performance_schema', 'sys', 'postgres', 'template0', 'template1'}

# --------------------------------------------------------------------------- limpeza do dump
SKIP_MYSQL = re.compile(rb'^\s*(?:USE\s|CREATE\s+DATABASE\s|DROP\s+DATABASE\s|CREATE\s+USER\s|DROP\s+USER\s|GRANT\s|REVOKE\s|ALTER\s+USER\s|SET\s+PASSWORD\s|FLUSH\s+PRIVILEGES)', re.I)
SKIP_VERSIONED = re.compile(rb'^\s*/\*!\d+\s+(?:USE\s|CREATE\s+DATABASE\s)', re.I)
DEFINER = re.compile(rb'\s*DEFINER\s*=\s*(?:`[^`]*`|\'[^\']*\'|[A-Za-z0-9_.%-]+)\s*@\s*(?:`[^`]*`|\'[^\']*\'|[A-Za-z0-9_.%-]+)', re.I)
COLLATION_0900 = re.compile(rb'utf8mb4_0900_(?:ai_ci|as_ci|as_cs|bin)|utf8mb4_[a-z_]+_0900_(?:ai_ci|as_cs|as_ci)', re.I)
SKIP_PG = re.compile(rb'^\s*(?:\\c(?:onnect)?\s|CREATE\s+DATABASE\s|DROP\s+DATABASE\s|CREATE\s+ROLE\s|ALTER\s+ROLE\s|DROP\s+ROLE\s|GRANT\s|REVOKE\s|ALTER\s+[A-Z ]+\s.+?\s+OWNER\s+TO\s)', re.I)
CREATE_TABLE = re.compile(rb'^\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:[`"]?[\w$-]+[`"]?\.)?[`"]?([\w$-]+)[`"]?', re.I)
INSERT = re.compile(rb'^\s*INSERT\s+INTO\s+(?:[`"]?[\w$-]+[`"]?\.)?[`"]?([\w$-]+)[`"]?', re.I)
COPY = re.compile(rb'^\s*COPY\s+(?:[\w"]+\.)?"?([\w$-]+)"?\s.*FROM\s+stdin', re.I)
PG_HINT = re.compile(rb'PostgreSQL database dump|^\s*SET\s+(?:statement_timeout|standard_conforming_strings|client_encoding)\b|^\s*COPY\s.+FROM\s+stdin|^\s*SELECT\s+pg_catalog\.set_config', re.I | re.M)
MY_HINT = re.compile(rb'MySQL dump|MariaDB dump|phpMyAdmin SQL Dump|ENGINE\s*=\s*(?:InnoDB|MyISAM|Aria)|/\*!40101|`[\w$]+`', re.I)


def _core():
    from . import app
    return app


def _actor(request):
    try:
        user = accounts.current_user(request)
    except HTTPException:
        user = {}
    return user or {}


def _require_admin(request):
    user = _actor(request)
    if (user.get('role') or 'admin') != 'admin':
        raise HTTPException(403, 'Esta ação exige uma conta de administrador.')
    return user.get('username') or 'admin'


def clean_line(line: bytes, pg: bool):
    """Devolve a linha limpa, ou None quando é para ignorar. Mexe só no que impede a importação noutro servidor."""
    if pg:
        return None if SKIP_PG.match(line) else line
    if SKIP_MYSQL.match(line) or SKIP_VERSIONED.match(line):
        return None
    if b'DEFINER' in line or b'definer' in line:
        line = DEFINER.sub(b'', line)
    if b'0900_' in line:
        line = COLLATION_0900.sub(b'utf8mb4_unicode_ci', line)
    return line


# --------------------------------------------------------------------------- envios por partes
def uploads():
    folder = store.DATA / 'imports'
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder


def _meta_path(upload_id):
    if not UPLOAD_ID.fullmatch(upload_id or ''):
        raise HTTPException(404, 'Envio não encontrado.')
    return uploads() / f'{upload_id}.json'


def load(upload_id):
    path = _meta_path(upload_id)
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        raise HTTPException(404, 'Envio não encontrado ou expirado.')


def save(meta):
    path = _meta_path(meta['id'])
    path.write_text(json.dumps(meta))
    path.chmod(0o600)


def drop(upload_id):
    for suffix in ('.json', '.part', '.sql'):
        (uploads() / f'{upload_id}{suffix}').unlink(missing_ok=True)


def sweep(max_age=24 * 3600):
    """Envios esquecidos (o utilizador fechou a página a meio) não ficam a ocupar disco."""
    now = time.time()
    for path in uploads().glob('*'):
        try:
            if now - path.stat().st_mtime > max_age:
                path.unlink()
        except OSError:
            pass


class UploadIn(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    size: int = Field(gt=0, le=MAX_UPLOAD)


@router.post('/uploads')
def upload_start(data: UploadIn):
    name = Path(data.filename).name
    if not re.search(r'\.(sql|sql\.gz|gz|zip|dump|backup|pgdump)$', name, re.I):
        raise HTTPException(400, 'Formatos aceites: .sql, .sql.gz e .zip (o export do phpMyAdmin, por exemplo) e .dump (pg_dump -Fc).')
    free = shutil.disk_usage(uploads()).free
    if data.size * 3 > free:
        raise HTTPException(507, 'Não há espaço livre suficiente no servidor para receber e preparar este ficheiro.')
    sweep()
    upload_id = secrets.token_hex(12)
    (uploads() / f'{upload_id}.part').touch(mode=0o600)
    save({'id': upload_id, 'filename': name, 'size': data.size, 'received': 0, 'created': time.time(), 'done': False})
    return {'id': upload_id, 'chunk': CHUNK}


@router.put('/uploads/{upload_id}')
async def upload_chunk(upload_id: str, request: Request, offset: int = 0):
    meta = load(upload_id)
    if meta['done']:
        raise HTTPException(409, 'Este envio já terminou.')
    if offset != meta['received']:
        # um bocado repetido (a ligação caiu depois de o servidor o gravar): diz onde continuar
        return {'received': meta['received'], 'retry_from': meta['received']}
    body = await request.body()
    if not body or len(body) > CHUNK + 1024 or meta['received'] + len(body) > meta['size']:
        raise HTTPException(400, 'Bocado do ficheiro inválido.')
    with (uploads() / f'{upload_id}.part').open('ab') as out:
        out.write(body)
    meta['received'] += len(body)
    save(meta)
    return {'received': meta['received']}


def _plain(meta):
    """Abre o ficheiro recebido como texto SQL: descomprime .gz e tira o .sql de dentro de um .zip (o maior, se houver vários)."""
    part = uploads() / f"{meta['id']}.part"
    with part.open('rb') as f:
        magic = f.read(4)
    if magic.startswith(b'PK'):
        archive = zipfile.ZipFile(part)
        entries = [i for i in archive.infolist() if not i.is_dir() and re.search(r'\.sql(\.gz)?$', i.filename, re.I)]
        if not entries:
            raise ValueError('O .zip não tem nenhum ficheiro .sql.')
        entry = max(entries, key=lambda i: i.file_size)
        if entry.file_size > MAX_PLAIN:
            raise ValueError('O ficheiro dentro do .zip é demasiado grande.')
        inner = archive.open(entry)
        return (gzip.open(inner) if entry.filename.lower().endswith('.gz') else inner), entry.filename
    if magic.startswith(b'\x1f\x8b'):
        return gzip.open(part), meta['filename']
    return part.open('rb'), meta['filename']


def is_custom_dump(meta):
    """Arquivo do pg_dump em formato próprio (-Fc): começa por «PGDMP» e importa-se com pg_restore."""
    with (uploads() / f"{meta['id']}.part").open('rb') as f:
        return f.read(5) == b'PGDMP'


TOC_LINE = re.compile(r'^\d+;\s*\d+\s+\d+\s+(TABLE DATA|TABLE)\s+(\S+)\s+(\S+)\s')


def analyse_custom(meta):
    """Descreve um arquivo -Fc pelo índice que o pg_restore lê sem precisar de servidor."""
    part = uploads() / f"{meta['id']}.part"
    tables, data = [], 0
    tool = shutil.which('pg_restore')
    if tool:
        try:
            listing = subprocess.run([tool, '--list', str(part)], capture_output=True, text=True, errors='replace', timeout=300).stdout
        except (OSError, subprocess.TimeoutExpired):
            listing = ''
        for line in listing.splitlines():
            m = TOC_LINE.match(line)
            if m and m[1] == 'TABLE':
                tables.append(m[3])
            elif m:
                data += 1
    return {'source': 'postgresql', 'format': 'custom', 'inner': meta['filename'], 'plain_size': part.stat().st_size, 'lines': 0,
            'tables': sorted(set(tables)), 'insert_statements': data, 'flags': {'use_database': 0, 'definers': 0, 'collations_0900': 0, 'accounts': 0}}


def restore_custom_command(t):
    """pg_restore de um arquivo -Fc lido da entrada padrão: sem donos nem permissões de outro servidor, para no primeiro erro
    e numa só transação (se falhar, a base fica como estava)."""
    base = ['docker', 'exec', '-i', t.container, 'pg_restore', '-U', t.user] if t.container else ['runuser', '-u', 'postgres', '--', 'pg_restore']
    return base + ['--no-owner', '--no-privileges', '--exit-on-error', '--single-transaction', '-d', t.db]


# objetos criados pela importação (como postgres) passam para o dono da base: sem isto a aplicação não conseguia correr as
# suas migrações (ALTER TABLE exige ser dono). Sequências de colunas identity/serial mudam com a tabela.
PG_ADOPT = ("DO $xdc$ DECLARE r record; o text := (SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = current_database()); BEGIN "
            "IF o IN ('postgres') THEN RETURN; END IF; "
            "FOR r IN SELECT format('%I.%I', n.nspname, c.relname) AS ref, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg\\_%' AND c.relkind IN ('r','p','v','m','S','f') "
            "AND c.relowner <> (SELECT oid FROM pg_roles WHERE rolname = o) AND NOT (c.relkind = 'S' AND EXISTS "
            "(SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid AND d.deptype IN ('a','i'))) "
            "AND NOT EXISTS (SELECT 1 FROM pg_depend e WHERE e.classid = 'pg_class'::regclass AND e.objid = c.oid AND e.deptype = 'e') LOOP "
            "EXECUTE format('ALTER %s %s OWNER TO %I', CASE r.relkind WHEN 'S' THEN 'SEQUENCE' WHEN 'v' THEN 'VIEW' WHEN 'm' THEN 'MATERIALIZED VIEW' "
            "WHEN 'f' THEN 'FOREIGN TABLE' ELSE 'TABLE' END, r.ref, o); END LOOP; END $xdc$")


def analyse(meta, sample=None):
    """Lê o dump uma vez e descreve-o, sem o executar."""
    if is_custom_dump(meta):
        return analyse_custom(meta)
    tables, inserts, copies = {}, 0, 0
    flags = {'use_database': 0, 'definers': 0, 'collations_0900': 0, 'accounts': 0}
    head, size, lines = b'', 0, 0
    reader, inner = _plain(meta)
    try:
        while line := reader.readline(1 << 22):
            size += len(line)
            lines += 1
            if size > MAX_PLAIN:
                raise ValueError('O ficheiro descomprimido é demasiado grande.')
            if len(head) < 65536:
                head += line[:4096]
            if (m := CREATE_TABLE.match(line)):
                tables.setdefault(m[1].decode(errors='replace'), 0)
            elif (m := INSERT.match(line)):
                inserts += 1
                name = m[1].decode(errors='replace')
                tables[name] = tables.get(name, 0) + 1
            elif (m := COPY.match(line)):
                copies += 1
                tables.setdefault(m[1].decode(errors='replace'), 0)
            if re.match(rb'^\s*(?:/\*!\d+\s+)?(?:USE\s|CREATE\s+DATABASE\s|DROP\s+DATABASE\s|\\c\s)', line, re.I):
                flags['use_database'] += 1
            if b'DEFINER' in line.upper()[:400] or DEFINER.search(line[:2000]):
                flags['definers'] += 1
            if b'0900_' in line and COLLATION_0900.search(line):
                flags['collations_0900'] += 1
            if re.match(rb'^\s*(?:CREATE\s+USER|GRANT|REVOKE|ALTER\s+USER)\s', line, re.I):
                flags['accounts'] += 1
    finally:
        reader.close()
    pg = bool(PG_HINT.search(head)) or copies > 0
    mysql = bool(MY_HINT.search(head)) and not pg
    return {'source': 'postgresql' if pg else 'mysql' if mysql else 'unknown', 'inner': inner, 'plain_size': size, 'lines': lines,
            'tables': sorted(tables), 'insert_statements': inserts + copies, 'flags': flags}


@router.post('/uploads/{upload_id}/finish')
def upload_finish(upload_id: str):
    meta = load(upload_id)
    if meta['received'] != meta['size']:
        raise HTTPException(409, f"O envio está incompleto ({meta['received']} de {meta['size']} bytes).")
    try:
        report = analyse(meta)
    except (ValueError, OSError, zipfile.BadZipFile, EOFError, zlib.error) as exc:
        drop(upload_id)
        raise HTTPException(400, f'Não consegui ler o ficheiro: {exc}')
    if not report['plain_size']:
        drop(upload_id)
        raise HTTPException(400, 'O ficheiro está vazio.')
    meta.update(done=True, report=report)
    save(meta)
    return {'id': upload_id, 'filename': meta['filename'], 'size': meta['size'], **report}


@router.delete('/uploads/{upload_id}')
def upload_cancel(upload_id: str):
    load(upload_id)
    drop(upload_id)
    return {'ok': True}


# --------------------------------------------------------------------------- importar
def _target(key, db):
    if not DB_NAME.fullmatch(db or '') or db in SYSTEM_DBS:
        raise HTTPException(400, 'Escolhe uma base de dados de uma aplicação (não as do sistema).')
    return dbexplorer.target(key, db)


def import_command(t):
    """Cliente de administração para a importação. MariaDB: --force não; para no primeiro erro. PostgreSQL: ON_ERROR_STOP."""
    if t.pg:
        return t.client()
    return t.client()[:-2] + ['--max-allowed-packet=1G', '-D', t.db] if t.client()[-2:] == ['-D', t.db] else t.client()


def row_counts(t, limit=300):
    """Linhas exatas de cada tabela depois de importar (COUNT(*), no máximo `limit` tabelas)."""
    names = [r['name'] for r in dbexplorer.tables(t.key, t.db) if r['kind'] == 'table'][:limit]
    out = []
    for name in names:
        try:
            _, rows = t.query(f'SELECT COUNT(*) FROM {t.table_ref("public", name)}')
            out.append({'table': name, 'rows': int(rows[0][0])})
        except (RuntimeError, ValueError, IndexError, HTTPException):
            out.append({'table': name, 'rows': None})
    return out


def run_import(meta, t, log, backup=True):
    report = meta['report']
    if t.pg and report['source'] == 'mysql':
        raise RuntimeError('Este ficheiro é um dump de MySQL/MariaDB e a base escolhida é PostgreSQL. Os dois formatos não são compatíveis: '
                           'cria uma base MariaDB e importa nela, ou converte o dump com uma ferramenta própria (por exemplo pgloader).')
    if not t.pg and report['source'] == 'postgresql':
        raise RuntimeError('Este ficheiro é um dump de PostgreSQL e a base escolhida é MariaDB. Importa-o numa base PostgreSQL.')
    engine_label = 'PostgreSQL' if t.pg else 'MariaDB / MySQL'
    if backup:
        log('A guardar uma cópia de segurança da base antes de importar…')
        saved = backups.dump(engine_label, t.db, t.container, t.user if t.container else None, prefix=f'{t.db}-pre-import', log=log)
        log(f'✓ Cópia de segurança: {saved.name} (em Bases de dados → Backups).')
    if report.get('format') == 'custom':
        return run_restore_custom(meta, t, log)
    reader, _ = _plain(meta)
    skipped = changed = 0
    log(f"A importar {meta['filename']} ({report['plain_size'] // 1048576} MB, {len(report['tables'])} tabelas) para «{t.db}»…")
    process = subprocess.Popen(import_command(t), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, cwd='/')
    started, done = time.monotonic(), 0
    try:
        if not t.pg:
            process.stdin.write(b'SET FOREIGN_KEY_CHECKS=0;\nSET UNIQUE_CHECKS=0;\n')
        while line := reader.readline(1 << 22):
            cleaned = clean_line(line, t.pg)
            if cleaned is None:
                skipped += 1
                continue
            changed += cleaned is not line and cleaned != line
            process.stdin.write(cleaned)
            done += len(line)
            if time.monotonic() - started > 15:
                started = time.monotonic()
                log(f"… {done * 100 // max(1, report['plain_size'])}%")
        if not t.pg:
            process.stdin.write(b'\nSET FOREIGN_KEY_CHECKS=1;\nSET UNIQUE_CHECKS=1;\n')
        process.stdin.close()
    except BrokenPipeError:
        pass
    finally:
        reader.close()
    error = process.stderr.read().decode(errors='replace')
    process.stderr.close()
    if process.wait(timeout=7200):
        raise RuntimeError('A importação parou no primeiro erro (a cópia de segurança ficou guardada):\n' + error[-2000:])
    if skipped:
        log(f'{skipped} linha(s) ignoradas (mudança de base, contas ou permissões de outro servidor).')
    if changed:
        log(f'{changed} linha(s) ajustadas (DEFINER de outro utilizador, collations do MySQL 8).')
    if t.pg:
        owner = t.query(f"SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = {t.literal(t.db)}")[1]
        if owner and owner[0][0] not in ('postgres', None):
            role = '"' + owner[0][0].replace('"', '""') + '"'
            t.script([f'GRANT ALL ON ALL TABLES IN SCHEMA public TO {role}', f'GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO {role}'])
            adopt_objects(t, log)
            log(f'✓ Tabelas importadas acessíveis ao dono da base ({owner[0][0]}).')
    return finish_import(meta, t, log)


def adopt_objects(t, log):
    try:
        t.script([PG_ADOPT])
    except RuntimeError as exc:
        log(f'Aviso: não passei as tabelas importadas para o dono da base ({str(exc)[-200:]}).')


def run_restore_custom(meta, t, log):
    """Arquivo -Fc (pg_dump --format=custom) com pg_restore."""
    if not t.pg:
        raise RuntimeError('Um arquivo do pg_dump só se importa numa base PostgreSQL.')
    log(f"A repor {meta['filename']} ({meta['size'] // 1048576} MB) em «{t.db}» com pg_restore…")
    with (uploads() / f"{meta['id']}.part").open('rb') as source:
        result = subprocess.run(restore_custom_command(t), stdin=source, capture_output=True, timeout=7200, cwd='/')
    if result.returncode:
        raise RuntimeError('O pg_restore parou no primeiro erro (nada foi alterado; a cópia de segurança ficou guardada):\n'
                           + result.stderr.decode(errors='replace')[-2000:])
    adopt_objects(t, log)
    return finish_import(meta, t, log)


def finish_import(meta, t, log):
    dbexplorer.forget()
    counts = row_counts(t)
    log('✓ Importação concluída. Linhas por tabela:')
    for c in counts:
        log(f"  {c['table']}: {'?' if c['rows'] is None else c['rows']}")
    store.set_setting(f'dbimport:{t.key}:{t.db}', json.dumps({'at': time.time(), 'file': meta['filename'], 'counts': counts}))
    forget_overview()
    return counts


class ImportIn(BaseModel):
    upload: str
    key: str = Field(max_length=200)
    db: str = Field(max_length=64)
    backup: bool = True


@router.post('/import')
def import_start(data: ImportIn, request: Request):
    actor = _require_admin(request)
    meta = load(data.upload)
    if not meta.get('done'):
        raise HTTPException(409, 'Termina primeiro o envio do ficheiro.')
    t = _target(data.key, data.db)
    source = meta['report']['source']
    if t.pg and source == 'mysql':
        raise HTTPException(400, 'Um dump de MySQL/MariaDB não se importa diretamente numa base PostgreSQL. Escolhe uma base MariaDB.')
    if not t.pg and source == 'postgresql':
        raise HTTPException(400, 'Um dump de PostgreSQL só se importa numa base PostgreSQL.')

    def perform(log):
        try:
            system.require_linux()
            run_import(meta, t, log, data.backup)
        finally:
            drop(data.upload)

    store.audit('db.imported', f"{t.key}/{t.db} · {meta['filename']} · {meta['size']} B", actor=actor)
    return _core().enqueue(f'db.{t.key}.{t.db}.import', perform, unique=True)


@router.get('/last-import')
def last_import(key: str, db: str):
    raw = store.setting(f'dbimport:{key}:{db}', '')
    return json.loads(raw) if raw else {}


# --------------------------------------------------------------------------- exportar
def export_command(t, tables=(), custom=False):
    for name in tables:
        if not TABLE.fullmatch(name):
            raise HTTPException(400, 'Nome de tabela inválido.')
    if t.pg:
        base = ['docker', 'exec', t.container, 'pg_dump', '-U', t.user] if t.container else ['runuser', '-u', 'postgres', '--', 'pg_dump']
        return (base + ['--no-owner', '--no-privileges'] + (['--format=custom'] if custom else [])
                + [x for name in tables for x in ('-t', t.ident('public').strip('"') + '.' + t.ident(name))] + ['--', t.db])
    if t.container:
        return dbexplorer.container_dump(t.container, t.db, '--single-transaction', '--routines', '--triggers') + list(tables)
    return [shutil.which('mariadb-dump') or 'mysqldump', '--single-transaction', '--routines', '--triggers', '--skip-definer' if _supports_skip_definer() else '--triggers',
            '--', t.db, *tables]


def _supports_skip_definer():
    return bool(shutil.which('mariadb-dump'))       # o mariadb-dump (10.11+) tem --skip-definer; o mysqldump antigo não


def _gzip_stream(command):
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd='/')
    compressor = zlib.compressobj(6, zlib.DEFLATED, 31)       # 31: cabeçalho gzip
    try:
        while chunk := process.stdout.read(1 << 20):
            yield compressor.compress(chunk)
        yield compressor.flush()
    finally:
        process.stdout.close()
        process.wait(timeout=60)


def _raw_stream(command):
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd='/')
    try:
        while chunk := process.stdout.read(1 << 20):
            yield chunk
    finally:
        process.stdout.close()
        process.wait(timeout=60)


@router.get('/export')
def export(key: str, db: str, request: Request, tables: str = '', format: str = 'sql'):
    """Dump .sql.gz de uma base (ou só das tabelas pedidas); no PostgreSQL também o arquivo .dump do pg_dump (-Fc, já comprimido,
    repõe-se com pg_restore). Só administradores; fica no registo de auditoria."""
    actor = _require_admin(request)
    t = _target(key, db)
    chosen = [x for x in tables.split(',') if x][:200]
    custom = format == 'custom' and t.pg
    command = export_command(t, chosen, custom=True) if custom else export_command(t, chosen)
    store.audit('db.exported', f"{t.key}/{db}{' · ' + ', '.join(chosen)[:200] if chosen else ''}{' · pg_dump -Fc' if custom else ''}", actor=actor)
    if custom:
        name = f"{db}-{time.strftime('%Y%m%d-%H%M%S')}.dump"
        return StreamingResponse(_raw_stream(command), media_type='application/octet-stream',
                                 headers={'Content-Disposition': f'attachment; filename="{name}"', 'Cache-Control': 'no-store'})
    name = f"{db}-{time.strftime('%Y%m%d-%H%M%S')}.sql.gz"
    return StreamingResponse(_gzip_stream(command), media_type='application/gzip',
                             headers={'Content-Disposition': f'attachment; filename="{name}"', 'Cache-Control': 'no-store'})


# --------------------------------------------------------------------------- visão geral e ligação a sites
def links_by_database():
    """{(motor, base): [{site, name, prefix, user}]} a partir do `.env` de cada projeto (só nomes; a palavra-passe não sai)."""
    out = {}
    for site in store.sites():
        try:
            env = deploy.environment(site)
        except (OSError, ValueError):
            continue
        prefixes = {k[:-len('DB_NAME')] for k in env if k.endswith('DB_NAME') and projectdb.PREFIX.fullmatch(k[:-len('DB_NAME')])}
        for prefix in sorted(prefixes):
            link = projectdb.connection(env, prefix)
            if link and link['local']:
                out.setdefault((link['engine'], link['name']), []).append({'site': site['id'], 'name': site['name'], 'prefix': prefix, 'user': link['user']})
    return out


def _table_counts():
    """Número de tabelas por base local (uma consulta por motor)."""
    counts = {}
    if not system.LINUX:
        return counts
    mysql = shutil.which('mariadb') or shutil.which('mysql')
    if mysql:
        try:
            raw = system.run([mysql, '--batch', '--skip-column-names', '-e', "SELECT table_schema, COUNT(*) FROM information_schema.tables WHERE table_type='BASE TABLE' GROUP BY table_schema;"])
            for line in raw.strip().splitlines():
                name, n = line.split('\t')
                counts[('mariadb', name)] = int(n)
        except (RuntimeError, ValueError):
            pass
    if shutil.which('psql'):
        for d in system.databases():
            if d.get('engine') == 'PostgreSQL' and not d.get('container') and not d.get('error') and d['name'] not in SYSTEM_DBS:
                try:
                    raw = system.run(['runuser', '-u', 'postgres', '--', 'psql', '-At', '-d', d['name'], '-c',
                                      "SELECT count(*) FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema')"])
                    counts[('postgresql', d['name'])] = int(raw.strip() or 0)
                except (RuntimeError, ValueError):
                    pass
    return counts


def forget_overview():
    from . import features
    features._cache.pop('dbhub:overview', None)


def engine_key(label):
    label = str(label or '').lower()
    return 'postgresql' if label.startswith('postgres') else 'mariadb' if label.startswith('maria') else None


@router.get('/overview')
def overview():
    from . import features
    data = features.cached('dbhub:overview', 20, lambda: {'databases': system.databases(), 'tables': _table_counts()})
    links = links_by_database()
    rows = []
    for d in data['databases']:
        if d.get('error'):
            continue
        engine = engine_key(d.get('engine'))
        local = not d.get('container')
        rows.append({**d, 'key': engine + (f"@{d['instance']}" if d.get('container') else ''), 'engine_key': engine,
                     'system': d.get('name') in SYSTEM_DBS, 'tables': data['tables'].get((engine, d.get('name'))) if local else None,
                     'sites': links.get((engine, d.get('name')), []) if local else []})
    errors = [d for d in data['databases'] if d.get('error')]
    return {'databases': rows, 'errors': errors, 'sites': [{'id': s['id'], 'name': s['name'], 'runtime': s.get('runtime')} for s in store.sites()],
            'engines': sorted({r['key'] for r in rows})}


def link_statements(engine, db, user, password):
    if engine == 'postgresql':
        return [f'DO $xdc$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = \'{user}\') THEN ALTER ROLE "{user}" LOGIN PASSWORD \'{password}\'; '
                f'ELSE CREATE ROLE "{user}" LOGIN PASSWORD \'{password}\'; END IF; END $xdc$;',
                f'GRANT ALL PRIVILEGES ON DATABASE "{db}" TO "{user}";']
    out = []
    for host in ('localhost', '127.0.0.1'):
        out += [f"CREATE OR REPLACE USER '{user}'@'{host}' IDENTIFIED BY '{password}';", f"GRANT ALL PRIVILEGES ON `{db}`.* TO '{user}'@'{host}';"]
    return out + ['FLUSH PRIVILEGES;']


def link_user(db, site_id):
    base = re.sub(r'[^a-z0-9_]', '_', f'{db.lower()[:16]}_{site_id.lower()[:12]}').strip('_')
    return base if projectdb.NAME.fullmatch(base) else 'u_' + base[:28]


class LinkIn(BaseModel):
    key: str = Field(max_length=200)
    db: str = Field(max_length=64)
    site: str = Field(max_length=64)
    prefix: str = Field(default='', max_length=22)
    overwrite: bool = False
    restart: bool = True


@router.post('/link')
def link(data: LinkIn, request: Request):
    """Liga uma base deste servidor a um projeto: conta própria (só esta base) e a ligação escrita no `.env` dele."""
    actor = _require_admin(request)
    site = store.site(data.site)
    if not site:
        raise HTTPException(404, 'Projeto não encontrado.')
    if not projectdb.PREFIX.fullmatch(data.prefix):
        raise HTTPException(400, 'Prefixo inválido: maiúsculas e algarismos terminados em _ (ex.: TIM_) ou vazio.')
    engine, container = dbexplorer.split_key(data.key)
    if container:
        raise HTTPException(400, 'Bases dentro de containers ligam-se pela rede Docker do próprio projeto: usa o separador Utilizadores para criar a conta.')
    if not projectdb.NAME.fullmatch(data.db):
        raise HTTPException(400, 'Só bases com nome em minúsculas, algarismos e _ se ligam automaticamente.')
    t = _target(data.key, data.db)
    taken = [k for k in (data.prefix + 'DB_NAME', data.prefix + 'DB_PASSWORD') if k in deploy.environment(site)]
    if taken and not data.overwrite:
        raise HTTPException(409, f"O projeto já tem {', '.join(taken)}. Marca «substituir» ou usa um prefixo (ex.: TIM_).")
    user = link_user(data.db, data.site)

    def perform(log):
        system.require_linux()
        password = secrets.token_urlsafe(24)
        admin = dbexplorer.Target(engine, 'postgres' if engine == 'postgresql' else 'mysql', None, 'postgres')
        for sql in link_statements(engine, data.db, user, password):
            try:
                dbexplorer.execute(admin.client(), stdin=sql + '\n', timeout=60)
            except RuntimeError as exc:
                raise RuntimeError(str(exc)[-600:].replace(password, '••••')) from None
        if engine == 'postgresql':
            from . import dbusers
            dbusers.run_sql(t, [s for s in dbusers.grant_statements('postgresql', data.db, user, 'owner') if 'DATABASE' not in s])
        log(f'✓ Conta «{user}» com acesso só a «{data.db}».')
        values = projectdb.variables(engine, data.db, user, password, data.prefix)
        deploy.save_environment(site, values, mode='merge')
        log('✓ Ligação escrita no .env de ' + site['name'] + ': ' + ', '.join(values))
        if data.restart and site.get('deployed_at'):
            try:
                deploy.restart(site, log)
            except (OSError, RuntimeError) as exc:
                log(f'Aviso: não reiniciei o projeto ({exc}).')
        forget_overview()

    store.audit('db.linked', f"{data.key}/{data.db} → {data.site}{' · ' + data.prefix if data.prefix else ''}", actor=actor)
    return _core().enqueue(f'site.{data.site}.database', perform, unique=True)


def link_keys(env, prefix):
    keys = [prefix + k for k in ('DB_HOST', 'DB_PORT', 'DB_NAME', 'DB_USER', 'DB_PASSWORD')]
    keys.append('ConnectionStrings__' + (prefix.rstrip('_').capitalize() or 'Default'))
    if not prefix:
        keys.append('DATABASE_URL')
    return [k for k in keys if k in env]


class UnlinkIn(BaseModel):
    site: str = Field(max_length=64)
    prefix: str = Field(default='', max_length=22)
    drop_user: bool = False


@router.post('/unlink')
def unlink(data: UnlinkIn, request: Request):
    """Retira do `.env` do projeto as variáveis desta ligação. Opcionalmente apaga a conta que só servia esta ligação."""
    actor = _require_admin(request)
    site = store.site(data.site)
    if not site or not projectdb.PREFIX.fullmatch(data.prefix):
        raise HTTPException(404, 'Ligação não encontrada.')
    env = deploy.environment(site)
    found = projectdb.connection(env, data.prefix)
    keys = link_keys(env, data.prefix)
    if not found or not keys:
        raise HTTPException(404, 'Este projeto não tem essa ligação no .env.')

    def perform(log):
        system.require_linux()
        deploy.save_environment(site, {}, mode='merge', remove=keys)
        log('✓ Retiradas do .env: ' + ', '.join(keys))
        if data.drop_user and found['local'] and found['user'] not in ('root', 'postgres', found['name']):
            admin = dbexplorer.Target(found['engine'], 'postgres' if found['engine'] == 'postgresql' else 'mysql', None, 'postgres')
            sql = (f'DROP OWNED BY "{found["user"]}"; DROP ROLE IF EXISTS "{found["user"]}";' if found['engine'] == 'postgresql'
                   else f"DROP USER IF EXISTS '{found['user']}'@'localhost', '{found['user']}'@'127.0.0.1';")
            try:
                if found['engine'] == 'postgresql':
                    dbexplorer.execute(dbexplorer.Target('postgresql', found['name']).client(), stdin=sql.split(';')[0] + ';\n', timeout=60)
                    dbexplorer.execute(admin.client(), stdin=sql.split(';', 1)[1].strip() + '\n', timeout=60)
                else:
                    dbexplorer.execute(admin.client(), stdin=sql + '\n', timeout=60)
                log(f"✓ Conta «{found['user']}» apagada (a base e os dados ficam).")
            except RuntimeError as exc:
                log(f'Aviso: não apaguei a conta ({str(exc)[-200:]}).')
        forget_overview()
        log('A base de dados e os dados não foram tocados. Reinicia o projeto para deixar de a usar.')

    store.audit('db.unlinked', f"{data.site}{' · ' + data.prefix if data.prefix else ''} · {found['engine']}/{found['name']}", actor=actor)
    return _core().enqueue(f'site.{data.site}.database', perform, unique=True)
