# XDC Control - (c) 2026 X Delta Core - XDC-SIG:e93a81f088e0ea2a - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Utilizadores das bases de dados: criar, repor palavra-passe, alterar permissões e remover (PostgreSQL e MariaDB/MySQL).

Níveis de permissão por base de dados:
  readonly   só leitura (SELECT);
  readwrite  leitura e escrita nos dados (SELECT, INSERT, UPDATE, DELETE), sem alterar a estrutura;
  owner      controlo total desta base de dados.
As palavras-passe são geradas pelo servidor (ou escolhidas, com validação) e só são devolvidas uma vez."""
import re
import secrets

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import dbexplorer, store

router = APIRouter(prefix='/api/db')
IDENT = re.compile(r'[A-Za-z_][A-Za-z0-9_]{0,62}')
LEVELS = ('readonly', 'readwrite', 'owner')
PROTECTED = {'postgres', 'root', 'mysql', 'mariadb.sys', 'debian-sys-maint', 'mariadb', 'rdsadmin'}


def _core():
    from . import app
    return app


def check_password(password):
    if len(password) < 12 or len(password) > 128 or not re.fullmatch(r'[A-Za-z0-9_@%+=.,:;!#*^~-]+', password):
        raise ValueError('A palavra-passe deve ter 12–128 caracteres, sem espaços, aspas ou barras.')
    return password


def grant_statements(engine, db, user, level, host='localhost'):
    """SQL para aplicar `level` a `user` em `db`. Devolve a lista de instruções (já validadas)."""
    if engine not in {'postgresql', 'mariadb'} or level not in LEVELS or not IDENT.fullmatch(user) or not IDENT.fullmatch(db):
        raise ValueError('Pedido inválido.')
    if engine == 'postgresql':
        base = [f'REVOKE ALL ON DATABASE "{db}" FROM "{user}";', f'GRANT CONNECT ON DATABASE "{db}" TO "{user}";']
        schema = ['REVOKE ALL ON ALL TABLES IN SCHEMA public FROM "{u}";', 'REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM "{u}";']
        if level == 'readonly':
            more = ['GRANT USAGE ON SCHEMA public TO "{u}";', 'GRANT SELECT ON ALL TABLES IN SCHEMA public TO "{u}";',
                    'ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO "{u}";']
        elif level == 'readwrite':
            more = ['GRANT USAGE ON SCHEMA public TO "{u}";', 'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO "{u}";',
                    'GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO "{u}";',
                    'ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO "{u}";',
                    'ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO "{u}";']
        else:
            more = ['GRANT ALL PRIVILEGES ON DATABASE "{db}" TO "{u}";', 'GRANT ALL ON SCHEMA public TO "{u}";', 'GRANT ALL ON ALL TABLES IN SCHEMA public TO "{u}";',
                    'GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO "{u}";']
        if level in {'readonly', 'readwrite'}:
            # as tabelas que a aplicação cria nas migrações pertencem ao dono da base, não ao postgres: os privilégios por omissão
            # têm de ser os do dono (FOR ROLE), senão um utilizador só de leitura não via nenhuma tabela nova
            what = "'SELECT'" if level == 'readonly' else "'SELECT, INSERT, UPDATE, DELETE'"
            more = more + ["DO $xdc$ DECLARE o text := (SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = current_database()); BEGIN "
                           "EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT ' || " + what + " || ' ON TABLES TO %I', o, '{u}'); "
                           + ("EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO %I', o, '{u}'); "
                              if level == 'readwrite' else '') + "END $xdc$;"]
        return base + [s.format(u=user, db=db) for s in (schema + more)]
    grant = {'readonly': 'SELECT', 'readwrite': 'SELECT, INSERT, UPDATE, DELETE', 'owner': 'ALL PRIVILEGES'}[level]
    return [f"REVOKE ALL PRIVILEGES, GRANT OPTION FROM '{user}'@'{host}';", f"GRANT {grant} ON `{db}`.* TO '{user}'@'{host}';", 'FLUSH PRIVILEGES;']


def run_sql(t, statements):
    """Executa as instruções como administrador, pela entrada padrão. Levanta RuntimeError com o erro (sem segredos)."""
    try:
        dbexplorer.execute(t.client(), stdin='\n'.join(statements) + '\n', timeout=60)
    except RuntimeError as exc:
        raise RuntimeError(re.sub(r"PASSWORD\s+'[^']*'|IDENTIFIED BY '[^']*'", 'PASSWORD ••••', str(exc)[-500:]))


def _target(key, db, user):
    t = dbexplorer.target(key, db)
    if not IDENT.fullmatch(user) or user.lower() in PROTECTED or user == t.user:
        raise HTTPException(400, 'Utilizador inválido ou protegido (administração do sistema).')
    return t


def _host(t):
    return '%' if t.container else 'localhost'


def _url(t, user, password):
    return f"{'postgresql' if t.pg else 'mysql'}://{user}:{password}@{t.container or '127.0.0.1'}:{5432 if t.pg else 3306}/{t.db}"


class PasswordIn(BaseModel):
    password: str | None = Field(None, max_length=128)


@router.post('/{engine}/{db}/users/{user}/password')
def reset_password(engine: str, db: str, user: str, data: PasswordIn):
    """Repõe a palavra-passe. Se não for indicada, gera uma forte. Devolve-a uma vez, com o URL de ligação."""
    t = _target(engine, db, user)
    try:
        password = check_password(data.password) if data.password else secrets.token_urlsafe(24)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    sql = f'ALTER ROLE "{user}" WITH LOGIN PASSWORD \'{password}\';' if t.pg else f"ALTER USER '{user}'@'{_host(t)}' IDENTIFIED BY '{password}'; FLUSH PRIVILEGES;"
    with _core().operation_lock:
        try:
            run_sql(t, [sql])
        except RuntimeError as exc:
            raise HTTPException(400, str(exc))
    store.audit('db.user.password', f'{engine}/{db} · {user}')
    return {'user': user, 'password': password, 'url': _url(t, user, password),
            'note': 'Atualiza a variável de ambiente das aplicações que usam este utilizador (ex.: DATABASE_URL).'}


class PermissionIn(BaseModel):
    level: str


@router.post('/{engine}/{db}/users/{user}/permissions')
def set_permissions(engine: str, db: str, user: str, data: PermissionIn):
    t = _target(engine, db, user)
    if data.level not in LEVELS:
        raise HTTPException(400, 'Nível inválido.')
    with _core().operation_lock:
        try:
            run_sql(t, grant_statements(t.engine, db, user, data.level, _host(t)))
        except RuntimeError as exc:
            raise HTTPException(400, str(exc))
    store.audit('db.user.permissions', f'{engine}/{db} · {user} · {data.level}')
    return {'ok': True, 'level': data.level}


class UserIn(BaseModel):
    user: str = Field(max_length=63)
    level: str = 'readwrite'


@router.post('/{engine}/{db}/users')
def create_user(engine: str, db: str, data: UserIn):
    t = _target(engine, db, data.user)
    if data.level not in LEVELS:
        raise HTTPException(400, 'Nível inválido.')
    password = secrets.token_urlsafe(24)
    create = f'CREATE ROLE "{data.user}" LOGIN PASSWORD \'{password}\';' if t.pg else f"CREATE USER '{data.user}'@'{_host(t)}' IDENTIFIED BY '{password}';"
    with _core().operation_lock:
        try:
            run_sql(t, [create] + grant_statements(t.engine, db, data.user, data.level, _host(t)))
        except RuntimeError as exc:
            raise HTTPException(400, str(exc))
    store.audit('db.user.created', f'{engine}/{db} · {data.user} · {data.level}')
    return {'user': data.user, 'password': password, 'url': _url(t, data.user, password), 'level': data.level}


@router.delete('/{engine}/{db}/users/{user}')
def delete_user(engine: str, db: str, user: str):
    t = _target(engine, db, user)
    sql = [f'REASSIGN OWNED BY "{user}" TO postgres;', f'DROP OWNED BY "{user}";', f'DROP ROLE "{user}";'] if t.pg else [f"DROP USER '{user}'@'{_host(t)}';", 'FLUSH PRIVILEGES;']
    with _core().operation_lock:
        try:
            run_sql(t, sql)
        except RuntimeError as exc:
            raise HTTPException(400, str(exc))
    store.audit('db.user.deleted', f'{engine}/{db} · {user}')
    return {'ok': True}
