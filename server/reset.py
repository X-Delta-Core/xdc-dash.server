# XDC Control - (c) 2026 X Delta Core - XDC-SIG:932b3d83ced19aca - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Reset the panel's first installation: remove administrators and sessions and issue a new setup token.

Sites, APIs, domains, settings and audit history are kept. Run on the server itself:

    sudo XDC_DATA=/var/lib/xdc-panel /opt/xdc-panel/.venv/bin/python -m server.reset --yes

Without --yes it only explains what would happen.
"""
import secrets
import sys

from . import store


def reset():
    store.init()
    users = [r['username'] for r in store.query('SELECT username FROM users')]
    store.execute('DELETE FROM sessions')
    store.execute('DELETE FROM users')
    token = secrets.token_urlsafe(32)
    path = store.DATA / 'setup-token'
    path.write_text(token, encoding='utf8')
    try:
        path.chmod(0o600)
    except OSError:
        pass
    store.audit('admin.reset', 'administradores removidos: ' + (', '.join(users) or 'nenhum'))
    return token, users


def main(argv):
    if '--yes' not in argv:
        print(f'Isto remove todos os administradores e sessões em {store.DATA} e gera um novo token de instalação.')
        print('Sites, APIs, domínios e definições são mantidos. Repete com --yes para confirmar.')
        return 1
    token, users = reset()
    print(f'Administradores removidos: {", ".join(users) or "nenhum"}')
    print(f'Novo token de instalação: {token}')
    print(f'(guardado em {store.DATA / "setup-token"}) — no login escolhe "Primeira instalação".')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
