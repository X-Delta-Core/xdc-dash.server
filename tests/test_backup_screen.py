"""Testes das cópias de segurança para vários destinos e do ecrã de estado do monitor."""
import base64
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

try:
    from test_panel import shared_session  # noqa: F401  (prepara a pasta de dados temporária)
except ImportError:
    from tests.test_panel import shared_session  # noqa: F401
from server import backupconnect, backupsets, compat, hardware, screen, store, system

SETTINGS = ('backup:plan', 'backup:destinations', 'backup:state', 'backup:key')


class Clean(unittest.TestCase):
    def setUp(self):
        store.init()
        for key in SETTINGS:
            store.set_setting(key, None)

    tearDown = setUp


class ScheduleTests(Clean):
    def at(self, *parts):
        return time.mktime((*parts, 0, 0, -1))

    def test_daily_slot_is_the_last_hour_that_passed(self):
        plan = {**backupsets.DEFAULT, 'enabled': True, 'at': '03:00'}
        previous, following = backupsets.slots(plan, self.at(2026, 3, 10, 12, 0, 0))
        self.assertEqual(time.localtime(previous)[2:5], (10, 3, 0))
        self.assertEqual(time.localtime(following)[2:5], (11, 3, 0))

    def test_weekly_slot_uses_the_chosen_weekday(self):
        plan = {**backupsets.DEFAULT, 'every': 'weekly', 'weekday': 0, 'at': '01:30'}
        previous, _ = backupsets.slots(plan, self.at(2026, 3, 12, 12, 0, 0))
        self.assertEqual(time.localtime(previous).tm_wday, 0)

    def test_due_waits_for_the_first_slot_after_activation(self):
        plan = {**backupsets.DEFAULT, 'enabled': True, 'every': 'hourly'}
        now = self.at(2026, 3, 10, 12, 30, 0)
        self.assertFalse(backupsets.due(plan, {'armed': now - 60}, now))
        self.assertTrue(backupsets.due(plan, {'armed': now - 3600}, now))
        self.assertFalse(backupsets.due({**plan, 'enabled': False}, {}, now))

    def test_status_reports_overdue_and_failure(self):
        store.set_setting('backup:plan', {'enabled': True})
        store.set_setting('backup:state', {'ok': False, 'last_ok': time.time() - 5 * 86400})
        status = backupsets.status()
        self.assertTrue(status['failed'] and status['overdue'] and status['next'])


class DestinationTests(Clean):
    def test_service_cannot_back_up_hidden_folders(self):
        self.assertTrue(backupsets.hidden_from_service('/home/ana/fotos'))
        self.assertTrue(backupsets.hidden_from_service('/root'))
        self.assertFalse(backupsets.hidden_from_service('/srv/homepage'))
        with self.assertRaises(HTTPException):
            backupsets.plan_save(backupsets.PlanIn(include=backupsets.IncludeIn(paths=['/home/ana'])))

    def test_cloud_token_must_be_complete(self):
        with self.assertRaises(HTTPException):
            backupsets.token('abc')
        section = backupsets.remote_settings('drive', {'token': 'Paste: {"access_token":"x","refresh_token":"y"} <---End'})
        self.assertEqual(section['type'], 'drive')
        self.assertIn('"access_token":"x"', section['token'])

    def test_custom_configuration_cannot_point_to_the_local_disk(self):
        with self.assertRaises(HTTPException):
            backupsets.remote_settings('custom', {'config': '[x]\ntype = local\n'})
        self.assertEqual(backupsets.remote_settings('custom', {'config': '[x]\ntype = mega\nuser = a\n'})['type'], 'mega')

    def test_fields_cannot_inject_configuration_lines(self):
        with self.assertRaises(HTTPException):
            backupsets.remote_settings('s3', {'access_key_id': 'a\ntype = local', 'secret_access_key': 'b'})


class RunTests(Clean):
    def test_each_destination_keeps_its_own_result_and_dumps_are_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            rows = [{'id': 'aaaaaaaa', 'name': 'Disco', 'kind': 'local', 'enabled': True, 'path': folder},
                    {'id': 'bbbbbbbb', 'name': 'Nuvem', 'kind': 'drive', 'enabled': True, 'folder': 'xdc'}]
            store.set_setting('backup:destinations', rows)
            store.set_setting('backup:plan', {'include': {'databases': False, 'panel': True, 'sites': False, 'web': False}})
            calls = []

            def fake(args, env=None, timeout=0, stdin=None):
                calls.append(args)
                if args[1] == 'backup' and env['RESTIC_REPOSITORY'].startswith('rclone:'):
                    return 1, '', 'sem rede'
                if args[1] == 'backup':
                    return 0, '{"message_type":"summary","snapshot_id":"0123456789ab","total_files_processed":3,"total_bytes_processed":10,"data_added":5}', ''
                return 0, '', ''

            log = []
            with patch.object(backupsets, 'execute', fake), patch.object(backupsets, 'tools', lambda: {'restic': True, 'rclone': True}):
                with self.assertRaises(RuntimeError):
                    backupsets.run(log.append)
            state = backupsets.state()
            self.assertTrue(state['destinations']['aaaaaaaa']['ok'])
            self.assertFalse(state['destinations']['bbbbbbbb']['ok'])
            self.assertFalse(state['ok'])
            self.assertFalse(backupsets.staging().exists())
            self.assertTrue(any(a[1] == 'forget' and '--prune' in a for a in calls))
            self.assertFalse(any(backupsets.key() in ' '.join(a) for a in calls))


class ConnectTests(Clean):
    def test_token_is_read_from_both_rclone_formats(self):
        plain = '{"access_token":"a","refresh_token":"b"}'
        blob = base64.urlsafe_b64encode(json.dumps({'token': plain}).encode()).decode().rstrip('=')
        self.assertEqual(backupconnect.parse_token(plain), plain)
        self.assertEqual(backupconnect.parse_token(blob), plain)
        self.assertIsNone(backupconnect.parse_token('nada'))

    def test_sign_in_returns_the_provider_page_and_finishes_with_the_pasted_address(self):
        class Fake:
            def __init__(self):
                self.go = threading.Event()
                self.stdout = self.lines()

            def lines(self):
                yield "NOTICE: go to the following link: http://127.0.0.1:53682/auth?state=abc\n"
                self.go.wait(10)
                yield 'Paste the following into your remote machine --->\n'
                yield '{"access_token":"secreto"}\n'
                yield '<---End paste\n'

            def poll(self):
                return None

            def wait(self, timeout=0):
                return 0

            def kill(self):
                self.go.set()

        fake, asked = Fake(), []

        def local(path):
            asked.append(path)
            if path.startswith('/auth'):
                return 307, 'https://accounts.google.com/o/oauth2/auth?x=1', ''
            fake.go.set()
            return 200, None, ''

        with patch.object(backupconnect, 'spawn', lambda args, env: fake), patch.object(backupconnect, 'local_request', local):
            session = backupconnect.start_oauth('drive', {})
            self.assertTrue(session['auth_url'].startswith('https://accounts.google.com/'))
            for bad in ('http://evil.example/?code=1', 'http://127.0.0.1:22/?code=1', 'https://127.0.0.1:53682/?code=1'):
                with self.assertRaises(HTTPException):
                    backupconnect.finish_oauth(session, bad)
            backupconnect.finish_oauth(session, 'http://127.0.0.1:53682/?state=abc&code=xyz')
            section = backupconnect.section_for(session['id'], 'drive')
        self.assertEqual(section['type'], 'drive')
        self.assertIn('secreto', section['token'])
        self.assertNotIn('secreto', json.dumps(backupconnect.public(session)))
        self.assertEqual(asked[-1], '/?state=abc&code=xyz')
        backupconnect.discard(session['id'])
        self.assertFalse(backupconnect.draft_file(session['id']).exists())

    def test_folder_names_cannot_escape_the_remote(self):
        for bad in ('../x', 'a/../b', 'outro:pasta', 'a\nb'):
            with self.assertRaises(HTTPException):
                backupconnect.clean_folder(bad)
        self.assertEqual(backupconnect.clean_folder('/copias/servidor/'), 'copias/servidor')

    def test_disks_are_classified_without_ever_offering_to_format(self):
        gb = 1024 ** 3
        tree = [{'name': 'nvme0n1', 'path': '/dev/nvme0n1', 'type': 'disk', 'size': 500 * gb, 'model': 'APPLE SSD', 'tran': 'nvme', 'children': [
                    {'name': 'nvme0n1p1', 'path': '/dev/nvme0n1p1', 'type': 'part', 'size': gb, 'fstype': 'vfat', 'mountpoint': '/boot/efi', 'uuid': 'AAAA-BBBB'},
                    {'name': 'nvme0n1p2', 'path': '/dev/nvme0n1p2', 'type': 'part', 'size': 499 * gb, 'fstype': 'ext4', 'mountpoint': '/', 'uuid': '1111-2222'}]},
                {'name': 'sda', 'path': '/dev/sda', 'type': 'disk', 'size': 2000 * gb, 'tran': 'usb', 'children': [
                    {'name': 'sda1', 'path': '/dev/sda1', 'type': 'part', 'size': 1000 * gb, 'fstype': 'ext4', 'uuid': '3333-4444', 'label': 'Backup'},
                    {'name': 'sda2', 'path': '/dev/sda2', 'type': 'part', 'size': 900 * gb, 'fstype': 'apfs', 'uuid': '5555-6666'}]},
                {'name': 'loop0', 'type': 'loop', 'size': gb, 'fstype': 'squashfs'}]
        rows = {r['device']: r for r in backupconnect.classify(tree)}
        self.assertEqual(set(rows), {'/dev/nvme0n1p2', '/dev/sda1', '/dev/sda2'})
        self.assertTrue(rows['/dev/nvme0n1p2']['system'])
        self.assertEqual((rows['/dev/sda1']['state'], rows['/dev/sda1']['transport'], rows['/dev/sda1']['system']), ('mountable', 'usb', False))
        self.assertEqual(rows['/dev/sda2']['state'], 'unusable')
        self.assertIn('APFS', rows['/dev/sda2']['note'])

    def test_mounting_writes_a_unit_that_survives_a_restart(self):
        calls = []
        row = {'uuid': '3333-4444', 'label': 'Meu Backup', 'device': '/dev/sda1', 'state': 'mountable', 'note': ''}
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(backupconnect, 'UNITS', Path(folder)), patch.object(backupconnect, 'MOUNTS', Path(folder)), \
                    patch.object(backupconnect, 'block_devices', lambda: [row]), patch.object(system, 'require_linux', lambda: None), \
                    patch.object(system, 'run', lambda args, **k: calls.append(args) or ''):
                result = backupconnect.mount_disk('3333-4444')
                unit = Path(folder) / 'mnt-xdc_meu_backup.mount'
                text = unit.read_text(encoding='utf-8')
        self.assertTrue(result['mount'].endswith('xdc_meu_backup'))
        self.assertIn('What=/dev/disk/by-uuid/3333-4444', text)
        self.assertIn('nofail', text)
        self.assertIn(['systemctl', 'enable', '--now', unit.name], calls)


class AdaptTests(unittest.TestCase):
    def facts(self, **extra):
        return {'linux': True, 'os': 'Ubuntu', 'arch': 'x86_64', 'kernel': '6.8.0-generic', 'vendor': 'Apple Inc.', 'product': 'Macmini8,1', 'package_manager': 'apt-get',
                'systemd': True, 'docker': True, 'proxies': ['Nginx Proxy Manager'], 'firewall': 'ufw', 'firewall_active': True, 'restic': True, 'rclone': True,
                'sensors': 6, 'fans': 0, 'monitor': 1920, 'screen': True, 'sleep_masked': False, **extra}

    def test_mac_mini_is_recognised_with_what_needs_attention(self):
        rows = {r['id']: r for r in compat.report(self.facts())}
        self.assertEqual(rows['apple']['title'], 'Mac mini (2018)')
        self.assertEqual((rows['apple-fans']['tone'], rows['sleep']['tone'], rows['screen']['tone']), ('warn', 'warn', 'ok'))
        ready = {r['id']: r for r in compat.report(self.facts(kernel='6.8.0-t2-jammy', fans=1, sleep_masked=True))}
        self.assertEqual(ready['apple']['tone'], 'ok')
        self.assertFalse([r for r in ready.values() if r['tone'] in ('warn', 'bad')])

    def test_virtual_machine_has_no_hardware_warnings(self):
        rows = {r['id']: r for r in compat.report(self.facts(vendor='QEMU', virtualization='kvm', sensors=0, monitor=0, screen=False))}
        self.assertNotIn('apple', rows)
        self.assertNotIn('sensors', rows)
        self.assertEqual((rows['virtual']['tone'], rows['screen']['tone']), ('info', 'info'))

    def test_installer_never_blocks_sleep_on_a_laptop(self):
        facts = {'ram': 4 << 30, 'swap': 1, 'linux': True, 'systemd': True, 'sleep_masked': False, 'ntp': True, 'journald_limited': True, 'fstrim': True}
        for battery, expected in ((False, ['nosleep']), (True, [])):
            with patch.object(hardware, 'collect_facts', lambda: {**facts, 'battery': battery}), patch.object(hardware, 'build_plan', lambda facts=None, real=hardware.build_plan: real(lambda k: '', facts)), patch.object(hardware, 'apply_ids', lambda *a: None):
                self.assertEqual(hardware.apply_safe(lambda m: None), expected, battery)

    def test_services_reach_the_monitor_screen(self):
        rows = [{'name': 'nginx', 'active': 'active'}, {'name': 'outro', 'active': 'failed'}, {'name': 'irrelevante', 'active': 'active'}]
        with patch.object(system, 'services', lambda: rows), patch.object(screen.shutil, 'which', lambda n: None):
            found = screen.Collector()._services()['services']
        self.assertEqual([(s['name'], s['up']) for s in found], [('outro', False), ('nginx', True)])


class ScreenTests(unittest.TestCase):
    def data(self, **extra):
        metric = {'cpu': 42.0, 'cores': 4, 'uptime': 90000, 'load': [0.5, 0.4, 0.3], 'memory': {'percent': 91.0, 'used': 2 ** 30, 'total': 2 ** 31},
                  'disk': {'percent': 50.0, 'free': 2 ** 33}, 'swap': {'percent': 0.0, 'total': 0}, 'network': {'rx': 2048, 'tx': 100}}
        return {'lang': 'en', 'hostname': 'srv', 'metric': metric, 'time': time.time(),
                'sites': [{'name': 'shop\033[2J', 'up': False, 'detail': 'timeout'}], 'services': [{'name': 'nginx', 'up': True}],
                'backup': {'enabled': False}, 'alerts': [{'level': 'danger', 'title': 'Disk almost full'}], 'access': 'http://10.0.0.2:8095', **extra}

    def test_every_size_is_filled_exactly(self):
        history = {k: [1.0, 50.0, 100.0] for k in ('cpu', 'mem', 'rx', 'tx')}
        for cols, rows in ((60, 20), (80, 25), (128, 48), (240, 67)):
            lines = screen.render(self.data(), history, cols, rows)
            self.assertEqual(len(lines), rows)
            self.assertEqual({screen.visible(line) for line in lines}, {cols})
            text = '\n'.join(lines)
            for needle in ('DOWN', 'nginx', 'Auto backups are OFF', 'Disk almost full', '10.0.0.2'):
                self.assertIn(needle, text)
            self.assertNotIn('\033[2J', text)  # nomes vindos de fora não controlam o terminal

    def test_health_disks_and_processes_appear_without_system_hints(self):
        history = {k: [1.0, 50.0] for k in ('cpu', 'mem', 'rx', 'tx')}
        data = self.data(health={'temp': 61.0, 'fan': 1800, 'updates': 3, 'security': 1, 'reboot': True, 'firewall': False},
                         disks=[{'mount': '/', 'percent': 40.0, 'free': 2 ** 38}], processes=[{'name': 'dockerd', 'cpu': 2.0, 'memory': 2 ** 28}])
        text = '\n'.join(screen.render(data, history, 160, 45))
        for needle in ('61°C', '1800 rpm', '3 updates', 'Restart pending', 'Firewall off', 'DISKS', 'dockerd'):
            self.assertIn(needle, text)
        self.assertNotIn('Alt+F2', text)

    def test_finds_the_connected_monitor(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, state, mode in (('card0-DP-1', 'disconnected', ''), ('card0-HDMI-A-1', 'connected', '3840x2160\n')):
                (Path(folder) / name).mkdir()
                (Path(folder) / name / 'status').write_text(state + '\n')
                (Path(folder) / name / 'modes').write_text(mode)
            self.assertEqual(screen.monitor_width(Path(folder)), 3840)
        self.assertEqual(screen.monitor_width(Path(folder)), 0)

    def test_waits_without_data_and_survives_a_snapshot_round_trip(self):
        empty = {k: [] for k in ('cpu', 'mem', 'rx', 'tx')}
        self.assertEqual(len(screen.render({'lang': 'pt-br'}, empty, 80, 25)), 25)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'status.json'
            screen.publish(self.data(), empty, path)
            self.assertEqual(screen.load(path)[0]['hostname'], 'srv')


if __name__ == '__main__':
    unittest.main()
