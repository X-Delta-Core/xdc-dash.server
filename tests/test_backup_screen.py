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

SETTINGS = ('backup:plan', 'backup:tasks', 'backup:destinations', 'backup:state', 'backup:key')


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
        store.set_setting('backup:tasks', [{'id': 'aaaaaaaa', 'name': 'Tudo', 'enabled': True, 'destinations': ['bbbbbbbb']}])
        store.set_setting('backup:state', {'tasks': {'aaaaaaaa': {'ok': False, 'last_ok': time.time() - 5 * 86400}}})
        status = backupsets.status()
        self.assertTrue(status['failed'] and status['overdue'] and status['next'])

    def test_every_few_hours_and_monthly_slots(self):
        base = {**backupsets.DEFAULT, 'enabled': True, 'at': '04:30'}
        previous, following = backupsets.slots({**base, 'every': 'hours', 'hours': 6}, self.at(2026, 3, 10, 13, 20, 0))
        self.assertEqual((time.localtime(previous).tm_hour, time.localtime(following).tm_hour), (12, 18))
        previous, following = backupsets.slots({**base, 'every': 'monthly', 'day': 15}, self.at(2026, 3, 10, 12, 0, 0))
        self.assertEqual(time.localtime(previous)[1:5], (2, 15, 4, 30))
        self.assertEqual(time.localtime(following)[1:5], (3, 15, 4, 30))
        previous, following = backupsets.slots({**base, 'every': 'monthly', 'day': 15}, self.at(2026, 12, 20, 12, 0, 0))
        self.assertEqual((time.localtime(previous)[:3], time.localtime(following)[:3]), ((2026, 12, 15), (2027, 1, 15)))

    def test_old_single_schedule_becomes_a_task_with_the_same_history(self):
        store.set_setting('backup:destinations', [{'id': 'aaaaaaaa', 'name': 'Disco', 'kind': 'local', 'enabled': True, 'path': '/mnt/b'}])
        store.set_setting('backup:plan', {'enabled': True, 'every': 'weekly', 'at': '02:00', 'weekday': 2})
        store.set_setting('backup:state', {'last_ok': 1000.0, 'ok': True})
        rows = backupsets.tasks()
        self.assertEqual((rows[0]['id'], rows[0]['tag'], rows[0]['every'], rows[0]['destinations']), ('main', 'xdc', 'weekly', ['aaaaaaaa']))
        self.assertEqual(backupsets.state()['tasks']['main']['last_ok'], 1000.0)
        self.assertEqual(backupsets.tasks()[0]['id'], 'main')            # migra uma só vez

    def test_scheduler_queues_each_due_task_once(self):
        store.set_setting('backup:tasks', [{'id': 'aaaaaaaa', 'name': 'Bases', 'enabled': True, 'every': 'hourly', 'destinations': ['bbbbbbbb']},
                                           {'id': 'cccccccc', 'name': 'Sites', 'enabled': False, 'destinations': ['bbbbbbbb']}])
        store.set_setting('backup:state', {'tasks': {'aaaaaaaa': {'armed': time.time() - 7200}}})
        queued = []
        core = type('Core', (), {'enqueue': staticmethod(lambda kind, fn, unique=False: queued.append(kind) or {'job_id': 'x'})})
        with patch.object(backupsets, '_core', lambda: core), patch.object(system, 'LINUX', True):
            self.assertTrue(backupsets.tick())
            self.assertFalse(backupsets.tick())                          # já foi pedida: não repete no minuto seguinte
        self.assertEqual(queued, ['backup.task.aaaaaaaa'])


class DestinationTests(Clean):
    def test_service_cannot_back_up_hidden_folders(self):
        self.assertTrue(backupsets.hidden_from_service('/home/ana/fotos'))
        self.assertTrue(backupsets.hidden_from_service('/root'))
        self.assertFalse(backupsets.hidden_from_service('/srv/homepage'))
        store.set_setting('backup:destinations', [{'id': 'aaaaaaaa', 'name': 'Disco', 'kind': 'local', 'enabled': True, 'path': '/mnt/b'}])
        with self.assertRaises(HTTPException):
            backupsets.task_save(backupsets.TaskIn(name='x', destinations=['aaaaaaaa'], include=backupsets.IncludeIn(paths=['/home/ana'])))

    def test_a_task_needs_something_to_copy_and_a_destination(self):
        store.set_setting('backup:destinations', [{'id': 'aaaaaaaa', 'name': 'Disco', 'kind': 'local', 'enabled': True, 'path': '/mnt/b'}])
        nothing = backupsets.IncludeIn(databases=False, panel=False, sites=False, web=False)
        for body in (dict(name='a', destinations=['aaaaaaaa'], include=nothing), dict(name='b', destinations=[]), dict(name='c', destinations=['ffffffff'])):
            with self.assertRaises(HTTPException):
                backupsets.task_save(backupsets.TaskIn(**body))
        saved = backupsets.task_save(backupsets.TaskIn(name='Bases', every='hours', hours=4, destinations=['aaaaaaaa'],
                                                       include=backupsets.IncludeIn(sites=False, web=False, panel=False)))
        mine = next(t for t in saved['tasks'] if t['id'] == saved['saved'])
        self.assertEqual((mine['tag'], mine['every'], mine['hours']), ('xdc-' + saved['saved'], 'hours', 4))
        self.assertEqual(backupsets.status()['active_tasks'], 1)

    def test_removing_a_destination_pauses_the_tasks_that_only_used_it(self):
        store.set_setting('backup:destinations', [{'id': 'aaaaaaaa', 'name': 'Disco', 'kind': 'local', 'enabled': True, 'path': '/mnt/b'},
                                                  {'id': 'bbbbbbbb', 'name': 'Nuvem', 'kind': 'drive', 'enabled': True, 'folder': 'x'}])
        store.set_setting('backup:tasks', [{'id': 'cccccccc', 'name': 'Só disco', 'enabled': True, 'destinations': ['aaaaaaaa']},
                                           {'id': 'dddddddd', 'name': 'Os dois', 'enabled': True, 'destinations': ['aaaaaaaa', 'bbbbbbbb']}])
        with patch.object(backupsets, 'write_remote', lambda *a: None):
            backupsets.destination_delete('aaaaaaaa')
        rows = {t['id']: t for t in backupsets.tasks()}
        self.assertFalse(rows['cccccccc']['enabled'])
        self.assertEqual((rows['dddddddd']['enabled'], rows['dddddddd']['destinations']), (True, ['bbbbbbbb']))

    def test_categories(self):
        self.assertEqual([backupsets.category(k) for k in ('local', 'sftp', 'webdav', 'drive', 's3', 'mega')], ['local', 'remote', 'remote', 'cloud', 'cloud', 'cloud'])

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
    def setup_two(self, folder, include=None):
        rows = [{'id': 'aaaaaaaa', 'name': 'Disco', 'kind': 'local', 'enabled': True, 'path': folder},
                {'id': 'bbbbbbbb', 'name': 'Nuvem', 'kind': 'drive', 'enabled': True, 'folder': 'xdc'}]
        store.set_setting('backup:destinations', rows)
        store.set_setting('backup:tasks', [{'id': 'cccccccc', 'name': 'Painel', 'enabled': True, 'destinations': ['aaaaaaaa', 'bbbbbbbb'],
                                            'include': include or {'databases': False, 'panel': True, 'sites': False, 'web': False}}])

    def fake_factory(self, calls, cloud_fails=True):
        lock = threading.Lock()

        def fake(args, env=None, timeout=0, stdin=None, on_line=None):
            with lock:
                calls.append(args)
            if args[1:2] == ['version']:
                return 0, 'restic 0.16.4 compiled with go1.21', ''
            if 'backup' in args and env['RESTIC_REPOSITORY'].startswith('rclone:') and cloud_fails:
                return 1, '', 'connection reset by peer'
            if 'backup' in args:
                return 0, '{"message_type":"summary","snapshot_id":"0123456789ab","total_files_processed":3,"total_bytes_processed":10,"data_added":5}', ''
            return 0, '', ''
        return fake

    def test_slow_cloud_is_retried_before_failing(self):
        seen = []

        def fake(args, env=None, timeout=0, stdin=None, on_line=None):
            seen.append(args)
            if len(seen) == 1:
                return 1, '', 'Fatal: unable to open repository: context deadline exceeded (Client.Timeout exceeded while awaiting headers)'
            return 0, 'ok', ''
        cloud = {'id': 'bbbbbbbb', 'name': 'Nuvem', 'kind': 'drive', 'folder': 'xdc'}
        with patch.object(backupsets, 'execute', fake), patch.object(backupsets, 'scoped', lambda a: a), patch.object(backupsets, 'environment', lambda d: {}), \
                patch.object(backupsets.time, 'sleep', lambda s: None):
            self.assertEqual(backupsets.restic(cloud, 'unlock'), 'ok')
            self.assertEqual(len(seen), 2)
            seen.clear()
            with self.assertRaises(RuntimeError):      # num disco local o erro é imediato: repetir não ajuda
                backupsets.restic({'id': 'aaaaaaaa', 'kind': 'local', 'path': '/mnt/x'}, 'unlock')

    def test_each_destination_keeps_its_own_result_and_dumps_are_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            self.setup_two(folder)
            calls, log = [], []
            with patch.object(backupsets, 'execute', self.fake_factory(calls)), patch.object(backupsets, 'tools', lambda: {'restic': True, 'rclone': True}), \
                    patch.object(backupsets.time, 'sleep', lambda s: None), patch.object(backupsets, '_core', lambda: None):
                with self.assertRaises(RuntimeError):
                    backupsets.run(log.append)
            current = backupsets.state()
            self.assertTrue(current['destinations']['aaaaaaaa']['ok'])
            self.assertFalse(current['destinations']['bbbbbbbb']['ok'])
            self.assertIn('rede', current['destinations']['bbbbbbbb']['error'].lower())      # o erro vem explicado em português
            self.assertFalse(current['tasks']['cccccccc']['ok'])
            self.assertFalse(backupsets.staging('cccccccc').exists())
            self.assertFalse(any(backupsets.key() in ' '.join(a) for a in calls))
            self.assertEqual(sum(1 for a in calls if 'backup' in a and 'rclone' not in ' '.join(a)), 1)
            self.assertTrue(any('connection' in line or 'Nova tentativa' in line for line in log))     # a rede foi repetida

    def test_forget_never_prunes_every_time_and_prune_runs_weekly(self):
        with tempfile.TemporaryDirectory() as folder:
            store.set_setting('backup:destinations', [{'id': 'aaaaaaaa', 'name': 'Disco', 'kind': 'local', 'enabled': True, 'path': folder}])
            store.set_setting('backup:tasks', [{'id': 'cccccccc', 'name': 'Painel', 'enabled': True, 'destinations': ['aaaaaaaa'], 'include': {'databases': False, 'panel': True, 'sites': False, 'web': False}}])
            first, second = [], []
            with patch.object(backupsets, 'tools', lambda: {'restic': True, 'rclone': False}), patch.object(backupsets, '_core', lambda: None):
                with patch.object(backupsets, 'execute', self.fake_factory(first, False)):
                    backupsets.run(lambda m: None)
                with patch.object(backupsets, 'execute', self.fake_factory(second, False)):
                    backupsets.run(lambda m: None)
            self.assertTrue(any('forget' in a and '--prune' not in a for a in first))
            self.assertTrue(any('prune' in a for a in first))                                    # a primeira vez limpa
            self.assertFalse(any('prune' in a for a in second))                                  # a segunda, no mesmo dia, não

    def test_local_destination_is_checked_before_copying(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = {'id': 'aaaaaaaa', 'name': 'Disco', 'kind': 'local', 'path': str(Path(folder) / 'novo' / 'xdc')}
            backupsets.prepare_local(dest, lambda m: None)
            self.assertTrue(Path(dest['path']).is_dir())                                         # cria a pasta que faltava
            self.assertFalse((Path(dest['path']) / '.xdc-write-test').exists())
            blocked = {**dest, 'path': str(Path(folder) / 'ficheiro')}
            Path(blocked['path']).write_text('x')                                                # um ficheiro no lugar da pasta
            with self.assertRaises(RuntimeError) as caught:
                backupsets.prepare_local(blocked, lambda m: None)
            self.assertIn(blocked['path'], str(caught.exception))
            with patch.object(backupsets.shutil, 'disk_usage', lambda p: type('U', (), {'free': 1024})()):
                with self.assertRaises(RuntimeError) as caught:
                    backupsets.prepare_local(dest, lambda m: None)
            self.assertIn('livres', str(caught.exception))

    def test_speed_options_fall_back_when_the_restic_is_old(self):
        calls = []

        def fake(args, env=None, timeout=0, stdin=None, on_line=None):
            calls.append(args)
            if '--pack-size' in args:
                return 1, '', 'Fatal: unknown flag: --pack-size'
            return 0, 'ok', ''
        dest = {'id': 'aaaaaaaa', 'name': 'x', 'kind': 'local', 'path': '/mnt/x'}
        with patch.object(backupsets, 'execute', fake), patch.object(backupsets, 'restic_version', lambda: (0, 16)):
            self.assertEqual(backupsets.restic(dest, 'backup', fast=True), 'ok')
        self.assertEqual(len(calls), 2)
        self.assertNotIn('--pack-size', calls[1])

    def test_slow_cloud_is_given_time_and_retried_before_the_task_fails(self):
        calls = []
        slow = 'Fatal: unable to open repository at rclone:xdc1:x: error talking HTTP to rclone: Get "http://localhost/file-1": context deadline exceeded (Client.Timeout exceeded while awaiting headers)'

        def fake(args, env=None, timeout=0, stdin=None, on_line=None):
            calls.append(args)
            return (1, '', slow) if len(calls) == 1 else (0, '{}', '')
        dest = {'id': 'bbbbbbbb', 'name': 'Google Drive', 'kind': 'drive', 'folder': 'x'}
        logged = []
        with patch.object(backupsets, 'execute', fake), patch.object(backupsets, 'restic_version', lambda: (0, 16)), \
                patch.object(backupsets, 'RETRY_WAIT', 0), patch.object(backupsets, 'state', lambda: {}), patch.object(backupsets, '_remember', lambda *a: None):
            backupsets.ensure_repository(dest, logged.append, force=True)
        self.assertEqual(len(calls), 2)                                                          # a primeira demora não deita a tarefa abaixo
        self.assertIn('rclone.timeout=5m', calls[0])                                             # e o restic espera mais pelo Google Drive
        self.assertTrue(any('Nova tentativa' in m for m in logged))

    def test_cloud_space_reads_the_account_quota_and_this_servers_backups(self):
        calls = []

        def fake(args, env=None, timeout=0, stdin=None, on_line=None):
            calls.append(args)
            if args[:2] == ['rclone', 'about']:
                return 0, json.dumps({'total': 2 * 10**12, 'used': 300 * 10**9, 'trashed': 5 * 10**9, 'other': 95 * 10**9, 'free': 16 * 10**11}), ''
            if args[:2] == ['rclone', 'size']:
                return 0, json.dumps({'count': 42, 'bytes': 12 * 10**9}), ''
            return 1, '', 'unexpected'
        dest = {'id': 'cafe0001', 'name': 'Google Drive', 'kind': 'drive', 'folder': 'X Delta Core/Backups'}
        backupsets.forget_space(dest['id'])
        with patch.object(backupsets, 'execute', fake), patch.object(backupsets, 'key', lambda: 'k'):
            s = backupsets.space(dest)
            self.assertEqual(backupsets.space(dest), s)                                         # guardado: não volta a perguntar ao Drive
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][-1], 'xdccafe0001:')
        self.assertEqual(calls[1][-1], 'xdccafe0001:X Delta Core/Backups')                       # só a pasta das cópias deste servidor
        self.assertEqual((s['total'], s['free'], s['occupied']), (2 * 10**12, 16 * 10**11, 4 * 10**11))
        self.assertEqual((s['backups'], s['backup_files'], s['trashed']), (12 * 10**9, 42, 5 * 10**9))
        self.assertTrue(s['supported'])
        backupsets.forget_space(dest['id'])

    def test_space_survives_a_destination_without_quota(self):
        def fake(args, env=None, timeout=0, stdin=None, on_line=None):
            return (1, '', 'about not supported') if args[1] == 'about' else (0, '{"count":1,"bytes":10}', '')
        dest = {'id': 'cafe0002', 'name': 'S3', 'kind': 's3', 'folder': 'b'}
        backupsets.forget_space(dest['id'])
        with patch.object(backupsets, 'execute', fake), patch.object(backupsets, 'key', lambda: 'k'):
            s = backupsets.space(dest, refresh=True)
        self.assertFalse(s['supported'])
        self.assertIsNone(s['free'])
        self.assertEqual(s['backups'], 10)
        backupsets.forget_space(dest['id'])

    def test_remote_options_are_dropped_when_restic_does_not_know_them(self):
        calls = []

        def fake(args, env=None, timeout=0, stdin=None, on_line=None):
            calls.append(args)
            if 'rclone.timeout=5m' in args:
                return 1, '', 'Fatal: unknown extended option rclone.timeout'
            return 0, 'ok', ''
        dest = {'id': 'bbbbbbbb', 'name': 'Drive', 'kind': 'drive', 'folder': 'x'}
        with patch.object(backupsets, 'execute', fake), patch.object(backupsets, 'restic_version', lambda: (0, 16)):
            self.assertEqual(backupsets.restic(dest, 'snapshots'), 'ok')
        self.assertNotIn('rclone.timeout=5m', calls[-1])
        self.assertEqual(backupsets.remote_options({'kind': 'local'}), [])

    def test_restic_runs_in_its_own_scope_and_falls_back_without_systemd(self):
        calls = []

        def fake(args, env=None, timeout=0, stdin=None, on_line=None):
            calls.append(args)
            if args[0] == 'systemd-run':
                return 1, '', 'Failed to start transient scope unit: Access denied'
            return 0, 'fine', ''
        dest = {'id': 'aaaaaaaa', 'name': 'x', 'kind': 'local', 'path': '/mnt/x'}
        with patch.object(backupsets, 'execute', fake), patch.object(system, 'LINUX', True), patch.object(backupsets.shutil, 'which', lambda n: '/usr/bin/' + n), \
                patch.object(backupsets.os, 'geteuid', lambda: 0, create=True), patch.dict(backupsets._scope, {'ok': True}):
            self.assertEqual(backupsets.restic(dest, 'snapshots'), 'fine')
            self.assertFalse(backupsets._scope['ok'])
        self.assertEqual((calls[0][0], calls[1][0]), ('systemd-run', 'restic'))
        self.assertIn('MemoryHigh=640M', calls[0])

    def test_friendly_errors_explain_what_went_wrong(self):
        self.assertIn('espaço', backupsets.friendly('write: no space left on device'))
        self.assertIn('só de leitura', backupsets.friendly('mkdir: read-only file system'))
        self.assertIn('expirou', backupsets.friendly('oauth2: invalid_grant'))

    def test_databases_are_listed_from_the_restic_find_output(self):
        sample = json.dumps([{'hits': 1, 'snapshot': 'aa11bb22', 'matches': [
            {'path': '/data/backup-staging/cccccccc/databases/postgres--host--minhadb.sql', 'type': 'file', 'size': 10},        # sem «name», como o restic 0.18 devolve
            {'path': '/data/backup-staging/cccccccc/databases/mariadb--loja--shop.sql', 'type': 'file', 'size': 20},
            {'path': '/srv/outro/dump.sql', 'type': 'file', 'size': 5}]}])
        dest = {'id': 'aaaaaaaa', 'name': 'x', 'kind': 'local', 'path': '/mnt/x'}
        with patch.object(backupsets, 'restic', lambda *a, **k: sample):
            found = backupsets.snapshot_databases(dest, 'aa11bb22')
        self.assertEqual([(d['engine'], d['instance'], d['database'], d['file']) for d in found],
                         [('postgres', 'host', 'minhadb', 'postgres--host--minhadb.sql'), ('mariadb', 'loja', 'shop', 'mariadb--loja--shop.sql')])

    def test_snapshots_show_which_task_made_them(self):
        store.set_setting('backup:tasks', [{'id': 'main', 'name': 'Cópia completa'}, {'id': 'cccccccc', 'name': 'Bases'}])
        rows = json.dumps([{'short_id': 'aa11bb22', 'time': '2026-01-01T03:00:00Z', 'tags': ['xdc'], 'hostname': 'h'},
                           {'short_id': 'cc33dd44', 'time': '2026-01-02T03:00:00Z', 'tags': ['xdc-cccccccc'], 'hostname': 'h'},
                           {'short_id': 'ee55ff66', 'time': '2026-01-02T04:00:00Z', 'tags': ['outro'], 'hostname': 'h'}])
        dest = {'id': 'aaaaaaaa', 'name': 'x', 'kind': 'local', 'path': '/mnt/x'}
        with patch.object(backupsets, 'restic', lambda *a, **k: rows):
            found = backupsets.snapshots(dest)
        self.assertEqual([(s['id'], s['task']) for s in found], [('cc33dd44', 'Bases'), ('aa11bb22', 'Cópia completa')])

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


class KioskTests(unittest.TestCase):
    """Ecrã gráfico do monitor: página estática servida só ao navegador da própria máquina."""

    class Fake:
        def view(self):
            return {'lang': 'pt', 'hostname': 'srv', 'metric': {'cpu': 1.0}}, {'cpu': list(range(300)), 'mem': [], 'rx': [], 'tx': []}

    def serve(self):
        from http.server import ThreadingHTTPServer
        server = ThreadingHTTPServer(('127.0.0.1', 0), None)
        port = server.server_address[1]
        server.RequestHandlerClass = screen.make_handler(self.Fake(), port)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return port

    def get(self, port, path, host=None):
        import http.client
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        conn.putrequest('GET', path, skip_host=True)
        conn.putheader('Host', host or f'127.0.0.1:{port}')
        conn.endheaders()
        response = conn.getresponse()
        return response.status, dict(response.getheaders()), response.read()

    def test_payload_carries_the_brand_and_a_bounded_history(self):
        with patch.object(screen, 'current_brand', lambda: {'name': 'Acme', 'subtitle': 'X', 'logo': None}):
            payload = screen.kiosk_payload(self.Fake(), 120)
        self.assertEqual(payload['data']['brand']['name'], 'Acme')
        self.assertEqual(len(payload['history']['cpu']), 120)
        self.assertIn(payload['theme'], screen.KIOSK_THEMES)

    def test_serves_the_page_assets_and_status(self):
        port = self.serve()
        with patch.object(screen, 'current_brand', lambda: {'name': 'Acme', 'subtitle': 'X', 'logo': None}):
            for path, kind in (('/', 'text/html'), ('/screen.css', 'text/css'), ('/screen.js', 'text/javascript'), ('/status.json', 'application/json')):
                status, headers, body = self.get(port, path)
                self.assertEqual(status, 200, path)
                self.assertTrue(headers['Content-Type'].startswith(kind), path)
                self.assertIn("default-src 'none'", headers['Content-Security-Policy'])
            self.assertEqual(json.loads(body)['data']['brand']['name'], 'Acme')
        self.assertEqual(self.get(port, '/inexistente')[0], 404)
        self.assertEqual(self.get(port, '/../server/store.py')[0], 404)  # só os ficheiros da lista branca

    def test_refuses_foreign_host_names(self):
        port = self.serve()
        for host in ('evil.example', f'evil.example:{port}', 'localhost', f'127.0.0.1:{port + 1}'):
            self.assertEqual(self.get(port, '/status.json', host)[0], 403, host)

    def test_logo_is_served_only_when_the_user_set_one(self):
        port = self.serve()
        with patch.object(screen, 'brand_logo', lambda: None):
            self.assertEqual(self.get(port, '/logo')[0], 404)
        with patch.object(screen, 'brand_logo', lambda: (b'<svg/>', 'image/svg+xml')):
            status, headers, body = self.get(port, '/logo')
        self.assertEqual((status, headers['Content-Type'], body), (200, 'image/svg+xml', b'<svg/>'))

    def test_heartbeat_tells_the_watchdog_when_the_browser_last_asked(self):
        port = self.serve()
        self.assertEqual(self.get(port, '/heartbeat')[2], b'-1')                 # ainda ninguém pediu dados
        import http.client
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        conn.request('GET', '/status.json', headers={'Host': f'127.0.0.1:{port}', 'X-XDC-Preview': '1'})
        conn.getresponse().read()
        self.assertEqual(self.get(port, '/heartbeat')[2], b'-1')                 # a pré-visualização do painel não prova que o monitor está vivo
        self.get(port, '/status.json')
        self.assertLess(int(self.get(port, '/heartbeat')[2]), 5)

    def test_config_is_clamped_and_themes_cannot_be_forged(self):
        c = screen.clean_config({'theme': 'neon', 'lang': 'xx', 'views': ['nope'], 'rotate': 9999, 'page': 'abc', 'margin': -3, 'dim_from': '99:99', 'dim_level': 1})
        self.assertEqual((c['theme'], c['lang'], c['views'], c['rotate'], c['page'], c['margin'], c['dim_from'], c['dim_level']), ('azul', '', ['main'], 120, 5, 0, '22:00', 20))
        self.assertEqual(screen.clean_config(None), screen.DEFAULT_CONFIG)
        self.assertEqual(screen.clean_config({'views': ['details', 'main'], 'views_version': screen.VIEWS_VERSION})['views'], ['main', 'details'])    # sempre pela ordem das vistas

    def test_each_part_refreshes_on_its_own_and_a_failure_only_ages_it(self):
        collector = screen.Collector()
        collector._boom = lambda: (_ for _ in ()).throw(RuntimeError('offline'))
        collector._fine = lambda: {'value': 1}
        collector.refresh('_boom')
        self.assertNotIn('boom', collector.view()[0].get('ages', {}))
        collector.refresh('_fine')
        data = collector.view()[0]
        self.assertEqual(data['value'], 1)
        self.assertIn('fine', data['ages'])
        self.assertEqual({name for name, _ in screen.Collector.PARTS} >= {'_security', '_certs', '_processes', '_apps', '_network', '_system'}, True)
        self.assertNotIn('_docker', {name for name, _ in screen.Collector.PARTS})     # o «docker stats» de 15 em 15 s saiu: o ecrã mostra processos

    def test_process_summary_counts_states_and_reads_proc(self):
        with tempfile.TemporaryDirectory() as folder:
            proc = Path(folder)
            (proc / 'sys' / 'fs').mkdir(parents=True)
            (proc / 'net').mkdir()
            (proc / 'stat').write_text('cpu  1 2 3\nprocesses 123456\nprocs_running 2\n')
            (proc / 'sys' / 'fs' / 'file-nr').write_text('4096\t96\t9223372036854775807\n')
            (proc / 'net' / 'sockstat').write_text('sockets: used 300\nTCP: inuse 40 orphan 0 tw 12 alloc 50 mem 3\n')
            (proc / 'net' / 'sockstat6').write_text('TCP6: inuse 5\n')
            top = [{'pid': 1, 'name': 'nginx', 'user': 'www', 'cpu': 1.0, 'memory': 10}, {'pid': 2, 'name': 'node', 'user': 'xdc', 'cpu': 9.5, 'memory': 5}]
            s = screen.process_summary(top, proc=str(proc))
        self.assertEqual((s['forks'], s['fds'], s['tcp'], s['tcp_tw']), (123456, 4000, 45, 12))
        self.assertEqual(s['total'], s['running'] + s['sleeping'] + s['zombie'] + s['stopped'])
        self.assertGreater(s['total'], 0)
        self.assertEqual([p['name'] for p in s['top']], ['node', 'nginx'])      # os que mais trabalham primeiro
        self.assertGreater(s['boot'], 0)

    def test_old_screen_left_behind_by_a_panel_update_is_detected(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            unit, mine, installed, mode = folder / 'xdc-screen.service', folder / 'new', folder / 'installed', folder / 'screen.mode'
            unit.write_text('ExecStart=/opt/xdc-panel/.venv/bin/python -m server.screen\n')
            mine.write_text('novo')
            installed.write_text('antigo')
            with patch.object(screen, 'SCREEN_UNIT', unit), patch.object(screen, 'PANEL_SCRIPT', mine), patch.object(screen, 'INSTALLED_SCRIPT', installed), patch.object(screen, 'SCREEN_MODE', mode):
                found = screen.screen_status()
                self.assertEqual((found['mode'], found['script_current']), ('text', False))
                self.assertTrue(screen.needs_repair(found))                       # o monitor ficou na consola de texto antiga
                mode.write_text('text\n')
                self.assertFalse(screen.needs_repair(screen.screen_status()))     # quem escolheu texto fica com texto
                mode.unlink()
                unit.write_text('ExecStart=/usr/local/bin/xdc-screen kiosk-run\n')
                installed.write_text('novo')
                self.assertFalse(screen.needs_repair(screen.screen_status()))     # tudo em dia
                unit.unlink()
                self.assertFalse(screen.needs_repair(screen.screen_status()))     # nunca foi ativado: não se instala nada sozinho

    def post(self, port, path, headers=None, host=None):
        import http.client
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        conn.putrequest('POST', path, skip_host=True)
        conn.putheader('Host', host or f'127.0.0.1:{port}')
        conn.putheader('Content-Length', '0')
        for key, value in (headers or {}).items():
            conn.putheader(key, value)
        conn.endheaders()
        response = conn.getresponse()
        return response.status, response.read()

    def test_console_button_only_works_from_this_machine_with_the_pages_own_header(self):
        port = self.serve()
        calls = []
        with patch.object(screen.subprocess, 'Popen', lambda args, **kw: calls.append(args)):
            self.assertEqual(self.post(port, '/console')[0], 403)                                                       # sem o cabeçalho da página
            self.assertEqual(self.post(port, '/console', {'X-XDC-Console': '1'}, host='evil.example')[0], 403)          # DNS rebinding
            self.assertEqual(self.post(port, '/console', {'X-XDC-Console': '1', 'Origin': 'http://evil.example'})[0], 403)
            self.assertEqual(self.post(port, '/status.json', {'X-XDC-Console': '1'})[0], 403)
            self.assertEqual(calls, [])
            self.assertEqual(self.post(port, '/console', {'X-XDC-Console': '1', 'Origin': f'http://127.0.0.1:{port}'})[0], 200)
        self.assertEqual(calls, [[screen.CONSOLE_COMMAND, 'console']])

    def test_data_service_memory_follows_the_server_and_site_checks_survive_a_flaky_dns(self):
        import httpx
        from server import ops
        script = (Path(__file__).resolve().parent.parent / 'scripts' / 'xdc-screen').read_text(encoding='utf-8')
        self.assertIn('MemoryHigh=${high}M', script)                # 110 MB fixos punham o serviço na swap com dezenas de sites
        self.assertNotIn('MemoryHigh=110M', script)
        self.assertIn('(( high < 160 )) && high=160', script)

        class Answer:
            status_code = 200

        class Flaky:
            def __init__(self, error, fails):
                self.error, self.fails, self.calls = error, fails, 0

            def get(self, url):
                self.calls += 1
                if self.calls <= self.fails:
                    raise httpx.ConnectError(self.error)
                return Answer()
        monitor = {'kind': 'http', 'target': 'https://exemplo.pt'}
        for error, fails, expected, calls in (('[Errno -3] Temporary failure in name resolution', 1, True, 2), ('[Errno -3] Temporary failure in name resolution', 2, False, 2),
                                              ('[Errno 111] Connection refused', 1, False, 1)):
            client = Flaky(error, fails)
            with patch.object(ops, 'probe_client', lambda: client), patch.object(ops.time, 'sleep', lambda s: None):
                self.assertEqual(ops.check_monitor(monitor)[0], expected, error)
            self.assertEqual(client.calls, calls, error)

    def test_kiosk_never_falls_back_to_the_console_or_shows_a_mouse_or_a_translate_bubble(self):
        script = (Path(__file__).resolve().parent.parent / 'scripts' / 'xdc-screen').read_text(encoding='utf-8')
        self.assertIn('browser-loop', script)                       # o navegador corre num ciclo dentro do cage: reiniciá-lo nunca mostra a consola
        self.assertIn('XCURSOR_THEME=xdc-blank', script)            # rato invisível no compositor
        self.assertIn('XDC_KIOSK_MAX_MB:-1200', script)             # o vigia de memória deixou de reiniciar a cada 100 s
        self.assertIn('over >= 2', script)                          # e só atua depois de duas medições seguidas
        self.assertIn('Translate,TranslateUI', script)
        self.assertNotIn('MAX_MB:-700', script)
        # a consola nunca aparece por si só: o getty do tty fica mascarado (o logind arrancava-o ao mudar de terminal e o systemd parava o ecrã)
        self.assertIn('systemctl mask --now "getty@tty$vt.service"', script)
        self.assertIn('systemctl unmask getty@tty1.service getty@tty11.service', script)       # desativar o ecrã devolve o login
        self.assertIn('ExecStopPost=+/usr/local/bin/xdc-screen blank', script)                 # entre dois arranques o monitor fica preto, sem texto
        self.assertIn('\n    blank)', script)
        # a causa dos reinícios a cada ~90 s: com «set -euo pipefail», ler o smaps_rollup de processos alheios (acesso negado) fazia sair o serviço no primeiro controlo
        self.assertNotIn('cat /proc/[0-9]*/smaps_rollup', script)
        self.assertIn('set +e', script.split('kiosk_run() {', 1)[1])
        self.assertIn('|| true; done', script)
        for command in ('console)', 'return)'):
            self.assertIn('\n    ' + command, script)
        page = (screen.KIOSK_WEB / 'screen' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('translate="no"', page)
        self.assertNotIn('<select', page)
        css = (screen.KIOSK_WEB / 'screen' / 'screen.css').read_text(encoding='utf-8')
        self.assertIn('cursor: none !important', css)
        self.assertIn('opacity: 0; pointer-events: none', css)       # o botão «Consola» só aparece quando se mexe no rato ou no teclado

    def test_unstable_screen_service_is_reported(self):
        def fake(restarts, entered):
            def run(args, **kw):
                return type('R', (), {'stdout': f'ActiveState=active\nNRestarts={restarts}\nActiveEnterTimestampMonotonic={entered}\n'})()
            return run
        uptime = Path(tempfile.mkdtemp()) / 'uptime'
        uptime.write_text('1000.5 900.0\n')
        real = Path.read_text
        with patch.object(screen.os, 'name', 'posix'), patch.object(screen.shutil, 'which', lambda name: '/bin/systemctl'), \
                patch.object(Path, 'read_text', lambda self, *a, **k: uptime.read_text() if str(self) == '/proc/uptime' else real(self, *a, **k)):
            with patch.object(screen.subprocess, 'run', fake(12, 900_000_000)):      # ligado há 100 s depois de 12 reinícios
                state = screen.service_state()
            self.assertEqual((state['restarts'], state['unstable']), (12, True))
            with patch.object(screen.subprocess, 'run', fake(12, 10_000_000)):       # ligado há ~16 min: já estabilizou
                self.assertFalse(screen.service_state()['unstable'])
            with patch.object(screen.subprocess, 'run', fake(1, 900_000_000)):
                self.assertFalse(screen.service_state()['unstable'])

    def test_page_never_uses_inline_handlers_or_innerhtml(self):
        for name in ('index.html', 'screen.js', 'screen.css'):
            text = (screen.KIOSK_WEB / 'screen' / name).read_text(encoding='utf-8')
            self.assertNotIn('innerHTML', text, name)
            self.assertNotRegex(text, r'\son\w+\s*=' if name.endswith('.html') else r'setAttribute\(\s*[\'"]on', name)
            self.assertNotIn('style="', text, name)

    def test_rotation_never_blanks_reloads_midway_or_wakes_the_console_by_itself(self):
        js = (screen.KIOSK_WEB / 'screen' / 'screen.js').read_text(encoding='utf-8')
        css = (screen.KIOSK_WEB / 'screen' / 'screen.css').read_text(encoding='utf-8')
        html = (screen.KIOSK_WEB / 'screen' / 'index.html').read_text(encoding='utf-8')
        self.assertNotIn('location.reload(), 3600', js)                       # já não recarrega de hora a hora a meio de uma página
        self.assertNotIn('++errors >= 5', js)                                 # nem depois de cinco erros (voltava à página 1 com o ecrã de espera)
        self.assertIn('if (next === 0 && wantsReload(nowMs))', js)            # recarrega só no regresso à página 1…
        self.assertIn('sessionStorage.setItem(KEEP', js)                      # …levando os dados, para desenhar logo
        self.assertIn("event.type === 'mousemove' && !moved(event)", js)      # o mousemove do Chromium com o cursor parado não mostra a «Consola»
        self.assertIn("img.getAttribute('src') !== src", js)                 # o logótipo não é recarregado a cada leitura
        self.assertNotIn('transition: transform 2s', css)                     # o ecrã não desliza a meio de uma página
        self.assertIn('id="pr-stats"', html)                                  # processos no lugar dos containers
        self.assertNotIn('id="ct"', html)


if __name__ == '__main__':
    unittest.main()
