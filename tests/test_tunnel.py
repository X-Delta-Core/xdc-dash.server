"""Testes do acesso de fora: endereços do servidor, Cloudflare Tunnel (DNS, regras e virtual hosts) e link temporário."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from test_panel import config, shared_session  # unittest discover -s tests
except ImportError:  # python -m unittest tests.test_tunnel
    from tests.test_panel import config, shared_session
from server import accounts, deploy, features, fwaccess, nginx, store, system, tunnel, zones

HOME_SERVER = {'addresses': [{'address': '127.0.0.1', 'interface': 'lo'}, {'address': '192.168.1.75', 'interface': 'wlp3s0'},
                             {'address': '100.122.114.117', 'interface': 'tailscale0'}, {'address': '172.17.0.1', 'interface': 'docker0'}]}


class AddressTests(unittest.TestCase):
    def test_tailscale_and_cgnat_are_never_public(self):
        with patch.object(system, 'host', lambda: HOME_SERVER), patch.object(features, 'external_ip', lambda: None), patch.dict('os.environ', {'XDC_PUBLIC_IPS': ''}):
            self.assertEqual(features.server_ips(), [])
            self.assertEqual(features.reachability(), {'public': None, 'lan': '192.168.1.75', 'tailscale': '100.122.114.117', 'behind_nat': True})

    def test_public_ipv4_is_asked_when_only_ipv6_is_on_the_server(self):
        host = {'addresses': HOME_SERVER['addresses'] + [{'address': '2001:8a0:7795:d900::2', 'interface': 'wlp3s0'}]}
        with patch.object(system, 'host', lambda: host), patch.object(features, 'external_ip', lambda: '85.240.1.2'), patch.dict('os.environ', {'XDC_PUBLIC_IPS': ''}):
            self.assertEqual(features.server_ips(), ['85.240.1.2', '2001:8a0:7795:d900::2'])


class TunnelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = shared_session()

    def setUp(self):
        self.zone = {'name': 'exemplo.pt', 'mode': 'cloudflare', 'zone_id': 'z1', 'created': time.time(), 'wildcard': True}
        zones.save_zone(self.zone)
        store.set_setting('cf:token:exemplo.pt', 'a' * 40)
        self.addCleanup(store.execute, 'DELETE FROM zones WHERE name=?', ('exemplo.pt',))
        self.addCleanup(store.execute, 'DELETE FROM settings WHERE key=?', ('tunnel:state',))

    def test_covered_names(self):
        self.assertFalse(tunnel.covers('loja.exemplo.pt'))
        zones.save_zone({**self.zone, 'tunnel': {'apex': False}})
        self.assertTrue(tunnel.covers('loja.exemplo.pt'))
        for name in ('exemplo.pt', 'www.exemplo.pt', 'a.b.exemplo.pt', 'outroexemplo.pt', ''):
            self.assertFalse(tunnel.covers(name), name)
        zones.save_zone({**self.zone, 'tunnel': {'apex': True}})
        self.assertTrue(tunnel.covers('www.exemplo.pt'))

    def test_virtual_hosts_behind_the_tunnel_never_redirect_to_https(self):
        zones.save_zone({**self.zone, 'tunnel': {'apex': True}})
        pair = (Path('/etc/x/fullchain.pem'), Path('/etc/x/privkey.pem'))
        with patch.object(nginx, 'cert_paths', lambda d: pair):
            text = nginx.server(['loja.exemplo.pt'], '    proxy_set_header X-Forwarded-Proto $scheme;', 'x')
            self.assertNotIn('301', text)
            self.assertIn('X-Forwarded-Proto https', text)
            self.assertIn('return 301', nginx.server(['outro.pt'], '', 'x'))
        site = config(runtime='node', domain='exemplo.pt')
        self.assertIn('X-Forwarded-Proto https', deploy.nginx_text(site))
        self.assertEqual(fwaccess.required_ports(site), [])

    def test_dns_changes_keep_email_and_flag_what_points_elsewhere(self):
        records = [{'id': '1', 'type': 'A', 'name': 'exemplo.pt', 'content': '92.112.198.139', 'proxied': True},
                   {'id': '2', 'type': 'MX', 'name': 'exemplo.pt', 'content': 'mx1.alojamento.pt'},
                   {'id': '3', 'type': 'A', 'name': '*.exemplo.pt', 'content': '100.122.114.117', 'proxied': False},
                   {'id': '4', 'type': 'A', 'name': 'api.exemplo.pt', 'content': '77.37.76.82'}]
        with patch.object(system, 'host', lambda: HOME_SERVER), patch.object(features, 'server_ips', lambda: []):
            only = tunnel.dns_plan(records, 'exemplo.pt', False, 't.cfargotunnel.com')
            full = tunnel.dns_plan(records, 'exemplo.pt', True, 't.cfargotunnel.com')
        self.assertEqual([(s['host'], bool(s['foreign'])) for s in only], [('*.exemplo.pt', False)])
        self.assertEqual([r['id'] for s in full for r in s['remove']], ['1', '3'])

    def test_enabling_creates_tunnel_records_and_fixes_pending_subdomains(self):
        records = [{'id': '3', 'type': 'A', 'name': '*.exemplo.pt', 'content': '100.122.114.117', 'proxied': False, 'ttl': 1}]
        calls, written, jobs = [], {}, []

        def cf(method, path, token, **kwargs):
            calls.append((method, path, kwargs.get('json')))
            if path == '/zones/z1':
                return {'account': {'id': 'acc'}}
            if path.endswith('/cfd_tunnel') and method == 'GET':
                return []
            if path.endswith('/cfd_tunnel'):
                return {'id': 'tid'}
            if path.endswith('/token'):
                return 'e' * 80
            if path.endswith('/dns_records') and method == 'GET':
                return records
            if path.endswith('/cfd_tunnel/tid'):
                return {'status': 'healthy'}
            return {'id': 'novo'}

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        sub = {'name': 'loja.exemplo.pt', 'zone': 'exemplo.pt', 'kind': 'subdomain', 'target': 'folder', 'path': str(Path(folder.name) / 'loja'), 'https': True, 'status': 'pending', 'proxied': True}
        store.execute('INSERT OR REPLACE INTO domains VALUES (?,?)', (sub['name'], zones.json.dumps(sub)))
        self.addCleanup(store.execute, 'DELETE FROM domains WHERE name=?', (sub['name'],))
        with patch.object(zones, 'cf', cf), patch.object(system, 'require_linux', lambda: None), patch.object(system, 'host', lambda: HOME_SERVER), \
                patch.object(features, 'server_ips', lambda: []), patch.object(tunnel, '_ensure_nginx', lambda log: None), \
                patch.object(tunnel, 'start_service', lambda token, log: None), patch.object(nginx, 'write', lambda name, text: written.update({name: text})), \
                patch.object(zones._core(), 'enqueue', lambda kind, callback, unique=False: jobs.append(callback) or {'job_id': 'x'}):
            tunnel.enable('exemplo.pt', tunnel.EnableIn())
            jobs[0](lambda message: None)
        posted = [body for method, path, body in calls if method == 'POST' and path.endswith('/dns_records')]
        self.assertEqual([(r['type'], r['name'], r['content'], r['proxied']) for r in posted], [('CNAME', '*.exemplo.pt', 'tid.cfargotunnel.com', True)])
        ingress = next(body for method, path, body in calls if method == 'PUT')['config']['ingress']
        self.assertEqual([r.get('hostname') for r in ingress], ['*.exemplo.pt', None])
        self.assertIn('server_name loja.exemplo.pt;', written['xdc-sub--loja.exemplo.pt'])
        saved = zones.subdomains('exemplo.pt')[0]
        self.assertEqual((saved['status'], saved['tunnel']), ('active', True))
        saved_zone = zones.get_zone('exemplo.pt')['tunnel']
        self.assertEqual(saved_zone['created'], ['novo'])
        self.assertEqual([(r['name'], r['content']) for r in saved_zone['replaced']], [('*.exemplo.pt', '100.122.114.117')])   # desativar repõe o que lá estava

    def test_a_failed_record_puts_the_old_one_back(self):
        calls = []

        def cf(method, path, token, **kwargs):
            calls.append((method, kwargs.get('json')))
            if method == 'POST' and kwargs['json']['type'] == 'CNAME':
                raise ValueError('recusado')
            return {'id': 'x'}

        z = {**self.zone, 'tunnel': {'apex': True}}
        old = {'id': '1', 'type': 'A', 'name': 'exemplo.pt', 'content': '92.112.198.139', 'proxied': True, 'ttl': 1}
        with patch.object(zones, 'cf', cf):
            with self.assertRaises(ValueError):
                tunnel.apply_dns(z, 't' * 40, [{'host': 'exemplo.pt', 'remove': [old], 'foreign': [old]}], 't.cfargotunnel.com', lambda m: None)
        self.assertEqual(calls[-1], ('POST', {'type': 'A', 'name': 'exemplo.pt', 'content': '92.112.198.139', 'proxied': True, 'ttl': 1}))

    def test_missing_permission_is_explained(self):
        def cf(method, path, token, **kwargs):
            raise ValueError('A Cloudflare recusou o pedido: Authentication error')

        with patch.object(zones, 'cf', cf):
            with self.assertRaisesRegex(ValueError, 'Cloudflare Tunnel'):
                tunnel.call('GET', '/accounts/acc/cfd_tunnel', 't')

    def test_temporary_link_points_at_the_project(self):
        self.assertEqual(tunnel.quick_origin({'id': 'a', 'access': 'ip', 'ip_port': 8100}), '--url http://127.0.0.1:8100')
        self.assertIn('--http-host-header loja.pt', tunnel.quick_origin({'id': 'a', 'access': 'domain', 'domain': 'loja.pt'}))
        self.assertEqual(tunnel.QUICK_URL.findall('INF |  https://red-blue-green-sky.trycloudflare.com  |'), ['https://red-blue-green-sky.trycloudflare.com'])
        self.assertEqual(tunnel.QUICK_URL.findall('https://api.trycloudflare.com'), [])

    def test_only_administrators_change_tunnels(self):
        self.assertIn('/api/tunnel', accounts.ADMIN_ONLY)
        self.assertEqual(self.session['client'].post('/api/tunnel/quick/nada').status_code, 403)   # sem CSRF não passa


if __name__ == '__main__':
    unittest.main()
