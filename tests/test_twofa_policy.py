"""0.9 · 2FA obrigatório: por omissão nada muda; com a regra ligada, quem não tem 2FA só pode ativá-lo."""
import unittest

try:
    from test_panel import shared_session
except ImportError:
    from tests.test_panel import shared_session
from server import accounts, store


class PolicyTests(unittest.TestCase):
    def tearDown(self):
        store.set_setting('security:require_2fa', 'off')

    def test_default_changes_nothing(self):
        store.set_setting('security:require_2fa', 'off')
        self.assertFalse(accounts.must_set_up_2fa({'role': 'admin', 'totp_enabled': 0}))

    def test_admins_only_or_everyone(self):
        store.set_setting('security:require_2fa', 'admins')
        self.assertTrue(accounts.must_set_up_2fa({'role': 'admin', 'totp_enabled': 0}))
        self.assertTrue(accounts.must_set_up_2fa({'role': None, 'totp_enabled': 0}))          # contas antigas sem função = administrador
        self.assertFalse(accounts.must_set_up_2fa({'role': 'operator', 'totp_enabled': 0}))
        self.assertFalse(accounts.must_set_up_2fa({'role': 'admin', 'totp_enabled': 1}))
        store.set_setting('security:require_2fa', 'all')
        self.assertTrue(accounts.must_set_up_2fa({'role': 'viewer', 'totp_enabled': 0}))
        store.set_setting('security:require_2fa', 'qualquer')
        self.assertEqual(accounts.twofa_policy(), 'off')

    def test_only_the_2fa_setup_stays_reachable(self):
        for path in ('/api/auth/me', '/api/auth/2fa/setup', '/api/auth/2fa/enable', '/api/auth/logout'):
            self.assertTrue(accounts.allowed_before_2fa(path), path)
        for path in ('/api/sites', '/api/console', '/api/users', '/api/auth/password'):
            self.assertFalse(accounts.allowed_before_2fa(path), path)

    def test_the_rule_blocks_the_api_until_2fa_is_on(self):
        s = shared_session()
        client, headers = s['client'], {'x-csrf-token': s['csrf']}
        self.assertEqual(client.get('/api/sites').status_code, 200)
        store.set_setting('security:require_2fa', 'admins')          # a conta de teste é administrador sem 2FA
        r = client.get('/api/sites')
        self.assertEqual(r.status_code, 403)
        self.assertTrue(r.json()['twofa_required'])
        self.assertEqual(client.get('/api/auth/me').status_code, 200)
        self.assertTrue(client.get('/api/auth/me').json()['must_set_up_2fa'])
        store.set_setting('security:require_2fa', 'off')
        # quem não tem 2FA não pode ligar a regra (ficava fora do painel)
        self.assertEqual(client.post('/api/security/2fa-policy', json={'policy': 'all'}, headers=headers).status_code, 409)
        self.assertEqual(client.get('/api/sites').status_code, 200)


if __name__ == '__main__':
    unittest.main()
