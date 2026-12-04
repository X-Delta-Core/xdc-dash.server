"""Centro de bases de dados: ligar bases a sites, importar dumps de outro alojamento (envio por partes, análise, limpeza),
exportar, e exportar/importar o .env com as diferenças mostradas antes de aplicar."""
import gzip
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

try:
    from test_panel import config, shared_session  # unittest discover -s tests
except ImportError:  # python -m unittest tests.test_dbhub
    from tests.test_panel import config, shared_session
from server import accounts, dbexplorer, dbhub, deploy, projectdb, store, system

HOSTINGER = b"""-- phpMyAdmin SQL Dump
-- version 5.2.1
CREATE DATABASE IF NOT EXISTS `u123_loja` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE `u123_loja`;
/*!40101 SET NAMES utf8mb4 */;
CREATE TABLE `produtos` (`id` int NOT NULL, `nome` varchar(80) COLLATE utf8mb4_0900_ai_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
INSERT INTO `produtos` VALUES (1,'Ma\xc3\xa7\xc3\xa3'),(2,'Pera');
CREATE TABLE `clientes` (`id` int NOT NULL) ENGINE=InnoDB;
INSERT INTO `clientes` VALUES (1);
CREATE DEFINER=`u123_admin`@`localhost` TRIGGER `t1` BEFORE INSERT ON `produtos` FOR EACH ROW SET NEW.nome = NEW.nome;
/*!50017 DEFINER=`u123_admin`@`%`*/ /*!50003 TRIGGER t2 BEFORE UPDATE ON clientes FOR EACH ROW BEGIN END */;
GRANT ALL PRIVILEGES ON `u123_loja`.* TO 'u123_admin'@'localhost';
"""
PG_DUMP = b"""--
-- PostgreSQL database dump
--
SET statement_timeout = 0;
CREATE TABLE public.pedidos (id integer);
ALTER TABLE public.pedidos OWNER TO antigo;
COPY public.pedidos (id) FROM stdin;
1
\\.
"""


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = shared_session()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for patcher in (patch.object(deploy, 'ROOT', self.root), patch.object(system, 'require_linux', lambda: None), patch.object(deploy, 'own_environment', lambda site: None),
                        patch.object(dbhub, 'uploads', lambda: self.root)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.site = config(id='loja', runtime='php', domain='loja.exemplo.pt', source='git')
        store.save_site(self.site)
        self.addCleanup(store.execute, 'DELETE FROM sites WHERE id=?', ('loja',))

    def call(self, method, url, **kwargs):
        return self.session['client'].request(method, url, headers={'X-CSRF-Token': self.session['csrf']}, **kwargs)

    def send(self, name, data, chunk=None):
        started = self.call('POST', '/api/dbhub/uploads', json={'filename': name, 'size': len(data)})
        self.assertEqual(started.status_code, 200, started.text)
        upload, size = started.json()['id'], chunk or started.json()['chunk']
        for offset in range(0, len(data), size):
            r = self.call('PUT', f'/api/dbhub/uploads/{upload}?offset={offset}', content=data[offset:offset + size])
            self.assertEqual(r.json()['received'], min(len(data), offset + size))
        return self.call('POST', f'/api/dbhub/uploads/{upload}/finish')


class CleaningTests(unittest.TestCase):
    def test_a_hostinger_dump_is_made_importable_here(self):
        lines = [dbhub.clean_line(l + b'\n', pg=False) for l in HOSTINGER.splitlines()]
        kept = b''.join(l for l in lines if l is not None)
        self.assertNotIn(b'CREATE DATABASE', kept)
        self.assertNotIn(b'USE `u123_loja`', kept)
        self.assertNotIn(b'GRANT', kept)
        self.assertNotIn(b'DEFINER', kept)
        self.assertNotIn(b'0900', kept)
        self.assertIn(b'COLLATE=utf8mb4_unicode_ci', kept)
        self.assertIn(b'CREATE TRIGGER `t1`', kept)
        self.assertIn("Maçã".encode(), kept)           # os dados não são tocados

    def test_postgres_dumps_lose_only_owners_and_database_switches(self):
        self.assertIsNone(dbhub.clean_line(b'ALTER TABLE public.pedidos OWNER TO antigo;\n', pg=True))
        self.assertIsNone(dbhub.clean_line(b'\\connect loja\n', pg=True))
        self.assertEqual(dbhub.clean_line(b'COPY public.pedidos (id) FROM stdin;\n', pg=True), b'COPY public.pedidos (id) FROM stdin;\n')


class UploadTests(Case):
    def test_chunked_upload_of_a_zipped_phpmyadmin_export_is_analysed(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as z:
            z.writestr('u123_loja.sql', HOSTINGER)
        r = self.send('u123_loja.sql.zip', buffer.getvalue(), chunk=100)
        self.assertEqual(r.status_code, 200, r.text)
        report = r.json()
        self.assertEqual((report['source'], report['tables']), ('mysql', ['clientes', 'produtos']))
        self.assertEqual(report['insert_statements'], 2)
        self.assertEqual((report['flags']['use_database'], report['flags']['accounts']), (2, 1))
        self.assertGreaterEqual(report['flags']['definers'], 2)
        self.assertGreaterEqual(report['flags']['collations_0900'], 2)

    def test_gzip_and_postgres_are_recognised(self):
        r = self.send('pg.sql.gz', gzip.compress(PG_DUMP)).json()
        self.assertEqual((r['source'], r['tables']), ('postgresql', ['pedidos']))

    def test_out_of_order_pieces_say_where_to_continue_and_bad_names_are_refused(self):
        started = self.call('POST', '/api/dbhub/uploads', json={'filename': 'a.sql', 'size': 10}).json()
        r = self.call('PUT', f"/api/dbhub/uploads/{started['id']}?offset=5", content=b'12345')
        self.assertEqual(r.json(), {'received': 0, 'retry_from': 0})
        self.assertEqual(self.call('POST', f"/api/dbhub/uploads/{started['id']}/finish").status_code, 409)
        self.assertEqual(self.call('POST', '/api/dbhub/uploads', json={'filename': 'virus.exe', 'size': 10}).status_code, 400)
        self.assertEqual(self.call('PUT', '/api/dbhub/uploads/../../etc?offset=0', content=b'x').status_code, 404)

    def test_import_cleans_the_stream_and_refuses_crossing_engines(self):
        meta = dbhub.load(self.send('loja.sql', HOSTINGER).json()['id'])
        captured = self.root / 'received.sql'
        writer = [sys.executable, '-c', f'import sys; open({str(captured)!r}, "wb").write(sys.stdin.buffer.read())']
        target = dbexplorer.Target('mariadb', 'loja_db')
        logs = []
        with patch.object(dbhub, 'import_command', lambda t: writer), patch.object(dbhub, 'row_counts', lambda t: [{'table': 'produtos', 'rows': 2}]), \
                patch.object(dbhub, 'forget_overview', lambda: None):
            counts = dbhub.run_import(meta, target, logs.append, backup=False)
        data = captured.read_bytes()
        self.assertTrue(data.startswith(b'SET FOREIGN_KEY_CHECKS=0;'))
        self.assertNotIn(b'USE `u123_loja`', data)
        self.assertNotIn(b'DEFINER', data)
        self.assertEqual(counts, [{'table': 'produtos', 'rows': 2}])
        self.assertTrue(any('produtos: 2' in l for l in logs))
        with self.assertRaisesRegex(RuntimeError, 'não são compatíveis'):
            dbhub.run_import(meta, dbexplorer.Target('postgresql', 'loja_db'), logs.append, backup=False)
        with patch.object(dbhub, '_target', lambda key, db: dbexplorer.Target('postgresql', db)):
            r = self.call('POST', '/api/dbhub/import', json={'upload': meta['id'], 'key': 'postgresql', 'db': 'loja_db'})
        self.assertEqual(r.status_code, 400)
        self.assertIn('MySQL', r.json()['detail'])

    def test_only_admins_import_and_export(self):
        for method, path in (('POST', '/api/dbhub/import'), ('POST', '/api/dbhub/link'), ('POST', '/api/dbhub/uploads')):
            self.assertIsNotNone(accounts.forbidden_for('operator', method, path), path)
        self.assertIsNotNone(accounts.forbidden_for('operator', 'GET', '/api/dbhub/export'))
        self.assertIsNone(accounts.forbidden_for('viewer', 'GET', '/api/dbhub/overview'))

    def test_export_streams_a_gzip_dump_and_is_audited(self):
        dump = [sys.executable, '-c', 'print("CREATE TABLE a (id int);")']
        with patch.object(dbhub, '_target', lambda key, db: dbexplorer.Target('mariadb', db)), patch.object(dbhub, 'export_command', lambda t, tables: dump):
            r = self.call('GET', '/api/dbhub/export?key=mariadb&db=loja_db&tables=a')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn(b'CREATE TABLE a', gzip.decompress(r.content))
        self.assertIn('loja_db-', r.headers['content-disposition'])
        last = store.query("SELECT detail FROM audit WHERE action='db.exported' ORDER BY id DESC LIMIT 1")[0]['detail']
        self.assertEqual(last, 'mariadb/loja_db · a')
        with self.assertRaises(Exception):
            dbhub.export_command(dbexplorer.Target('mariadb', 'x'), ['a; DROP'])


class LinkTests(Case):
    def test_linked_sites_come_from_each_env_and_unlink_removes_only_that_link(self):
        env = {**projectdb.variables('mariadb', 'loja_db', 'loja_db_loja', 'segredo'), **projectdb.variables('mariadb', 'tim', 'tim_loja', 's2', 'TIM_'), 'OUTRA': '1'}
        deploy.save_environment(self.site, env)
        links = dbhub.links_by_database()
        self.assertEqual(links[('mariadb', 'loja_db')], [{'site': 'loja', 'name': 'Test Site', 'prefix': '', 'user': 'loja_db_loja'}])
        self.assertEqual(links[('mariadb', 'tim')][0]['prefix'], 'TIM_')
        from server import app as module
        with patch.object(module, 'enqueue', lambda kind, perform, unique=False: perform(lambda m: None) or {'job_id': 'j'}):
            r = self.call('POST', '/api/dbhub/unlink', json={'site': 'loja', 'prefix': 'TIM_'})
        self.assertEqual(r.status_code, 200, r.text)
        left = deploy.environment(self.site)
        self.assertFalse(any(k.startswith('TIM_') for k in left))
        self.assertNotIn('ConnectionStrings__Tim', left)
        self.assertIn('DATABASE_URL', left)
        self.assertIn('OUTRA', left)
        self.assertEqual(self.call('POST', '/api/dbhub/unlink', json={'site': 'loja', 'prefix': 'TIM_'}).status_code, 404)

    def test_link_validates_before_touching_anything(self):
        bad = self.call('POST', '/api/dbhub/link', json={'key': 'mariadb', 'db': 'loja_db', 'site': 'loja', 'prefix': 'tim'})
        self.assertEqual(bad.status_code, 400)
        docker = self.call('POST', '/api/dbhub/link', json={'key': 'mariadb@app-db', 'db': 'loja_db', 'site': 'loja'})
        self.assertEqual(docker.status_code, 400)
        self.assertEqual(self.call('POST', '/api/dbhub/link', json={'key': 'mariadb', 'db': 'x', 'site': 'nada'}).status_code, 404)
        self.assertEqual(dbhub.link_user('loja_db', 'loja'), 'loja_db_loja')
        self.assertTrue(projectdb.NAME.fullmatch(dbhub.link_user('Base-Antiga', '1site')))


class EnvTransferTests(Case):
    def test_export_is_admin_only_audited_and_has_every_value(self):
        deploy.save_environment(self.site, {'API_KEY': 'segredo', 'JSON': '{"a":1}'})
        r = self.call('GET', '/api/sites/loja/environment/export')
        self.assertEqual(r.status_code, 200)
        self.assertIn('API_KEY="segredo"', r.text)
        self.assertEqual(r.headers['cache-control'], 'no-store')
        self.assertIn('loja.env', r.headers['content-disposition'])
        self.assertEqual(store.query("SELECT detail FROM audit WHERE action='site.environment.exported' ORDER BY id DESC LIMIT 1")[0]['detail'], 'loja · 2 variáveis')
        with patch.object(accounts, 'current_user', lambda request: {'username': 'op', 'role': 'operator'}):
            self.assertEqual(self.call('GET', '/api/sites/loja/environment/export').status_code, 403)

    def test_import_shows_the_differences_before_applying(self):
        deploy.save_environment(self.site, {'A': '1', 'B': '2', 'C': '3', 'KEEP': 'x'})
        r = self.call('POST', '/api/sites/loja/environment/diff', json={'dotenv': 'A=1\nB=mudou\nNOVA=x\nPORT=1\nVAZIA=\n'})
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertEqual((d['add'], d['change'], d['same'], d['skipped'], d['empty']), (['NOVA', 'VAZIA'], ['B'], ['A'], ['PORT'], ['VAZIA']))
        self.assertEqual(d['kept'], ['C', 'KEEP'])
        self.assertNotIn('mudou', str(d))
        self.assertEqual(deploy.environment(self.site)['B'], '2')            # nada aplicado ainda
        self.assertEqual(self.call('POST', '/api/sites/loja/environment/diff', json={'dotenv': 'linha errada'}).status_code, 400)


if __name__ == '__main__':
    unittest.main()
