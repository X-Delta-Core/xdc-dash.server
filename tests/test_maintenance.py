"""0.9.1 · Janela de manutenção: alertas em silêncio durante um trabalho planeado."""
import time
import unittest
from unittest import mock

try:
    from test_panel import shared_session
except ImportError:
    from tests.test_panel import shared_session
from server import alerts, statusstrip, store


class MaintenanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = shared_session()
        cls.client, cls.headers = s['client'], {'x-csrf-token': s['csrf']}

    def tearDown(self):
        store.set_setting('alerts:maintenance', None)

    def test_nothing_is_sent_during_maintenance_and_it_ends_by_itself(self):
        r = self.client.post('/api/alerts/maintenance', json={'minutes': 30, 'reason': 'atualização'}, headers=self.headers)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(alerts.maintenance())
        with mock.patch.object(alerts, 'send_email') as email:
            out = alerts.dispatch('x', 'y', {'email': {'enabled': True}, 'telegram': {'enabled': False}, 'webhook': {'enabled': False}})
        email.assert_not_called()
        self.assertIn('maintenance', out)
        self.assertEqual(statusstrip.alerts_card()['value'], 'Em manutenção')
        self.assertFalse(alerts.maintenance(now=time.time() + 31 * 60))         # acaba sozinha
        self.assertIn('maintenance', self.client.get('/api/alerts').json())

    def test_end_now_and_limits(self):
        self.client.post('/api/alerts/maintenance', json={'minutes': 60}, headers=self.headers)
        self.assertEqual(self.client.delete('/api/alerts/maintenance', headers=self.headers).status_code, 200)
        self.assertIsNone(alerts.maintenance())
        self.assertEqual(self.client.post('/api/alerts/maintenance', json={'minutes': 1}, headers=self.headers).status_code, 422)


if __name__ == '__main__':
    unittest.main()
