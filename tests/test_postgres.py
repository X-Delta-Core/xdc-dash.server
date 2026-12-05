"""PostgreSQL como motor de primeira linha: instalação e configuração (cálculos), bases de projetos (variáveis, privilégios,
rodar e apagar), modo só de leitura do explorador, importação de arquivos -Fc, cópias de segurança e o assistente de migração
MariaDB → PostgreSQL.

Os testes com motores reais usam o PostgreSQL 17 e o MariaDB locais desta máquina de desenvolvimento quando existem
(ver LOCAL_PG / LOCAL_MY) e são ignorados quando não existem. Só criam bases e contas começadas por pgx_ e apagam-nas no fim."""
import json
import os
import secrets
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from test_panel import config, shared_session  # unittest discover -s tests
except ImportError:  # python -m unittest tests.test_postgres
    from tests.test_panel import config, shared_session
from server import app, backups, backupsets, dbexplorer, dbhub, dbproject, dbusers, deploy, pgmigrate, pgserver, projectdb, restoretest, store, system

PG_BIN = Path(os.environ.get('XDC_TEST_PG_BIN', r'C:\Users\fleon\Desktop\xdc-tmain\_tools\pg17\pgsql\bin'))
PG_CONN = ['-h', '127.0.0.1', '-p', os.environ.get('XDC_TEST_PG_PORT', '5433'), '-U', 'postgres']
MY_BIN = Path(os.environ.get('XDC_TEST_MY_BIN', r'C:\xampp2\mysql\bin'))
MY_CONN = ['--default-character-set=utf8mb4', '-h', '127.0.0.1', '-P', os.environ.get('XDC_TEST_MY_PORT', '3306'), '-u', 'root']


def _tool(folder, name):
    for candidate in (folder / f'{name}.exe', folder / name):
        if candidate.is_file():
            return str(candidate)
    return None


def _alive(command):
    try:
        return subprocess.run(command, capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


PSQL, MYSQL = _tool(PG_BIN, 'psql'), _tool(MY_BIN, 'mysql') or _tool(MY_BIN, 'mariadb')
HAVE_PG = bool(PSQL) and _alive([PSQL, *PG_CONN, '-d', 'postgres', '-Atc', 'SELECT 1'])
HAVE_MY = bool(MYSQL) and _alive([MYSQL, *MY_CONN, '-e', 'SELECT 1'])


def local_pg(tool):
    return [_tool(PG_BIN, tool), *PG_CONN]


def pg(sql, db='postgres'):
    result = subprocess.run(local_pg('psql') + ['-X', '-q', '-At', '-v', 'ON_ERROR_STOP=1', '-d', db], input=sql.encode(), capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors='replace'))
    return result.stdout.decode()


def my(sql):
    result = subprocess.run([MYSQL, *MY_CONN], input=sql.encode(), capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors='replace'))
    return result.stdout.decode()


def as_local(command):
    """Um comando do servidor (runuser -u postgres -- psql …) apontado para o PostgreSQL local de testes."""
    if command[:4] == ['runuser', '-u', 'postgres', '--']:
        command = command[4:]
    return local_pg(command[0]) + command[1:]


# ---------------------------------------------------------------- cálculos e texto (qualquer sistema)
class ServerConfigTests(unittest.TestCase):
    def test_memory_follows_ram_and_shrinks_beside_mariadb(self):
        alone, shared = pgserver.tuning(2 * 1024 ** 3, 2), pgserver.tuning(2 * 1024 ** 3, 2, shared_with_mariadb=True)
        self.assertEqual((alone['shared_buffers'], shared['shared_buffers']), ('512MB', '256MB'))
        self.assertEqual(pgserver.tuning(512 * 1024 ** 2)['shared_buffers'], '128MB')
        self.assertEqual(pgserver.tuning(128 * 1024 ** 3, 32)['shared_buffers'], '8192MB')          # teto
        for ram in (256 * 1024 ** 2, 4 * 1024 ** 3, 64 * 1024 ** 3):
            t = pgserver.tuning(ram, 4)
            self.assertTrue(4 <= int(t['work_mem'][:-2]) <= 64)
            self.assertTrue(32 <= int(t['maintenance_work_mem'][:-2]) <= 1024)
            self.assertLess(int(t['shared_buffers'][:-2]), int(t['effective_cache_size'][:-2]) + 1)

    def test_config_listens_only_on_loopback_with_scram(self):
        text = pgserver.config_text(pgserver.tuning(4 * 1024 ** 3, 2))
        self.assertIn("listen_addresses = '127.0.0.1,::1'", text)
        self.assertIn("password_encryption = 'scram-sha-256'", text)
        self.assertIn("shared_buffers = '1024MB'", text)
        self.assertIn('checkpoint_completion_target = 0.9', text)

    def test_hba_review_keeps_custom_rules_and_flags_weak_methods(self):
        debian = ('local all postgres peer\nlocal all all peer\nhost all all 127.0.0.1/32 scram-sha-256\nhost all all ::1/128 scram-sha-256\n'
                  'local replication all peer\nhost replication all 127.0.0.1/32 scram-sha-256\n')
        self.assertEqual(pgserver.hba_review(debian), {'problems': [], 'replaceable': True})
        self.assertEqual(pgserver.hba_review(pgserver.MANAGED_HBA)['problems'], [])
        weak = pgserver.hba_review('host all all 127.0.0.1 255.255.255.255 trust\nhost all all ::1/128 md5\n')
        self.assertTrue(weak['replaceable'])
        self.assertEqual(len(weak['problems']), 2)
        docker = pgserver.hba_review(debian + 'host all all 172.17.0.0/16 scram-sha-256\n')
        self.assertFalse(docker['replaceable'])

    def test_status_off_linux_is_honest(self):
        with patch.object(pgserver.system, 'LINUX', False):
            s = pgserver.status()
        self.assertFalse(s['installed'])
        self.assertIn('shared_buffers', s['recommended'])


class ProjectFormatTests(unittest.TestCase):
    def test_env_formats_for_postgres(self):
        v = projectdb.variables('postgresql', 'loja', 'loja', 'pw-1_x')
        self.assertEqual(v['DATABASE_URL'], 'postgres://loja:pw-1_x@127.0.0.1:5432/loja')
        self.assertEqual(v['ConnectionStrings__Default'], 'Host=127.0.0.1;Port=5432;Database=loja;Username=loja;Password=pw-1_x')
        self.assertEqual((v['DB_HOST'], v['DB_PORT'], v['DB_NAME'], v['DB_USER'], v['DB_PASSWORD']), ('127.0.0.1', '5432', 'loja', 'loja', 'pw-1_x'))
        second = projectdb.variables('postgresql', 'loja', 'loja', 'pw', 'PG_')
        self.assertIn('ConnectionStrings__Pg', second)
        self.assertNotIn('DATABASE_URL', second)
        self.assertEqual(projectdb.connection(second, 'PG_')['engine'], 'postgresql')

    def test_owner_role_has_least_privileges(self):
        sql = ' '.join(projectdb.statements('postgresql', 'loja', 'loja', 'pw'))
        for word in ('NOSUPERUSER', 'NOCREATEDB', 'NOCREATEROLE', 'NOREPLICATION', 'REVOKE ALL ON DATABASE "loja" FROM PUBLIC', 'OWNER "loja"'):
            self.assertIn(word, sql)

    def test_rotate_and_drop_statements(self):
        self.assertEqual(dbproject.password_statements('postgresql', 'loja', 'pw'), ['ALTER ROLE "loja" WITH LOGIN PASSWORD \'pw\';'])
        self.assertEqual(len(dbproject.password_statements('mariadb', 'loja', 'pw')), 3)
        drop = dbproject.drop_statements('postgresql', 'loja', 'loja')
        self.assertIn('DROP DATABASE IF EXISTS "loja" WITH (FORCE);', drop)
        self.assertEqual(drop[-1], 'DROP ROLE IF EXISTS "loja";')
        self.assertNotIn('DROP USER', ' '.join(dbproject.drop_statements('mariadb', 'loja', 'loja', drop_user=False)))
        with self.assertRaises(ValueError):
            dbproject.drop_statements('postgresql', 'x"; DROP', 'loja')


class ReadOnlyTests(unittest.TestCase):
    def test_leaving_read_only_mode_is_refused(self):
        for sql in ('SET default_transaction_read_only = off; COMMIT; DELETE FROM t', 'commit; delete from t', 'SELECT set_config(\'transaction_read_only\', \'off\', false)',
                    'SET SESSION TRANSACTION READ WRITE; DELETE FROM t', "SELECT E'\\''; COMMIT; DELETE FROM t; SELECT 'x'", 'DO $$ BEGIN DELETE FROM t; END $$'):
            self.assertTrue(dbexplorer.escapes_read_only(sql), sql)
        self.assertTrue(dbexplorer.escapes_read_only('SELECT 1 # 2; COMMIT', pg=True))
        for sql in ("SELECT CASE WHEN a THEN 'commit' ELSE 'x' END FROM t", 'SELECT * FROM "commit"', 'WITH x AS (SELECT 1) SELECT * FROM x',
                    "SELECT 'a; COMMIT' -- ; COMMIT", 'SELECT begin_date, end_date FROM t'):
            self.assertFalse(dbexplorer.escapes_read_only(sql), sql)
        with self.assertRaises(RuntimeError):
            dbexplorer.Target('postgresql', 'x').query('COMMIT; DELETE FROM t')


# ---------------------------------------------------------------- tradução MariaDB → PostgreSQL (sem motores)
def column(table, name, data_type, column_type, nullable='YES', default=None, extra='', **more):
    return {'table': table, 'name': name, 'data_type': data_type, 'column_type': column_type, 'nullable': nullable, 'default': default, 'extra': extra, **more}


class MappingTests(unittest.TestCase):
    def test_exact_type_mapping(self):
        cases = [(('tinyint', 'tinyint(1)'), 'smallint'), (('tinyint', 'tinyint(3) unsigned'), 'smallint'), (('smallint', 'smallint(5) unsigned'), 'integer'),
                 (('int', 'int(11)'), 'integer'), (('int', 'int(10) unsigned'), 'bigint'), (('bigint', 'bigint(20)'), 'bigint'),
                 (('bigint', 'bigint(20) unsigned'), 'numeric(20,0)'), (('varchar', 'varchar(80)'), 'varchar(80)'), (('longtext', 'longtext'), 'text'),
                 (('blob', 'blob'), 'bytea'), (('json', 'json'), 'jsonb'), (('enum', "enum('a','b')"), 'text'), (('date', 'date'), 'date'),
                 (('time', 'time'), 'interval'), (('year', 'year(4)'), 'smallint'), (('bit', 'bit(3)'), 'bit(3)'), (('float', 'float'), 'real')]
        for (dt, ct), wanted in cases:
            extra = {'length': 80} if dt == 'varchar' else {}
            self.assertEqual(pgmigrate.map_type(column('t', 'c', dt, ct, **extra))[0], wanted, ct)
        self.assertEqual(pgmigrate.map_type(column('t', 'c', 'datetime', 'datetime(3)', dt_precision=3))[0], 'timestamp(3)')
        self.assertEqual(pgmigrate.map_type(column('t', 'c', 'decimal', 'decimal(10,2)', precision=10, scale=2))[0], 'numeric(10,2)')
        self.assertEqual(pgmigrate.map_type(column('t', 'c', 'longtext', 'longtext'), is_json=True)[0], 'jsonb')
        self.assertEqual(pgmigrate.map_type(column('t', 'id', 'bigint', 'bigint(20) unsigned', extra='auto_increment'))[0], 'bigint')
        self.assertIsNotNone(pgmigrate.map_type(column('t', 'g', 'point', 'point'))[2])

    def test_defaults(self):
        d = lambda *a, **k: pgmigrate.pg_default(column('t', 'c', *a, **k), pgmigrate.map_type(column('t', 'c', *a, **k))[0], True)
        self.assertEqual(d('varchar', 'varchar(5)', default="'it''s'", length=5), ("'it''s'", None))
        self.assertEqual(d('int', 'int(11)', default='0'), ('0', None))
        self.assertEqual(d('int', 'int(11)', default='NULL'), (None, None))
        self.assertEqual(d('datetime', 'datetime', default='current_timestamp()'), ('CURRENT_TIMESTAMP', None))
        self.assertEqual(d('bit', 'bit(1)', default="b'1'"), ("B'1'", None))
        self.assertIsNone(d('datetime', 'datetime', default="'0000-00-00 00:00:00'")[0])
        self.assertIsNotNone(d('varchar', 'varchar(36)', default='uuid()', length=36)[1])
        self.assertEqual(pgmigrate.enum_values("enum('a','it''s','c,d')"), ['a', "it's", 'c,d'])

    def test_plan_orders_keys_after_data_and_resets_sequences(self):
        schema = {'database': 'loja', 'version': '11.8.3-MariaDB', 'mariadb': True, 'routines': 1, 'triggers': 0,
                  'tables': [{'name': 'clientes', 'auto': 120, 'kind': 'BASE TABLE'}, {'name': 'vista', 'auto': None, 'kind': 'VIEW'}],
                  'columns': [column('clientes', 'id', 'int', 'int(10) unsigned', 'NO', extra='auto_increment'),
                              column('clientes', 'estado', 'enum', "enum('ativo','inativo')", 'NO', default="'ativo'"),
                              column('clientes', 'dados', 'longtext', 'longtext')],
                  'indexes': [{'table': 'clientes', 'index': 'PRIMARY', 'non_unique': 0, 'seq': 1, 'column': 'id', 'sub_part': None, 'type': 'BTREE'},
                              {'table': 'clientes', 'index': 'estado', 'non_unique': 1, 'seq': 1, 'column': 'estado', 'sub_part': None, 'type': 'BTREE'}],
                  'fks': [], 'json_columns': [['clientes', 'dados']]}
        plan = pgmigrate.build_plan(schema)
        t = plan['tables'][0]
        self.assertIn('"id" bigint GENERATED BY DEFAULT AS IDENTITY NOT NULL', t['create'])
        self.assertIn('"dados" jsonb', t['create'])
        self.assertIn('PRIMARY KEY ("id")', t['post'][0])
        self.assertIn('GREATEST(COALESCE(MAX("id"), 0) + 1, 120)', t['sequences'][0])
        self.assertIn("CHECK (\"estado\" IN ('ativo', 'inativo'))", t['checks'][0]['sql'])
        self.assertEqual(plan['views'], ['vista'])
        self.assertTrue(any('procedimento' in w for w in plan['warnings']))
        self.assertIn('CREATE TABLE "clientes"', pgmigrate.summary(plan)['sql'])

    def test_index_names_never_collide(self):
        taken = set()
        names = [pgmigrate.short('x' * 70, taken) for _ in range(3)]
        self.assertEqual(len(set(names)), 3)
        self.assertTrue(all(len(n.encode()) <= 63 for n in names))


# ---------------------------------------------------------------- API (sem motores: as operações são capturadas)
class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = shared_session()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.jobs = []
        for patcher in (patch.object(deploy, 'ROOT', self.root), patch.object(system, 'require_linux', lambda: None), patch.object(deploy, 'own_environment', lambda site: None),
                        patch.object(app, 'enqueue', lambda kind, callback, unique=False: self.jobs.append((kind, callback)) or {'job_id': 'x'})):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.site = config(id='pgloja', runtime='node', domain='pgloja.exemplo.pt', source='git')
        store.save_site(self.site)
        self.addCleanup(store.execute, 'DELETE FROM sites WHERE id=?', ('pgloja',))
        deploy.save_environment(self.site, projectdb.variables('postgresql', 'pgloja', 'pgloja', 'antiga-palavra-passe'), mode='merge')

    def call(self, method, url, **kwargs):
        return self.session['client'].request(method, url, headers={'X-CSRF-Token': self.session['csrf']}, **kwargs)

    def test_rotate_writes_every_format_and_hides_the_password(self):
        r = self.call('POST', '/api/dbhub/project/pgloja/rotate', json={'prefix': '', 'restart': False})
        self.assertEqual(r.status_code, 200, r.text)
        ran = []
        with patch.object(dbexplorer, 'execute', lambda args, stdin=None, timeout=45: ran.append(stdin) or ''):
            self.jobs[-1][1](lambda m: None)
        env = deploy.environment(self.site)
        self.assertNotEqual(env['DB_PASSWORD'], 'antiga-palavra-passe')
        self.assertIn(f"ALTER ROLE \"pgloja\" WITH LOGIN PASSWORD '{env['DB_PASSWORD']}'", ran[0])
        self.assertTrue(env['DATABASE_URL'].startswith('postgres://pgloja:'))
        self.assertTrue(env['ConnectionStrings__Default'].endswith('Password=' + env['DB_PASSWORD']))
        listing = self.call('GET', '/api/dbhub/project/pgloja').json()['links'][0]
        self.assertNotIn('password', listing)
        self.assertIn('DATABASE_URL', listing['variables'])

    def test_drop_needs_the_exact_name_and_cleans_the_env(self):
        self.assertEqual(self.call('POST', '/api/dbhub/project/pgloja/drop', json={'confirm': 'outra'}).status_code, 400)
        r = self.call('POST', '/api/dbhub/project/pgloja/drop', json={'confirm': 'pgloja', 'backup': False})
        self.assertEqual(r.status_code, 200, r.text)
        ran = []
        with patch.object(dbexplorer, 'execute', lambda args, stdin=None, timeout=45: ran.append(stdin) or ''), patch.object(dbhub, 'forget_overview', lambda: None):
            self.jobs[-1][1](lambda m: None)
        self.assertTrue(any('DROP DATABASE IF EXISTS "pgloja"' in s for s in ran))
        self.assertTrue(any('DROP ROLE IF EXISTS "pgloja"' in s for s in ran))
        env = deploy.environment(self.site)
        self.assertFalse(any(k in env for k in ('DB_NAME', 'DB_PASSWORD', 'DATABASE_URL', 'ConnectionStrings__Default')))

    def test_migration_refuses_bad_input_and_keeps_existing_links(self):
        self.assertEqual(self.call('POST', '/api/dbhub/migrate', json={'source': 'mysql', 'target': 'novo'}).status_code, 400)
        with patch.object(pgmigrate.system, 'LINUX', True), patch.object(pgmigrate.system, 'databases', lambda: [{'name': 'loja', 'engine': 'MariaDB / MySQL', 'size': 1}]), \
                patch.object(pgserver, 'installed', lambda: True):
            self.assertEqual(self.call('POST', '/api/dbhub/migrate', json={'source': 'loja', 'target': 'Mau-Nome'}).status_code, 422)
            taken = self.call('POST', '/api/dbhub/migrate', json={'source': 'loja', 'target': 'loja_pg', 'site': 'pgloja', 'prefix': ''})
            self.assertEqual(taken.status_code, 409)
            ok = self.call('POST', '/api/dbhub/migrate', json={'source': 'loja', 'target': 'loja_pg', 'site': 'pgloja', 'prefix': 'PG_'})
            self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual(self.jobs[-1][0], 'db.migrate.loja')

    def test_dump_archives_are_accepted_and_exported(self):
        started = self.call('POST', '/api/dbhub/uploads', json={'filename': 'loja.dump', 'size': 10})
        self.assertEqual(started.status_code, 200, started.text)
        self.call('DELETE', f"/api/dbhub/uploads/{started.json()['id']}")
        command = dbhub.export_command(dbexplorer.Target('postgresql', 'loja'), ['itens'], custom=True)
        self.assertIn('--format=custom', command)
        self.assertEqual(command[-2:], ['--', 'loja'])
        self.assertNotIn('--format=custom', dbhub.export_command(dbexplorer.Target('postgresql', 'loja')))
        restore = dbhub.restore_custom_command(dbexplorer.Target('postgresql', 'loja'))
        for flag in ('--no-owner', '--no-privileges', '--exit-on-error', '--single-transaction'):
            self.assertIn(flag, restore)

    def test_postgres_status_route(self):
        r = self.call('GET', '/api/dbhub/postgres/status')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn('recommended', r.json())


# ---------------------------------------------------------------- motores reais (máquina de desenvolvimento)
@unittest.skipUnless(HAVE_PG, 'PostgreSQL local de testes indisponível')
class PostgresEngineTests(unittest.TestCase):
    def setUp(self):
        self.tag = 'pgx_' + secrets.token_hex(4)
        self.addCleanup(self.cleanup)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def cleanup(self):
        rows = pg(f"SELECT datname FROM pg_database WHERE datname LIKE '{self.tag}%' OR datname LIKE 'pgx_restore_test_%'")
        for name in rows.split():
            pg(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE);')
        for role in pg(f"SELECT rolname FROM pg_roles WHERE rolname LIKE '{self.tag}%'").split():
            pg(f'DROP ROLE IF EXISTS "{role}";')

    def seed(self, db):
        pg("CREATE TABLE itens (id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, nome text NOT NULL, notas text);"
           "CREATE TABLE \"Mistura\" (k int PRIMARY KEY, v jsonb);"
           "INSERT INTO itens (nome, notas) SELECT 'item ' || g, CASE WHEN g % 3 = 0 THEN E'duas\\nlinhas\\t\\\\' END FROM generate_series(1, 1500) g;"
           "INSERT INTO \"Mistura\" VALUES (1, '{\"a\": 1}'), (2, NULL);", db)

    def test_project_statements_create_an_isolated_owner(self):
        name = self.tag
        for sql in projectdb.statements('postgresql', name, name, 'Palavra_passe_12345'):
            pg(sql)
        self.assertEqual(pg(f"SELECT rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname = '{name}'").strip(), 'f|f|f')
        self.assertEqual(pg(f"SELECT has_database_privilege('public', '{name}', 'CONNECT')").strip(), 'f')
        self.assertEqual(pg(f"SELECT pg_get_userbyid(datdba), pg_encoding_to_char(encoding) FROM pg_database WHERE datname = '{name}'").strip(), f'{name}|UTF8')
        # o dono cria tabelas no esquema public da sua base (PostgreSQL 15+: public pertence a pg_database_owner)
        pg(f'SET ROLE "{name}"; CREATE TABLE t (id int);', name)
        # e uma conta só de leitura vê as tabelas novas do dono
        reader = name + '_ro'
        pg(f'CREATE ROLE "{reader}" LOGIN PASSWORD \'Outra_palavra_12345\';')
        pg('\n'.join(dbusers.grant_statements('postgresql', name, reader, 'readonly')), name)
        pg(f'SET ROLE "{name}"; CREATE TABLE depois (id int);', name)
        self.assertEqual(pg(f"SELECT has_table_privilege('{reader}', 'depois', 'SELECT'), has_table_privilege('{reader}', 'depois', 'INSERT')", name).strip(), 't|f')
        pg(f'REASSIGN OWNED BY "{reader}" TO postgres; DROP OWNED BY "{reader}";', name)

    def test_imported_objects_move_to_the_database_owner(self):
        name = self.tag
        for sql in projectdb.statements('postgresql', name, name, 'Palavra_passe_12345'):
            pg(sql)
        self.seed(name)                     # criado como postgres, tal como uma importação
        pg(dbhub.PG_ADOPT + ';', name)
        owners = pg("SELECT DISTINCT tableowner FROM pg_tables WHERE schemaname = 'public'", name).split()
        self.assertEqual(owners, [name])
        pg(f'SET ROLE "{name}"; ALTER TABLE itens ADD COLUMN extra int; INSERT INTO itens (nome) VALUES (\'x\');', name)

    def test_custom_archive_is_described_and_restored(self):
        source, target = self.tag + '_src', self.tag
        pg(f'CREATE DATABASE "{source}";')
        self.seed(source)
        archive = self.root / 'abc123abc123abc123abc123.part'
        subprocess.run(local_pg('pg_dump') + ['--format=custom', '-f', str(archive), source], check=True, capture_output=True, timeout=120)
        with patch.object(dbhub, 'uploads', lambda: self.root), patch.object(dbhub.shutil, 'which', lambda name: _tool(PG_BIN, name)):
            meta = {'id': 'abc123abc123abc123abc123', 'filename': 'loja.dump', 'size': archive.stat().st_size}
            self.assertTrue(dbhub.is_custom_dump(meta))
            report = dbhub.analyse(meta)
        self.assertEqual((report['source'], report['format']), ('postgresql', 'custom'))
        self.assertEqual(report['tables'], ['Mistura', 'itens'])
        self.assertEqual(report['insert_statements'], 2)
        for sql in projectdb.statements('postgresql', target, target, 'Palavra_passe_12345'):
            pg(sql)
        command = as_local(dbhub.restore_custom_command(dbexplorer.Target('postgresql', target)))
        with archive.open('rb') as handle:
            result = subprocess.run(command, stdin=handle, capture_output=True, timeout=300)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))
        self.assertEqual(pg('SELECT count(*) FROM itens', target).strip(), '1500')

    def test_backup_naming_and_restore_test_count_rows(self):
        db = self.tag
        pg(f'CREATE DATABASE "{db}";')
        self.seed(db)
        folder = self.root / 'dbs'
        listed = [{'name': db, 'engine': 'PostgreSQL', 'size': 1, 'connections': 0}]
        real_dump = backups.dump_command
        with patch.object(backupsets.system, 'LINUX', True), patch.object(backupsets.system, 'databases', lambda: listed), \
                patch.object(backups, 'dump_command', lambda *a: as_local(real_dump(*a))):
            made, failed = backupsets.dump_databases(folder, lambda m: None)
        self.assertEqual((made, failed), ([f'postgres--host--{db}.sql'], []))
        dump = folder / made[0]
        self.assertEqual(restoretest.expected_rows(dump), {'public.itens': 1500, 'public."Mistura"': 2})
        real_restore = backups.restore_command
        places = {('postgres', 'host'): {'engine': 'PostgreSQL', 'container': None, 'user': None}}
        logs = []
        with patch.object(restoretest, 'PREFIX', 'pgx_restore_test_'), patch.object(restoretest, '_pg', lambda place, *args: local_pg(args[0]) + list(args[1:])), \
                patch.object(backups, 'restore_command', lambda *a: as_local(real_restore(*a))):
            row = restoretest.test_database(dump, places, logs.append)
        self.assertTrue(row['ok'], row)
        self.assertEqual((row['tables'], row['rows'], row['expected_rows']), (2, 1502, 1502))
        self.assertEqual(pg("SELECT count(*) FROM pg_database WHERE datname LIKE 'pgx_restore_test_%'").strip(), '0')


@unittest.skipUnless(HAVE_PG and HAVE_MY, 'PostgreSQL e MariaDB locais de testes indisponíveis')
class MigrationEngineTests(unittest.TestCase):
    SETUP = r"""
CREATE DATABASE {db} CHARACTER SET utf8mb4; USE {db};
CREATE TABLE users (id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY, email VARCHAR(120) NOT NULL, active TINYINT(1) NOT NULL DEFAULT 1,
  role ENUM('admin','user') NOT NULL DEFAULT 'user', bio TEXT, avatar BLOB, prefs JSON, created DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  born DATE, t TIME, flags BIT(3) DEFAULT b'101', price DECIMAL(10,2) DEFAULT 0.00, ratio DOUBLE, code CHAR(5) DEFAULT 'ab''c',
  big BIGINT UNSIGNED, UNIQUE KEY uq_email (email), KEY idx_role (role, active)) ENGINE=InnoDB AUTO_INCREMENT=500;
CREATE TABLE posts (id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id INT UNSIGNED, title VARCHAR(200), body LONGTEXT, FULLTEXT KEY ft (body),
  CONSTRAINT fk_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE);
CREATE TABLE nokey (a INT, b VARCHAR(10));
CREATE VIEW v_users AS SELECT id, email FROM users;
INSERT INTO users (email, bio, avatar, prefs, born, t, ratio, big) VALUES
  ('a@x.pt', 'linha1\nlinha2\ttab \\ barra ''aspas'' NULL \\N', X'00FF10', '{{"a": [1,2]}}', '2020-01-02', '838:59:59', 1.5e20, 18446744073709551615),
  ('b@x.pt', NULL, NULL, NULL, NULL, NULL, NULL, NULL),
  ('c@x.pt', 'Olá «mundo» 😀', '', '{{}}', '1999-12-31', '-01:00:00', -0.25, 0);
INSERT INTO posts (user_id, title, body) VALUES (500, 'Primeiro', 'corpo'), (NULL, '', REPEAT('x', 5000)), (502, 'é', 'NULL');
INSERT INTO nokey VALUES (1, 'a'), (NULL, NULL), (NULL, '');
"""

    def setUp(self):
        self.source, self.target = 'pgx_src_' + secrets.token_hex(3), 'pgx_dst_' + secrets.token_hex(3)
        self.addCleanup(self.cleanup)
        my(self.SETUP.format(db=self.source))
        self.eng = pgmigrate.Engines([MYSQL, *MY_CONN], local_pg('psql'))

    def cleanup(self):
        my(f'DROP DATABASE IF EXISTS `{self.source}`;')
        pg(f'DROP DATABASE IF EXISTS "{self.target}" WITH (FORCE);')
        pg(f'DROP ROLE IF EXISTS "{self.target}";')

    def test_schema_data_keys_and_counts(self):
        logs = []
        report = pgmigrate.migrate(self.eng, self.source, self.target, self.target, 'Palavra_passe_12345', logs.append)
        self.assertTrue(report['ok'], report)
        self.assertEqual({r['table']: r['target'] for r in report['tables']}, {'users': 3, 'posts': 3, 'nokey': 3})
        self.assertEqual(report['problems'], [])
        self.assertTrue(any('v_users' in w for w in report['warnings']))
        q = lambda sql: pg(sql, self.target).strip()
        expected = 'linha1\nlinha2\ttab \\ barra \'aspas\' NULL \\N'           # comparado em hexadecimal: o psql do Windows troca \n por \r\n
        self.assertEqual(q("SELECT encode(convert_to(bio, 'UTF8'), 'hex') FROM users WHERE id = 500"), expected.encode().hex())
        self.assertEqual(q("SELECT encode(avatar, 'hex'), prefs->'a'->>1, t, flags, big FROM users WHERE id = 500"), '00ff10|2|838:59:59|101|18446744073709551615')
        self.assertEqual(q("SELECT bio IS NULL, avatar IS NULL, prefs IS NULL FROM users WHERE id = 501"), 't|t|t')
        self.assertEqual(q("SELECT bio, length(avatar), t FROM users WHERE id = 502"), 'Olá «mundo» 😀|0|-01:00:00')
        self.assertEqual(q("SELECT body FROM posts WHERE title = 'é'"), 'NULL')                # o texto «NULL» continua a ser texto
        self.assertEqual(q("SELECT count(*) FILTER (WHERE a IS NULL), count(*) FILTER (WHERE b = '') FROM nokey"), '2|1')
        types = dict(line.split('|') for line in q("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'users'").splitlines())
        self.assertEqual((types['id'], types['active'], types['prefs'], types['avatar'], types['created'], types['big']),
                         ('bigint', 'smallint', 'jsonb', 'bytea', 'timestamp without time zone', 'numeric'))
        indexes = q("SELECT string_agg(indexname, ',' ORDER BY indexname) FROM pg_indexes WHERE tablename = 'users'")
        self.assertEqual(indexes, 'users_idx_role,users_pkey,users_uq_email')
        self.assertEqual(q("SELECT count(*) FROM pg_constraint WHERE conname = 'fk_user' AND contype = 'f'"), '1')
        self.assertEqual(q(f"SET ROLE \"{self.target}\"; INSERT INTO users (email) VALUES ('n@x.pt') RETURNING id"), '503')
        with self.assertRaises(RuntimeError):
            pg("INSERT INTO users (email, role) VALUES ('z@x.pt', 'chefe')", self.target)       # CHECK do ENUM
        self.assertEqual(q("SELECT DISTINCT tableowner FROM pg_tables WHERE schemaname = 'public'"), self.target)
        self.assertEqual(my(f'SELECT COUNT(*) FROM `{self.source}`.users;').split()[-1], '3')        # a origem ficou como estava

    def test_failed_copy_removes_the_new_database_and_leaves_the_source(self):
        broken = pgmigrate.Engines([MYSQL, *MY_CONN], local_pg('psql'))
        real = pgmigrate.copy_table

        def explode(eng, source, target, owner, table, timeout=0):
            if table['name'] == 'users':
                raise RuntimeError('falha simulada')
            return real(eng, source, target, owner, table)
        with patch.object(pgmigrate, 'copy_table', explode), self.assertRaises(RuntimeError):
            pgmigrate.migrate(broken, self.source, self.target, self.target, 'Palavra_passe_12345', lambda m: None)
        self.assertEqual(pg(f"SELECT count(*) FROM pg_database WHERE datname = '{self.target}'").strip(), '0')
        self.assertEqual(pg(f"SELECT count(*) FROM pg_roles WHERE rolname = '{self.target}'").strip(), '0')
        self.assertIn('users', my(f'SHOW TABLES FROM `{self.source}`;'))

    def test_existing_target_is_never_overwritten(self):
        pg(f'CREATE DATABASE "{self.target}";')
        with self.assertRaises(RuntimeError):
            pgmigrate.migrate(self.eng, self.source, self.target, self.target, 'Palavra_passe_12345', lambda m: None)


if __name__ == '__main__':
    unittest.main()
