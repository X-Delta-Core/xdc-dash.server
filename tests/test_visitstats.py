"""0.9.1 · Visitas de todos os sites, guardadas para sempre a partir dos registos do Nginx."""
import gzip
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

try:
    from test_panel import shared_session
except ImportError:
    from tests.test_panel import shared_session
from server import features, store, visitstats

CHROME = 'Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/131.0 Safari/537.36'
IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) AppleWebKit/605.1.15 Version/17.0 Mobile Safari/604.1'


def line(ts, ip='203.0.113.7', path='/', code=200, ua=CHROME, ref='-', host='loja.test', country='PT'):
    stamp = time.strftime('%d/%b/%Y:%H:%M:%S +0000', time.gmtime(ts))
    return f'{ip} - - [{stamp}] "GET {path} HTTP/1.1" {code} 512 "{ref}" "{ua}" "{host}" "{country}"\n'


class VisitsTests(unittest.TestCase):
    def setUp(self):
        shared_session()
        self.tmp = tempfile.TemporaryDirectory()
        self.logs = Path(self.tmp.name)
        (store.DATA / 'visits.sqlite').unlink(missing_ok=True)
        for suffix in ('-wal', '-shm'):
            Path(str(store.DATA / 'visits.sqlite') + suffix).unlink(missing_ok=True)
        visitstats._last['at'] = 0
        self.sites = [{'id': 'loja', 'name': 'Loja', 'domain': 'loja.test', 'access': 'domain'},
                      {'id': 'blog', 'name': 'Blog', 'domain': 'blog.test', 'access': 'domain'}]
        self.patches = [mock.patch.object(features, 'NGINX_LOGS', self.logs), mock.patch.object(store, 'sites', return_value=self.sites),
                        mock.patch('server.zones.subdomains', return_value=[])]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def write(self, name, text, mode='a'):
        with open(self.logs / name, mode, encoding='utf-8') as f:
            f.write(text)

    def test_counts_all_sites_and_reads_only_what_is_new(self):
        now = time.time()
        self.write('xdc-loja.access.log', line(now - 60) + line(now - 50, path='/produtos') + line(now - 40, path='/app.js')
                   + line(now - 30, ip='198.51.100.1', ua=IPHONE, ref='https://www.google.com/search', country='BR')
                   + line(now - 20, ua='Googlebot/2.1') + line(now - 10, path='/x', code=502))
        self.write('xdc-blog.access.log', line(now - 30, host='blog.test', path='/post', ref='https://loja.test/'))
        self.assertEqual(visitstats.ingest(now), 7)
        s = visitstats.summary('24h', now=now)
        t = s['totals']
        self.assertEqual(t['requests'], 7)
        self.assertEqual(t['pageviews'], 4)                    # sem o .js, o robô e o 502
        self.assertEqual(t['visitors'], 2)                     # duas redes/navegadores diferentes
        self.assertEqual(t['new_visitors'], 2)
        self.assertEqual((t['errors'], t['bots']), (1, 1))
        self.assertEqual(dict(s['top']['country'])['BR'], 1)
        self.assertIn(['www.google.com'.removeprefix('www.'), 1], s['top']['ref'])
        self.assertIn('Direto', dict(s['top']['ref']))
        self.assertIn('Telemóvel', dict(s['top']['device']))
        self.assertEqual({r['site'] for r in s['sites']}, {'loja', 'blog'})
        # sem linhas novas: nada a somar (a posição de cada ficheiro fica guardada)
        self.assertEqual(visitstats.ingest(now), 0)
        self.write('xdc-loja.access.log', line(now - 5, path='/contactos'))
        self.assertEqual(visitstats.ingest(now), 1)
        self.assertEqual(visitstats.summary('24h', now=now)['totals']['pageviews'], 5)
        self.assertEqual(visitstats.summary('24h', site='blog', now=now)['totals']['pageviews'], 1)

    def test_first_read_includes_rotated_logs_and_all_time_keeps_them(self):
        now = time.time()
        old = now - 20 * 86400
        with gzip.open(self.logs / 'xdc-loja.access.log.2.gz', 'wt', encoding='utf-8') as f:
            f.write(line(old) + line(old + 10, path='/antigo'))
        self.write('xdc-loja.access.log.1', line(now - 3 * 86400))
        self.write('xdc-loja.access.log', line(now - 60))
        self.assertEqual(visitstats.ingest(now), 4)
        self.assertEqual(visitstats.summary('24h', now=now)['totals']['pageviews'], 1)
        self.assertEqual(visitstats.summary('7d', now=now)['totals']['pageviews'], 2)
        everything = visitstats.summary('all', now=now)
        self.assertEqual(everything['totals']['pageviews'], 4)
        self.assertEqual(everything['totals']['visitors'], 1)       # o mesmo visitante em dias diferentes
        self.assertEqual(everything['totals']['new_visitors'], 1)
        self.assertEqual(visitstats.summary('7d', now=now)['totals']['new_visitors'], 0)   # já tinha vindo há 20 dias

    def test_rotation_finishes_the_old_file_then_starts_the_new_one(self):
        now = time.time()
        self.write('xdc-loja.access.log', line(now - 100))
        visitstats.ingest(now)
        self.write('xdc-loja.access.log', line(now - 90, path='/a'))               # escrito antes de rodar
        os.replace(self.logs / 'xdc-loja.access.log', self.logs / 'xdc-loja.access.log.1')
        self.write('xdc-loja.access.log', line(now - 80, path='/b'), mode='w')
        self.assertEqual(visitstats.ingest(now), 2)
        self.assertEqual(visitstats.summary('24h', now=now)['totals']['pageviews'], 3)

    def test_viewers_only_see_networks_not_full_ips(self):
        now = time.time()
        self.write('xdc-loja.access.log', line(now - 10, ip='203.0.113.7') + line(now - 9, ip='203.0.113.9'))
        visitstats.ingest(now)
        self.assertEqual(visitstats.summary('24h', now=now, full_ips=False)['top']['ip'], [['203.0.113.0/24', 2]])
        self.assertEqual(len(visitstats.summary('24h', now=now)['top']['ip']), 2)

    def test_endpoint_and_bad_range(self):
        s = shared_session()
        self.assertEqual(s['client'].get('/api/visits/summary?range=24h').status_code, 200)
        self.assertEqual(s['client'].get('/api/visits/summary?range=1y').status_code, 400)
        self.assertEqual(s['client'].get('/api/visits/summary?site=nada').status_code, 404)


class CounterTests(unittest.TestCase):
    def test_sql_is_read_only_and_quotes_names(self):
        from server.dbexplorer import Target
        pg = Target('postgresql', 'xdc_main')
        sql = visitstats._counter_sql(pg, {'schema': 'public', 'table': 'users', 'column': 'created_at', 'kind': 'timestamp'}, 1000)
        self.assertEqual(sql, 'SELECT COUNT(*) AS total, SUM(CASE WHEN "created_at" >= to_timestamp(1000) THEN 1 ELSE 0 END) AS recent FROM "public"."users"')
        maria = Target('mariadb', 'loja')
        sql = visitstats._counter_sql(maria, {'table': 'orders', 'column': 'ts', 'kind': 'epoch_ms'}, 1000)
        self.assertIn('`ts` >= 1000000', sql)
        self.assertIn('FROM `orders`', sql)
        bad = visitstats._counter_sql(pg, {'table': 'a"; DROP TABLE x; --', 'column': 'c', 'kind': 'epoch'}, None)
        self.assertIn('"a""; DROP TABLE x; --"', bad)                       # o nome fica entre aspas: nunca é SQL

    def test_only_admins_add_counters(self):
        s = shared_session()
        r = s['client'].post('/api/visits/counters', json={'label': 'x', 'key': 'nada', 'db': 'a', 'table': 't', 'column': 'c'},
                             headers={'x-csrf-token': s['csrf']})
        self.assertEqual(r.status_code, 400)                                   # motor inválido (o admin chega à validação)
        self.assertEqual(s['client'].get('/api/visits/counters').json()['counters'], [])


if __name__ == '__main__':
    unittest.main()
