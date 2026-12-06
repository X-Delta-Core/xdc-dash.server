"""Adaptação a um servidor que já estava a funcionar: proxy no Docker, aplicações existentes, eliminações,
catálogo de containers e aplicações completas (frontend + ASP.NET)."""
import re
import json
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

try:  # o mesmo módulo que os outros testes: partilha a sessão e configura XDC_DATA antes de importar o servidor
    from test_panel import config, shared_session  # unittest discover -s tests
except ImportError:
    from tests.test_panel import config, shared_session

from server import app as module, catalog, containers, deploy, discovery, runtimes, stack, store, system

NPM = '''
# configuration file /etc/nginx/nginx.conf:
http {
  include /data/nginx/proxy_host/*.conf;
  map "$host|$http_host" $forward_host { "~*^(?<n>[^|]+)\\|\\k<n>(?<p>:[0-9]+)$" "$host$p"; default $host; }
}
server { listen 80; set $server "127.0.0.1"; set $port "80"; server_name localhost-nginx-proxy-manager; }
server { listen 81 default; server_name nginxproxymanager; root /app/frontend; }
if ($query_string ~ "GLOBALS(=|\\[|\\%[0-9A-Z]{0,2})") { set $block 1; }
# configuration file /data/nginx/proxy_host/1.conf:
server {
  set $forward_scheme http;
  set $server         "shop";
  set $port           8080;
  listen 80;
listen 443 ssl;
  server_name shop.example.pt;
  ssl_certificate /data/custom_ssl/npm-1/fullchain.pem;
  location / { include conf.d/include/proxy.conf; }
}
'''

HOST = '''
upstream api { server 127.0.0.1:5000; }
server { listen 80; server_name www.example.com example.com; location / { return 301 https://example.com$request_uri; } }
server { listen 443 ssl; server_name example.com; root /var/www/site; location /api/ { proxy_pass http://api/; } }
'''


def container(name, image, state='running', project=None, files='a.yaml', entry=(), published=(), internal=()):
    labels = {'com.docker.compose.project': project, 'com.docker.compose.project.config_files': files} if project else {}
    return {'id': name.ljust(12, 'a')[:12], 'name': name, 'image': image, 'state': state, 'health': None, 'started': None, 'exit_code': 0, 'restart': 'no',
            'aliases': [name], 'addresses': [], 'published': list(published), 'internal': list(internal), 'entry': list(entry), 'labels': labels}


class DiscoveryTests(unittest.TestCase):
    def test_proxy_manager_hosts_are_read_and_internal_servers_ignored(self):
        blocks = discovery.server_blocks(NPM)
        self.assertEqual([b['names'] for b in blocks], [['shop.example.pt']])
        self.assertEqual(blocks[0]['target'], 'http://shop:8080')
        self.assertTrue(blocks[0]['tls'])
        self.assertEqual(blocks[0]['certificate_path'], '/data/custom_ssl/npm-1/fullchain.pem')

    def test_host_nginx_upstreams_and_redirects(self):
        blocks = discovery.server_blocks(HOST)
        self.assertEqual(blocks[0]['names'], ['www.example.com', 'example.com'])
        self.assertEqual(blocks[1]['target'], 'http://127.0.0.1:5000/')
        self.assertEqual(blocks[1]['root'], '/var/www/site')

    def test_domain_is_linked_to_the_application_and_leftovers_marked(self):
        rows = [container('shop', 'shop:v2', project='shop', files='v2.yaml', entry=('dotnet', 'Shop.Api.dll')),
                container('shop-web', 'nginx:1.28', 'exited', project='shop', files='v1.yaml'),
                container('db', 'postgres:18')]
        found = discovery._proxy_domains({'kind': 'container', 'name': 'npm', 'label': 'Nginx Proxy Manager'}, discovery.server_blocks(NPM), rows,
                                         lambda path: (_ for _ in ()).throw(RuntimeError('sem certificado')))
        self.assertEqual(found[0]['container'], 'shop')
        apps = {a['id']: a for a in discovery.group_apps(rows, found)}
        shop = apps['shop']
        self.assertEqual(shop['state'], 'running')          # o resto antigo não torna a aplicação «parcial»
        self.assertEqual(shop['tech'], ['ASP.NET (.NET)'])
        self.assertEqual([c['leftover'] for c in shop['containers']], [False, True])
        self.assertEqual(shop['domains'], [{'domain': 'shop.example.pt', 'tls': True}])
        self.assertEqual(apps['db']['role'], 'database')


class SystemTests(unittest.TestCase):
    def test_long_command_output_is_not_truncated(self):
        import sys
        out = system.run([sys.executable, '-c', 'print("first"); print("x" * 100000)'])
        self.assertTrue(out.startswith('first'))

    def test_streamed_output_reaches_the_log(self):
        import sys
        lines = []
        system.run_stream([sys.executable, '-c', 'print("a"); print("b")'], lines.append)
        self.assertEqual('\n'.join(lines), 'a\nb')
        with self.assertRaises(RuntimeError):
            system.run_stream([sys.executable, '-c', 'raise SystemExit(3)'], lines.append)

    def test_nginx_is_never_installed_over_an_existing_proxy_for_domain_sites(self):
        with patch.object(system, 'web_ports_taken', return_value='docker-proxy'), patch.object(system, 'install') as install:
            with self.assertRaisesRegex(RuntimeError, 'IP e porta'):
                runtimes.ensure_nginx(lambda m: None, {'access': 'domain'})
            install.assert_not_called()


class FullStackTests(unittest.TestCase):
    components = [{'id': 'web', 'kind': 'static', 'dir': 'frontend', 'path': '/', 'output': 'dist'},
                  {'id': 'api', 'kind': 'dotnet', 'dir': 'backend', 'path': '/api', 'port': 5080, 'project': 'Shop.Api.csproj'}]

    def test_validation_and_nginx(self):
        site = deploy.validate(config(runtime='app', components=self.components))
        self.assertEqual(deploy.units(site), ['xdc-site-test-site-api'])
        self.assertEqual(deploy.ports(site), [5080])
        text = deploy.nginx_text(site)
        self.assertIn('current/frontend/dist', text)
        self.assertIn('location ^~ /api/', text)
        self.assertIn('proxy_pass http://xdc_test_site_5080;', text)          # upstream com keepalive
        self.assertIn('server 127.0.0.1:5080 max_fails=0;', text)
        # o Nginx recusa dois «root» no mesmo server («"root" directive is duplicate»)
        self.assertEqual(len(re.findall(r'(?m)^\s*root ', text)), 1)
        self.assertRegex(text, r'(?m)^\s*root \S*current/frontend/dist;')
        self.assertIn('location ^~ /assets/', text)
        # só o frontend estático, sem backend
        alone = deploy.validate(config(runtime='app', components=[{'id': 'web', 'kind': 'static', 'dir': '.', 'path': '/', 'output': 'build', 'build': True}]))
        text = deploy.nginx_text(alone)
        self.assertEqual(len(re.findall(r'(?m)^\s*root ', text)), 1)
        self.assertRegex(text, r'(?m)^\s*root \S*/current/build;')

    def test_unsafe_components_are_refused(self):
        for bad in ([], [{'id': 'api', 'kind': 'dotnet', 'path': '/api', 'port': 5000}],
                    [{'id': 'web', 'kind': 'static', 'dir': '../etc', 'path': '/'}],
                    [{'id': 'web', 'kind': 'node', 'path': '/', 'port': 80}],
                    [{'id': 'web', 'kind': 'python', 'path': '/', 'port': 5000, 'start_command': 'x; rm -rf /'}],
                    [{'id': 'a', 'kind': 'node', 'path': '/', 'port': 5000}, {'id': 'b', 'kind': 'node', 'path': '/b', 'port': 5000}]):
            with self.assertRaises(ValueError, msg=bad):
                deploy.validate(config(runtime='app', components=bad))

    def test_install_command_follows_the_lock_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            self.assertEqual(stack.install_command(path)[:2], ['npm', 'install'])
            (path / 'package-lock.json').write_text('{}')
            self.assertEqual(stack.install_command(path)[:2], ['npm', 'ci'])
            (path / 'pnpm-lock.yaml').write_text('')
            self.assertEqual(stack.install_command(path)[:2], ['corepack', 'pnpm'])

    def test_repository_with_react_and_aspnet_is_recognised(self):
        files = {'frontend/package.json': json.dumps({'dependencies': {'react': '19'}, 'devDependencies': {'vite': '7'}, 'scripts': {'build': 'vite build'}}),
                 'frontend/package-lock.json': '{}', 'backend/Shop.Api/Shop.Api.csproj': '<Project Sdk="Microsoft.NET.Sdk.Web"><TargetFramework>net10.0</TargetFramework></Project>',
                 'backend/Shop.Api/Program.cs': '', 'backend/Shop.Api/appsettings.json': '{}', 'backend/Shop.Tests/Shop.Tests.csproj': '<Project/>'}
        found = stack.analyze(list(files), files.get)
        self.assertEqual(found['runtime'], 'app')
        self.assertEqual([(c['kind'], c['path']) for c in found['components']], [('static', '/'), ('dotnet', '/api')])
        self.assertTrue(all(c['ok'] for c in found['checks']))
        stack.validate(found['components'], deploy.START_COMMAND)
        self.assertIsNone(stack.analyze(['index.html'], lambda p: ''))
        self.assertEqual(runtimes.target_framework(files['backend/Shop.Api/Shop.Api.csproj']), 10)

    def test_dotnet_environment_names_are_accepted(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(system, 'require_linux'), patch.object(deploy, 'ROOT', Path(folder)):
            (Path(folder) / 'shop' / 'shared').mkdir(parents=True)
            deploy.save_environment({'id': 'shop'}, {'ConnectionStrings__Default': 'Host=db'})
            self.assertEqual(deploy.environment_keys({'id': 'shop'}), ['ConnectionStrings__Default'])
            with self.assertRaises(ValueError):
                deploy.save_environment({'id': 'shop'}, {'ASPNETCORE_URLS': 'http://0.0.0.0'})


class CleanupTests(unittest.TestCase):
    def test_old_images_keep_newest_and_never_touch_used_ones(self):
        images = [{'ID': f'id{i}', 'Repository': 'shop', 'Tag': f'v{i}', 'CreatedAt': f'2026-01-0{i}', 'Size': '1MB'} for i in range(1, 6)]
        stale = containers.stale_images(images, {'shop:v1'}, keep=2)
        self.assertEqual([i['ref'] for i in stale], ['shop:v3', 'shop:v2'])

    def test_catalog_compose_publishes_locally_with_secrets_in_env(self):
        for key in catalog.CATALOG:
            text = catalog.compose_text(key, 8123)
            self.assertIn('127.0.0.1:8123:', text, key)
            self.assertNotIn('privileged', text)
            self.assertNotIn('docker.sock', text)
        self.assertIn('${DB_PASSWORD}', catalog.compose_text('postgres', 5432))


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = shared_session()
        cls.client, cls.headers = s['client'], {'x-csrf-token': s['csrf']}
        # o test_panel encerra a fila de operações quando termina; estes testes usam uma própria
        cls.pool = patch.object(module, 'pool', ThreadPoolExecutor(max_workers=2))
        cls.pool.start()

    @classmethod
    def tearDownClass(cls):
        module.pool.shutdown(wait=True)
        cls.pool.stop()

    def wait(self, job):
        for _ in range(100):
            row = store.query('SELECT status, log FROM jobs WHERE id=?', (job,))[0]
            if row['status'] not in {'queued', 'running'}:
                return row
            time.sleep(.05)
        self.fail('operação não terminou')

    def test_same_installation_is_not_started_twice(self):
        import threading
        release = threading.Event()
        first = module.enqueue('package.install.test', lambda log: release.wait(5) and None, unique=True)
        second = module.enqueue('package.install.test', lambda log: None, unique=True)
        release.set()
        self.assertEqual(first['job_id'], second['job_id'])
        self.assertTrue(second['existing'])
        self.wait(first['job_id'])

    def test_site_can_be_deleted(self):
        response = self.client.post('/api/sites', json=config(id='gone-site', domain='gone.example.com'), headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        response = self.client.delete('/api/sites/gone-site', headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.wait(response.json()['job_id'])['status'], 'success')
        self.assertIsNone(store.site('gone-site'))
        self.assertEqual(self.client.delete('/api/sites/gone-site', headers=self.headers).status_code, 404)

    def test_new_endpoints_answer(self):
        for url in ['/api/discovery', '/api/packages', '/api/catalog/containers']:
            self.assertEqual(self.client.get(url).status_code, 200, url)


if __name__ == '__main__':
    unittest.main()


class MaintenanceTests(unittest.TestCase):
    """A limpeza tem de apagar mesmo as versões antigas com nome (o `docker system prune` só apagava as sem nome)."""

    def fake(self, calls, fail=()):
        images = [{'ID': f'id{i}', 'Repository': 'shop', 'Tag': f'v{i}', 'CreatedAt': f'2026-01-0{i}', 'Size': '400MB'} for i in range(1, 7)]

        def run(args, **k):
            calls.append(list(args))
            if args[:3] == ['docker', 'image', 'ls']:
                return ''.join(json.dumps(i) + '\n' for i in images)
            if args[:2] == ['docker', 'ps']:
                return json.dumps({'ID': 'c1', 'Names': 'shop', 'Image': 'shop:v6', 'State': 'running'}) + '\n'
            if args[:2] == ['docker', 'inspect']:
                return 'sha256:id6\n'
            if args[:3] == ['docker', 'image', 'rm'] and args[3] in fail:
                raise RuntimeError('em uso')
            return ''
        return run

    def test_old_versions_are_listed_and_removed_one_by_one(self):
        from server import ops
        calls, log = [], []
        with patch.object(system, 'LINUX', True), patch.object(ops.shutil, 'which', lambda n: '/usr/bin/docker' if n == 'docker' else None), \
             patch.object(system, 'run', self.fake(calls, fail={'shop:v1'})), patch.object(ops, '_rotated_logs', lambda: []):
            items = {i['id']: i for i in ops.cleanup_items(keep=2)}
            self.assertEqual([e['name'] for e in items['docker-images']['entries']], ['shop:v3', 'shop:v2', 'shop:v1'])
            self.assertFalse(items['docker-images']['default'])
            self.assertEqual(ops._clean_one('docker-images', 2, log.append), (3, 1))
        removed = [c[3] for c in calls if c[:3] == ['docker', 'image', 'rm']]
        self.assertEqual(removed, ['shop:v3', 'shop:v2', 'shop:v1'])
        self.assertTrue(any(line.startswith('Mantido shop:v1') for line in log))

    def test_old_site_versions_are_listed_and_the_one_in_use_is_never_removed(self):
        import tempfile
        from pathlib import Path
        from server import deploy, ops, store
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            releases = root / 'loja' / 'releases'
            for name in ('20260101', '20260102', '20260103', '20260104', '20260105'):
                (releases / name).mkdir(parents=True)
                (releases / name / 'app.js').write_text('x' * 10)
            current = root / 'loja' / 'current'
            try:
                current.symlink_to(releases / '20260101', target_is_directory=True)     # a que está em uso é a mais antiga
            except OSError:
                self.skipTest('sem permissão para criar ligações simbólicas neste sistema')
            with patch.object(deploy, 'ROOT', root), patch.object(store, 'sites', lambda: [{'id': 'loja'}]):
                old = [p.name for _, p in ops._old_releases(2)]
                self.assertEqual(old, ['20260102', '20260103'])                      # ficam as 2 mais recentes e a que está em uso
                log = []
                self.assertEqual(ops._clean_one('releases', 2, log.append), (2, 0))
            self.assertEqual(sorted(p.name for p in releases.iterdir()), ['20260101', '20260104', '20260105'])


class DbResetTests(unittest.TestCase):
    """Repor uma base de dados: esvazia só tabelas (não vistas), repõe contadores e nunca toca nas bases do sistema."""

    def test_statements_for_each_engine(self):
        from server import dbexplorer
        rows = [{'schema': 'public', 'name': 'users', 'kind': 'table'}, {'schema': 'public', 'name': 'orders', 'kind': 'table'},
                {'schema': 'public', 'name': 'report', 'kind': 'view'}]
        pg = dbexplorer.Target('postgresql', 'loja')
        self.assertEqual(dbexplorer.reset_statements(pg, rows), ['TRUNCATE TABLE "public"."users", "public"."orders" RESTART IDENTITY CASCADE'])
        maria = dbexplorer.Target('mariadb', 'loja')
        self.assertEqual(dbexplorer.reset_statements(maria, rows), ['SET FOREIGN_KEY_CHECKS=0', 'TRUNCATE TABLE `users`', 'TRUNCATE TABLE `orders`', 'SET FOREIGN_KEY_CHECKS=1'])
        self.assertEqual(dbexplorer.reset_statements(pg, [{'schema': 'public', 'name': 'v', 'kind': 'view'}]), [])

    def test_system_databases_and_wrong_confirmation_are_refused(self):
        from fastapi import HTTPException
        from server import dbexplorer
        with self.assertRaises(HTTPException) as e:
            dbexplorer.reset('postgresql', 'postgres', dbexplorer.ResetIn(confirm='postgres'))
        self.assertEqual(e.exception.status_code, 400)
        with self.assertRaises(HTTPException) as e:
            dbexplorer.reset('postgresql', 'loja', dbexplorer.ResetIn(confirm='outra'))
        self.assertIn('nome exato', e.exception.detail)


class DbExplorerTests(unittest.TestCase):
    """Bases de dados em containers: chaves, leitura sem perder NULL nem texto com várias linhas, e SQL gerado."""

    def test_key_and_clients(self):
        from fastapi import HTTPException
        from server import backups, dbexplorer
        self.assertEqual(dbexplorer.split_key('postgresql@postgres'), ('postgresql', 'postgres'))
        self.assertEqual(dbexplorer.split_key('mariadb'), ('mariadb', None))
        for bad in ('oracle', 'postgresql@-x', 'postgresql@a b', 'postgresql@'):
            with self.assertRaises(HTTPException):
                dbexplorer.split_key(bad)
        pg = dbexplorer.Target('postgresql', 'shop', 'postgres', 'admin')
        self.assertEqual(pg.client()[:6], ['docker', 'exec', '-i', 'postgres', 'psql', '-U'])
        with self.assertRaises(RuntimeError):
            pg.query('\\! id')
        my = dbexplorer.Target('mariadb', 'shop', 'maria')
        self.assertIn('--binary-mode', my.client())  # sem comandos do cliente (\!, system) vindos da entrada padrão
        command = backups.dump_command('MariaDB / MySQL', 'shop', 'maria', 'root')
        self.assertEqual(command[:5], ['docker', 'exec', 'maria', 'sh', '-c'])
        self.assertNotIn('-p', ' '.join(command[6:]))

    def test_output_parsing(self):
        from server import dbexplorer
        columns, rows = dbexplorer.parse_csv(f'id,nota,vazio\n1,"linha um\nlinha dois",{dbexplorer.NULL}\n2,"",x\n')
        self.assertEqual(columns, ['id', 'nota', 'vazio'])
        self.assertEqual(rows, [['1', 'linha um\nlinha dois', None], ['2', '', 'x']])
        self.assertEqual(dbexplorer.parse_batch('a\tb\n1\\n2\tNULL\n')[1], [['1\n2', None]])

    def test_table_designer(self):
        from fastapi import HTTPException
        from server import dbexplorer
        data = dbexplorer.TableIn(**{'schema': 'public', 'name': 'clientes', 'columns': [
            {'name': 'id', 'type': 'id', 'primary': True}, {'name': 'nome', 'type': 'varchar', 'nullable': False, 'default': "O'Brien"},
            {'name': 'criado', 'type': 'datetime', 'default': 'now'}, {'name': 'loja', 'type': 'bigint', 'references': 'lojas.id'}]})
        sql = dbexplorer.create_table_sql(dbexplorer.Target('postgresql', 'shop'), data)
        for part in ['CREATE TABLE "public"."clientes"', 'GENERATED BY DEFAULT AS IDENTITY', "DEFAULT 'O''Brien'", 'DEFAULT CURRENT_TIMESTAMP',
                     'PRIMARY KEY ("id")', 'REFERENCES "public"."lojas" ("id")']:
            self.assertIn(part, sql)
        self.assertIn('`id` BIGINT AUTO_INCREMENT NOT NULL', dbexplorer.create_table_sql(dbexplorer.Target('mariadb', 'shop'), data))
        for columns in ([{'name': 'a b'}], [{'name': 'a'}, {'name': 'A'}], [{'name': 'a', 'type': 'inventado'}]):
            with self.assertRaises(HTTPException):
                dbexplorer.create_table_sql(dbexplorer.Target('postgresql', 'shop'), dbexplorer.TableIn(name='t', columns=columns))

    def test_rows_of_a_container_database(self):
        from server import dbexplorer
        calls = []

        def execute(args, stdin=None, timeout=45):
            calls.append((list(args), stdin))
            sql = args[-1]
            if 'pg_attribute' in sql:
                return 'name,type,nullable,dflt,identity,pk,uniq\nid,bigint,f,,t,t,f\nnome,text,t,\x02NULL,f,f,f\n'
            if sql.startswith('SELECT count(*)'):
                return 'count\n1\n'
            if sql.startswith('WITH changed'):
                return 'count\n1\n'
            return 'id,nome\n1,Ana\n'

        found = [{'name': 'shop', 'engine': 'PostgreSQL', 'container': 'abc', 'instance': 'postgres', 'user': 'admin'}]
        dbexplorer.forget()
        with patch.object(system, 'require_linux', lambda: None), patch.object(system, 'databases', lambda: found), patch.object(dbexplorer, 'execute', execute):
            result = dbexplorer.rows('postgresql@postgres', 'shop', table='clientes', q='a%', sort='nome; DROP', dir='desc')
            data = dbexplorer.RowIn(table='clientes', values={'nome': "x'; --"}, key={'id': '1'})
            self.assertEqual(dbexplorer.row_update('postgresql@postgres', 'shop', data), {'changed': 1})
            from fastapi import HTTPException
            with self.assertRaises(HTTPException):  # sem a chave primária completa não se altera nada
                dbexplorer.row_update('postgresql@postgres', 'shop', dbexplorer.RowIn(table='clientes', values={'nome': 'y'}, key={'nome': 'Ana'}))
            with self.assertRaises(HTTPException):
                dbexplorer.rows('postgresql@outro', 'shop', table='clientes')
        dbexplorer.forget()
        self.assertEqual((result['total'], result['rows'], result['sort']), (1, [['1', 'Ana']], 'id'))
        select = next(c[0][-1] for c in calls if c[0][-1].startswith('SELECT "id"'))
        self.assertIn("ILIKE '%a!%%' ESCAPE '!'", select)
        self.assertNotIn('DROP', select)
        self.assertTrue(any("SET \"nome\" = 'x''; --' WHERE \"id\" = '1'" in c[0][-1] for c in calls))


class AdoptTests(unittest.TestCase):
    """Ligar uma aplicação Compose existente a um repositório: só o serviço escolhido muda de imagem."""

    def test_image_names_and_paths(self):
        from fastapi import HTTPException
        from server import adopt
        self.assertEqual(adopt.image_repository('werrigest:20261130-v27'), 'werrigest')
        self.assertEqual(adopt.image_repository('registry.local:5000/shop:v2@sha256:abc'), 'registry.local:5000/shop')
        self.assertEqual(adopt.safe_relative('backend\\Dockerfile', 'x'), 'backend/Dockerfile')
        for bad in ('../x', '/etc/passwd', 'a/../../b', 'a b'):
            with self.assertRaises(HTTPException):
                adopt.safe_relative(bad, 'x')

    def test_deploy_replaces_only_the_service_and_rolls_back(self):
        from server import adopt
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            compose_file = base / 'compose.yaml'
            compose_file.write_text('services: {}')
            record = {'id': 'shop', 'name': 'shop', 'project': 'shop', 'service': 'web', 'image_repo': 'shop', 'working_dir': tmp,
                      'config_files': [str(compose_file)], 'releases': [], 'repository': 'https://github.com/a/b', 'branch': 'main'}
            container = {'id': 'c1', 'image': 'shop:old', 'state': 'running', 'labels': {'com.docker.compose.project': 'shop', 'com.docker.compose.service': 'web',
                         'com.docker.compose.project.config_files': str(compose_file), 'com.docker.compose.project.working_dir': tmp}}
            images, broken = [], {'shop:xdc-bad'}

            def wait(rec, log, seconds=150):
                if images[-1] in broken:
                    raise RuntimeError('não ficou de pé')

            def stream(args, log, **k):
                self.assertEqual(args[-1], 'web')
                self.assertIn('--no-deps', args)
                override = json.loads(Path(args[args.index('up') - 1]).read_text())
                self.assertEqual(list(override['services']), ['web'])
                images.append(override['services']['web']['image'])

            tag = ['shop:xdc-good']
            with patch.object(adopt, 'folder', lambda pid: base / 'adopted' / pid), patch.object(system, 'require_linux', lambda: None), patch.object(system, 'run', lambda *a, **k: ''), \
                 patch.object(system, 'run_stream', stream), patch.object(adopt, 'service_container', lambda *a, **k: container), patch.object(adopt, 'wait_up', wait), \
                 patch.object(adopt, 'build_image', lambda r, log: (tag[0], {'sha': 'a' * 40, 'message': 'novo'})):
                adopt.save(dict(record))
                adopt.deploy('shop', lambda m: None)
                saved = adopt.all_linked()['shop']
                self.assertEqual((saved['current'], saved['previous'], [r['image'] for r in saved['releases']]), ('shop:xdc-good', 'shop:old', ['shop:xdc-good', 'shop:old']))
                tag[0] = 'shop:xdc-bad'
                with self.assertRaises(RuntimeError):
                    adopt.deploy('shop', lambda m: None)
                self.assertEqual(images[-2:], ['shop:xdc-bad', 'shop:old'])
                self.assertEqual(adopt.all_linked()['shop']['current'], 'shop:xdc-good')
                self.assertEqual(adopt.unlink('shop'), {'ok': True})

    def test_unknown_variables_stop_the_deploy(self):
        from server import adopt
        with patch.object(system, 'run', lambda *a, **k: 'WARN[0000] The "IMAGE_TAG" variable is not set. Defaulting to a blank string.'):
            with self.assertRaisesRegex(RuntimeError, 'variáveis'):
                adopt.check_compose({'project': 'shop'}, ['compose.yaml'], '.')


class RealServerFindingsTests(unittest.TestCase):
    def test_bind_mounts_are_not_listed_twice(self):
        from collections import namedtuple
        from server import system
        Part = namedtuple('Part', 'device mountpoint fstype')
        parts = [Part('/dev/mapper/root', '/', 'ext4'), Part('/dev/sda2', '/boot', 'ext4'), Part('/dev/mapper/root', '/var/tmp', 'ext4')]
        with patch.object(system.psutil, 'disk_partitions', lambda **_: parts):
            self.assertEqual([p.mountpoint for p in system.partitions()], ['/', '/boot'])

    def test_chassis_loses_the_emoji(self):
        from server import hardware
        self.assertEqual(hardware.plain_label('vm 🖴'), 'vm')
        self.assertIsNone(hardware.plain_label(None))
