"""Sites vindos da Hostinger (PHP em public_html/, regras do .htaccess) e capacidade para picos de tráfego
(keepalive às aplicações, Nginx, PHP-FPM, limites dos serviços)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from server import deploy, gitops, htaccess, runtimes, stack

IFOO_HTACCESS = '''Options -Indexes
<IfModule mod_rewrite.c>
  RewriteEngine On
  RewriteCond %{HTTPS} !=on
  RewriteRule ^ https://%{HTTP_HOST}%{REQUEST_URI} [L,R=301]
  RewriteRule ^app(/|$) - [F,L]
  RewriteRule ^(admin|administrator|painel|wp-admin)(/|$) - [R=404,L]
  RewriteCond %{REQUEST_FILENAME} !-f
  RewriteRule ^ index.php [L,QSA]
</IfModule>
<FilesMatch "\\.(css|js)$">
  Header set Cache-Control "public, max-age=2592000"
</FilesMatch>
<FilesMatch "^(\\.env|composer\\.(json|lock)|dev-router\\.php)$">
  Require all denied
</FilesMatch>
'''


class HostingerSiteDetectionTests(unittest.TestCase):
    def test_php_site_in_public_html_beside_an_aspnet_api_is_offered_first(self):
        files = {'README.md': '', 'public_html/index.php': '<?php', 'public_html/.htaccess': IFOO_HTACCESS,
                 'xdc-api/IFoo.Api/IFoo.Api.csproj': '<Project Sdk="Microsoft.NET.Sdk.Web"><PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>',
                 'xdc-api/IFoo.Api/Program.cs': '', 'xdc-ifooapp/pubspec.yaml': 'name: ifoo'}
        roots = sorted({p.split('/')[0] for p in files})
        found = gitops.merge_candidates(gitops.analyze_from(roots, files.get, list(files)), stack.analyze(list(files), files.get))
        self.assertEqual((found[0]['runtime'], found[0]['public_dir']), ('php', 'public_html'))
        self.assertIn('app', [c['runtime'] for c in found], 'a API .NET continua a ser uma opção')
        self.assertNotIn('static-unknown', [c['id'] for c in found])

    def test_static_site_in_a_subfolder(self):
        files = {'docs.md': '', 'www/index.html': '<html>'}
        found = gitops.analyze_from(['docs.md', 'www'], files.get, list(files))
        self.assertEqual((found[0]['runtime'], found[0]['public_dir']), ('static', 'www'))

    def test_a_vite_project_is_not_mistaken_for_a_public_folder_site(self):
        files = {'package.json': '{"devDependencies":{"vite":"8"},"scripts":{"build":"vite build"}}', 'public/index.html': ''}
        found = gitops.analyze_from(['package.json', 'public'], files.get, list(files))
        self.assertEqual(found[0]['id'], 'vite')


class HtaccessTests(unittest.TestCase):
    def test_blocking_rules_become_nginx_locations(self):
        items = htaccess.rules(IFOO_HTACCESS)
        self.assertIn(('dir', '/app', 403), items)
        self.assertIn(('dir', '/admin', 404), items)
        self.assertIn(('dir', '/wp-admin', 404), items)
        self.assertEqual([i for i in items if i[0] == 'regex'], [('regex', '^(\\.env|composer\\.(json|lock)|dev-router\\.php)$', 403)])
        self.assertFalse(any('https' in str(i) or 'index.php' in str(i) for i in items), 'HTTPS e front controller não são regras de bloqueio')
        text = htaccess.nginx(items)
        self.assertIn('location ^~ /app/ { return 403; }', text)
        self.assertIn('location = /painel { return 404; }', text)
        self.assertIn('location ~ "(^|/)(\\.env|composer\\.(json|lock)|dev-router\\.php)$" { return 403; }', text)

    def test_a_denied_subfolder_is_closed_and_unknown_patterns_are_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'storage').mkdir()
            (root / 'storage' / '.htaccess').write_text('Require all denied\n')
            (root / '.htaccess').write_text('RewriteRule ^(.*)\\.bak$ - [F]\nRewriteRule ^old/(.*)$ /new/$1 [R=301,L]\n')
            self.assertEqual(htaccess.collect(root), [('dir', '/storage', 403)])

    def test_php_vhost_blocks_internal_folders_before_the_php_location(self):
        with tempfile.TemporaryDirectory() as folder:
            release = Path(folder) / 'ifoo' / 'current' / 'public_html'
            release.mkdir(parents=True)
            (release / '.htaccess').write_text(IFOO_HTACCESS)
            site = {'id': 'ifoo', 'runtime': 'php', 'domain': 'ifoohortfruit.xdeltacore.com', 'public_dir': 'public_html', 'php_socket': '/run/php/php8.3-fpm.sock'}
            with patch.object(deploy, 'site_path', return_value=Path(folder) / 'ifoo'), patch('server.tunnel.covers', return_value=False):
                text = deploy.nginx_text(site)
        self.assertLess(text.index('location ^~ /app/'), text.index('location ~ \\.php$'))
        self.assertLess(text.index('dev-router'), text.index('location ~ \\.php$'))


class CapacityTests(unittest.TestCase):
    def test_proxied_apps_use_keepalive_upstreams(self):
        site = {'id': 'xdc-main', 'runtime': 'node', 'domain': 'xdeltacore.com', 'port': 3100, 'public_dir': '.',
                'routes': [{'path': '/api', 'site': 'xdc-api'}]}
        with patch.object(deploy, 'route_port', return_value=4100), patch.object(deploy.store, 'site', return_value={}), \
                patch('server.tunnel.covers', return_value=False):
            text = deploy.nginx_text(site)
        self.assertNotIn('proxy_pass http://127.0.0.1', text)
        self.assertIn('upstream xdc_xdc_main_3100 {', text)
        self.assertIn('upstream xdc_xdc_main_4100 {', text)
        self.assertIn('keepalive 64;', text)
        self.assertTrue(text.startswith('# Managed by XDC Server'))
        self.assertLess(text.index('upstream xdc_xdc_main_3100'), text.index('server {'))
        self.assertIn("'' '';", deploy.UPGRADE_MAP_TEXT, 'sem upgrade o Connection vai vazio, senão o keepalive não funciona')

    def test_nginx_main_conf_is_raised_never_lowered(self):
        stock = 'user www-data;\nworker_processes auto;\npid /run/nginx.pid;\n\nevents {\n\tworker_connections 768;\n\t# multi_accept on;\n}\n\nhttp {\n}\n'
        tuned = deploy.tune_nginx_main(stock)
        self.assertIn('worker_connections 16384;', tuned)
        self.assertIn('worker_processes auto;\nworker_rlimit_nofile 65536;', tuned)
        self.assertIn('multi_accept on;', tuned)
        self.assertIsNone(deploy.tune_nginx_main(tuned))
        big = tuned.replace('16384', '50000')
        self.assertIsNone(deploy.tune_nginx_main(big))

    def test_php_pool_grows_with_memory_and_never_shrinks(self):
        stock = '[www]\nuser = www-data\npm = dynamic\npm.max_children = 5\npm.start_servers = 2\npm.min_spare_servers = 1\npm.max_spare_servers = 3\n;pm.max_requests = 500\n'
        tuned = runtimes.php_pool_plan(stock, 32000)
        self.assertIn('pm.max_children = 128', tuned)
        self.assertIn('pm.max_requests = 1000', tuned)
        self.assertEqual(tuned.count('pm.max_children'), 1)
        self.assertIsNone(runtimes.php_pool_plan(tuned, 32000))
        self.assertIn('pm.max_children = 16', runtimes.php_pool_plan(stock, 2000))

    def test_app_services_can_hold_thousands_of_connections(self):
        site = {'id': 'xdc-api', 'runtime': 'node', 'port': 4100}
        with tempfile.TemporaryDirectory() as folder, patch.object(deploy, 'user_for', return_value='xdc-api'), \
                patch.object(deploy, 'user_home', return_value=None), patch.object(deploy, 'site_path', return_value=Path(folder)), \
                patch.object(deploy, '_exec_start', return_value='/usr/bin/node server.js'), \
                patch.object(stack, 'node_launch', return_value=('/usr/bin/node server.js', None)), \
                patch.object(deploy.system, 'run'), patch.object(deploy, 'Path') as fake:
            written = {}
            fake.return_value.write_text.side_effect = lambda text: written.setdefault('unit', text)
            deploy.node_service(site)
        self.assertIn('LimitNOFILE=65536', written['unit'])
        self.assertIn('TasksMax=1024', written['unit'])


if __name__ == '__main__':
    unittest.main()
