"""0.9 · faixa «Estado do servidor» e menu novo (Backups e Monitorização com entrada própria)."""
import re
import unittest
from pathlib import Path
from unittest import mock

try:
    from test_panel import shared_session
except ImportError:
    from tests.test_panel import shared_session
from server import statusstrip, store

ROOT = Path(__file__).resolve().parent.parent


class StripTests(unittest.TestCase):
    def test_six_cards_and_a_failing_card_never_hides_the_others(self):
        s = statusstrip.strip()
        self.assertEqual([c['id'] for c in s['cards']], ['backups', 'sites', 'certs', 'updates', 'security', 'alerts'])
        self.assertTrue(all(c['tone'] in ('ok', 'warn', 'bad', 'mute') for c in s['cards']))
        with mock.patch.object(statusstrip, 'CARDS', (('sites', mock.Mock(side_effect=RuntimeError('x'))),) + statusstrip.CARDS[2:]):
            cards = statusstrip.strip()['cards']
        self.assertEqual(cards[0]['value'], 'Sem leitura')
        self.assertEqual(len(cards), 5)

    def test_alerts_card_asks_for_a_channel(self):
        store.set_setting('alerts:config', {'enabled': False})
        self.assertEqual(statusstrip.alerts_card()['tone'], 'warn')

    def test_endpoint(self):
        s = shared_session()
        r = s['client'].get('/api/overview/status')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn('attention', r.json())


class MenuTests(unittest.TestCase):
    def test_backups_and_monitoring_have_their_own_entry_and_old_links_still_work(self):
        app = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
        self.assertIn("['monitoring', 'Monitorização', 'activity']", app)
        self.assertIn("['backups', 'Backups', 'archive']", app)
        hub = (ROOT / 'web' / 'pages-hub.js').read_text(encoding='utf-8')
        for old in ('settings/backups', 'settings/alertas', 'settings/logs', 'settings/tarefas', 'server/uptime'):
            self.assertIn(f"'{old}'", hub)                           # endereços antigos (favoritos, alertas por email) redirecionam
        html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        self.assertLess(html.index('pages-hub.js'), html.index('/app.js'))

    def test_settings_no_longer_lists_the_moved_sections(self):
        js = (ROOT / 'web' / 'pages-system.js').read_text(encoding='utf-8')
        groups = re.search(r'const SETTINGS_GROUPS = (.+);', js)[1]
        for moved in ("'backups'", "'alertas'", "'logs'", "'tarefas'"):
            self.assertNotIn(moved, groups)


if __name__ == '__main__':
    unittest.main()
