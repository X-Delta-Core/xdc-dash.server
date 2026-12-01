# XDC Control - (c) 2026 X Delta Core - XDC-SIG:e93a81f088e0ea2a - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Utilizadores das bases de dados: criar, repor palavra-passe, alterar permissões e remover (PostgreSQL e MariaDB/MySQL).

Níveis de permissão por base de dados:
  readonly   só leitura (SELECT);
  readwrite  leitura e escrita nos dados (SELECT, INSERT, UPDATE, DELETE), sem alterar a estrutura;
  owner      controlo total desta base de dados.
As palavras-passe são geradas pelo servidor (ou escolhidas, com validação) e só são devolvidas uma vez."""
import re
import secrets
import shutil
import subprocess

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import store, system

router = APIRouter(prefix='/api/db')
IDENT = re.compile(r'[A-Za-z_][A-Za-z0-9_]{0,62}')
LEVELS = ('readonly', 'readwrite', 'owner')
PROTECTED = {'postgres', 'root', 'mysql', 'mariadb.sys', 'debian-sys-maint', 'mariadb', 'rdsadmin'}


def _features():
    from . import features
    return features


def _core():
    from . import app
    return app


def check_password(password):
    if len(password) < 12 or len(password) > 128 or not re.fullmatch(r'[A-Za-z0-9_@%+=.,:;!#*^~-]+', password):
        raise ValueError('A palavra-passe deve ter 12–128 caracteres, sem espaços, aspas ou barras.')
    return password


def grant_statements(engine, db, user, level):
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
        return base + [s.format(u=user, db=db) for s in (schema + more)]
    grant = {'readonly': 'SELECT', 'readwrite': 'SELECT, INSERT, UPDATE, DELETE', 'owner': 'ALL PRIVILEGES'}[level]
    return [f"REVOKE ALL PRIVILEGES, GRANT OPTION FROM '{user}'@'localhost';", f"GRANT {grant} ON `{db}`.* TO '{user}'@'localhost';", 'FLUSH PRIVILEGES;']


def run_sql(engine, db, statements):
    """Executa as instruções como administrador local. Levanta RuntimeError com o erro (sem segredos)."""
    if engine == 'postgresql':
        args = ['runuser', '-u', 'postgres', '--', 'psql', '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-d', db]
    else:
        args = [shutil.which('mariadb') or shutil.which('mysql') or 'mysql']
    result = subprocess.run(args, input='\n'.join(statements), capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise RuntimeError(re.sub(r"PASSWORD\s+'[^']*'|IDENTIFIED BY '[^']*'", 'PASSWORD ••••', (result.stderr or result.stdout)[-500:]))


def _target(engine, db, user):
    _features()._engine(engine)
    _features()._db_target(engine, db)
    if not IDENT.fullmatch(user) or user.lower() in PROTECTED:
        raise HTTPException(400, 'Utilizador inválido ou protegido (administração do sistema).')


def _url(engine, user, password, db):
    return f"{'postgresql' if engine == 'postgresql' else 'mysql'}://{user}:{password}@127.0.0.1:{5432 if engine == 'postgresql' else 3306}/{db}"


class PasswordIn(BaseModel):
    password: str | None = Field(None, max_length=128)


@router.post('/{engine}/{db}/users/{user}/password')
def reset_password(engine: str, db: str, user: str, data: PasswordIn):
    """Repõe a palavra-passe. Se não for indicada, gera uma forte. Devolve-a uma vez, com o URL de ligação."""
    _target(engine, db, user)
    try:
        password = check_password(data.password) if data.password else secrets.token_urlsafe(24)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    sql = f'ALTER ROLE "{user}" WITH LOGIN PASSWORD \'{password}\';' if engine == 'postgresql' else f"ALTER USER '{user}'@'localhost' IDENTIFIED BY '{password}'; FLUSH PRIVILEGES;"
    with _core().operation_lock:
        try:
            run_sql(engine, db, [sql])
        except RuntimeError as exc:
            raise HTTPException(400, str(exc))
    store.audit('db.user.password', f'{engine}/{db} · {user}')
    return {'user': user, 'password': password, 'url': _url(engine, user, password, db),
            'note': 'Atualiza a variável de ambiente das aplicações que usam este utilizador (ex.: DATABASE_URL).'}


class PermissionIn(BaseModel):
    level: str


@router.post('/{engine}/{db}/users/{user}/permissions')
def set_permissions(engine: str, db: str, user: str, data: PermissionIn):
    _target(engine, db, user)
    if data.level not in LEVELS:
        raise HTTPException(400, 'Nível inválido.')
    with _core().operation_lock:
        try:
            run_sql(engine, db, grant_statements(engine, db, user, data.level))
        except RuntimeError as exc:
            raise HTTPException(400, str(exc))
    store.audit('db.user.permissions', f'{engine}/{db} · {user} · {data.level}')
    return {'ok': True, 'level': data.level}


class UserIn(BaseModel):
    user: str = Field(max_length=63)
    level: str = 'readwrite'


@router.post('/{engine}/{db}/users')
def create_user(engine: str, db: str, data: UserIn):
    _target(engine, db, data.user)
    if data.level not in LEVELS:
        raise HTTPException(400, 'Nível inválido.')
    password = secrets.token_urlsafe(24)
    create = f'CREATE ROLE "{data.user}" LOGIN PASSWORD \'{password}\';' if engine == 'postgresql' else f"CREATE USER '{data.user}'@'localhost' IDENTIFIED BY '{password}';"
    with _core().operation_lock:
        try:
            run_sql(engine, db, [create] + grant_statements(engine, db, data.user, data.level))
        except RuntimeError as exc:
            raise HTTPException(400, str(exc))
    store.audit('db.user.created', f'{engine}/{db} · {data.user} · {data.level}')
    return {'user': data.user, 'password': password, 'url': _url(engine, data.user, password, db), 'level': data.level}


@router.delete('/{engine}/{db}/users/{user}')
def delete_user(engine: str, db: str, user: str):
    _target(engine, db, user)
    sql = [f'REASSIGN OWNED BY "{user}" TO postgres;', f'DROP OWNED BY "{user}";', f'DROP ROLE "{user}";'] if engine == 'postgresql' else [f"DROP USER '{user}'@'localhost';", 'FLUSH PRIVILEGES;']
    with _core().operation_lock:
        try:
            run_sql(engine, db, sql)
        except RuntimeError as exc:
            raise HTTPException(400, str(exc))
    store.audit('db.user.deleted', f'{engine}/{db} · {user}')
    return {'ok': True}
