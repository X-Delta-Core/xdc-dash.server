"""Testes da configuração por projeto: `.env`, base de dados própria, deteção de servidores Node, .NET e nomes do túnel."""
import gzip
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from test_panel import config, shared_session  # unittest discover -s tests
except ImportError:  # python -m unittest tests.test_env
    from tests.test_panel import config, shared_session
from server import deploy, envfile, features, gitops, projectdb, runtimes, store, system, tunnel, zones


class EnvFileTests(unittest.TestCase):
    def test_parse_reads_the_usual_dotenv_forms(self):
        text = '# nota\nexport A=1\nB="com \\"aspas\\""\nC=\'{"k":"v"}\'\nD=valor # comentário\nE=\n'
        self.assertEqual(envfile.parse(text), {'A': '1', 'B': 'com "aspas"', 'C': '{"k":"v"}', 'D': 'valor', 'E': ''})
        with self.assertRaisesRegex(ValueError, 'Linha 2'):
            envfile.parse('A=1\nsem igual')

    def test_values_survive_writing_and_reading(self):
        values = {'ICE': '[{"urls":"stun:x"}]', 'P': 'a b#c$d', 'Q': "it's \\ here", 'ConnectionStrings__Default': 'Server=x;Password=y'}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / '.env'
            envfile.write(path, values)
            self.assertEqual(envfile.read(path), values)

    def test_merge_skips_managed_names_and_never_overwrites_a_secret(self):
        result, skipped = envfile.merged({'A': '1', 'B': '2'}, {'C': '3'}, ['B'], 'PORT=9\nA=novo', {'KEY': 'hex32'})
        self.assertEqual((result['A'], result['C'], skipped, len(result['KEY'])), ('novo', '3', ['PORT'], 64))
        self.assertNotIn('B', result)
        with self.assertRaises(ValueError):
            envfile.merged({'KEY': 'antiga'}, generate={'KEY': 'hex32'})
        with self.assertRaises(ValueError):
            envfile.check('NODE_ENV', 'x')
        with self.assertRaises(ValueError):
            envfile.check('A', 'duas\nlinhas')

    def test_only_frontend_prefixes_reach_the_build(self):
        self.assertEqual(envfile.public({'VITE_API': 'x', 'REACT_APP_API_URL': 'y', 'DB_PASSWORD': 'z'}), {'VITE_API': 'x', 'REACT_APP_API_URL': 'y'})


class ProjectCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = shared_session()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for patcher in (patch.object(deploy, 'ROOT', self.root), patch.object(system, 'require_linux', lambda: None), patch.object(deploy, 'own_environment', lambda site: None)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.site = config(id='env-site', runtime='node', domain='env.exemplo.pt', source='git')
        store.save_site(self.site)
        self.addCleanup(store.execute, 'DELETE FROM sites WHERE id=?', ('env-site',))

    def call(self, method, url, **kwargs):
        client = self.session['client']
        return client.request(method, url, headers={'X-CSRF-Token': self.session['csrf']}, **kwargs)


class EnvironmentApiTests(ProjectCase):
    def test_variables_work_before_the_first_deploy_and_values_never_leave(self):
        saved = self.call('POST', '/api/sites/env-site/environment', json={'mode': 'merge', 'dotenv': 'API_KEY=segredo-123\nPORT=1', 'generate': {'DATA_ENCRYPTION_KEY': 'hex32'}})
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()['skipped'], ['PORT'])
        self.call('POST', '/api/sites/env-site/environment', json={'mode': 'merge', 'values': {'OUTRA': 'x'}})
        listed = self.call('GET', '/api/sites/env-site/environment')
        self.assertEqual(listed.json()['keys'], ['API_KEY', 'DATA_ENCRYPTION_KEY', 'OUTRA'])
        self.assertNotIn('segredo-123', listed.text + saved.text)
        self.call('POST', '/api/sites/env-site/environment', json={'mode': 'merge', 'remove': ['OUTRA']})
        self.assertEqual(deploy.environment_keys(self.site), ['API_KEY', 'DATA_ENCRYPTION_KEY'])
        self.call('POST', '/api/sites/env-site/environment', json={'values': {'SO_ESTA': '1'}})
        self.assertEqual(deploy.environment_keys(self.site), ['SO_ESTA'])

    def test_a_static_project_can_become_a_node_server(self):
        store.save_site({**self.site, 'runtime': 'static', 'public_dir': 'build', 'build': 'npm'})
        body = {'name': 'X', 'repository': 'https://github.com/example/project', 'branch': 'main', 'build': 'npm', 'runtime': 'node'}
        changed = self.call('PATCH', '/api/sites/env-site', json=body)
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual((store.site('env-site')['runtime'], store.site('env-site')['public_dir']), ('node', '.'))
        self.assertEqual(self.call('PATCH', '/api/sites/env-site', json={**body, 'runtime': 'docker'}).status_code, 422)


class ProjectDatabaseTests(ProjectCase):
    def test_connection_is_written_for_node_and_aspnet(self):
        values = projectdb.variables('mariadb', 'loja', 'loja', 'pw')
        self.assertEqual(values['DATABASE_URL'], 'mysql://loja:pw@127.0.0.1:3306/loja')
        self.assertIn('Database=loja;User ID=loja', values['ConnectionStrings__Default'])
        second = projectdb.variables('postgresql', 'tim', 'tim', 'pw', 'TIM_')
        self.assertEqual((second['TIM_DB_PORT'], 'DATABASE_URL' in second), ('5432', False))
        self.assertIn('ConnectionStrings__Tim', second)

    def test_the_password_stays_on_the_server(self):
        deploy.save_environment(self.site, projectdb.variables('mariadb', 'loja', 'loja', 'senha-secreta'))
        response = self.call('GET', '/api/projectdb/env-site')
        self.assertEqual(response.json()['links'][0]['name'], 'loja')
        self.assertNotIn('senha-secreta', response.text)

    def test_dumps_cannot_switch_database_and_import_runs_as_nobody(self):
        source, target = self.root / 'dump.sql.gz', self.root / 'clean.sql'
        source.write_bytes(gzip.compress(b'CREATE DATABASE antiga;\nUSE antiga;\nCREATE TABLE t (a int);\n'))
        self.assertEqual(projectdb.clean_dump(source, target), 2)
        self.assertEqual(target.read_bytes(), b'CREATE TABLE t (a int);\n')
        command, secret = projectdb.client_command({'engine': 'mariadb', 'name': 'loja', 'user': 'loja', 'password': 'pw'})
        self.assertEqual(command[:4], ['runuser', '-u', 'nobody', '--'])
        self.assertIn('--sandbox', command)
        self.assertNotIn('pw', command)
        self.assertEqual(secret, {'MYSQL_PWD': 'pw'})

    def test_importing_needs_a_linked_database(self):
        response = self.call('PUT', '/api/projectdb/env-site/import', content=b'select 1;')
        self.assertEqual(response.status_code, 409)


class RuntimeTests(unittest.TestCase):
    def test_a_frontend_with_its_own_node_server_is_not_published_as_static(self):
        package = '{"dependencies":{"react":"19","vite":"8"},"scripts":{"start":"node server.js","build":"vite build"}}'
        files = {'package.json': package, 'server.js': '', 'vite.config.js': ''}
        found = gitops.analyze_from(list(files), files.get, list(files))
        self.assertEqual((found[0]['id'], found[0]['runtime']), ('node-own', 'node'))

    def test_dotnet_download_is_picked_for_the_architecture(self):
        releases = {'latest-sdk': '10.0.1', 'releases': [{'sdk': {'version': '10.0.1', 'files': [
            {'rid': 'linux-arm64', 'name': 'dotnet-sdk-linux-arm64.tar.gz', 'url': 'a', 'hash': 'AA'},
            {'rid': 'linux-x64', 'name': 'dotnet-sdk-linux-x64.tar.gz', 'url': 'b', 'hash': 'BB'}]}}]}
        self.assertEqual(runtimes.dotnet_download(releases, 'linux-x64'), ('10.0.1', 'b', 'bb'))
        self.assertIsNone(runtimes.dotnet_download(releases, 'linux-arm'))

    def test_debian_without_the_package_uses_the_official_sdk(self):
        def refuse(args, log, **kwargs):
            if 'install' in args:
                raise RuntimeError('Unable to locate package')

        used = []
        with patch.object(runtimes, 'ensure_icu', lambda log: None), patch.object(runtimes, 'dotnet_sdks', lambda: []), \
                patch.object(system, 'package_manager', lambda: 'apt-get'), patch.object(system, 'run_stream', refuse), \
                patch.object(runtimes, 'install_dotnet', lambda log, major: used.append(major)):
            runtimes.ensure_dotnet(lambda m: None, '<TargetFramework>net10.0</TargetFramework>')
        self.assertEqual(used, [10])

    def test_icu_lookup_never_walks_the_whole_disk(self):
        # um glob recursivo em /usr/lib e /usr/local/lib deixava os testes do CI presos até ao limite de 6 horas
        real_glob, patterns = runtimes.glob.glob, []

        def spy(pattern, **kwargs):
            patterns.append((pattern, kwargs))
            return real_glob(pattern, **kwargs)

        with tempfile.TemporaryDirectory() as lib:
            arch = Path(lib) / 'x86_64-linux-gnu'
            arch.mkdir()
            (arch / 'libicuuc.so.74').write_text('')
            with patch.object(runtimes, 'ICU_DIRS', (lib,)), patch.object(runtimes.shutil, 'which', lambda name: None), \
                    patch.object(runtimes.Path, 'is_file', lambda self: False), patch.object(runtimes.glob, 'glob', spy):
                self.assertTrue(runtimes.icu_present())
        self.assertTrue(patterns)
        self.assertFalse([p for p, kwargs in patterns if '**' in p or kwargs.get('recursive')])


class TunnelHostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = shared_session()

    def setUp(self):
        self.zone = {'name': 'exemplo.pt', 'mode': 'cloudflare', 'zone_id': 'z1', 'created': time.time(), 'tunnel': {'apex': True}}
        zones.save_zone(self.zone)
        store.set_setting('cf:token:exemplo.pt', 'a' * 40)
        store.set_setting('tunnel:state', {'id': 'tid'})
        self.addCleanup(store.execute, 'DELETE FROM zones WHERE name=?', ('exemplo.pt',))
        self.addCleanup(store.execute, 'DELETE FROM settings WHERE key=?', ('tunnel:state',))

    def test_main_domain_answers_www_and_sees_the_real_visitor(self):
        text = deploy.nginx_text(config(runtime='node', domain='exemplo.pt'))
        self.assertIn('server_name exemplo.pt www.exemplo.pt;', text)
        self.assertIn('real_ip_header CF-Connecting-IP;', text)
        self.assertNotIn('real_ip_header', deploy.nginx_text(config(runtime='node', domain='outro.pt')))

    def test_a_name_is_moved_only_when_served_here_and_can_go_back(self):
        old = {'id': '4', 'type': 'A', 'name': 'api.exemplo.pt', 'content': '77.37.76.82', 'proxied': False, 'ttl': 1}
        calls, jobs = [], []

        def cf(method, path, token, **kwargs):
            calls.append((method, kwargs.get('json')))
            return [old] if method == 'GET' else {'id': 'novo'}

        self.assertEqual([(o['host'], o['ready']) for o in tunnel.overrides([old], self.zone)], [('api.exemplo.pt', False)])
        with self.assertRaises(Exception):
            tunnel.move_host('exemplo.pt', tunnel.HostIn(host='api.exemplo.pt'))
        with patch.object(zones, 'cf', cf), patch.object(tunnel, 'served_here', lambda host: True), \
                patch.object(zones._core(), 'enqueue', lambda kind, callback, unique=False: jobs.append(callback) or {'job_id': 'x'}):
            tunnel.move_host('exemplo.pt', tunnel.HostIn(host='api.exemplo.pt'))
            jobs[-1](lambda m: None)
            self.assertEqual([m for m, _ in calls], ['GET', 'DELETE', 'POST'])
            self.assertEqual(calls[-1][1]['content'], 'tid.cfargotunnel.com')
            tunnel.return_host('exemplo.pt', 'api.exemplo.pt')
            jobs[-1](lambda m: None)
        self.assertEqual((calls[-1][0], calls[-1][1]['content']), ('POST', '77.37.76.82'))
        self.assertFalse(zones.get_zone('exemplo.pt')['tunnel'].get('hosts'))


if __name__ == '__main__':
    unittest.main()
