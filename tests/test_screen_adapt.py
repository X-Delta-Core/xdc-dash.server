"""Adaptação a servidores que já existiam: serviços, discos e cópias próprias no ecrã, e o painel atrás de um Cloudflare Tunnel."""
import asyncio
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from test_panel import shared_session  # noqa: F401  (prepara a pasta de dados temporária)
except ImportError:
    from tests.test_panel import shared_session  # noqa: F401
from server import app as core, screen


class ScreenOptions(unittest.TestCase):
    def test_service_groups(self):
        groups = screen.service_groups('E-mail=postfix+dovecot.service, Túnel=cloudflared ,redis-server,, mau=rm -rf /')
        self.assertEqual(groups, [('E-mail', ['postfix', 'dovecot']), ('Túnel', ['cloudflared']), ('redis-server', ['redis-server'])])
        self.assertEqual(screen.service_groups(''), [])

    def test_disk_labels(self):
        self.assertEqual(screen.disk_labels('/srv/nas/=NAS, /mnt/x=Externo, nada=1'), {'/srv/nas': 'NAS', '/mnt/x': 'Externo'})

    def test_external_backups(self):
        self.assertIsNone(screen.external_backups(''))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'b.json'
            self.assertEqual(screen.external_backups(str(path)), [])          # configurado mas ainda sem ficheiro
            path.write_text(json.dumps({'destinations': [{'name': 'Local', 'ok': True, 'last': 1700000000},
                                                         {'name': 'Pendrive', 'ok': False, 'present': False}, {'ok': True}]}))
            rows = screen.external_backups(str(path))
        self.assertEqual([r['name'] for r in rows], ['Local', 'Pendrive'])
        self.assertTrue(rows[0]['ok'])
        self.assertFalse(rows[1]['present'])

    def test_services_use_configured_groups(self):
        states = {'xdc-panel': 'active', 'postfix': 'active', 'dovecot': 'failed', 'cloudflared': 'active'}
        with patch.dict(os.environ, {'XDC_SCREEN_SERVICES': 'E-mail=postfix+dovecot,Túnel=cloudflared'}), \
                patch.object(screen, 'unit_states', lambda units: {u: states.get(u, 'unknown') for u in units}), \
                patch('server.system.services', lambda: [{'name': 'velho.service', 'active': 'failed'}, {'name': 'nginx.service', 'active': 'active'}]), \
                patch('shutil.which', lambda name: None):
            got = {s['name']: s['up'] for s in screen.Collector()._services()['services']}
        self.assertEqual(got, {'E-mail': False, 'Túnel': True, 'xdc-panel': True, 'velho': False})


    def test_sites_limit_counts_distinct_domains(self):
        found = [{'domain': f's{i}.exemplo.pt', 'managed': False} for i in range(5) for _ in range(2)]   # cada domínio vem de dois proxies
        checked = []

        def check(m):
            checked.append(m['target'])
            return True, 10, 'HTTP 200'
        with patch.dict(os.environ, {'XDC_SCREEN_MAX_SITES': '4'}), patch('server.ops.monitors', lambda: []), patch('server.ops._state', lambda: {}), \
                patch('server.ops.check_monitor', check), patch('server.store.sites', lambda: []), \
                patch('server.discovery.snapshot', lambda: {'domains': found}):
            sites = screen.Collector()._sites()['sites']
        self.assertEqual([s['name'] for s in sites], ['s0.exemplo.pt', 's1.exemplo.pt', 's2.exemplo.pt', 's3.exemplo.pt'])
        self.assertEqual(len(checked), 4)


class TrustedProxy(unittest.TestCase):
    def run_scope(self, client, headers, env):
        seen = {}

        async def inner(scope, receive, send):
            seen['client'] = scope['client']
        with patch.dict(os.environ, env):
            asyncio.run(core.TrustedProxy(inner)({'type': 'http', 'client': client, 'headers': headers}, None, None))
        return seen['client'][0]

    def test_uses_cloudflare_header_only_from_loopback(self):
        header = [(b'cf-connecting-ip', b'203.0.113.7')]
        self.assertEqual(self.run_scope(('127.0.0.1', 5000), header, {'XDC_TRUSTED_PROXY': 'cloudflare'}), '203.0.113.7')
        self.assertEqual(self.run_scope(('192.168.1.20', 5000), header, {'XDC_TRUSTED_PROXY': 'cloudflare'}), '192.168.1.20')
        self.assertEqual(self.run_scope(('127.0.0.1', 5000), header, {'XDC_TRUSTED_PROXY': ''}), '127.0.0.1')
        self.assertEqual(self.run_scope(('127.0.0.1', 5000), [(b'cf-connecting-ip', b'nao-e-ip')], {'XDC_TRUSTED_PROXY': 'cloudflare'}), '127.0.0.1')


class CloudflareAccess(unittest.TestCase):
    ENV = {'XDC_CF_ACCESS_TEAM': 'equipa', 'XDC_CF_ACCESS_AUD': 'aud-1', 'XDC_CF_ACCESS_USERS': 'ana@exemplo.pt=ana,*=admin'}

    @classmethod
    def setUpClass(cls):
        from cryptography.hazmat.primitives.asymmetric import rsa
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def token(self, key=None, **claims):
        import base64
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding
        enc = lambda raw: base64.urlsafe_b64encode(raw).rstrip(b'=').decode()
        body = {'iss': 'https://equipa.cloudflareaccess.com', 'aud': ['aud-1'], 'exp': time.time() + 300, 'email': 'Ana@Exemplo.pt', **claims}
        signing = enc(json.dumps({'alg': 'RS256', 'kid': 'k1'}).encode()) + '.' + enc(json.dumps(body).encode())
        return signing + '.' + enc((key or self.key).sign(signing.encode(), padding.PKCS1v15(), hashes.SHA256()))

    def user(self, token):
        from server import cfaccess
        with patch.dict(os.environ, self.ENV), patch.object(cfaccess, '_fetch_keys', lambda cfg, force=False: {'k1': self.key.public_key()}):
            return cfaccess.username_for({'cf-access-jwt-assertion': token})

    def test_valid_token_maps_email_to_user(self):
        self.assertEqual(self.user(self.token()), ('ana', 'ana@exemplo.pt'))
        self.assertEqual(self.user(self.token(email='outro@exemplo.pt')), ('admin', 'outro@exemplo.pt'))

    def test_rejects_bad_tokens(self):
        for bad in (self.token(key=self.other), self.token(iss='https://outra.cloudflareaccess.com'), self.token(aud=['aud-2']),
                    self.token(exp=time.time() - 600), self.token(email=''), 'nao.e.jwt', ''):
            self.assertEqual(self.user(bad), (None, None), bad[:40])

    def test_off_without_configuration(self):
        from server import cfaccess
        with patch.dict(os.environ, {'XDC_CF_ACCESS_TEAM': '', 'XDC_CF_ACCESS_AUD': '', 'XDC_CF_ACCESS_USERS': ''}):
            self.assertEqual(cfaccess.username_for({'cf-access-jwt-assertion': self.token()}), (None, None))


class SensorsAndTraffic(unittest.TestCase):
    def test_sensor_rows_names_dedupes_and_orders(self):
        t = {'sensors': [
            {'group': 'Outros sensores', 'label': 'TA0P', 'current': 51.5, 'level': 'ok', 'source': 'applesmc'},
            {'group': 'Outros sensores', 'label': 'TC0G', 'current': 99.0, 'level': 'critical', 'source': 'applesmc'},   # código sem nome: fora
            {'group': 'Processador', 'label': 'Core 1', 'current': 60.0, 'level': 'warm', 'source': 'coretemp'},
            {'group': 'Processador', 'label': 'Package id 0', 'current': 61.0, 'level': 'warm', 'source': 'coretemp'},
            {'group': 'Discos', 'label': '/dev/sda', 'current': 35.0, 'level': 'ok', 'source': 'smartctl'},
            {'group': 'Outros sensores', 'label': 'TM0S', 'current': 53.2, 'level': 'ok', 'source': 'applesmc'}]}
        self.assertEqual([r['name'] for r in screen.sensor_rows(t)], ['CPU (pacote)', 'Núcleo 1', 'Memória (módulo)', 'Ar de entrada', 'Disco sda'])

    def test_fan_rows_from_sysfs(self):
        with tempfile.TemporaryDirectory() as folder:
            mon = Path(folder) / 'hwmon3'
            mon.mkdir()
            for name, value in (('fan1_input', '1794'), ('fan1_label', 'Exhaust  '), ('fan1_min', '1800'), ('fan1_max', '5500')):
                (mon / name).write_text(value + '\n')
            self.assertEqual(screen.fan_rows(folder), [{'name': 'Ventoinha (exaustão)', 'rpm': 1794, 'min': 1800, 'max': 5500}])
            self.assertEqual(screen.fan_rows(folder + '/nada', [{'label': 'cpu', 'rpm': 900}]), [{'name': 'Ventoinha do CPU', 'rpm': 900, 'min': None, 'max': None}])

    def test_traffic_file(self):
        self.assertIsNone(screen.traffic(''))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 's.json'
            self.assertEqual(screen.traffic(str(path)), {})
            path.write_text(json.dumps({'totals': {'visitors': 24, 'pages': 1322, 'requests': '61342'}, 'series': [{'ts': 1, 'pages': 2, 'requests': 3}] * 60,
                                        'top_sites': [{'host': 'techlab.pt', 'pages': 286, 'visitors': 20}, {'pages': 1}], 'security_events': {'firewall': 16, 'bans': 0},
                                        'security': {'banned_now': 1}, 'mail_queue': 0, 'nas': {'mounted': True, 'percent': 0.1}, 'disk_health': {'passed': True, 'pending': 8}}))
            got = screen.traffic(str(path))
        self.assertEqual(got['totals'], {'visitors': 24, 'pages': 1322, 'requests': None})
        self.assertEqual(len(got['series']), 48)
        self.assertEqual([s['host'] for s in got['top_sites']], ['techlab.pt'])
        self.assertEqual((got['events']['firewall'], got['banned_now'], got['mail_queue'], got['disk_health']['pending']), (16, 1, 0, 8))
        self.assertTrue(got['nas']['mounted'])

class ThirdPageIsOptional(unittest.TestCase):
    def test_default_screen_has_two_pages_and_page_three_needs_the_traffic_file(self):
        self.assertEqual(screen.DEFAULT_CONFIG['views'], ['main', 'details'])
        self.assertEqual(screen.clean_config({'views': ['main', 'details', 'traffic']})['views'], ['main', 'details', 'traffic'])    # pode ser escolhida
        class Fake:
            def view(self):
                return {'lang': 'pt', 'hostname': 'x', 'metric': {'cpu': 1.0}, 'traffic': None}, {'cpu': [1], 'mem': [], 'rx': [], 'tx': []}
        with patch.object(screen, 'screen_config', lambda: {**screen.DEFAULT_CONFIG, 'views': ['main', 'details', 'traffic']}), patch.object(screen, 'current_brand', lambda: {}):
            self.assertEqual(screen.kiosk_payload(Fake())['config']['views'], ['main', 'details'])          # sem XDC_SCREEN_TRAFFIC a página 3 não existe, mesmo escolhida

    def test_settings_hide_page_three_without_the_traffic_file_and_brand_text_cannot_loop(self):
        root = Path(__file__).resolve().parent.parent
        js = (root / 'web' / 'pages-system.js').read_text(encoding='utf-8')
        self.assertIn('s.traffic_configured ?', js)
        self.assertIn("f['view_' + v]?.checked", js)
        self.assertIn("!/XDC/i.test(name)", js)     # um nome com «XDC» (ex.: «XDC SERVER») fazia o observador repetir a troca sem parar e travava a página


if __name__ == '__main__':    unittest.main()
