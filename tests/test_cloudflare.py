"""Testes da gestão na Cloudflare (sem rede: o cliente é substituído) e das ligações entre projetos."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

try:
    from test_panel import config, shared_session  # unittest discover -s tests
except ImportError:  # python -m unittest tests.test_cloudflare
    from tests.test_panel import config, shared_session
from server import accounts, cfmanage, cfsecurity, deploy, features, links, store, system, zones


class CloudflareCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = shared_session()

    def setUp(self):
        zones.save_zone({'name': 'exemplo.pt', 'mode': 'cloudflare', 'zone_id': 'z1', 'created': time.time(), 'tunnel': {'apex': True}})
        store.set_setting('cf:token:exemplo.pt', 'segredo-do-token-' + 'a' * 30)
        self.addCleanup(store.execute, 'DELETE FROM zones WHERE name=?', ('exemplo.pt',))
        self.calls = []

    def cf(self, answers=None, denied=()):
        def fake(method, path, token, **kwargs):
            self.calls.append((method, path, kwargs.get('json')))
            if any(part in path for part in denied):
                raise ValueError('A Cloudflare recusou o pedido: Authentication error')
            for part, value in (answers or {}).items():
                if path.endswith(part):
                    return value
            if path == '/zones/z1':
                return {'account': {'id': 'acc'}}
            return []
        return patch.object(zones, 'cf', fake)

    def api(self, method, url, **kwargs):
        return self.session['client'].request(method, '/api/cloudflare/zones/exemplo.pt' + url, headers={'X-CSRF-Token': self.session['csrf']}, **kwargs)


class CloudflareTests(CloudflareCase):
    def test_missing_permissions_are_named_and_the_token_never_leaves(self):
        with self.cf(denied=('cfd_tunnel',)), patch.object(cfmanage, 'analytics_data', lambda z, t, d: {}):
            response = self.api('GET', '/permissions')
        found = {c['key']: c for c in response.json()['capabilities']}
        self.assertEqual((found['dns']['ok'], found['tunnel']['ok'], found['purge']['ok']), (True, False, None))
        self.assertIn('Conta · Cloudflare Tunnel · Editar', found['tunnel']['detail'])
        self.assertNotIn('segredo-do-token', response.text)

    def test_only_known_settings_and_own_urls_are_sent(self):
        with self.cf():
            self.assertEqual(self.api('PATCH', '/settings', json={'key': 'ssl', 'value': 'strict'}).status_code, 200)
            self.assertEqual(self.api('PATCH', '/settings', json={'key': 'ssl', 'value': 'qualquer'}).status_code, 400)
            self.assertEqual(self.api('POST', '/purge', json={'urls': ['https://outro.pt/x']}).status_code, 400)
            self.assertEqual(self.api('POST', '/purge', json={'urls': []}).status_code, 200)
        self.assertEqual(self.calls[-1], ('POST', '/zones/z1/purge_cache', {'purge_everything': True}))

    def test_publishing_purges_only_that_address(self):
        logs = []
        with self.cf():
            cfmanage.purge_after_deploy(config(domain='exemplo.pt'), logs.append)
            cfmanage.purge_after_deploy(config(domain='outro.pt'), logs.append)
        self.assertEqual(self.calls, [('POST', '/zones/z1/purge_cache', {'hosts': ['exemplo.pt', 'www.exemplo.pt']})])
        with self.cf(denied=('purge_cache',)):
            cfmanage.purge_after_deploy(config(domain='loja.exemplo.pt'), logs.append)
        self.assertIn('Cache Purge', logs[-1])

    def test_dns_records_are_validated(self):
        body = cfmanage.dns_body(cfmanage.DnsIn(type='a', name='@', content='93.184.216.34', proxied=True), 'exemplo.pt')
        self.assertEqual((body['name'], body['proxied']), ('exemplo.pt', True))
        self.assertEqual(cfmanage.dns_body(cfmanage.DnsIn(type='MX', name='@', content='mx.exemplo.pt'), 'exemplo.pt')['priority'], 10)
        for bad in ({'type': 'A', 'name': 'x', 'content': '100.122.114.117', 'proxied': True}, {'type': 'A', 'name': 'x', 'content': 'nao-e-ip'}, {'type': 'NS', 'name': 'x', 'content': 'y'}):
            with self.assertRaises(Exception):
                cfmanage.dns_body(cfmanage.DnsIn(**bad), 'exemplo.pt')

    def test_the_tunnel_record_is_protected(self):
        record = {'id': 'r1', 'type': 'CNAME', 'name': '*.exemplo.pt', 'content': 't.cfargotunnel.com', 'comment': 'XDC Control tunnel'}
        with self.cf({'/dns_records/r1': record}):
            self.assertEqual(self.api('DELETE', '/dns/r1').status_code, 409)
        self.assertNotIn('DELETE', [m for m, _, _ in self.calls])

    def test_rules_never_lock_out_the_server_itself(self):
        self.assertEqual(cfmanage.rule_target('pt'), ('country', 'PT'))
        self.assertEqual(cfmanage.rule_target('203.0.113.9/24'), ('ip_range', '203.0.113.0/24'))
        with self.cf(), patch.object(features, 'server_ips', lambda: ['203.0.113.7']), patch.object(features, 'external_ip', lambda: None):
            self.assertEqual(self.api('POST', '/rules', json={'mode': 'block', 'value': '203.0.113.7'}).status_code, 409)
            self.assertEqual(self.api('POST', '/rules', json={'mode': 'block', 'value': '198.51.100.4'}).status_code, 200)

    def test_email_login_needs_someone_allowed_and_only_removes_its_own(self):
        body = cfmanage.access_body(cfmanage.AccessIn(host='admin.exemplo.pt', emails=['a@exemplo.pt']), 'exemplo.pt')
        self.assertEqual(body['policies'][0]['include'], [{'email': {'email': 'a@exemplo.pt'}}])
        with self.assertRaises(Exception):
            cfmanage.access_body(cfmanage.AccessIn(host='admin.exemplo.pt'), 'exemplo.pt')
        apps = [{'id': 'x1', 'name': 'Outra', 'domain': 'admin.exemplo.pt'}]
        with self.cf({'/access/apps': apps}):
            self.assertEqual(self.api('DELETE', '/access/x1').status_code, 404)

    def test_only_administrators_change_cloudflare(self):
        self.assertTrue(accounts.forbidden_for('operator', 'POST', '/api/cloudflare/zones/exemplo.pt/purge'))
        self.assertTrue(accounts.forbidden_for('operator', 'POST', '/api/runtimes/dotnet/check'))


class SecurityTests(CloudflareCase):
    def test_token_link_only_asks_for_what_the_panel_uses(self):
        url = self.session['client'].get('/api/cloudflare/zones/token-guide').json()['url']
        keys = json.loads(parse_qs(urlsplit(url).query)['permissionGroupKeys'][0])
        self.assertEqual({k['key'] for k in keys}, {'zone', 'dns', 'zone_settings', 'cache', 'firewall_services', 'analytics', 'ssl_and_certificates'})
        self.assertIn({'key': 'zone', 'type': 'read'}, keys)

    def test_an_empty_phase_is_not_a_missing_permission(self):
        def fake(method, path, token, **kwargs):
            self.calls.append((method, path, kwargs.get('json')))
            if method == 'GET':
                raise ValueError('A Cloudflare recusou o pedido: could not find entrypoint ruleset in the zone phase')
            return {}

        with patch.object(zones, 'cf', fake):
            cfmanage.probe(zones.get_zone('exemplo.pt'), 'token', 'waf')
            self.assertEqual(self.api('POST', '/waf', json={'preset': 'probes', 'action': 'block'}).status_code, 200)
        method, path, body = self.calls[-1]
        self.assertEqual((method, path.rsplit('/', 3)[-2]), ('PUT', 'http_request_firewall_custom'))
        self.assertIn('/.env', body['rules'][0]['expression'])

    def test_rules_are_built_only_from_validated_parts(self):
        rule = cfsecurity.waf_rule(cfsecurity.WafIn(preset='countries', action='block', host='api.exemplo.pt', path='/admin', countries=['pt', 'es']), 'exemplo.pt')
        self.assertEqual(rule['expression'], 'http.host eq "api.exemplo.pt" and starts_with(http.request.uri.path, "/admin") and not ip.src.country in {"ES" "PT"}')
        for bad in ({'preset': 'area', 'host': 'outro.pt'}, {'preset': 'area', 'path': '/a") or true or ("'}, {'preset': 'area'}, {'preset': 'countries', 'path': '/a', 'countries': ['xxx']}, {'preset': 'probes', 'action': 'skip'}):
            with self.assertRaises(Exception):
                cfsecurity.waf_rule(cfsecurity.WafIn(**bad), 'exemplo.pt')
        limit = cfsecurity.rate_rule(cfsecurity.RateIn(path='/api/auth/', requests=20), 'exemplo.pt')['ratelimit']
        self.assertEqual((limit['period'], limit['mitigation_timeout']), (10, 10))
        self.assertEqual(cfsecurity.cache_rule(cfsecurity.CacheIn(preset='bypass', host='api.exemplo.pt'), 'exemplo.pt')['action_parameters'], {'cache': False})

    def test_rules_made_outside_the_panel_are_left_alone(self):
        with self.cf({'/entrypoint': {'id': 'rs', 'rules': [{'id': 'minha', 'description': 'Feita à mão', 'action': 'block', 'expression': 'true'}]}}):
            self.assertEqual(self.api('DELETE', '/rulesets/waf/minha').status_code, 404)
        self.assertNotIn('DELETE', [m for m, _, _ in self.calls])

    def test_the_recommended_profile_never_lowers_a_strict_connection(self):
        for mode, sent in (('strict', False), ('flexible', True)):
            self.calls.clear()
            with self.cf({'/settings/ssl': {'value': mode}}):
                self.assertEqual(self.api('POST', '/profile', json={'profile': 'recommended'}).status_code, 200)
            self.assertEqual(any(m == 'PATCH' and p.endswith('/settings/ssl') for m, p, _ in self.calls), sent)

    def test_diagnosis_offers_fixes_and_survives_missing_permissions(self):
        answers = {'/settings/ssl': {'value': 'off'}, '/settings/always_use_https': {'value': 'on'}, '/settings/min_tls_version': {'value': '1.2'},
                   '/settings/security_level': {'value': 'medium'}, '/settings/development_mode': {'value': 'off'}, '/entrypoint': {'id': 'rs', 'rules': []}}
        with self.cf(answers, denied=('dnssec', 'cfd_tunnel')):
            report = self.api('GET', '/health').json()
        checks = {c['key']: c for c in report['checks']}
        self.assertEqual(checks['ssl']['fix'], {'type': 'setting', 'key': 'ssl', 'value': 'full'})
        self.assertIsNone(checks['https']['fix'])
        self.assertIsNone(checks['dnssec']['ok'])
        self.assertTrue(0 < report['score'] < 100)

    def test_statistics_group_countries_and_events_name_the_busiest_ip(self):
        groups = [{'dimensions': {'when': 'd'}, 'sum': {'requests': 3, 'countryMap': [{'clientCountryName': 'PT', 'requests': 3}]}, 'uniq': {'uniques': 1}}] * 2
        with patch.object(cfmanage, 'graphql', lambda *a: {'viewer': {'zones': [{'series': groups}]}}):
            data = cfmanage.analytics_data(zones.get_zone('exemplo.pt'), 't', 1)
        self.assertEqual((data['hourly'], data['totals']['requests'], data['countries'][0]['requests']), (True, 6, 6))
        events = [{'clientIP': ip, 'action': 'block', 'clientCountryName': 'NL'} for ip in ('1.1.1.1', '2.2.2.2', '2.2.2.2')]
        with patch.object(cfmanage, 'graphql', lambda *a: {'viewer': {'zones': [{'events': events}]}}):
            found = self.api('GET', '/events').json()
        self.assertEqual(found['ips'][0], {'name': '2.2.2.2', 'count': 2})

    def test_scans_are_unlisted_and_limited_to_the_domain(self):
        sent = []
        with self.cf(), patch.object(cfsecurity, '_scanner', lambda m, p, t, **k: sent.append(k.get('json')) or (200, {'uuid': 'abc'})):
            self.assertEqual(self.api('POST', '/scan', json={'url': 'https://outro.pt/'}).status_code, 400)
            self.assertEqual(self.api('POST', '/scan', json={'url': 'https://exemplo.pt/?chave=1'}).status_code, 400)
            self.assertEqual(self.api('POST', '/scan', json={'url': 'https://exemplo.pt/'}).json(), {'id': 'abc'})
        self.assertEqual(sent, [{'url': 'https://exemplo.pt/', 'visibility': 'Unlisted'}])


class LinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = shared_session()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for patcher in (patch.object(deploy, 'ROOT', Path(folder.name)), patch.object(system, 'require_linux', lambda: None), patch.object(deploy, 'own_environment', lambda s: None)):
            patcher.start()
            self.addCleanup(patcher.stop)
        for site in (config(id='frente', runtime='node', domain='frente.exemplo.pt', port=3100),
                     config(id='motor', runtime='app', domain='api.exemplo.pt', components=[{'id': 'api', 'kind': 'dotnet', 'path': '/', 'port': 5080, 'dir': '.'}])):
            store.save_site(site)
            self.addCleanup(store.execute, 'DELETE FROM sites WHERE id=?', (site['id'],))

    def test_projects_offer_an_internal_and_a_public_address(self):
        found = self.session['client'].get('/api/sites/frente/neighbors').json()['projects']
        motor = next(p for p in found if p['id'] == 'motor')
        self.assertEqual((motor['internal'], motor['public']), ('http://127.0.0.1:5080', 'https://api.exemplo.pt'))

    def test_checking_links_reports_status_without_the_values(self):
        deploy.save_environment(store.site('frente'), {'API_URL': 'https://utilizador:segredo@api.exemplo.pt/v1?chave=abc', 'OUTRA': 'texto'})

        class Answer:
            status_code = 401

        with patch.object(links.httpx, 'get', lambda *a, **k: Answer()):
            response = self.session['client'].post('/api/sites/frente/check-links', headers={'X-CSRF-Token': self.session['csrf']})
        result = response.json()['results'][0]
        self.assertEqual((result['name'], result['target'], result['ok']), ('API_URL', 'api.exemplo.pt', True))
        for secret in ('segredo', 'utilizador', 'chave=abc'):
            self.assertNotIn(secret, response.text)


if __name__ == '__main__':
    unittest.main()
