"""Com o limite da API do GitHub esgotado (60 pedidos/h por IP sem conta), a verificação de atualizações continua pelo git."""
import unittest
from unittest.mock import patch

from server import gitops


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
