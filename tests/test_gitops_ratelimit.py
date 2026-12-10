"""Com o limite da API do GitHub esgotado (60 pedidos/h por IP sem conta), a verificação de atualizações continua pelo git."""
import unittest
from unittest.mock import patch

from server import gitops


class PanelAutoUpdateTests(unittest.TestCase):
    def test_stable_target_resolves_the_published_tag(self):
        repository = gitops.PANEL_DEFAULT['repository']
        with patch.object(gitops, 'gh') as github, patch.object(gitops, 'head') as head:
            github.return_value.status_code = 200
            github.return_value.json.return_value = {'tag_name': 'v0.9.2'}
            head.return_value = {'sha': 'a' * 40}
            config = {**gitops.PANEL_DEFAULT, 'channel': 'stable'}
            self.assertEqual(gitops.panel_target(config, None)['tag'], 'v0.9.2')
            head.assert_called_once_with(repository, 'v0.9.2', None)
            github.return_value.json.return_value = {'tag_name': 'v0.9.3', 'prerelease': True}
            with self.assertRaises(gitops.GitError):
                gitops.panel_target(config, None)

    def test_auto_install_rechecks_preference_and_attempts_once(self):
        from server import adopt, apis
        sha = 'a' * 40
        cfg = {**gitops.PANEL_DEFAULT, 'auto_install': True}
        status = {'available': True, 'latest': {'sha': sha}, 'compare': {'status': 'ahead'}}
        values = {}
        callbacks = []

        def enqueue(kind, callback, *, unique):
            self.assertEqual(kind, 'panel.update')
            self.assertTrue(unique)
            callbacks.append(callback)

        with patch.object(gitops, 'panel_config', side_effect=lambda: dict(cfg)), \
                patch.object(gitops, 'panel_status', return_value=status), \
                patch.object(gitops.system, 'LINUX', True), \
                patch.object(gitops.store, 'setting', side_effect=values.get), \
                patch.object(gitops.store, 'set_setting', side_effect=values.__setitem__), \
                patch.object(gitops.store, 'audit'), patch.object(gitops.store, 'sites', return_value=[]), \
                patch.object(adopt, 'all_linked', return_value={}), patch.object(apis, 'all_apis', return_value=[]), \
                patch.object(gitops, 'panel_apply') as apply:
            gitops.watch_once(enqueue)
            cfg['auto_install'] = False
            callbacks.pop()(print)
            apply.assert_not_called()
            cfg['auto_install'] = True
            gitops.watch_once(enqueue)
            callbacks.pop()(print)
            apply.assert_called_once_with(print, sha)
            gitops.watch_once(enqueue)
            self.assertEqual(callbacks, [])


class RateLimitTests(unittest.TestCase):
    def test_head_falls_back_to_git_ls_remote(self):
        sha = 'a' * 40

        def limited(*a, **k):
            raise gitops.GitError('Limite da API GitHub atingido. Liga uma conta GitHub para aumentar o limite (renova às 20:34).')
        with patch.object(gitops, 'gh', limited), patch.object(gitops.system, 'run', lambda args, **k: f'{sha}\trefs/heads/main\n'):
            got = gitops.head('https://github.com/X-Delta-Core/xdc-keel.server.git', 'main')
        self.assertEqual(got['sha'], sha)
        self.assertEqual(got['via'], 'git')

    def test_other_errors_are_not_hidden(self):
        def broken(*a, **k):
            raise gitops.GitError('Sem ligação ao GitHub: ConnectError')
        with patch.object(gitops, 'gh', broken), self.assertRaises(gitops.GitError):
            gitops.head('https://github.com/X-Delta-Core/xdc-keel.server.git', 'main')

    def test_no_git_answer_keeps_the_rate_limit_message(self):
        def limited(*a, **k):
            raise gitops.GitError('Limite da API GitHub atingido.')
        with patch.object(gitops, 'gh', limited), patch.object(gitops.system, 'run', lambda args, **k: ''), self.assertRaises(gitops.GitError) as caught:
            gitops.head('https://github.com/X-Delta-Core/xdc-keel.server.git', 'main')
        self.assertIn('Limite da API', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
