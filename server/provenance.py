# XDC Control - (c) 2026 X Delta Core - XDC-SIG:8c2561aaa0237e8b - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Assinatura do autor: cada ficheiro de código leva uma linha «XDC-SIG» que identifica o X Delta Core como autor.

O painel confere as assinaturas ao arrancar. Se alguém apagar ou alterar a assinatura (ou copiar ficheiros para outro projeto sem ela),
o arranque pára com uma mensagem a explicar que o software tem licença. Não é cifra: é uma marca de autoria que a licença proíbe remover
e que serve de prova se aparecer uma cópia. Ficheiros novos recebem a assinatura com `python scripts/sign.py`."""
import hashlib
import re
import sys
from pathlib import Path

AUTHOR = 'X Delta Core'
YEAR = 2026
REPO = 'github.com/X-Delta-Core/xdc-dash.server'
ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ('server', 'web', 'scripts')
SUFFIXES = {'.py', '.js', '.css', '.html', '.sh', '.ps1', '.service', '.example'}
PATTERN = re.compile(r'XDC-SIG:([0-9a-f]{16})')


def signature(relative: str) -> str:
    """Assinatura esperada de um ficheiro: depende do caminho, por isso não se copia de um ficheiro para outro."""
    return hashlib.sha256(f'XDC|{AUTHOR}|{relative}'.encode()).hexdigest()[:16]


def header_text(relative: str) -> str:
    return f'XDC Control - (c) {YEAR} {AUTHOR} - XDC-SIG:{signature(relative)} - XDC Source-Available License 1.0: free to use, no modification, no resale - {REPO}'


def comment_for(suffix: str, text: str):
    """Linha de comentário adequada ao tipo de ficheiro, ou None se o tipo não aceita comentários."""
    if suffix in {'.py', '.sh', '.ps1', '.service', '.example'}:
        return f'# {text}'
    if suffix in {'.js', '.css'}:
        return f'/* {text} */'
    if suffix == '.html':
        return f'<!-- {text} -->'
    return None


def sources(root: Path = ROOT):
    for folder in FOLDERS:
        base = root / folder
        if base.is_dir():
            for path in sorted(base.rglob('*')):
                if path.is_file() and path.suffix in SUFFIXES and '__pycache__' not in path.parts:
                    yield path


def problems(root: Path = ROOT):
    """Ficheiros sem assinatura válida (lista de caminhos relativos)."""
    bad = []
    for path in sources(root):
        relative = path.relative_to(root).as_posix()
        head = '\n'.join(path.read_text(encoding='utf-8', errors='replace').splitlines()[:4])
        found = PATTERN.search(head)
        if not found or found.group(1) != signature(relative):
            bad.append(relative)
    return bad


def enforce(root: Path = ROOT):
    """Pára o arranque se faltar a assinatura do autor em algum ficheiro."""
    bad = problems(root)
    if bad:
        shown = ', '.join(bad[:5]) + (f' (+{len(bad) - 5})' if len(bad) > 5 else '')
        sys.stderr.write(
            '\nXDC Control: assinatura do autor em falta ou alterada em: ' + shown + '\n'
            f'Este software é propriedade de {AUTHOR} e a licença proíbe remover as assinaturas.\n'
            'Para reparar uma instalação oficial volta a correr o instalador. Para ficheiros novos de uma contribuição: python scripts/sign.py\n'
            f'Licença e código oficial: {REPO}\n')
        raise SystemExit(78)
