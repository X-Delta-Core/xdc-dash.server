"""Subdomínio ligado como endereço principal do projeto, e os falsos alarmes corrigidos na 0.8.7."""
import json
import time
import unittest
from unittest.mock import patch

try:
    from test_panel import config, shared_session  # unittest discover -s tests
except ImportError:
    from tests.test_panel import config, shared_session
from server import cfmanage, features, fwaccess, nginx, store, system, tunnel, zones


class PrimaryAddressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = shared_session()

    def setUp(self):
        self.zone = {'name': 'exemplo.pt', 'mode': 'cloudflare', 'zone_id': 'z1', 'created': time.time(), 'wildcard': True, 'tunnel': {'apex': False}}
        zones.save_zone(self.zone)
        self.site = config(id='barbert', access='ip', domain='', ip_port=8100, runtime='node', deployed_at=time.time())
        store.save_site(self.site)
        self.sub = {'name': 'barbert.exemplo.pt', 'zone': 'exemplo.pt', 'kind': 'subdomain', 'target': 'site', 'site': 'barbert', 'https': True, 'tunnel': True, 'status': 'active'}
        store.execute('INSERT OR REPLACE INTO domains VALUES (?,?)', (self.sub['name'], json.dumps(self.sub)))
        self.addCleanup(store.execute, 'DELETE FROM zones WHERE name=?', ('exemplo.pt',))
        self.addCleanup(store.execute, 'DELETE FROM domains WHERE name=?', (self.sub['name'],))
        self.addCleanup(store.execute, 'DELETE FROM sites WHERE id=?', ('barbert',))

    def test_linked_subdomain_is_listed_and_offered_as_main_address(self):
        self.assertEqual(zones.linked_hosts('barbert'), ['barbert.exemplo.pt'])
        c = self.session['client']
        found = next(s for s in c.get('/api/sites').json()['sites'] if s['id'] == 'barbert')
        self.assertEqual(found['linked'], ['barbert.exemplo.pt'])
        with patch.object(features, 'reachability', lambda: {'public': None, 'lan': '192.168.1.75', 'tailscale': None, 'behind_nat': True}):
            listed = tunnel.site_addresses(store.site('barbert'))['list']
        first = listed[0]
        self.assertEqual((first['kind'], first['url'], first['can_primary']), ('subdomain', 'https://barbert.exemplo.pt', True))

    def test_making_it_primary_turns_ip_access_off_and_moves_the_vhost(self):
        calls = []
        with patch.object(zones.deploy, 'rewrite_nginx', lambda cfg: calls.append(('site-vhost', cfg['domain']))), \
                patch.object(zones.nginx, 'remove', lambda name: calls.append(('remove', name))), \
                patch.object(fwaccess, 'close_site_ports', lambda site, log, keep=None: []):
            cfg = zones.apply_primary('barbert', 'barbert.exemplo.pt')
        self.assertEqual((cfg['access'], cfg['domain'], cfg['ip_port']), ('domain', 'barbert.exemplo.pt', None))
        saved = store.site('barbert')
        self.assertEqual((saved['access'], saved['domain']), ('domain', 'barbert.exemplo.pt'))
        self.assertEqual(calls, [('site-vhost', 'barbert.exemplo.pt'), ('remove', 'xdc-sub--barbert.exemplo.pt')])
        self.assertEqual(zones.linked_hosts('barbert'), [])          # o subdomínio passou a ser o domínio do projeto
        with self.assertRaises(ValueError):
            zones.apply_primary('barbert', 'outro.exemplo.pt')

    def test_endpoint_rejects_a_subdomain_that_is_not_linked(self):
        s = self.session
        r = s['client'].post('/api/sites/barbert/primary-domain', json={'domain': 'outro.exemplo.pt'}, headers={'x-csrf-token': s['csrf']})
        self.assertEqual(r.status_code, 400)

    def test_only_tunnel_subdomains_can_be_primary(self):
        zones.save_zone({**self.zone, 'tunnel': None})
        with self.assertRaises(ValueError):
            zones.apply_primary('barbert', 'barbert.exemplo.pt')


class FalseAlarmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shared_session()      # arranca a aplicação (cria as tabelas)

    def test_tunnel_and_tailscale_ports_are_not_public(self):
        class Addr:
            def __init__(self, port):
                self.ip, self.port = '0.0.0.0', port

        class Conn:
            def __init__(self, port, pid):
                self.status, self.type, self.laddr, self.raddr, self.pid = 'LISTEN', 1, Addr(port), None, pid
        names = {10: 'cloudflared', 11: 'tailscaled', 12: 'sshd'}
        with patch.object(features.psutil, 'net_connections', lambda kind='inet': [Conn(20241, 10), Conn(41641, 11), Conn(22, 12)]), \
                patch.object(features.psutil, 'Process', lambda pid: type('P', (), {'name': lambda s: names[pid]})()):
            rows = {r['port']: r['exposure'] for r in features.ports()}
        self.assertEqual(rows, {22: 'public', 20241: 'tunnel', 41641: 'tunnel'})

    def test_tailscale_interface_rule_is_not_an_allow_all_rule(self):
        self.assertTrue(features._private_interface('Anywhere on tailscale0'))
        self.assertTrue(features._private_interface('Anywhere on docker0'))
        self.assertFalse(features._private_interface('Anywhere on eth0'))
        self.assertFalse(features._private_interface('Anywhere'))

    def test_failed_operation_stops_alerting_once_it_ran_fine_afterwards(self):
        store.execute('DELETE FROM jobs')
        now = time.time()
        store.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?)', ('j1', 'site.a.deploy', 'failed', now - 300, now - 290, 'x'))
        store.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?)', ('j2', 'site.b.deploy', 'failed', now - 200, now - 190, 'x'))
        store.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?)', ('j3', 'site.a.deploy', 'success', now - 100, now - 90, 'x'))
        store.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?)', ('j4', 'domain.x.exemplo.pt.create', 'failed', now - 80, now - 70, 'x'))
        store.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?)', ('j5', 'domain.x.exemplo.pt.delete', 'success', now - 60, now - 50, 'x'))
        self.addCleanup(store.execute, 'DELETE FROM jobs')
        titles = [n['title'] for n in features.notifications() if n['title'].startswith('Operação falhada')]
        self.assertEqual(titles, ['Operação falhada: site.b.deploy'])

    def test_cloudflare_access_not_enabled_is_not_a_missing_permission(self):
        zone = {'name': 'exemplo.pt', 'zone_id': 'z1'}

        def probe(z, token, key):
            if key == 'access':
                raise ValueError('A Cloudflare recusou o pedido: access.api.error.not_enabled: Access is not enabled')
        with patch.object(cfmanage, '_zone', lambda name: (zone, 'a' * 40)), patch.object(cfmanage, 'probe', probe), patch.object(zones, 'cf', lambda *a, **k: {}):
            found = {c['key']: c for c in cfmanage.permissions('exemplo.pt')['capabilities']}
        self.assertIsNone(found['access']['ok'])
        self.assertTrue(found['access']['pending'])
        self.assertIn('Zero Trust', found['access']['detail'])
        self.assertTrue(found['zone']['ok'])


if __name__ == '__main__':
    unittest.main()
