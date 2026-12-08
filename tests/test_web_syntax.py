"""Cada ficheiro JavaScript do painel tem de ter sintaxe válida: um erro num só ficheiro faz desaparecer páginas inteiras."""
import shutil
import subprocess
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / 'web'


@unittest.skipUnless(shutil.which('node'), 'Node.js não está instalado (o CI tem-no)')
class WebSyntaxTests(unittest.TestCase):
    def test_every_script_parses(self):
        bad = []
        for path in sorted(WEB.rglob('*.js')):
            result = subprocess.run(['node', '--check', str(path)], capture_output=True, text=True, timeout=60)
            if result.returncode:
                bad.append(f'{path.relative_to(WEB)}: {result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "erro"}')
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
