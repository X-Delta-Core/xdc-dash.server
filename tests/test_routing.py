"""Testes do encaminhamento de domínios, dos proxies detetados e do estado do DNS."""
import unittest
from unittest.mock import patch

from fastapi import HTTPException

try:
    from test_panel import shared_session  # noqa: F401  (prepara a pasta de dados temporária)
except ImportError:
    from tests.test_panel import shared_session  # noqa: F401
from server import discovery, fwaccess, proxyscan, routing, store


class ProxyReadTests(unittest.TestCase):
    def test_apache_virtual_hosts(self):
        text = '''# <VirtualHost *:80> ServerName comentado.pt </VirtualHost>
<VirtualHost *:443>
    ServerName loja.exemplo.pt
    ServerAlias www.loja.exemplo.pt
    DocumentRoot "/var/www/loja"
    SSLCertificateFile /etc/ssl/loja.pem
</VirtualHost>
<VirtualHost *:80>
    ServerName api.exemplo.pt:80
    ProxyPass /.well-known !
    ProxyPass / http://127.0.0.1:3000/
</VirtualHost>'''
        blocks = proxyscan.apache_blocks(text)
        self.assertEqual(blocks[0]['names'], ['loja.exemplo.pt', 'www.loja.exemplo.pt'])
        self.assertEqual((blocks[0]['root'], blocks[0]['tls'], blocks[0]['target']), ('/var/www/loja', True, None))
        self.assertEqual((blocks[1]['names'], blocks[1]['target']), (['api.exemplo.pt'], 'http://127.0.0.1:3000/'))

    def test_caddy_routes(self):
        config = {'apps': {'http': {'servers': {'s': {'listen': [':443'], 'routes': [
            {'match': [{'host': ['app.exemplo.pt']}], 'handle': [{'handler': 'subroute', 'routes': [{'handle': [{'handler': 'reverse_proxy', 'upstreams': [{'dial': 'web:8080'}]}]}]}]},
            {'match': [{'host': ['docs.exemplo.pt']}], 'handle': [{'handler': 'subroute', 'routes': [{'handle': [{'handler': 'vars', 'root': '/srv/docs'}]}, {'handle': [{'handler': 'file_server'}]}]}]}]}}}}}
        blocks = proxyscan.caddy_blocks(config)
        self.assertEqual(blocks[0]['target'], 'http://web:8080')
        self.assertEqual((blocks[1]['root'], blocks[1]['tls']), ('/srv/docs', True))

    def test_cloudflare_tunnel_ingress(self):
        text = 'tunnel: abc\ningress:\n  - hostname: casa.exemplo.pt\n    service: http://localhost:8123\n  - service: http_status:404\n'
        self.assertEqual(proxyscan.tunnel_blocks(text), [{'names': ['casa.exemplo.pt'], 'target': 'http://localhost:8123', 'root': None, 'redirect': None, 'tls': True}])

    def test_domains_show_the_folder_on_the_server(self):
        containers = [{'name': 'proxy', 'labels': {}, 'mounts': [{'source': '/opt/npm/data', 'target': '/data', 'type': 'bind'}]},
                      {'name': 'loja', 'labels': {'com.docker.compose.project.working_dir': '/srv/loja'}, 'mounts': []}]
        domains = [{'proxy': {'kind': 'container', 'name': 'proxy'}, 'container': None, 'target': None, 'root': '/data/sites/a'},
                   {'proxy': {'kind': 'container', 'name': 'proxy'}, 'container': 'loja', 'target': 'http://loja:80', 'root': None}]
        discovery.link_folders(domains, containers)
        self.assertEqual([d['folder'] for d in domains], ['/opt/npm/data/sites/a', '/srv/loja'])


class DnsTests(unittest.TestCase):
    def test_every_situation_has_its_own_state(self):
        public, local = {'203.0.113.7'}, {'192.168.1.20'}
        cases = [(['203.0.113.7'], 'here'), (['192.168.1.20'], 'lan'), (['104.16.1.1'], 'cloudflare'), (['198.51.100.9'], 'elsewhere'), ([], 'missing'), (None, 'unknown')]
        for answers, expected in cases:
            self.assertEqual(routing.classify(answers, public, local), expected, answers)


class RouteTests(unittest.TestCase):
    def setUp(self):
        store.init()
        store.set_setting('npm:connection', None)
        store.set_setting('npm:password', None)
        routing._tokens.update(key=None, value=None, until=0)

    tearDown = setUp

    def containers(self, **app):
        return [{'name': 'npm', 'networks': ['proxy_net'], 'published': []},
                {'name': 'loja', 'networks': ['bridge'], 'published': [{'ip': '0.0.0.0', 'port': 8085, 'container_port': 80}], **app}]

    def data(self, **extra):
        return routing.RouteIn(domain='loja.exemplo.pt', engine='npm', target='container', container='loja', port=80, https=False, **extra)

    def test_proxy_reaches_the_app_by_shared_network_or_open_port(self):
        with patch.object(routing, 'lan_ip', lambda: '192.168.1.20'):
            self.assertEqual(routing.reach_from_proxy(self.containers(), 'npm', self.data()), ('192.168.1.20', 8085))
            self.assertEqual(routing.reach_from_proxy(self.containers(networks=['proxy_net']), 'npm', self.data()), ('loja', 80))
            closed = self.containers(published=[{'ip': '127.0.0.1', 'port': 8085, 'container_port': 80}])
            with self.assertRaises(HTTPException) as caught:
                routing.reach_from_proxy(closed, 'npm', self.data())
        self.assertIn('docker network connect proxy_net loja', caught.exception.detail)

    def test_account_is_checked_and_password_is_stored_encrypted(self):
        seen = []

        class Reply:
            def __init__(self, code, data):
                self.status_code, self.data, self.content = code, data, b'x'

            def json(self):
                return self.data

        def fake(method, url, **kwargs):
            seen.append((method, url))
            if url.endswith('/api/tokens'):
                return Reply(200, {'token': 't'}) if kwargs['json']['secret'] == 'certa' else Reply(401, {})
            return Reply(200, [{'id': 1, 'domain_names': ['a.exemplo.pt'], 'forward_host': 'x', 'forward_port': 80, 'certificate_id': 3, 'ssl_forced': 1}] if url.endswith('proxy-hosts') else [])

        with patch.object(routing, 'transport', fake), patch.object(routing, 'detected_npm', lambda: None):
            with self.assertRaises(HTTPException):
                routing.npm_connect(routing.NpmIn(url='http://127.0.0.1:81', email='a@exemplo.pt', password='errada'))
            self.assertIsNone(routing.connection())
            state = routing.npm_connect(routing.NpmIn(url='http://127.0.0.1:81/', email='a@exemplo.pt', password='certa'))
            hosts = routing.npm_hosts()
        self.assertTrue(state['connected'])
        self.assertNotIn('certa', str(state))
        raw = store.query("SELECT value FROM settings WHERE key='npm:password'")[0]['value']
        self.assertNotIn('certa', raw)
        self.assertEqual((hosts[0]['target'], hosts[0]['https']), ('http://x:80', True))

    def test_bad_domains_and_folders_through_the_proxy_are_refused(self):
        with self.assertRaises(HTTPException):
            routing.validate(routing.RouteIn(domain='nao é um domínio', engine='npm', target='port', port=80, https=False))
        with self.assertRaises(HTTPException):
            routing.validate(routing.RouteIn(domain='a.exemplo.pt', engine='npm', target='redirect', url='https://x.pt/;return', https=False))
        with self.assertRaises(HTTPException):
            routing.through_npm(routing.RouteIn(domain='a.exemplo.pt', engine='npm', target='folder', path='/srv'), 'a.exemplo.pt', '', [])


class FirewallAccessTests(unittest.TestCase):
    ADDED = "Added user rules (see 'ufw status' for running firewall):\nufw limit 22/tcp comment 'SSH limitado'\nufw allow from 192.168.1.0/24 to any port 8080 proto tcp\nufw allow 443/tcp\n"

    def test_saved_rules_are_readable_with_the_firewall_off(self):
        rules = fwaccess.ufw_added(self.ADDED)
        self.assertEqual([(r['to'], r['action'], r['from']) for r in rules], [('22/tcp', 'LIMIT', 'Anywhere'), ('8080/tcp', 'ALLOW', '192.168.1.0/24'), ('443/tcp', 'ALLOW', 'Anywhere')])
        self.assertEqual((rules[0]['comment'], rules[0]['spec']), ('SSH limitado', ['limit', '22/tcp']))

    def test_access_level_of_each_port(self):
        rules, lan = fwaccess.ufw_added(self.ADDED), ['192.168.1.0/24']
        expected = {443: 'all', 8080: 'lan', 3306: 'none'}
        for port, level in expected.items():
            self.assertEqual(fwaccess.level(rules, port, 'tcp', True, 'deny', lan), level, port)
        self.assertEqual(fwaccess.level(rules, 3306, 'tcp', True, 'allow', lan), 'all')
        self.assertEqual(fwaccess.level(rules, 3306, 'tcp', False, 'deny', lan), 'open')

    def test_the_way_into_the_panel_is_never_cut(self):
        self.assertTrue(fwaccess.keeps_me(['192.168.1.0/24'], '192.168.1.5'))
        self.assertTrue(fwaccess.keeps_me([], '127.0.0.1'))
        self.assertFalse(fwaccess.keeps_me([], '192.168.1.5'))
        self.assertFalse(fwaccess.keeps_me(['10.0.0.0/8'], '192.168.1.5'))


if __name__ == '__main__':
    unittest.main()
