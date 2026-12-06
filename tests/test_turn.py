"""0.9.1 · Servidor TURN das videochamadas: configuração fechada, credenciais temporárias e API."""
import base64
import hashlib
import hmac
import unittest
from unittest import mock

try:
    from test_panel import shared_session
except ImportError:
    from tests.test_panel import shared_session
from server import turn

CFG = {**turn.DEFAULT, 'host': 'turn.exemplo.pt'}


class ConfTests(unittest.TestCase):
    def setUp(self):
        self.text = turn.conf_text(CFG, 's3gredo', ['85.240.10.10', '192.168.1.5', '2001:db8::5'])
        self.lines = self.text.splitlines()

    def test_only_udp_turn_with_temporary_credentials(self):
        for line in ('use-auth-secret', 'static-auth-secret=s3gredo', 'no-tcp', 'no-tls', 'no-dtls', 'no-tcp-relay', 'no-stun', 'no-cli',
                     'no-multicast-peers', 'listening-port=3478', 'min-port=49160', 'max-port=49199', 'realm=turn.exemplo.pt'):
            self.assertIn(line, self.lines)
        self.assertFalse([l for l in self.lines if l.startswith(('user=', 'lt-cred-mech', 'allowed-peer-ip'))])

    def test_never_a_bridge_to_the_server_or_the_internal_network(self):
        denied = [l.split('=', 1)[1] for l in self.lines if l.startswith('denied-peer-ip=')]
        for r in ('10.0.0.0-10.255.255.255', '127.0.0.0-127.255.255.255', '192.168.0.0-192.168.255.255', '172.16.0.0-172.31.255.255',
                  '169.254.0.0-169.254.255.255', '100.64.0.0-100.127.255.255', '::1', 'fc00::-fdff:ffff:ffff:ffff:ffff:ffff:ffff:ffff'):
            self.assertIn(r, denied)
        for own in ('85.240.10.10', '192.168.1.5', '2001:db8::5'):
            self.assertIn(own, denied)                                   # o próprio servidor nunca é destino
        self.assertIn('external-ip=85.240.10.10/192.168.1.5', self.lines)  # atrás de um router

    def test_service_is_limited_and_isolated(self):
        for line in ('MemoryMax=256M', 'CPUQuota=60%', 'NoNewPrivileges=yes', 'ProtectSystem=strict', 'ProtectHome=yes', 'RuntimeDirectory=turnserver'):
            self.assertIn(line, turn.DROPIN_TEXT)

    def test_credentials_are_the_standard_hmac(self):
        c = turn.credentials('s3gredo', 'reuniao:7', ttl=600, now=1000)
        self.assertEqual(c['username'], '1600:reuniao:7')
        expected = base64.b64encode(hmac.new(b's3gredo', b'1600:reuniao:7', hashlib.sha1).digest()).decode()
        self.assertEqual(c['credential'], expected)

    def test_urls(self):
        self.assertEqual(turn.urls(CFG, []), 'turn:turn.exemplo.pt:3478?transport=udp')
        self.assertEqual(turn.urls({**CFG, 'host': ''}, ['192.168.1.5', '85.240.10.10']), 'turn:85.240.10.10:3478?transport=udp')
        self.assertEqual(turn.urls({**CFG, 'host': ''}, ['192.168.1.5']), '')


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = shared_session()
        cls.client, cls.headers = s['client'], {'x-csrf-token': s['csrf']}

    def test_status_never_shows_the_secret(self):
        r = self.client.get('/api/turn')
        self.assertEqual(r.status_code, 200)
        self.assertNotIn(turn.secret(create=True), r.text)

    def test_reveal_is_audited_and_not_cached(self):
        r = self.client.post('/api/turn/reveal', headers=self.headers)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers['cache-control'], 'no-store')
        self.assertEqual(r.json()['XDC_TURN_SECRET'], turn.secret())

    def test_bad_ranges_are_refused(self):
        base = {'host': '', 'port': 3478, 'user_quota': 12, 'total_quota': 120, 'max_bps': 2_000_000}
        r = self.client.post('/api/turn', json={**base, 'min_port': 49160, 'max_port': 49161}, headers=self.headers)
        self.assertEqual(r.status_code, 400)
        r = self.client.post('/api/turn', json={**base, 'port': 49170, 'min_port': 49160, 'max_port': 49199}, headers=self.headers)
        self.assertEqual(r.status_code, 400)
        r = self.client.post('/api/turn', json={**base, 'host': 'a b;rm', 'min_port': 49160, 'max_port': 49199}, headers=self.headers)
        self.assertEqual(r.status_code, 422)

    def test_writes_are_admin_only(self):
        from server import accounts
        self.assertTrue(any('/api/turn'.startswith(p) for p in accounts.ADMIN_ONLY))
        self.assertTrue(any('/api/visits/counters'.startswith(p) for p in accounts.ADMIN_ONLY))


if __name__ == '__main__':
    unittest.main()
