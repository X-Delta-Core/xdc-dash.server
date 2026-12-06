"""0.9 · alertas por webhook: genérico assinado, Discord, Slack, Teams, ntfy e Gotify."""
import hashlib
import hmac
import json
import unittest
from unittest import mock

try:                                  # primeiro: aponta XDC_DATA para uma pasta temporária antes de carregar o servidor
    import test_panel  # noqa: F401
except ImportError:
    import tests.test_panel  # noqa: F401
from server import alerts, vault


class WebhookRequestTests(unittest.TestCase):
    def setUp(self):
        self.brand = mock.patch.object(alerts, '_brand', return_value='Painel')
        self.brand.start()

    def tearDown(self):
        self.brand.stop()

    def test_generic_is_signed_with_the_shared_secret(self):
        url, headers, data = alerts.webhook_request('generic', 'https://x.test/h', 'Assunto', 'Corpo', 'danger', 'segredo')
        self.assertEqual(url, 'https://x.test/h')
        body = json.loads(data)
        self.assertEqual((body['subject'], body['level'], body['source']), ('Assunto', 'danger', 'Painel'))
        self.assertEqual(headers['X-XDC-Signature'], 'sha256=' + hmac.new(b'segredo', data, hashlib.sha256).hexdigest())
        self.assertNotIn('X-XDC-Signature', alerts.webhook_request('generic', 'https://x.test/h', 'a', 'b')[1])

    def test_each_service_gets_its_own_format(self):
        discord = json.loads(alerts.webhook_request('discord', 'https://d.test', 'A', 'x' * 5000)[2])
        self.assertLessEqual(len(discord['content']), 1990)
        self.assertEqual(discord['allowed_mentions'], {'parse': []})               # um alerta nunca faz @everyone
        self.assertIn('text', json.loads(alerts.webhook_request('slack', 'https://s.test', 'A', 'B')[2]))
        url, headers, data = alerts.webhook_request('ntfy', 'https://ntfy.sh/t', 'Título', 'Corpo', 'danger', 'tk')
        self.assertEqual((data, headers['Priority'], headers['Authorization']), (b'Corpo', '5', 'Bearer tk'))
        url, headers, _ = alerts.webhook_request('gotify', 'https://g.test/', 'A', 'B', secret='app')
        self.assertEqual((url, headers['X-Gotify-Key']), ('https://g.test/message', 'app'))

    def test_url_checks(self):
        for bad in ('ftp://x.test', 'https://user:pass@x.test/h', 'nada', ''):
            with self.assertRaises(ValueError):
                alerts.check_webhook_url(bad)
        self.assertEqual(alerts.check_webhook_url('https://x.test/h'), 'https://x.test/h')

    def test_url_and_secret_are_encrypted_at_rest(self):
        self.assertTrue(vault.is_secret('alerts:webhook_url'))
        self.assertTrue(vault.is_secret('alerts:webhook_secret'))

    def test_any_channel_counts_the_webhook(self):
        cfg = {c: {'enabled': False} for c in alerts.CHANNELS}
        self.assertFalse(alerts.any_channel(cfg))
        cfg['webhook']['enabled'] = True
        self.assertTrue(alerts.any_channel(cfg))


if __name__ == '__main__':
    unittest.main()
