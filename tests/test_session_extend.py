"""0.9.1 · Aviso antes de a sessão expirar e «Continuar sessão» com limite."""
import hashlib
import time
import unittest

try:
    from test_panel import shared_session
except ImportError:
    from tests.test_panel import shared_session
from server import store


class SessionExtendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = shared_session()
        cls.client, cls.headers = s['client'], {'x-csrf-token': s['csrf']}

    def token(self):
        return hashlib.sha256(self.client.cookies.get('xdc_session').encode()).hexdigest()

    def test_extend_has_a_hard_limit(self):
        info = self.client.get('/api/auth/session').json()
        self.assertIn('expires', info)
        tok = self.token()
        # sessão quase a expirar: pode prolongar
        store.execute('UPDATE sessions SET expires=? WHERE token=?', (time.time() + 120, tok))
        r = self.client.post('/api/auth/session/extend', headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertGreater(r.json()['expires'], time.time() + 3600)
        # login muito antigo: já passou o limite (3× o tempo da sessão, máx. 72 h) e não prolonga mais
        created = store.query('SELECT created FROM sessions WHERE token=?', (tok,))[0]['created']
        store.execute('UPDATE sessions SET created=?, expires=? WHERE token=?', (time.time() - 80 * 3600, time.time() + 120, tok))
        self.assertFalse(self.client.get('/api/auth/session').json()['can_extend'])
        self.assertEqual(self.client.post('/api/auth/session/extend', headers=self.headers).status_code, 409)
        store.execute('UPDATE sessions SET created=?, expires=? WHERE token=?', (created, time.time() + 8 * 3600, tok))


if __name__ == '__main__':
    unittest.main()
