# XDC Control - (c) 2026 X Delta Core - XDC-SIG:f48eb098c0120706 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Base de dados de um projeto, depois de criada: rodar a palavra-passe e eliminar a base (PostgreSQL e MariaDB).

Rodar: gera uma palavra-passe nova no servidor, muda-a na conta da base e reescreve as variáveis do `.env` (DB_PASSWORD,
DATABASE_URL e a ConnectionString do .NET) de uma vez, e reinicia o projeto. A palavra-passe nunca passa pelo navegador.
Eliminar: só com o nome da base escrito à mão; guarda primeiro um dump em Backups, termina as ligações abertas, apaga a base e a
conta que só a ela servia e retira as variáveis do `.env`."""
import secrets

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import backups, dbexplorer, deploy, projectdb, store, system

router = APIRouter(prefix='/api/dbhub/project')     # /api/dbhub: só administradores
PROTECTED = {'root', 'postgres', 'mysql', 'mariadb.sys', 'debian-sys-maint'}


def _core():
    from . import app
    return app


def _link(site_id, prefix):
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Projeto não encontrado.')
    if not projectdb.PREFIX.fullmatch(prefix or ''):
        raise HTTPException(400, 'Prefixo inválido.')
    link = projectdb.connection(deploy.environment(site), prefix)
    if not link or not link['local']:
        raise HTTPException(404, 'Este projeto não tem uma base de dados local ligada com esse prefixo.')
    if link['user'] in PROTECTED:
        raise HTTPException(400, 'A ligação usa uma conta de administração do motor: muda-a primeiro para uma conta própria.')
    return site, link


def _admin(engine):
    return dbexplorer.Target(engine, 'postgres' if engine == 'postgresql' else 'mysql', None, 'postgres')


def password_statements(engine, user, password):
    if not projectdb.NAME.fullmatch(user):
        raise ValueError('Utilizador inválido.')
    if engine == 'postgresql':
        return [f'ALTER ROLE "{user}" WITH LOGIN PASSWORD \'{password}\';']
    return [f"ALTER USER IF EXISTS '{user}'@'{host}' IDENTIFIED BY '{password}';" for host in ('localhost', '127.0.0.1')] + ['FLUSH PRIVILEGES;']


def drop_statements(engine, name, user, drop_user=True):
    """Instruções (como administrador) para apagar a base e, opcionalmente, a conta. Nomes já validados."""
    if not projectdb.NAME.fullmatch(name) or not projectdb.NAME.fullmatch(user):
        raise ValueError('Nome inválido.')
    if engine == 'postgresql':
        out = [f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{name}' AND pid <> pg_backend_pid();",
               f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE);']
        return out + ([f'DROP ROLE IF EXISTS "{user}";'] if drop_user else [])
    out = [f'DROP DATABASE IF EXISTS `{name}`;']
    return out + ([f"DROP USER IF EXISTS '{user}'@'localhost', '{user}'@'127.0.0.1';", 'FLUSH PRIVILEGES;'] if drop_user else [])


def _run(engine, statements, secret=''):
    admin = _admin(engine)
    for sql in statements:
        try:
            dbexplorer.execute(admin.client(), stdin=sql + '\n', timeout=120)
        except RuntimeError as exc:
            message = str(exc)[-600:]
            raise RuntimeError(message.replace(secret, '••••') if secret else message) from None


class RotateIn(BaseModel):
    prefix: str = Field(default='', max_length=22)
    restart: bool = True


@router.post('/{site_id}/rotate')
def rotate(site_id: str, data: RotateIn):
    site, link = _link(site_id, data.prefix)

    def perform(log):
        system.require_linux()
        password = secrets.token_urlsafe(24)
        _run(link['engine'], password_statements(link['engine'], link['user'], password), password)
        log(f"✓ Palavra-passe nova na conta «{link['user']}» ({projectdb.ENGINES[link['engine']]['label']}).")
        values = projectdb.variables(link['engine'], link['name'], link['user'], password, data.prefix)
        deploy.save_environment(site, values, mode='merge')
        log('✓ .env atualizado: ' + ', '.join(values))
        if data.restart and site.get('deployed_at'):
            try:
                deploy.restart(site, log)
            except (OSError, RuntimeError) as exc:
                log(f'Aviso: não reiniciei o projeto ({exc}). Reinicia-o para usar a palavra-passe nova.')
        else:
            log('Reinicia o projeto para ele usar a palavra-passe nova.')

    store.audit('db.project.rotated', f"{site_id} · {link['engine']}/{link['name']} · {link['user']}")
    return _core().enqueue(f'site.{site_id}.database', perform, unique=True)


class DropIn(BaseModel):
    prefix: str = Field(default='', max_length=22)
    confirm: str = Field(max_length=64)
    drop_user: bool = True
    backup: bool = True


@router.post('/{site_id}/drop')
def drop(site_id: str, data: DropIn):
    site, link = _link(site_id, data.prefix)
    if data.confirm != link['name']:
        raise HTTPException(400, 'Escreve o nome exato da base de dados para confirmar.')
    if link['name'] in {'postgres', 'mysql', 'sys', 'information_schema', 'performance_schema', 'template0', 'template1'}:
        raise HTTPException(400, 'Base do sistema: não se apaga.')
    others = [s['name'] for s in store.sites() if s['id'] != site_id and any(
        (c or {}).get('name') == link['name'] and c.get('engine') == link['engine']
        for c in (projectdb.connection(_env(s), p) for p in _prefixes(_env(s))))]
    if others:
        raise HTTPException(409, f"Outros projetos ainda usam esta base ({', '.join(others[:5])}). Desliga-os primeiro.")
    keys = _keys(deploy.environment(site), data.prefix)

    def perform(log):
        system.require_linux()
        label = 'PostgreSQL' if link['engine'] == 'postgresql' else 'MariaDB / MySQL'
        if data.backup:
            log('A guardar uma cópia da base antes de a apagar…')
            saved = backups.dump(label, link['name'], prefix=f"{link['name']}-before-drop", log=log)
            log(f'✓ Cópia guardada: {saved.name} (Bases de dados → Backups).')
        statements = drop_statements(link['engine'], link['name'], link['user'], data.drop_user)
        database = [s for s in statements if 'DATABASE' in s or 'pg_terminate_backend' in s]
        _run(link['engine'], database)
        log(f"✓ Base «{link['name']}» apagada.")
        if data.drop_user:
            try:
                _run(link['engine'], [s for s in statements if s not in database])
                log(f"✓ Conta «{link['user']}» removida.")
            except RuntimeError as exc:
                log(f"Aviso: a conta «{link['user']}» ficou (ainda tem acesso a outras bases?): {str(exc)[-200:]}")
        deploy.save_environment(site, {}, mode='merge', remove=keys)
        log('✓ Retiradas do .env: ' + ', '.join(keys))
        dbexplorer.forget()
        from . import dbhub
        dbhub.forget_overview()
        log('O projeto deixa de ter base de dados: reinicia-o ou liga-lhe outra base.')

    store.audit('db.project.dropped', f"{site_id} · {link['engine']}/{link['name']}{' · com cópia' if data.backup else ' · SEM cópia'}")
    return _core().enqueue(f'site.{site_id}.database', perform, unique=True)


def _env(site):
    try:
        return deploy.environment(site)
    except (OSError, ValueError):
        return {}


def _prefixes(env):
    return sorted({k[:-len('DB_NAME')] for k in env if k.endswith('DB_NAME') and projectdb.PREFIX.fullmatch(k[:-len('DB_NAME')])})


def _keys(env, prefix):
    keys = [prefix + k for k in ('DB_HOST', 'DB_PORT', 'DB_NAME', 'DB_USER', 'DB_PASSWORD')]
    keys.append('ConnectionStrings__' + (prefix.rstrip('_').capitalize() or 'Default'))
    if not prefix:
        keys.append('DATABASE_URL')
    return [k for k in keys if k in env]


@router.get('/{site_id}')
def links(site_id: str):
    """As ligações do projeto com os nomes das variáveis que cada uma escreve (sem valores)."""
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Projeto não encontrado.')
    env = _env(site)
    out = []
    for prefix in _prefixes(env):
        found = projectdb.connection(env, prefix)
        if found:
            out.append({k: v for k, v in found.items() if k != 'password'} | {'variables': _keys(env, prefix),
                                                                             'protected': found['user'] in PROTECTED})
    return {'links': out}
