"""Qualidade da internet: latência, velocidade, ligação, nota e capacidade; e o ecrã do monitor que a mostra."""
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from test_panel import shared_session  # unittest discover -s tests
except ImportError:
    from tests.test_panel import shared_session
from server import netquality, screen, store

ROOT = Path(__file__).resolve().parent.parent


class MeasureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = shared_session()      # arranca a aplicação (cria a base de dados)

    def setUp(self):
        store.set_setting(netquality.KEY, {})
        netquality._test.update(running=False, error=None)

    def test_latency_stats_count_loss_and_jitter(self):
        values = iter([10.0, 14.0, None, 12.0, 10.0, 12.0, None, 11.0])
        with patch.object(netquality, 'tcp_ping', lambda *a, **k: next(values)), patch.object(netquality.time, 'sleep', lambda s: None):
            found = netquality.probe(8)
        self.assertEqual((found['sent'], found['ok'], found['loss']), (8, 6, 25.0))
        self.assertEqual((found['min'], found['max']), (10.0, 14.0))
        self.assertGreater(found['jitter'], 0)

    def test_everything_down_means_offline(self):
        with patch.object(netquality, 'tcp_ping', lambda *a, **k: None), patch.object(netquality.time, 'sleep', lambda s: None):
            found = netquality.probe(6)
        self.assertEqual((found['ok'], found['loss'], found['avg']), (0, 100.0, None))
        self.assertEqual(netquality.grade(found, None)['level'], 'offline')

    def test_grade_weighs_latency_loss_and_upload(self):
        good = {'ok': 8, 'avg': 14, 'jitter': 2, 'loss': 0}
        self.assertEqual(netquality.grade(good, {'down': 300, 'up': 100})['level'], 'excellent')
        slow_up = netquality.grade(good, {'down': 300, 'up': 3})
        self.assertIn(slow_up['level'], ('good', 'fair'))
        self.assertTrue(any('Envio muito lento' in r for r in slow_up['reasons']))      # o envio é o que os visitantes recebem
        bad = netquality.grade({'ok': 5, 'avg': 220, 'jitter': 60, 'loss': 12}, {'down': 5, 'up': 2})
        self.assertEqual(bad['level'], 'poor')
        wifi = netquality.grade(good, {'down': 300, 'up': 100}, {'kind': 'wifi', 'quality': 'poor'})
        self.assertLess(wifi['score'], 100)

    def test_capacity_is_visitors_per_minute_from_the_upload_line(self):
        cap = netquality.capacity({'up': 80})
        self.assertEqual(cap['page_kb'], 1024)
        self.assertAlmostEqual(cap['pages_per_s'], 80 * 1e6 / 8 * 0.8 / (1024 * 1024), delta=0.1)
        self.assertAlmostEqual(cap['visitors_per_min'], cap['pages_per_s'] * 60, delta=6)
        self.assertIsNone(netquality.capacity(None))

    def test_speed_test_is_stored_with_history_and_only_one_runs_at_a_time(self):
        with patch.object(netquality, 'measure_download', lambda: {'mbps': 94.31, 'ttfb': 120.4}), patch.object(netquality, 'measure_upload', lambda: {'mbps': 31.84}):
            first = netquality.run_speed_test()
            netquality.run_speed_test()
        self.assertEqual((first['speed']['down'], first['speed']['up'], first['speed']['ttfb']), (94.3, 31.8, 120))
        self.assertEqual(len(netquality.state()['speeds']), 2)
        netquality._test['running'] = True
        self.assertIsNone(netquality.run_speed_test())            # já há um a correr
        self.assertFalse(netquality.start_speed_test())

    def test_failed_speed_test_reports_the_reason_and_frees_the_slot(self):
        def boom():
            raise RuntimeError('Sem resposta do servidor de testes')
        with patch.object(netquality, 'measure_download', boom):
            self.assertIsNone(netquality.run_speed_test())
        self.assertIn('Sem resposta', netquality._test['error'])
        self.assertFalse(netquality._test['running'])

    def test_tick_measures_latency_every_time_and_speed_only_when_due(self):
        calls = []
        with patch.object(netquality, 'record_latency', lambda: calls.append('lat')), patch.object(netquality, 'start_speed_test', lambda: calls.append('speed') or True):
            netquality.tick()                                        # nunca mediu a velocidade
            store.set_setting(netquality.KEY, {'speed': {'at': int(time.time())}})
            netquality.tick()                                        # acabou de medir
            store.set_setting(netquality.KEY, {'speed': {'at': int(time.time()) - 7 * 3600}})
            netquality.tick()                                        # passaram mais de 6 horas
            store.set_setting(netquality.KEY, {'speed': {'at': 0}, 'auto': {'enabled': False, 'hours': 6}})
            netquality.tick()                                        # automático desligado
        self.assertEqual(calls, ['lat', 'speed', 'lat', 'lat', 'speed', 'lat'])
        with patch.dict('os.environ', {'XDC_NO_PUBLIC_LOOKUP': '1'}), patch.object(netquality, 'record_latency', lambda: calls.append('x')):
            netquality.tick()
        self.assertNotIn('x', calls)                                 # a opção que desliga as perguntas à internet também desliga as medições

    def test_wifi_and_default_interface_are_read_from_the_system(self):
        route = 'Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\nwlp3s0\t00000000\t0101A8C0\t0003\t0\t0\t600\neth0\t00000000\t0101A8C0\t0003\t0\t0\t100\n'
        with patch.object(Path, 'read_text', lambda self, *a, **k: route if str(self).endswith('route') else ''):
            self.assertEqual(netquality.default_interface(), 'eth0')                # a rota de menor métrica
        iw = type('R', (), {'stdout': 'Connected to aa:bb\n\tsignal: -52 dBm\n\trx bitrate: 433.3 MBit/s\n\ttx bitrate: 866.7 MBit/s\n'})()
        with patch.object(netquality.shutil, 'which', lambda n: '/usr/sbin/iw'), patch.object(netquality.subprocess, 'run', lambda *a, **k: iw):
            self.assertEqual(netquality.wifi_info('wlp3s0'), {'signal': -52, 'rx_rate': 433.3, 'tx_rate': 866.7})
        with patch.object(netquality, 'default_interface', lambda: 'wlp3s0'), patch.object(netquality.os.path, 'isdir', lambda p: True), \
                patch.object(netquality, 'wifi_info', lambda i: {'signal': -80, 'tx_rate': 150.0}):
            info = netquality.link_info()
        self.assertEqual((info['kind'], info['quality'], info['speed']), ('wifi', 'poor', 150.0))

    def test_api_reports_everything_and_the_auto_setting_is_admin_only_data(self):
        s = self.session
        c, h = s['client'], {'x-csrf-token': s['csrf']}
        store.set_setting(netquality.KEY, {'latency': {'avg': 14.0, 'ok': 8, 'jitter': 1, 'loss': 0}, 'lat': [{'t': 1, 'ms': 14.0, 'loss': 0}], 'speed': {'down': 90, 'up': 30, 'at': 1}})
        body = c.get('/api/netquality').json()
        self.assertEqual((body['grade']['level'], body['capacity']['up'], body['lat_history']), ('excellent', 30, [14.0]))
        self.assertIn('link', body)
        with patch.object(netquality, 'start_speed_test', lambda: True):
            self.assertEqual(c.post('/api/netquality/test', headers=h).json(), {'running': True})
        with patch.object(netquality, 'start_speed_test', lambda: False):
            self.assertEqual(c.post('/api/netquality/test', headers=h).status_code, 409)
        self.assertEqual(c.post('/api/netquality/auto', json={'enabled': False, 'hours': 12}, headers=h).json(), {'enabled': False, 'hours': 12})
        self.assertEqual(c.post('/api/netquality/auto', json={'enabled': True, 'hours': 99}, headers=h).status_code, 422)


class KioskInternetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shared_session()

    def test_the_monitor_gets_the_measured_quality_from_the_database(self):
        store.set_setting(netquality.KEY, {'latency': {'avg': 20.0, 'ok': 8, 'jitter': 3, 'loss': 0}, 'lat': [{'t': 1, 'ms': 20.0, 'loss': 0}] * 5,
                                           'speed': {'down': 100, 'up': 40, 'at': 1}, 'speeds': [{'t': 1, 'down': 100, 'up': 40}] * 3})
        with patch.object(netquality, 'link_info', lambda: {'iface': 'wlp3s0', 'kind': 'wifi', 'speed': 433, 'signal': -52, 'quality': 'excellent', 'ssid': 'x'}):
            part = screen.Collector()._internet()['netq']
        self.assertEqual((part['grade']['level'], part['speed']['up'], len(part['lat_history']), len(part['speed_history'])), ('excellent', 40, 5, 3))
        self.assertNotIn('ssid', part['link'])                       # o ecrã nunca mostra o nome da rede
        self.assertIn(('_internet', 30), screen.Collector.PARTS)

    def test_every_element_the_page_script_uses_exists_in_the_html(self):
        html = (ROOT / 'web' / 'screen' / 'index.html').read_text(encoding='utf-8')
        js = (ROOT / 'web' / 'screen' / 'screen.js').read_text(encoding='utf-8')
        ids = set(re.findall(r'\$\(\s*[\'"]([\w-]+)[\'"]\s*\)', js)) | set(re.findall(r'chart\(\s*\'([\w-]+)\',\s*\'([\w-]+)\'', js) and sum(map(list, re.findall(r'chart\(\s*\'([\w-]+)\',\s*\'([\w-]+)\'', js)), []))
        missing = sorted(i for i in ids if f'id="{i}"' not in html)
        self.assertEqual(missing, [])
        for needed in ('k-inet', 'inet', 'inet-grade', 'h-chart', 'n-chart', 'l-chart', 'speeds', 'hw'):
            self.assertIn(f'id="{needed}"', html)

    def test_page_translations_cover_every_language_for_the_new_texts(self):
        js = (ROOT / 'web' / 'screen' / 'screen.js').read_text(encoding='utf-8')
        for key in ('inet', 'link_t', 'g_excellent', 'g_poor', 'dl', 'ul', 'latency', 'loss', 'capacity', 'visitors_min', 'speed_t', 'hw_t'):
            row = re.search(rf"\b{key}: \[((?:'[^']*'|\"[^\"]*\")(?:, (?:'[^']*'|\"[^\"]*\")){{4}})\]", js)
            self.assertIsNotNone(row, key)                            # en, pt, es, fr, de


if __name__ == '__main__':
    unittest.main()
