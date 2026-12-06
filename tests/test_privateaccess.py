import unittest
from unittest.mock import patch

try:
    from test_panel import config, shared_session  # unittest discover -s tests
except ImportError:
    from tests.test_panel import config, shared_session
from server import deploy, privateaccess, store, system


class NginxTests(unittest.TestCase):
    def site(self, **private):
        return config(id='api-priv', domain='api.priv.test', runtime='node', port=4100,
                      routes=[{'path': '/api/tim', 'site': 'api-net'}], private={'enabled': True, 'public': ['/api'], 'home': True, **private})

    def setUp(self):
        store.save_site(config(id='api-net', runtime='app', access='internal', port=5080, deployed_at=1.0,
                               components=[{'id': 'api', 'kind': 'dotnet', 'path': '/', 'dir': 'dotnet', 'port': 5080, 'health': '/health'}]))
        store.set_setting(privateaccess.HOME_KEY, '81.193.193.252')

    def tearDown(self):
        store.execute("DELETE FROM sites WHERE id IN ('api-net','api-priv')")
        store.set_setting(privateaccess.HOME_KEY, '')

    def test_private_paths_are_denied_outside_the_tunnel_and_public_paths_stay_open(self):
        text = deploy.nginx_text(self.site())
        server = text.split('location', 1)[0]
        for source in ('127.0.0.1', '::1', '100.64.0.0/10', 'fd7a:115c:a1e0::/48', '81.193.193.252'):
            self.assertIn(f'allow {source};', server)
        self.assertIn('deny all;', server)
        self.assertIn('error_page 403 /__xdc_denied.html;', text)                     # a página com a marca, como as offline
        self.assertIn('root /var/lib/xdc-offline/_denied;', text)
        self.assertIn('location = /__xdc_denied_brand.json', text)                    # atualiza-se em tempo real
        public = text.split('location ^~ /api/ {', 1)[1].split('}', 1)[0]
        self.assertIn('allow all;', public)
        self.assertIn('proxy_pass http://xdc_api_priv_4100;', public)
        routed = text.split('location ^~ /api/tim/ {', 1)[1].split('}', 1)[0]
        self.assertIn('allow all;', routed)                                       # /api/tim → a API interna, dentro de /api: aberto
        main = text.split('location / {', 1)[1].split('}', 1)[0]
        self.assertNotIn('allow all', main)                                       # o resto herda o deny do servidor

    def test_without_home_or_disabled(self):
        text = deploy.nginx_text(self.site(home=False))
        self.assertNotIn('81.193.193.252', text)
        self.assertNotIn('deny all;\n    error_page', deploy.nginx_text(self.site(enabled=False)))
        self.assertNotIn('__xdc_denied', deploy.nginx_text(self.site(enabled=False)))

    def test_a_route_outside_the_public_paths_stays_private(self):
        site = self.site(public=['/api/tim'])
        site['routes'] = [{'path': '/status', 'site': 'api-net'}]
        text = deploy.nginx_text(site)
        self.assertNotIn('allow all', text.split('location ^~ /status/ {', 1)[1].split('}', 1)[0])
        self.assertIn('allow all', text.split('location ^~ /api/tim/ {', 1)[1].split('}', 1)[0])

    def test_clean(self):
        site = {'runtime': 'node', 'access': 'domain'}
        self.assertEqual(privateaccess.clean({'enabled': True, 'public': ['/api/', '/api', '/v1'], 'home': False}, site),
                         {'enabled': True, 'public': ['/api', '/v1'], 'home': False})
        with self.assertRaises(ValueError):
            privateaccess.clean({'enabled': True, 'public': ['/../x']}, site)
        with self.assertRaises(ValueError):
            privateaccess.clean({'enabled': True}, {'runtime': 'static', 'access': 'domain'})
        self.assertTrue(privateaccess.is_public({'public': ['/api']}, '/api/tim/x'))
        self.assertFalse(privateaccess.is_public({'public': ['/api']}, '/apis'))


class RefreshTests(unittest.TestCase):
    def tearDown(self):
        store.execute("DELETE FROM sites WHERE id='home-site'")
        store.set_setting(privateaccess.HOME_KEY, '')

    def test_home_ip_change_rewrites_only_private_sites(self):
        store.save_site(config(id='home-site', runtime='node', deployed_at=1.0, private={'enabled': True, 'public': ['/api'], 'home': True}))
        store.set_setting(privateaccess.HOME_KEY, '1.1.1.1')
        from server import features
        with patch.object(features, 'external_ip', return_value='2.2.2.2'), patch.object(deploy, 'rewrite_nginx') as rewrite:
            self.assertTrue(privateaccess.refresh())
            self.assertFalse(privateaccess.refresh())                              # o mesmo IP: nada a fazer
        self.assertEqual([c.args[0]['id'] for c in rewrite.call_args_list], ['home-site'])
        self.assertEqual(privateaccess.home_ip(), '2.2.2.2')


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = shared_session()
        cls.client, cls.headers = s['client'], {'x-csrf-token': s['csrf']}

    def tearDown(self):
        store.execute("DELETE FROM sites WHERE id='api-ui'")

    def test_view_and_save(self):
        store.save_site(config(id='api-ui', runtime='node', port=4300))
        r = self.client.get('/api/sites/api-ui/private')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json()['enabled'])
        self.assertTrue(r.json()['supported'])
        with patch.object(system, 'LINUX', False):
            r = self.client.post('/api/sites/api-ui/private', json={'enabled': True, 'public': ['/api'], 'home': False}, headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json()['applied'])                                       # ainda por publicar: entra no primeiro deploy
        self.assertEqual(store.site('api-ui')['private'], {'enabled': True, 'public': ['/api'], 'home': False})
        self.assertEqual(self.client.post('/api/sites/api-ui/private', json={'enabled': True, 'public': ['x y']}, headers=self.headers).status_code, 400)
        self.assertEqual(self.client.get('/api/sites/nao-existe/private').status_code, 404)


if __name__ == '__main__':
    unittest.main()
