"""Auditoria de segurança por projeto: verificações de rede (com respostas simuladas), leitura das ferramentas de dependências,
pontuação, cache e API."""
import json
import unittest
from unittest import mock

import httpx

try:
    from test_panel import config, shared_session  # define a pasta de dados temporária antes de importar o painel
except ImportError:
    from tests.test_panel import config, shared_session
from server import siteaudit, store

INDEX = b'<!doctype html><html><head><title>App</title></head><body><div id="root"></div></body></html>'
GOOD_HEADERS = {'strict-transport-security': 'max-age=31536000; includeSubDomains', 'content-security-policy': "default-src 'self'; frame-ancestors 'self'",
                'x-content-type-options': 'nosniff', 'referrer-policy': 'strict-origin-when-cross-origin', 'permissions-policy': 'camera=()', 'server': 'nginx'}


def good(request):
    if request.url.scheme == 'http':
        return httpx.Response(301, headers={'location': f'https://{request.url.host}/'})
    headers = {**GOOD_HEADERS, 'set-cookie': 'sid=1; Path=/; Secure; HttpOnly; SameSite=Lax'}
    return httpx.Response(200, headers=headers, content=INDEX)        # site de página única: tudo devolve o index.html


def bad(request):
    if request.url.path == '/.env':
        return httpx.Response(200, content=b'DB_PASSWORD=segredo\n')
    if request.url.path == '/.git/HEAD':
        return httpx.Response(200, content=b'ref: refs/heads/main\n')
    if request.url.path != '/':
        return httpx.Response(404, content=b'not found')
    return httpx.Response(200, headers={'server': 'nginx/1.22.1', 'x-powered-by': 'Express', 'set-cookie': 'sid=1; Path=/'}, content=INDEX)


def offline(request):
    return httpx.Response(503, headers={'x-xdc-offline': '1'}, content=INDEX)


def run(handler, url='https://loja.pt'):
    factory = lambda follow=False: httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=follow)
    cert = siteaudit.item('cert', 'HTTPS', 'Validade do certificado', 'ok', 'simulado')
    with mock.patch.object(siteaudit, '_client', factory), mock.patch.object(siteaudit, 'check_certificate', return_value=cert):
        return {i['id']: i for i in siteaudit.network_checks(url)}


class NetworkTests(unittest.TestCase):
    def test_well_configured_site_is_all_green(self):
        items = run(good)
        for cid in ('https', 'redirect', 'hsts', 'csp', 'nosniff', 'frame', 'referrer', 'permissions', 'banner', 'cookies', 'exposed', 'cert'):
            self.assertEqual(items[cid]['status'], 'ok', (cid, items[cid]))
            self.assertEqual(items[cid]['fix'], '')

    def test_problems_are_reported_with_how_to_fix(self):
        items = run(bad)
        self.assertEqual(items['redirect']['status'], 'bad')
        self.assertEqual(items['hsts']['status'], 'bad')
        self.assertEqual(items['nosniff']['status'], 'warn')
        self.assertEqual(items['frame']['status'], 'warn')
        self.assertEqual(items['banner']['status'], 'warn')
        self.assertIn('nginx/1.22.1', items['banner']['detail'])
        self.assertIn('X-Powered-By', items['banner']['detail'])
        self.assertEqual(items['cookies']['status'], 'bad')                  # sem Secure
        self.assertEqual(items['exposed']['status'], 'bad')
        self.assertIn('/.env', items['exposed']['detail'])
        self.assertIn('/.git/HEAD', items['exposed']['detail'])
        self.assertNotIn('/composer.json', items['exposed']['detail'])
        self.assertTrue(all(i['fix'] for i in items.values() if i['status'] in ('warn', 'bad')))

    def test_short_hsts_and_report_only_csp_are_warnings(self):
        def handler(request):
            if request.url.scheme == 'http':
                return httpx.Response(302, headers={'location': 'https://loja.pt/'})
            return httpx.Response(200, headers={'strict-transport-security': 'max-age=300', 'content-security-policy-report-only': "default-src 'self'"}, content=INDEX)
        items = run(handler)
        self.assertEqual((items['hsts']['status'], items['csp']['status'], items['redirect']['status']), ('warn', 'warn', 'warn'))

    def test_site_switched_off_in_the_panel_skips_header_checks(self):
        items = run(offline)
        self.assertEqual(items['headers']['status'], 'na')
        self.assertEqual(items['redirect']['status'], 'na')

    def test_no_public_address(self):
        items = siteaudit.network_checks(None)
        self.assertEqual([i['status'] for i in items], ['na'])


class ParsingTests(unittest.TestCase):
    def test_npm_audit_json(self):
        out = json.dumps({'auditReportVersion': 2, 'metadata': {'vulnerabilities': {'info': 0, 'low': 1, 'moderate': 2, 'high': 0, 'critical': 1, 'total': 4}}})
        self.assertEqual(siteaudit.npm_counts('npm warn x\n' + out), {'critical': 1, 'high': 0, 'moderate': 2, 'low': 1})
        item = siteaudit._severity_item('deps-npm', 'Pacotes npm', siteaudit.npm_counts(out), 'npm audit', 'fix')
        self.assertEqual(item['status'], 'bad')
        with self.assertRaises(ValueError):
            siteaudit.npm_counts(json.dumps({'error': {'summary': 'sem rede'}}))

    def test_dotnet_vulnerable_text(self):
        text = '''The following sources were used:
   https://api.nuget.org/v3/index.json

Project `Loja` has the following vulnerable packages
   [net8.0]:
   Top-level Package                 Requested   Resolved   Severity   Advisory URL
   > System.Text.Json                8.0.0       8.0.0      High       https://github.com/advisories/GHSA-1
   > Newtonsoft.Json                 12.0.1      12.0.1     Moderate   https://github.com/advisories/GHSA-2
'''
        self.assertEqual(siteaudit.dotnet_counts(text), {'critical': 0, 'high': 1, 'moderate': 1, 'low': 0})
        self.assertEqual(siteaudit.dotnet_counts("The given project `Loja` has no vulnerable packages given the current sources."), {'critical': 0, 'high': 0, 'moderate': 0, 'low': 0})

    def test_dependency_checks_for_dotnet_and_composer(self):
        from pathlib import Path
        release = Path('/srv/x/release')
        def find(root, pattern, depth=3):
            return [release / 'Loja.csproj'] if pattern == '*.csproj' else [release / 'composer.lock'] if pattern == 'composer.lock' else []
        def as_site(site, args, cwd, timeout=60):
            return '   > System.Text.Json   8.0.0   8.0.0   High   https://x' if args[0] == 'dotnet' else json.dumps({'advisories': {}})
        with mock.patch.object(siteaudit.system, 'LINUX', True), mock.patch.object(siteaudit, '_release', return_value=release), \
                mock.patch.object(siteaudit, '_find', find), mock.patch.object(siteaudit, '_as_site', as_site), \
                mock.patch.object(siteaudit.shutil, 'which', return_value='/usr/bin/x'):
            items = {i['id']: i for i in siteaudit.dependency_checks({'id': 'loja'})}
        self.assertEqual(items['deps-dotnet']['status'], 'bad')
        self.assertEqual(items['deps-dotnet']['title'], 'Pacotes NuGet (.NET)')
        self.assertEqual(items['deps-composer']['status'], 'ok')

    def test_composer_audit_json(self):
        out = json.dumps({'advisories': {'guzzlehttp/guzzle': [{'severity': 'medium'}, {'severity': 'critical'}]}, 'abandoned': {}})
        self.assertEqual(siteaudit.composer_counts(out), {'critical': 1, 'high': 0, 'moderate': 1, 'low': 0})
        self.assertEqual(siteaudit.composer_counts(json.dumps({'advisories': []})), {'critical': 0, 'high': 0, 'moderate': 0, 'low': 0})

    def test_score_ignores_unavailable_checks(self):
        items = [siteaudit.item('a', 'g', 'a', 'ok', ''), siteaudit.item('b', 'g', 'b', 'warn', ''), siteaudit.item('c', 'g', 'c', 'bad', ''), siteaudit.item('d', 'g', 'd', 'na', '')]
        self.assertEqual(siteaudit.score(items), 50)
        self.assertIsNone(siteaudit.score(items[3:]))
        self.assertEqual([siteaudit.grade(v) for v in (95, 80, 65, 45, 10, None)], ['A', 'B', 'C', 'D', 'F', '—'])


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = shared_session()
        cls.client, cls.headers = s['client'], {'x-csrf-token': s['csrf']}

    def setUp(self):
        store.save_site(config(id='auditado', name='Auditado', domain='auditado.pt', deployed_at=1))
        for key in ('ops:uptime', 'health:sites', 'siteaudit:auditado'):
            store.execute('DELETE FROM settings WHERE key=?', (key,))
        self.addCleanup(lambda: store.execute('DELETE FROM sites WHERE id=?', ('auditado',)))

    def test_audit_is_cached_and_served_by_the_api(self):
        net = [siteaudit.item('https', 'HTTPS', 'HTTPS acessível', 'ok', 'x')]
        with mock.patch.object(siteaudit, 'network_checks', return_value=net), mock.patch.object(siteaudit.system, 'LINUX', False):
            result = siteaudit.audit(store.site('auditado'), lambda m: None)
        ids = {i['id']: i['status'] for i in result['items']}
        self.assertEqual(ids['deps'], 'na')                                  # fora do Linux: indisponível, não conta
        self.assertEqual(ids['perms'], 'na')
        self.assertEqual(ids['uptime'], 'warn')                              # ninguém vigia o site
        self.assertEqual(result['score'], 75)
        body = self.client.get('/api/sites/auditado/security').json()
        self.assertEqual(body['audit']['score'], 75)
        self.assertFalse(body['running'])
        summary = self.client.get('/api/security/sites').json()
        self.assertEqual(next(r for r in summary['sites'] if r['id'] == 'auditado')['grade'], 'B')

    def test_monitoring_item_follows_the_project_monitors(self):
        store.set_setting('ops:uptime', [{'id': 'cccccccc', 'name': 'a', 'kind': 'http', 'target': 'https://auditado.pt/', 'interval': 2, 'enabled': False}])
        self.addCleanup(lambda: store.execute('DELETE FROM settings WHERE key=?', ('ops:uptime',)))
        self.assertEqual(siteaudit.monitoring_check(store.site('auditado'))['status'], 'warn')
        store.set_setting('ops:uptime', [{'id': 'cccccccc', 'name': 'a', 'kind': 'http', 'target': 'https://auditado.pt/', 'interval': 2, 'enabled': True}])
        self.assertEqual(siteaudit.monitoring_check(store.site('auditado'))['status'], 'ok')

    def test_post_queues_a_job(self):
        queued = {}
        core = mock.Mock(enqueue=lambda kind, fn, unique=False: queued.update(kind=kind, fn=fn, unique=unique) or {'job_id': 'abc'})
        with mock.patch.object(siteaudit, '_core', return_value=core):
            r = self.client.post('/api/sites/auditado/security', headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json(), {'job_id': 'abc'})
        self.assertEqual((queued['kind'], queued['unique']), ('site.auditado.audit', True))
        with mock.patch.object(siteaudit, 'audit', return_value={'score': 1}) as audit:
            self.assertIsNone(queued['fn'](lambda m: None))                   # o trabalho corre a auditoria do projeto
        self.assertEqual(audit.call_args[0][0]['id'], 'auditado')
        self.assertEqual(self.client.post('/api/sites/nao-existe/security', headers=self.headers).status_code, 404)


if __name__ == '__main__':
    unittest.main()
