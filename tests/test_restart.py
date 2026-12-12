"""0.9.3 · Reinício seguro: motivo, atividade, agenda, backup obrigatório e verificação."""
import time
import unittest
from unittest import mock

try:
    from test_panel import shared_session
except ImportError:
    from tests.test_panel import shared_session
from fastapi import HTTPException
from server import restart, store


def ts(*args):
    return time.mktime(args + (0, 0, -1)) if len(args) == 6 else time.mktime(args)


class ClassifyTests(unittest.TestCase):
    def test_packages_get_a_kind_and_reason(self):
        self.assertEqual(restart.classify('linux-image-6.8.0-45-generic')['kind'], 'kernel')
        self.assertEqual(restart.classify('libc6')['kind'], 'libc')
        self.assertEqual(restart.classify('systemd')['kind'], 'systemd')
        self.assertEqual(restart.classify('libssl3')['kind'], 'openssl')
        other = restart.classify('tzdata')
        self.assertEqual(other['kind'], 'other')
        self.assertTrue(other['reason'])

    def test_kernel_versions_compare_numerically(self):
        self.assertGreater(restart._version('6.8.0-100-generic'), restart._version('6.8.0-45-generic'))

    def test_requests_are_classified(self):
        self.assertIsNone(restart.classify_request('GET', '/login'))
        self.assertEqual(restart.classify_request('POST', '/login')[::2], ('login', True))
        self.assertEqual(restart.classify_request('POST', '/checkout/confirm')[::2], ('compra', True))
        self.assertEqual(restart.classify_request('POST', '/api/payments/intent')[::2], ('pagamento', True))
        self.assertEqual(restart.classify_request('PUT', '/api/profile')[::2], ('escrita', False))


class DecideTests(unittest.TestCase):
    cfg = {**restart.DEFAULT, 'mode': 'weekly', 'weekday': 2, 'at': '04:00'}
    quiet = {'critical': 0}
    busy = {'critical': 2}

    def test_no_reason_means_no_restart(self):
        verdict, _ = restart.decide(self.cfg, {'required': False, 'uptime_days': 3}, self.quiet, {})
        self.assertEqual(verdict, 'skip')

    def test_old_uptime_or_pending_flag_is_a_reason(self):
        self.assertEqual(restart.decide(self.cfg, {'required': True, 'uptime_days': 1}, self.quiet, {})[0], 'go')
        self.assertEqual(restart.decide(self.cfg, {'required': False, 'uptime_days': 40}, self.quiet, {})[0], 'go')

    def test_critical_actions_postpone_until_the_wait_limit(self):
        now = time.time()
        need = {'required': True, 'uptime_days': 1}
        self.assertEqual(restart.decide(self.cfg, need, self.busy, {'since': now - 60}, now)[0], 'wait')
        self.assertEqual(restart.decide(self.cfg, need, self.busy, {'since': now - 181 * 60}, now)[0], 'give_up')

    def test_slot_follows_mode_day_and_hour(self):
        wed_5am = time.mktime((2026, 12, 9, 5, 0, 0, 0, 0, -1))      # quarta-feira
        self.assertTrue(restart.slot_open(self.cfg, 0, wed_5am))
        self.assertFalse(restart.slot_open(self.cfg, wed_5am - 2 * 86400, wed_5am))        # já reiniciou há 2 dias
        self.assertFalse(restart.slot_open({**self.cfg, 'weekday': 3}, 0, wed_5am))
        self.assertFalse(restart.slot_open({**self.cfg, 'mode': 'off'}, 0, wed_5am))
        self.assertTrue(restart.slot_open({**self.cfg, 'mode': 'monthly', 'monthday': 9}, 0, wed_5am))
        self.assertTrue(restart.in_window(self.cfg, wed_5am))
        self.assertFalse(restart.in_window(self.cfg, wed_5am + 3 * 3600))


class FlowTests(unittest.TestCase):
    def test_failed_backup_blocks_the_reboot(self):
        with mock.patch.object(restart, 'full_backup', side_effect=RuntimeError('disco cheio')), \
                mock.patch.object(restart, '_alert') as alert, mock.patch.object(restart.system, 'run') as run:
            with self.assertRaises(RuntimeError):
                restart.perform(lambda m: None)
        alert.assert_called_once()
        run.assert_not_called()
        self.assertEqual(restart.state()['phase'], 'failed')

    def test_good_backup_drains_then_schedules_reboot(self):
        with mock.patch.object(restart, 'full_backup', return_value=True), mock.patch.object(restart, 'drain', return_value=0) as drain, \
                mock.patch.object(restart.shutil, 'which', return_value='/bin/systemd-run'), mock.patch.object(restart.system, 'run') as run:
            restart.perform(lambda m: None, drain_seconds=1)
        drain.assert_called_once()
        self.assertTrue(any('reboot' in c.args[0] for c in run.call_args_list))
        self.assertEqual(restart.state()['phase'], 'rebooting')
        self.assertTrue(restart.state()['verify'])

    def test_critical_actions_need_confirmation(self):
        busy = {'minutes': 5, 'visitors': 3, 'acting': 1, 'critical': 1, 'sites': []}
        with mock.patch.object(restart, 'activity', return_value=busy):
            with self.assertRaises(HTTPException) as ctx:
                restart.start('admin')
        self.assertEqual(ctx.exception.status_code, 409)

    def test_verify_report_is_saved_and_alerted(self):
        store.set_setting('restart:state', {'verify': {'time': time.time(), 'boot_uptime': 10 ** 9, 'attempts': 0}})
        report = {'ok': ['nginx'], 'failed': [], 'recovered': ['xdc-site-a'], 'time': time.time()}
        with mock.patch.object(restart.system, 'LINUX', True), mock.patch.object(restart, 'uptime_seconds', return_value=120), \
                mock.patch.object(restart, 'verify_boot', return_value=report), mock.patch.object(restart, '_alert') as alert:
            restart.tick()
        self.assertEqual(restart.state()['report']['recovered'], ['xdc-site-a'])
        self.assertIsNone(restart.state()['verify'])
        alert.assert_called_once()
        store.set_setting('restart:state', {})


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = shared_session()
        cls.client, cls.headers = s['client'], {'x-csrf-token': s['csrf']}

    def test_config_roundtrip_and_validation(self):
        r = self.client.post('/api/restart/config', json={'mode': 'weekly', 'weekday': 2, 'at': '03:30'}, headers=self.headers)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get('/api/restart').json()['config']['at'], '03:30')
        self.assertEqual(self.client.post('/api/restart/config', json={'mode': 'daily'}, headers=self.headers).status_code, 422)
        store.set_setting('restart:config', None)

    def test_ui_files_are_wired(self):
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        self.assertIn('pages-restart.js', (root / 'web' / 'index.html').read_text(encoding='utf-8'))
        self.assertIn('reinicio', (root / 'web' / 'pages-restart.js').read_text(encoding='utf-8'))
