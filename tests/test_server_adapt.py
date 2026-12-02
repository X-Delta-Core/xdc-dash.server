"""Adaptação a um servidor que já estava a funcionar: proxy no Docker, aplicações existentes, eliminações,
catálogo de containers e aplicações completas (frontend + ASP.NET)."""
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
        self.assertIn('proxy_pass http://127.0.0.1:5080;', text)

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
