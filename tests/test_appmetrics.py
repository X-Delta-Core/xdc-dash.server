"""Métricas de cada projeto ao longo do tempo: leitura dos registos, cgroups, redução de resolução, consultas e API."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from test_panel import config, shared_session  # unittest discover -s tests
except ImportError:  # python -m unittest tests.test_appmetrics
    from tests.test_panel import config, shared_session
from server import appmetrics, deploy, features, screen, siteanalytics, store, system

OLD = '1.2.3.4 - - [05/Dec/2026:10:00:00 +0000] "GET / HTTP/1.1" 200 512 "-" "Mozilla/5.0"'
WITH_HOST = OLD + ' "loja.test" "PT"'
NEW = WITH_HOST + ' 0.123 "0.120"'


def access(code=200, rt='0.050', path='/'):
    return f'1.2.3.4 - - [05/Dec/2026:10:00:00 +0000] "GET {path} HTTP/1.1" {code} 512 "-" "Mozilla/5.0" "loja.test" "PT" {rt} "-"\n'


class LogFormatTests(unittest.TestCase):
    def test_new_format_appends_response_time_and_keeps_the_old_prefix(self):
        self.assertIn('$request_time "$upstream_response_time"', deploy.LOG_FORMAT_TEXT)
        old_line = appmetrics.OLD_LOG_FORMAT_TEXT.splitlines()[1].rstrip("';")
        self.assertTrue(deploy.LOG_FORMAT_TEXT.splitlines()[1].startswith(old_line))       # só se acrescenta no fim

    def test_every_reader_still_understands_old_and_new_lines(self):
        for line in (OLD, WITH_HOST, NEW):
            self.assertTrue(siteanalytics.LINE.match(line), line)
            self.assertTrue(screen.ACCESS_LINE.match(line), line)
            self.assertTrue(features.LOG_LINE.match(line), line)
        self.assertEqual(siteanalytics.LINE.match(NEW)[10], 'PT')                          # o país continua no mesmo grupo

    def test_parse_line_reads_status_and_response_time(self):
        self.assertEqual(appmetrics.parse_line(NEW), (200, 0.123))
        self.assertEqual(appmetrics.parse_line(OLD), (200, None))
        self.assertEqual(appmetrics.parse_line(WITH_HOST), (200, None))
        self.assertEqual(appmetrics.parse_line(access(502, '-')), (502, None))
        self.assertIsNone(appmetrics.parse_line('lixo'))

    def test_connections_held_open_count_but_do_not_skew_response_time(self):
        self.assertEqual(appmetrics.parse_line(access(200, '25.004', '/api/ifoo/public/version?wait=25&v=3')), (200, None))
        self.assertEqual(appmetrics.parse_line(access(200, '30.000', '/admin/changes?since=1&wait=30')), (200, None))
        self.assertEqual(appmetrics.parse_line(access(101, '600.0', '/ws')), (101, None))
        self.assertEqual(appmetrics.parse_line(access(200, '0.010', '/api/events/list')), (200, 0.01))   # só o caminho exato
        self.assertEqual(appmetrics.parse_line(access(200, '0.020', '/waiting?page=1')), (200, 0.02))

    def test_old_format_on_the_server_is_upgraded_and_validated(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'xdc-00-logformat.conf'
            path.write_text(appmetrics.OLD_LOG_FORMAT_TEXT)
            calls = []
            with patch.object(deploy, 'LOG_FORMAT', path), patch.object(system, 'LINUX', True), \
                    patch.object(system, 'capabilities', return_value={'privileged': True, 'systemd': True}), \
                    patch.object(system, 'run', side_effect=lambda args, **k: calls.append(args) or ''):
                self.assertTrue(appmetrics.ensure_log_format())
                self.assertEqual(path.read_text(), deploy.LOG_FORMAT_TEXT)
                self.assertIn(['nginx', '-t'], calls)
                self.assertIn(['systemctl', 'reload', 'nginx'], calls)
                self.assertFalse(appmetrics.ensure_log_format())                          # já atualizado: nada a fazer
            path.write_text('# escrito à mão\n')
            with patch.object(deploy, 'LOG_FORMAT', path), patch.object(system, 'LINUX', True), \
                    patch.object(system, 'capabilities', return_value={'privileged': True, 'systemd': True}):
                self.assertFalse(appmetrics.ensure_log_format())                          # um formato que não é o do painel fica
            self.assertEqual(path.read_text(), '# escrito à mão\n')


class LogTailTests(unittest.TestCase):
    def test_reads_only_new_complete_lines_and_follows_rotation(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / 'xdc-loja.access.log'
            log.write_text(access() * 3)
            tail = appmetrics.LogTail()
            self.assertEqual(tail.lines(log), [])                                         # primeira vez: começa no fim
            with open(log, 'a') as f:
                f.write(access(500) + access(200)[:20])                                     # a última linha ainda vai a meio
            got = tail.lines(log)
            self.assertEqual([appmetrics.parse_line(x)[0] for x in got], [500])
            with open(log, 'a') as f:
                f.write(access(200)[20:] + access(404))
            self.assertEqual([appmetrics.parse_line(x)[0] for x in tail.lines(log)], [200, 404])
            with open(log, 'a') as f:
                f.write(access(201))
            log.rename(Path(f'{log}.1'))                                                    # o logrotate rodou antes da leitura
            log.write_text(access(503))
            self.assertEqual(sorted(appmetrics.parse_line(x)[0] for x in tail.lines(log)), [201, 503])


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.logs, self.cgroup = root / 'logs', root / 'cgroup'
        self.logs.mkdir()
        self.unit = self.cgroup / 'system.slice' / 'xdc-site-loja.service'
        self.unit.mkdir(parents=True)
        self.site = {'id': 'loja', 'runtime': 'node', 'port': 3100}

    def tearDown(self):
        self.tmp.cleanup()

    def cgroup_values(self, usec, memory, pids):
        (self.unit / 'cpu.stat').write_text(f'usage_usec {usec}\nuser_usec 1\nsystem_usec 1\n')
        (self.unit / 'memory.current').write_text(f'{memory}\n')
        (self.unit / 'pids.current').write_text(f'{pids}\n')

    def test_cpu_memory_requests_errors_and_response_times(self):
        log = self.logs / 'xdc-loja.access.log'
        log.write_text('')
        collector = appmetrics.Collector()
        with patch.object(appmetrics, 'CGROUP', self.cgroup), patch.object(features, 'NGINX_LOGS', self.logs):
            self.cgroup_values(1_000_000, 50 * 2 ** 20, 7)
            first = collector.sample([self.site], now=1000)['loja']
            self.assertIsNone(first['cpu'])                                               # precisa de duas leituras
            self.assertEqual((first['mem'], first['tasks']), (50 * 2 ** 20, 7))
            self.assertIsNone(first['req'])
            with open(log, 'a') as f:
                f.write(''.join(access(200, '0.100') for _ in range(18)) + access(500, '0.900') + access(502, '-'))
            self.cgroup_values(31_000_000, 60 * 2 ** 20, 9)
            p = collector.sample([self.site], now=1060)['loja']
        self.assertEqual(p['cpu'], 50.0)                                                    # 30 s de CPU em 60 s = meio núcleo
        self.assertEqual((p['mem'], p['tasks']), (60 * 2 ** 20, 9))
        self.assertEqual((p['req'], p['err']), (20.0, 2.0))
        self.assertEqual(p['rt'], 142.1)                                                    # (18 × 100 + 900) / 19 ms
        self.assertEqual(p['p95'], 900.0)

    def test_routed_paths_count_for_the_project_that_serves_them(self):
        """«Caminhos»: /api/tim do domínio público é servido pela API só interna, que não tem registo próprio."""
        log = self.logs / 'xdc-api.access.log'
        log.write_text('')
        public = {'id': 'api', 'runtime': 'node', 'port': 4100, 'routes': [{'path': '/api', 'site': 'old'}, {'path': '/api/tim', 'site': 'net'}]}
        sites = [public, {'id': 'net', 'runtime': 'app', 'access': 'internal'}, {'id': 'old', 'runtime': 'node'}, {'id': 'other', 'runtime': 'node'}]
        collector = appmetrics.Collector()
        with patch.object(appmetrics, 'CGROUP', self.cgroup), patch.object(features, 'NGINX_LOGS', self.logs):
            collector.sample(sites, now=0)
            with open(log, 'a') as f:
                f.write(access(200, '0.010', '/api/tim/auth/me?x=1') + access(500, '0.030', '/api/tim') + access(200, '0.100', '/api/timeline')
                        + access(200, '0.200', '/status') + access(200, '0.300', '/api/caldeira/x'))
            p = collector.sample(sites, now=60)
        self.assertEqual((p['net']['req'], p['net']['err'], p['net']['rt']), (2.0, 1.0, 20.0))          # /api/tim e /api/tim/…
        self.assertEqual((p['old']['req'], p['old']['rt']), (2.0, 200.0))                              # /api/timeline e /api/caldeira: /api
        self.assertEqual(p['api']['req'], 1.0)                                                          # /status fica no próprio site
        self.assertIsNone(p['other']['req'])                                                           # sem registo nem caminhos
        self.assertEqual(appmetrics.served_by(appmetrics.route_table(sites)['api'], '/api/tim'), 'net')

    def test_static_sites_have_requests_but_no_process(self):
        (self.logs / 'xdc-www.access.log').write_text('')
        collector = appmetrics.Collector()
        with patch.object(appmetrics, 'CGROUP', self.cgroup), patch.object(features, 'NGINX_LOGS', self.logs):
            collector.sample([{'id': 'www', 'runtime': 'static'}], now=0)
            p = collector.sample([{'id': 'www', 'runtime': 'static'}], now=30)['www']
        self.assertEqual(p['req'], 0.0)
        self.assertIsNone(p['cpu'])
        self.assertIsNone(p['mem'])

    def test_docker_projects_use_docker_stats_grouped_by_compose_project(self):
        outputs = {'ps': 'abc123\txdc-loja\ndef456\txdc-loja\nfff000\toutro\n', 'stats': 'abc123\t12.5%\t100MiB / 2GiB\t5\ndef456\t2.5%\t1.5GiB / 2GiB\t3\nfff000\t9%\t1MiB / 2GiB\t1\n'}
        with patch.object(system, 'LINUX', True), patch.object(appmetrics.shutil, 'which', return_value='/usr/bin/docker'), \
                patch.object(system, 'run', side_effect=lambda args, **k: outputs['ps' if args[1] == 'ps' else 'stats']):
            usage = appmetrics.docker_usage()
        self.assertEqual(usage['xdc-loja'], {'cpu': 15.0, 'mem': 100 * 2 ** 20 + int(1.5 * 2 ** 30), 'tasks': 8})


class StorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shared_session()
        appmetrics.ensure_schema()

    def setUp(self):
        store.execute('DELETE FROM app_metrics')

    def fill(self, site, now, minutes):
        base = int(now // 60 * 60)
        for i in range(minutes):
            t = base - i * 60
            appmetrics.write_points({site: {'cpu': 10.0 + (i % 2) * 10, 'mem': 1000.0, 'tasks': 3, 'req': 6.0, 'err': 1.0 if i % 3 == 0 else 0.0, 'rt': 100.0, 'p95': 200.0 + i}}, t)
        return base

    def test_downsampling_retention_and_ranges(self):
        now = 1_800_000_000
        self.fill('loja', now, 3 * 60)
        appmetrics.write_points({'loja': {'cpu': 99.0}}, now - 3 * 86400)                  # mais velho do que 48 h
        appmetrics.downsample(now)
        rows = {r['res']: r['n'] for r in store.query('SELECT res, COUNT(*) AS n FROM app_metrics WHERE site=? GROUP BY res', ('loja',))}
        self.assertEqual(rows[60], 180)                                                      # o ponto antigo de 1 minuto foi apagado
        self.assertGreaterEqual(rows[900], 11)
        self.assertGreaterEqual(rows[3600], 2)
        quarter = store.query('SELECT * FROM app_metrics WHERE site=? AND res=900 ORDER BY t DESC LIMIT 1 OFFSET 1', ('loja',))[0]
        self.assertAlmostEqual(quarter['cpu'], 15.0, delta=0.7)
        self.assertEqual(quarter['req'], 6.0)
        appmetrics.downsample(now)                                                           # idempotente
        self.assertEqual(rows[900], store.query('SELECT COUNT(*) AS n FROM app_metrics WHERE site=? AND res=900', ('loja',))[0]['n'])

        hour = appmetrics.series('loja', '1h', now=now)
        self.assertEqual(len(hour['times']), 60)
        self.assertEqual(hour['summary']['requests'], 360)                                   # 6 por minuto durante 60 minutos
        self.assertEqual(hour['summary']['rt_avg'], 100.0)
        self.assertEqual(hour['summary']['cpu_max'], 20.0)
        self.assertEqual(hour['latest']['t'], int(now // 60 * 60))
        week = appmetrics.series('loja', '7d', now=now)
        self.assertEqual(len(week['times']), 7 * 24)
        self.assertEqual(sum(1 for v in week['req'] if v is not None), 4)                    # 3 horas + o minuto da hora atual
        self.assertAlmostEqual(week['summary']['requests'], 3 * 60 * 6, delta=6 * 15)
        self.assertTrue(week['has']['cpu'] and week['has']['rt'])

    def test_overview_ranks_projects_and_forget_deletes_everything(self):
        now = time.time()
        store.save_site(config(id='metrics-a', name='A'))
        store.save_site(config(id='metrics-b', name='B'))
        try:
            self.fill('metrics-a', now, 30)
            appmetrics.write_points({'metrics-b': {'cpu': 80.0, 'mem': 5000.0}}, now // 60 * 60)
            o = appmetrics.overview('1h', now=now)
            self.assertEqual([x['id'] for x in o['sites']], ['metrics-b', 'metrics-a'])
            a = o['sites'][1]
            self.assertEqual(a['requests'], 180)
            self.assertEqual(len(a['spark_cpu']), len(o['times']))
            appmetrics.forget('metrics-a')
            self.assertFalse(store.query('SELECT 1 FROM app_metrics WHERE site=?', ('metrics-a',)))
        finally:
            store.execute("DELETE FROM sites WHERE id IN ('metrics-a','metrics-b')")
        appmetrics.prune_orphans()
        self.assertFalse(store.query('SELECT 1 FROM app_metrics'))

    def test_tick_writes_one_point_per_site(self):
        store.save_site(config(id='metrics-tick'))
        try:
            with patch.object(appmetrics, 'COLLECTOR') as fake, patch.object(appmetrics, 'ensure_log_format'):
                fake.sample.return_value = {'metrics-tick': {'cpu': 1.0, 'mem': 2.0, 'tasks': 1, 'req': None, 'err': None, 'rt': None, 'p95': None}}
                appmetrics.tick(now=1_800_000_030)
            row = store.query('SELECT * FROM app_metrics WHERE site=? AND res=60', ('metrics-tick',))
            self.assertEqual((row[0]['t'], row[0]['cpu']), (1_800_000_000, 1.0))
        finally:
            store.execute("DELETE FROM sites WHERE id='metrics-tick'")


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = shared_session()
        cls.client = s['client']
        store.save_site(config(id='metrics-api', runtime='node', port=3150))

    @classmethod
    def tearDownClass(cls):
        store.execute("DELETE FROM sites WHERE id='metrics-api'")
        appmetrics.forget('metrics-api')

    def test_site_metrics_and_overview(self):
        appmetrics.write_points({'metrics-api': {'cpu': 12.0, 'mem': 1024.0, 'tasks': 2, 'req': 3.0, 'err': 0.0, 'rt': 40.0, 'p95': 90.0}}, time.time() // 60 * 60)
        r = self.client.get('/api/sites/metrics-api/metrics?range=1h')
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertEqual(data['process'], 'systemd')
        self.assertEqual(data['latest']['cpu'], 12.0)
        self.assertIn(12.0, data['cpu'])
        for rng in appmetrics.RANGES:
            self.assertEqual(self.client.get(f'/api/sites/metrics-api/metrics?range={rng}').status_code, 200, rng)
        self.assertEqual(self.client.get('/api/sites/metrics-api/metrics?range=2y').status_code, 400)
        self.assertEqual(self.client.get('/api/sites/nao-existe/metrics').status_code, 404)
        o = self.client.get('/api/metrics/apps?range=24h')
        self.assertEqual(o.status_code, 200, o.text)
        self.assertIn('sites', o.json())


if __name__ == '__main__':
    unittest.main()
