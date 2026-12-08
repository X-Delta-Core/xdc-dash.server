"""O repositório oficial passou de xdc-dash.server para xdc-keel.server: as instalações antigas migram sozinhas."""
import unittest

from server import gitops, provenance, store


class RenameTests(unittest.TestCase):
    def setUp(self):
        store.init()
        self.saved = store.setting('panel:update')
        self.addCleanup(lambda: store.set_setting('panel:update', self.saved) if self.saved is not None
                        else store.execute("DELETE FROM settings WHERE key='panel:update'"))

    def test_default_points_to_the_new_name(self):
        self.assertEqual(gitops.PANEL_DEFAULT['repository'], 'https://github.com/X-Delta-Core/xdc-keel.server.git')
        self.assertIn('xdc-keel.server', provenance.REPO)

    def test_saved_old_address_is_migrated_once(self):
        for old in ('https://github.com/X-Delta-Core/xdc-dash.server.git', 'https://github.com/x-delta-core/xdc-dash.server',
                    'https://github.com/X-Delta-Core/xdc-dash.server/'):
            store.set_setting('panel:update', {'repository': old, 'branch': 'main', 'auto_check': False, 'interval': 15})
            cfg = gitops.panel_config()
            self.assertEqual(cfg['repository'], gitops.PANEL_REPOSITORY)
            self.assertEqual(cfg['interval'], 15)                       # o resto da configuração fica como estava
            self.assertEqual(store.setting('panel:update')['repository'], gitops.PANEL_REPOSITORY)

    def test_forks_and_other_repositories_are_left_alone(self):
        for other in ('https://github.com/someone/xdc-dash.server.git', 'https://github.com/X-Delta-Core/xdc-keel.server.git',
                      'https://github.com/X-Delta-Core/other.git'):
            store.set_setting('panel:update', {'repository': other})
            self.assertEqual(gitops.panel_config()['repository'], other)

    def test_signatures_do_not_depend_on_the_repository_name(self):
        # as instalações antigas conferem as assinaturas da versão nova com o seu próprio provenance.py
        self.assertEqual(provenance.signature('server/app.py'), '6e1e62565a88b976')


if __name__ == '__main__':
    unittest.main()
