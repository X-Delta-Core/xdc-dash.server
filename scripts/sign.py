#!/usr/bin/env python3
# XDC Control - (c) 2026 X Delta Core - XDC-SIG:a380958e6e10c07f - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Acrescenta (ou corrige) a assinatura «XDC-SIG» no cabeçalho de todos os ficheiros de código.
Uso:  python scripts/sign.py            assina tudo o que falta
      python scripts/sign.py --check    só verifica (sai com erro se faltar alguma)"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from server import provenance  # noqa: E402

OLD = re.compile(r'XDC-SIG:')


def keep_first_line(suffix: str, first: str) -> bool:
    """A linha 1 tem de ficar onde está (shebang, doctype ou declaração de codificação)."""
    return first.startswith('#!') or (suffix == '.html' and first.lower().startswith('<!doctype')) or (suffix == '.py' and re.match(r'#.*coding[:=]', first) is not None)


def sign(path: Path) -> bool:
    relative = path.relative_to(ROOT).as_posix()
    line = provenance.comment_for(path.suffix, provenance.header_text(relative))
    if line is None:
        return False
    raw = path.read_text(encoding='utf-8')
    bom = '﻿' if raw.startswith('﻿') else ''
    raw = raw[len(bom):]
    newline = '\r\n' if '\r\n' in raw else '\n'
    lines = raw.split(newline)
    had_old = [i for i, x in enumerate(lines[:4]) if OLD.search(x)]
    at = 1 if lines and keep_first_line(path.suffix, lines[0]) else 0
    if lines[at:at + 1] == [line]:
        return False
    lines = [x for i, x in enumerate(lines) if i not in had_old]
    at = 1 if lines and keep_first_line(path.suffix, lines[0]) else 0
    lines.insert(at, line)
    path.write_text(bom + newline.join(lines), encoding='utf-8', newline='')
    return True


def main():
    if '--check' in sys.argv:
        bad = provenance.problems(ROOT)
        print('Assinaturas em falta:', *bad, sep='\n  ') if bad else print('Todas as assinaturas estão corretas.')
        raise SystemExit(1 if bad else 0)
    changed = [p for p in provenance.sources(ROOT) if sign(p)]
    print(f'{len(changed)} ficheiro(s) assinado(s).')


if __name__ == '__main__':
    main()
