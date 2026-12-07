"""Tarefas agendadas de cada projeto: agenda (cron → OnCalendar), comandos, unidades systemd, execuções e API."""
import datetime
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from test_panel import config, shared_session  # unittest discover -s tests
except ImportError:  # python -m unittest tests.test_schedules
    from tests.test_panel import config, shared_session
from server import deploy, schedules, store, system


def at(*args):
    return datetime.datetime(*args).timestamp()


class CronTests(unittest.TestCase):
    def test_cron_expressions_become_systemd_calendars(self):
        cases = {'*/15 * * * *': '*-*-* *:00/15:00', '0 3 * * 1-5': 'Mon..Fri *-*-* 03:00:00', '0 3 * * 0,1,3,5,6': 'Sun,Mon,Wed,Fri,Sat *-*-* 03:00:00', '30 2 1 * *': '*-*-01 02:30:00',
                 '@daily': '*-*-* 00:00:00', '@weekly': 'Sun *-*-* 00:00:00', '5,35 */2 * jan-mar sun': 'Sun *-01,02,03-* 00/2:05,35:00',
                 '0 12 * * 7': 'Sun *-*-* 12:00:00', '* * * * *': '*-*-* *:*:00', '10-12 0 * * *': '*-*-* 00:10,11,12:00'}
        for expression, calendar in cases.items():
            self.assertEqual(schedules.on_calendar(schedules.parse_cron(expression)), calendar, expression)

    def test_invalid_expressions_are_explained(self):
        for expression, needle in {'* * * *': '5 campos', '61 * * * *': 'minuto', '0 0 31 2 *': 'nunca', '0 0 1 * 1': 'não os dois',
                                   '@reboot': '@reboot', '*/0 * * * *': 'Intervalo', 'x * * * *': 'inválido', '5-1 * * * *': 'limites'}.items():
            with self.assertRaises(ValueError) as caught:
                schedules.parse_cron(expression)
            self.assertIn(needle, str(caught.exception), expression)

    def test_next_run(self):
        daily = schedules.parse_cron('0 3 * * *')
        self.assertEqual(schedules.next_run(daily, at(2026, 12, 5, 2, 59, 30)), at(2026, 12, 5, 3, 0))
        self.assertEqual(schedules.next_run(daily, at(2026, 12, 5, 3, 0)), at(2026, 12, 6, 3, 0))
        weekdays = schedules.parse_cron('30 8 * * 1-5')
        self.assertEqual(schedules.next_run(weekdays, at(2026, 12, 5, 9, 0)), at(2026, 12, 7, 8, 30))      # sábado → segunda
        monthly = schedules.parse_cron('0 0 29 2 *')
        self.assertEqual(schedules.next_run(monthly, at(2026, 3, 1), horizon_days=2000), at(2028, 2, 29, 0, 0))
        every = schedules.parse_cron('*/20 * * * *')
        self.assertEqual(schedules.next_run(every, at(2026, 12, 5, 10, 41)), at(2026, 12, 5, 11, 0))

    def test_presets(self):
        self.assertEqual(schedules.to_cron({'kind': 'interval', 'every': 5}), '*/5 * * * *')
        self.assertEqual(schedules.to_cron({'kind': 'interval', 'every': 1}), '* * * * *')
        self.assertEqual(schedules.to_cron({'kind': 'hourly', 'minute': 7}), '7 * * * *')
        self.assertEqual(schedules.to_cron({'kind': 'daily', 'time': '03:30'}), '30 3 * * *')
        self.assertEqual(schedules.to_cron({'kind': 'weekly', 'time': '22:05', 'weekday': 0}), '5 22 * * 0')
        self.assertEqual(schedules.to_cron({'kind': 'monthly', 'time': '01:00', 'day': 15}), '0 1 15 * *')
        for bad in ({'kind': 'interval', 'every': 60}, {'kind': 'daily', 'time': '25:00'}, {'kind': 'monthly', 'time': '01:00', 'day': 31}, {'kind': 'nada'}):
            with self.assertRaises(ValueError):
                schedules.to_cron(bad)
        info = schedules.schedule({'kind': 'daily', 'time': '04:15'})
        self.assertEqual((info['cron'], info['on_calendar'], len(info['next_runs'])), ('15 4 * * *', '*-*-* 04:15:00', 3))
        self.assertEqual(info['text'], 'Todos os dias às 04:15')


class CommandTests(unittest.TestCase):
    def test_simple_commands_follow_the_start_command_rules(self):
        self.assertEqual(schedules.check_command(' php artisan schedule:run ', False), 'php artisan schedule:run')
        self.assertEqual(schedules.check_command('node scripts/limpar.js --dias=30', False), 'node scripts/limpar.js --dias=30')
        for bad in ('rm -rf / ; echo', 'curl x | sh', 'echo $(id)', 'a && b', 'echo "x"', 'cmd > /tmp/out'):
            with self.assertRaises(ValueError):
                schedules.check_command(bad, False)

    def test_shell_mode_allows_metacharacters_but_not_new_lines(self):
        self.assertEqual(schedules.check_command('cd www && php cron.php | tee -a cron.log', True), 'cd www && php cron.php | tee -a cron.log')
        for bad in ('echo a\nrm -rf /', 'x\x00y', ''):
            with self.assertRaises(ValueError):
                schedules.check_command(bad, True)

    def test_exec_start_uses_the_panel_quoting(self):
        self.assertEqual(schedules.exec_start({'command': 'php artisan x', 'shell': False}), '/bin/sh -c "exec php artisan x"')
        line = schedules.exec_start({'command': 'echo "100%" $HOME \\ fim', 'shell': True})
        self.assertEqual(line, '/bin/sh -c "echo \\"100%%\\" $$HOME \\\\ fim"')                  # % e $ não são expandidos pelo systemd


class UnitTests(unittest.TestCase):
    site = {'id': 'loja', 'runtime': 'python', 'port': 3200}
    task = {'id': 'ab12cd34', 'name': 'Limpar 100% da cache\n', 'kind': 'interval', 'every': 10, 'command': 'python manage.py clearsessions', 'shell': False, 'timeout': 600, 'enabled': True}

    def test_service_and_timer_text(self):
        service = schedules.service_text(self.site, self.task)
        user = deploy.user_for(self.site)
        base = deploy.site_path(self.site)
        for needle in ('Type=oneshot', f'User={user}', f'Group={user}', f'WorkingDirectory={base}/current', f'EnvironmentFile=-{base}/shared/.env',
                       'ExecStart=/bin/sh -c "exec python manage.py clearsessions"', 'TimeoutStartSec=600', 'NoNewPrivileges=true',
                       'ProtectSystem=strict', f'{base}/current/.venv/bin', 'SyslogIdentifier=xdc-task-loja-ab12cd34'):
            self.assertIn(needle, service)
        self.assertIn('Description=XDC tarefa Limpar 100%% da cache  (loja)', service)          # sem quebras de linha nem especificadores
        timer = schedules.timer_text(self.site, self.task, '*-*-* *:00/10:00')
        self.assertIn('OnCalendar=*-*-* *:00/10:00', timer)
        self.assertIn('Unit=xdc-task-loja-ab12cd34.service', timer)
        self.assertIn('WantedBy=timers.target', timer)

    def test_apply_writes_units_atomically_and_unapply_removes_them(self):
        calls = []
        with tempfile.TemporaryDirectory() as folder, patch.object(schedules, 'UNITS', Path(folder)), patch.object(schedules, 'can_apply', return_value=True), \
                patch.object(system, 'run', side_effect=lambda args, **k: calls.append(args) or ''):
            self.assertTrue(schedules.apply(self.site, self.task))
            files = sorted(p.name for p in Path(folder).iterdir())
            self.assertEqual(files, ['xdc-task-loja-ab12cd34.service', 'xdc-task-loja-ab12cd34.timer'])      # sem ficheiros temporários
            self.assertIn(['systemctl', 'daemon-reload'], calls)
            self.assertIn(['systemctl', 'enable', '--now', 'xdc-task-loja-ab12cd34.timer'], calls)
            calls.clear()
            schedules.apply(self.site, {**self.task, 'enabled': False})
            self.assertIn(['systemctl', 'disable', '--now', 'xdc-task-loja-ab12cd34.timer'], calls)
            self.assertTrue(schedules.unapply('loja', 'ab12cd34'))
            self.assertEqual(list(Path(folder).iterdir()), [])
        self.assertFalse(schedules.apply(self.site, self.task))                                # fora de um Linux com systemd: nada

    def test_unit_states_parse_systemctl_show(self):
        raw = ('Id=xdc-task-loja-ab12cd34.service\nActiveState=inactive\nResult=exit-code\nExecMainStartTimestamp=@1733400000\n'
               'ExecMainExitTimestamp=@1733400012\nExecMainStatus=3\nInvocationID=\nLoadState=loaded\n\n'
               'Id=xdc-task-loja-ab12cd34.timer\nActiveState=active\nNextElapseUSecRealtime=@1733403600\nLastTriggerUSec=@1733400000\nLoadState=loaded\n')
        with patch.object(system, 'LINUX', True), patch.object(system, 'capabilities', return_value={'systemd': True, 'privileged': True}), \
                patch.object(system, 'run', return_value=raw):
            state = schedules.unit_states('loja', ['ab12cd34'])['ab12cd34']
        self.assertEqual((state['started'], state['finished'], state['code'], state['result']), (1733400000, 1733400012, 3, 'exit-code'))
        self.assertEqual((state['next'], state['timer']), (1733403600, 'active'))


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = shared_session()
        cls.client, cls.headers = s['client'], {'x-csrf-token': s['csrf']}
        store.save_site(config(id='tasks-site', runtime='node', port=3210))

    @classmethod
    def tearDownClass(cls):
        store.execute("DELETE FROM sites WHERE id='tasks-site'")
        schedules.purge('tasks-site', lambda *_: None)

    def create(self, **changes):
        body = {'name': 'Relatório diário', 'kind': 'daily', 'time': '3:05', 'command': 'node scripts/report.js', **changes}
        return self.client.post('/api/sites/tasks-site/tasks', json=body, headers=self.headers)

    def test_create_list_edit_pause_and_delete(self):
        r = self.create()
        self.assertEqual(r.status_code, 200, r.text)
        created = r.json()['task']
        self.assertFalse(r.json()['applied'])                                                  # Windows/desenvolvimento: só guarda
        self.assertEqual((created['time'], created['cron_expression'], created['timeout']), ('03:05', '5 3 * * *', 3600))
        listed = self.client.get('/api/sites/tasks-site/tasks').json()
        task = next(t for t in listed['tasks'] if t['id'] == created['id'])
        self.assertEqual(task['schedule_text'], 'Todos os dias às 03:05')
        self.assertEqual(task['on_calendar'], '*-*-* 03:05:00')
        self.assertIsNotNone(task['next_run'])
        self.assertIsNone(task['last_run'])
        self.assertEqual(task['unit'], f"xdc-task-tasks-site-{created['id']}")
        r = self.client.post(f"/api/sites/tasks-site/tasks/{created['id']}", json={'name': 'Cópia', 'kind': 'cron', 'cron': '*/30 * * * *', 'command': 'tar czf /tmp/x.tgz . && echo ok', 'shell': True, 'timeout': 120}, headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()['task']['id'], r.json()['task']['created']), (created['id'], created['created']))
        r = self.client.post(f"/api/sites/tasks-site/tasks/{created['id']}/toggle", json={'enabled': False}, headers=self.headers)
        self.assertFalse(r.json()['task']['enabled'])
        task = next(t for t in self.client.get('/api/sites/tasks-site/tasks').json()['tasks'] if t['id'] == created['id'])
        self.assertIsNone(task['next_run'])                                                    # em pausa: sem próxima execução
        self.assertEqual(self.client.delete(f"/api/sites/tasks-site/tasks/{created['id']}", headers=self.headers).status_code, 200)
        self.assertFalse(schedules.task('tasks-site', created['id']))

    def test_validation_and_development_mode(self):
        self.assertEqual(self.create(command='curl x | sh').status_code, 400)
        self.assertEqual(self.create(kind='cron', cron='0 0 31 2 *').status_code, 400)
        self.assertEqual(self.create(kind='weekly', time='99:00').status_code, 400)
        self.assertEqual(self.client.post('/api/sites/nao-existe/tasks', json={'name': 'x', 'command': 'ls'}, headers=self.headers).status_code, 404)
        r = self.client.post('/api/schedules/check', json={'kind': 'interval', 'every': 15}, headers=self.headers)
        self.assertEqual(r.json()['on_calendar'], '*-*-* *:00/15:00')
        self.assertEqual(self.client.post('/api/schedules/check', json={'kind': 'cron', 'cron': 'x'}, headers=self.headers).status_code, 400)
        task = self.create(name='Correr agora').json()['task']
        self.addCleanup(self.client.delete, f"/api/sites/tasks-site/tasks/{task['id']}", headers=self.headers)
        # modo de desenvolvimento (sem systemd): também num CI Linux, onde o systemctl e o journalctl são reais
        with patch.object(system, 'LINUX', False):
            self.assertEqual(self.client.post(f"/api/sites/tasks-site/tasks/{task['id']}/run", headers=self.headers).status_code, 409)
            log = self.client.get(f"/api/sites/tasks-site/tasks/{task['id']}/log")
            self.assertIn('Linux', log.json()['log'])
        self.assertEqual(self.client.get(f"/api/sites/tasks-site/tasks/{task['id']}/log?run=;rm").status_code, 400)

    def test_runs_are_recorded_from_the_unit_state_and_trimmed(self):
        task = self.create(name='Execuções').json()['task']
        self.addCleanup(self.client.delete, f"/api/sites/tasks-site/tasks/{task['id']}", headers=self.headers)
        # só esta tarefa conta: tarefas deixadas por outros testes não podem mudar o total
        others = [t['id'] for t in schedules.tasks('tasks-site') if t['id'] != task['id']]
        for other in others:
            self.client.delete(f"/api/sites/tasks-site/tasks/{other}", headers=self.headers)
        state = {task['id']: {'active': 'inactive', 'result': 'success', 'started': 1000.0, 'finished': 1004.5, 'code': 0}}
        with patch.object(system, 'LINUX', True), patch.object(system, 'capabilities', return_value={'systemd': True, 'privileged': False}), \
                patch.object(schedules, 'unit_states', return_value=state):
            self.assertEqual(schedules.poll(['tasks-site']), 1)
            schedules.poll(['tasks-site'])                                                     # a mesma execução não se repete
            state[task['id']].update(active='activating', started=2000.0)
            schedules.poll(['tasks-site'])
        history = schedules.runs('tasks-site', task['id'])
        self.assertEqual([(r['started'], r['result']) for r in history], [(2000.0, 'running'), (1000.0, 'success')])
        for i in range(schedules.KEEP_RUNS + 5):
            schedules.record_run('tasks-site', task['id'], f'{3000 + i}.000000', 3000.0 + i, 3001.0 + i, 0, 'success')
        self.assertEqual(len(schedules.runs('tasks-site', task['id'], limit=100)), schedules.KEEP_RUNS)
        listed = next(t for t in self.client.get('/api/sites/tasks-site/tasks').json()['tasks'] if t['id'] == task['id'])
        self.assertEqual(listed['last_run']['duration'], 1.0)

    def test_journal_outcome(self):
        ok = ('999.0 srv systemd[1]: Starting xdc-task-a.service - old...\n'
              '1000.5 srv systemd[1]: Starting xdc-task-a.service - XDC tarefa...\n'
              '1003.2 srv xdc-task-a[12]: done\n'
              '1004.0 srv systemd[1]: xdc-task-a.service: Deactivated successfully.\n'
              '1004.0 srv systemd[1]: Finished xdc-task-a.service - XDC tarefa.\n')
        self.assertEqual(schedules.journal_outcome(ok, 1000.5), (1004.0, 0, 'success'))
        failed = ('1000.5 srv systemd[1]: Starting xdc-task-a.service...\n'
                  '1001.0 srv systemd[1]: xdc-task-a.service: Main process exited, code=exited, status=134/n/a\n'
                  "1001.0 srv systemd[1]: xdc-task-a.service: Failed with result 'exit-code'.\n")
        self.assertEqual(schedules.journal_outcome(failed, 1000.5), (1001.0, 134, 'exit-code'))
        self.assertEqual(schedules.journal_outcome("1001.0 srv systemd[1]: x.service: Failed with result 'timeout'.\n", 1000), (1001.0, 1, 'timeout'))
        self.assertIsNone(schedules.journal_outcome('1000.5 srv systemd[1]: Starting xdc-task-a.service...\n', 1000.5))   # ainda a correr
        self.assertIsNone(schedules.journal_outcome('990.0 srv systemd[1]: xdc-task-a.service: Deactivated successfully.\n', 1000.5))  # execução anterior

    def test_manual_run_of_a_paused_task_is_finished_from_the_journal(self):
        """Sem temporizador ativo o systemd descarrega a unidade ao terminar: o resultado vem do journal e a linha provisória não fica «a correr»."""
        task = self.create(name='Em pausa', enabled=False).json()['task']
        schedules.record_run('tasks-site', task['id'], '5000.000000', 5000.0, None, None, 'running')       # o que «Executar agora» grava
        journal = ('5000.4 srv systemd[1]: Starting x...\n5002.0 srv systemd[1]: x.service: Main process exited, code=exited, status=0/SUCCESS\n'
                   '5002.0 srv systemd[1]: x.service: Deactivated successfully.\n')
        with patch.object(system, 'LINUX', True), patch.object(system, 'capabilities', return_value={'systemd': True, 'privileged': False}), \
                patch.object(schedules, 'unit_states', return_value={}), patch.object(system, 'run', return_value=journal) as run:
            schedules.poll(['tasks-site'])
        self.assertIn('--since', run.call_args.args[0])
        history = schedules.runs('tasks-site', task['id'])
        self.assertEqual([(r['started'], r['finished'], r['code'], r['result']) for r in history], [(5000.0, 5002.0, 0, 'success')])
        # se o systemd ainda a conhece, a linha provisória dá lugar à execução real (sem duplicar)
        schedules.record_run('tasks-site', task['id'], '6000.000000', 6000.0, None, None, 'running')
        state = {task['id']: {'active': 'activating', 'started': 6001.25}}
        with patch.object(system, 'LINUX', True), patch.object(system, 'capabilities', return_value={'systemd': True, 'privileged': False}), \
                patch.object(schedules, 'unit_states', return_value=state):
            schedules.poll(['tasks-site'])
        history = schedules.runs('tasks-site', task['id'])
        self.assertEqual([(r['started'], r['result']) for r in history], [(6001.25, 'running'), (5000.0, 'success')])

    def test_removing_the_project_removes_its_tasks(self):
        store.save_site(config(id='tasks-gone'))
        r = self.client.post('/api/sites/tasks-gone/tasks', json={'name': 'x', 'kind': 'hourly', 'minute': 5, 'command': 'ls'}, headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        with patch.object(system, 'LINUX', False):
            deploy.remove('tasks-gone', False, lambda *_: None)
        self.assertEqual(schedules.tasks('tasks-gone'), [])


if __name__ == '__main__':
    unittest.main()
