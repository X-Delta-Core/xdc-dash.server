"""Monitorização por projeto: criada na primeira publicação, sem duplicar, retirada ao eliminar, e a API do separador Resumo."""
import unittest
from unittest import mock

try:
    from test_panel import config, shared_session  # unittest discover -s tests (define a pasta de dados temporária)
except ImportError:
    from tests.test_panel import config, shared_session
from server import deploy, healthmonitor, ops, store


def reset():
    for key in ('ops:uptime', 'ops:uptime_state', healthmonitor.REGISTRY):
        store.execute('DELETE FROM settings WHERE key=?', (key,))


class AddressTests(unittest.TestCase):
    def test_public_address_of_each_kind_of_project(self):
        self.assertEqual(healthmonitor.site_url(config(domain='loja.pt', access='domain')), 'https://loja.pt')
        self.assertEqual(healthmonitor.site_url(config(domain='nas.lan')), 'http://nas.lan')
        self.assertIsNone(healthmonitor.site_url(config(access='internal')))
        with mock.patch('server.zones.linked_hosts', return_value=[]):
            self.assertIsNone(healthmonitor.site_url(config(access='ip', ip_port=8081)))
        with mock.patch('server.zones.linked_hosts', return_value=['app.exemplo.pt']):
            self.assertEqual(healthmonitor.site_url(config(access='ip', ip_port=8081)), 'https://app.exemplo.pt')

    def test_health_paths_follow_the_nginx_prefix(self):
        site = config(runtime='app', health_path='/estado', components=[
            {'id': 'web', 'kind': 'static', 'path': '/'},
            {'id': 'api', 'kind': 'node', 'path': '/api', 'port': 3001, 'health': '/health', 'strip': True},
            {'id': 'adm', 'kind': 'python', 'path': '/admin', 'port': 3002, 'health': '/admin/ping', 'strip': False},
            {'id': 'x', 'kind': 'python', 'path': '/x', 'port': 3003, 'health': '/ping', 'strip': False},     # não público
            {'id': 'y', 'kind': 'node', 'path': '/y', 'port': 3004, 'health': '/'},
        ])
        self.assertEqual(healthmonitor.health_paths(site), ['/estado', '/api/health', '/admin/ping'])


class CreateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shared_session()

    def setUp(self):
        reset()
        self.addCleanup(reset)

    def test_first_publish_creates_monitors_once(self):
        site = config(id='loja', name='Loja', domain='loja.pt', runtime='app', components=[{'id': 'api', 'kind': 'node', 'path': '/api', 'port': 3001, 'health': '/health', 'strip': True}])
        lines = []
        created = healthmonitor.create(site, lines.append)
        self.assertEqual(len(created), 2)
        self.assertEqual(sorted(m['target'] for m in ops.monitors()), ['https://loja.pt/', 'https://loja.pt/api/health'])
        self.assertTrue(all(m['enabled'] and m['kind'] == 'http' for m in ops.monitors()))
        self.assertEqual(healthmonitor.create(site, lines.append), [])          # publicações seguintes: nada de novo
        self.assertEqual(len(ops.monitors()), 2)

    def test_existing_monitor_for_the_address_is_not_duplicated(self):
        store.set_setting('ops:uptime', [{'id': 'aaaaaaaa', 'name': 'manual', 'kind': 'http', 'target': 'https://loja.pt', 'interval': 5, 'enabled': True}])
        self.assertEqual(healthmonitor.create(config(id='loja', domain='loja.pt')), [])
        self.assertEqual(len(ops.monitors()), 1)
        self.assertEqual([m['id'] for m in healthmonitor.site_monitors(config(id='loja', domain='loja.pt'))], ['aaaaaaaa'])

    def test_internal_projects_get_nothing_and_errors_never_break_the_deploy(self):
        self.assertEqual(healthmonitor.create(config(id='int', access='internal')), [])
        self.assertNotIn('int', healthmonitor.registry())
        lines = []
        with mock.patch.object(healthmonitor, 'create', side_effect=RuntimeError('boom')):
            healthmonitor.after_deploy(config(), lines.append)
        self.assertIn('boom', lines[0])

    def test_internal_services_are_watched_on_the_server_itself(self):
        site = config(id='api-net', name='API .NET', access='internal', runtime='app', port=5080,
                      components=[{'id': 'api', 'kind': 'dotnet', 'path': '/', 'port': 5080, 'health': '/health'}])
        self.assertEqual(len(healthmonitor.create(site)), 1)
        self.assertEqual([(m['kind'], m['target']) for m in ops.monitors()], [('http', 'http://127.0.0.1:5080/health')])
        bare = config(id='worker', access='internal', runtime='node', port=4300)
        healthmonitor.create(bare)
        self.assertIn(('tcp', '127.0.0.1:4300'), [(m['kind'], m['target']) for m in ops.monitors()])
        summary = healthmonitor.summary(site)
        self.assertIsNone(summary['url'])
        self.assertEqual(summary['missing'], [])
        self.assertEqual(len(summary['monitors']), 1)

    def test_deleting_the_project_removes_only_its_automatic_monitors(self):
        site = config(id='apagar', domain='apagar.pt')
        store.save_site(site)
        healthmonitor.create(site)
        store.set_setting('ops:uptime', ops.monitors() + [{'id': 'bbbbbbbb', 'name': 'outro', 'kind': 'http', 'target': 'https://outro.pt', 'interval': 2, 'enabled': True}])
        store.set_setting('ops:uptime_state', {m['id']: {'history': []} for m in ops.monitors()})
        with mock.patch.object(deploy.system, 'LINUX', False):
            deploy.remove('apagar', False, lambda m: None)
        self.assertEqual([m['id'] for m in ops.monitors()], ['bbbbbbbb'])
        self.assertEqual(list(store.setting('ops:uptime_state')), ['bbbbbbbb'])
        self.assertNotIn('apagar', healthmonitor.registry())

    def test_deleted_monitor_is_not_recreated_on_the_next_publish(self):
        site = config(id='loja', domain='loja.pt')
        [mid] = healthmonitor.create(site)
        ops.uptime_delete(mid)
        self.assertEqual(healthmonitor.create(site), [])
        self.assertEqual(len(healthmonitor.create(site, force=True)), 1)      # o botão «Vigiar este projeto» volta a criar


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = shared_session()
        cls.client, cls.headers = s['client'], {'x-csrf-token': s['csrf']}

    def setUp(self):
        reset()
        store.save_site(config(id='vigiado', name='Vigiado', domain='vigiado.pt', deployed_at=1))
        self.addCleanup(lambda: store.execute('DELETE FROM sites WHERE id=?', ('vigiado',)))
        self.addCleanup(reset)

    def test_create_pause_edit_and_delete(self):
        r = self.client.get('/api/sites/vigiado/health')
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()['monitors'], r.json()['missing']), ([], ['https://vigiado.pt/']))
        r = self.client.post('/api/sites/vigiado/health', headers=self.headers)
        self.assertEqual(r.json()['created'], 1)
        mid = r.json()['monitors'][0]['id']
        r = self.client.patch(f'/api/sites/vigiado/health/{mid}', json={'enabled': False, 'interval': 5}, headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((ops.monitors()[0]['enabled'], ops.monitors()[0]['interval']), (False, 5))
        r = self.client.patch(f'/api/sites/vigiado/health/{mid}', json={'target': 'https://outro-site.pt/health'}, headers=self.headers)
        self.assertEqual(r.status_code, 400)                                  # só endereços do próprio projeto
        r = self.client.patch(f'/api/sites/vigiado/health/{mid}', json={'target': 'https://vigiado.pt/health'}, headers=self.headers)
        self.assertEqual(ops.monitors()[0]['target'], 'https://vigiado.pt/health')
        self.assertEqual(self.client.delete('/api/sites/vigiado/health/ffffffff', headers=self.headers).status_code, 404)
        self.assertEqual(self.client.delete(f'/api/sites/vigiado/health/{mid}', headers=self.headers).status_code, 200)
        self.assertEqual(ops.monitors(), [])
        self.assertEqual(healthmonitor.registry()['vigiado'], [])

    def test_history_and_state_are_returned(self):
        [mid] = healthmonitor.create(store.site('vigiado'))
        response = mock.Mock(status_code=503, headers={'x-xdc-offline': '1'})
        with mock.patch.object(ops, 'probe_client', return_value=mock.Mock(get=mock.Mock(return_value=response))), mock.patch.object(ops, '_notify') as notify:
            ops.tick(now=10_000)
            ops.tick(now=10_200)
        notify.assert_not_called()                                           # desligado de propósito: sem alertas
        m = self.client.get('/api/sites/vigiado/health').json()['monitors'][0]
        self.assertEqual((m['id'], m['up'], m['uptime'], len(m['history']), m['auto']), (mid, True, 100.0, 2, True))


if __name__ == '__main__':
    unittest.main()
