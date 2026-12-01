# XDC Control - (c) 2026 X Delta Core - XDC-SIG:0f3cc29ac27f31e7 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Usado pelo instalador quando o repositório é privado: guarda o token de leitura como credencial das atualizações do painel.

    XDC_GITHUB_TOKEN=github_pat_… XDC_REPO=https://github.com/dono/repo.git XDC_BRANCH=main python -m server.bootstrap

O token é validado no GitHub, fica cifrado em XDC_DATA e passa a ser usado pelo painel para verificar e descarregar atualizações.
Nunca é escrito em ficheiros de configuração nem em registos."""
import os
import sys

from . import gitops, store


def run(token, repository=None, branch=None):
    store.init()
    if repository:
        gitops.parse(repository)  # valida antes de guardar qualquer segredo
    credential = gitops.add_credential('Atualizações do painel', token, purpose='panel')
    cfg = gitops.panel_config()
    cfg.update(credential=credential['id'])
    if repository:
        cfg['repository'] = repository
    if branch and gitops.BRANCH_RE.fullmatch(branch):
        cfg['branch'] = branch
    store.set_setting('panel:update', cfg)
    store.set_setting('panel:status', None)
    store.audit('panel.update.bootstrap', f"@{credential.get('login')} · {cfg['repository']}")
    return credential


def main():
    token = os.environ.get('XDC_GITHUB_TOKEN', '').strip()
    if not token:
        print('XDC_GITHUB_TOKEN não definido.', file=sys.stderr)
        return 1
    try:
        credential = run(token, os.environ.get('XDC_REPO'), os.environ.get('XDC_BRANCH'))
    except (ValueError, gitops.GitError) as exc:
        print(f'Não foi possível guardar o token: {exc}', file=sys.stderr)
        return 2
    print(f"Atualizações do painel ligadas à conta @{credential.get('login')}.")
    return 0


if __name__ == '__main__':
    sys.exit(main())
