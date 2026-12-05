# XDC Control - (c) 2026 X Delta Core - XDC-SIG:1ee15433647e29d9 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Base de dados de um projeto: cria-a com uma conta só dela, escreve a ligação no `.env` e importa um ficheiro SQL.

A palavra-passe é gerada no servidor e vai diretamente para o `.env` do projeto: nunca passa pelo navegador. A importação
corre como o utilizador `nobody` com a conta limitada da própria base, para um dump não conseguir tocar no resto do sistema."""
import os
import re
import secrets
import shutil
import subprocess
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import dbexplorer, deploy, store, system

router = APIRouter(prefix='/api/projectdb')   # só administradores (accounts.ADMIN_ONLY)
ENGINES = {'mariadb': {'port': 3306, 'binaries': ('mariadbd', 'mysqld'), 'label': 'MariaDB'},
           'postgresql': {'port': 5432, 'binaries': ('pg_ctlcluster', 'psql'), 'label': 'PostgreSQL'}}
PREFIX = re.compile(r'(?:[A-Z][A-Z0-9]{0,20}_)?')
NAME = re.compile(r'[a-z][a-z0-9_]{1,30}')
REPO_SQL = re.compile(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+){0,3}\.sql')
MAX_IMPORT = 512 * 1024 * 1024
# um dump de outro alojamento traz o nome da base antiga: aqui entra sempre na base do projeto
OTHER_DATABASE = re.compile(rb'^\s*(?:USE\s|CREATE\s+DATABASE\s|DROP\s+DATABASE\s|\\c(?:onnect)?\s)', re.I)


def _core():
    from . import app
    return app


def _site(site_id):
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Site não encontrado.')
    return site


def connection(env, prefix=''):
    """A ligação guardada no `.env` (com a palavra-passe: só para uso no servidor)."""
    name, user, password = env.get(prefix + 'DB_NAME'), env.get(prefix + 'DB_USER'), env.get(prefix + 'DB_PASSWORD')
    if not (name and user and password and NAME.fullmatch(name) and NAME.fullmatch(user)):
        return None
    engine = 'postgresql' if env.get(prefix + 'DB_PORT') == '5432' else 'mariadb'
    local = env.get(prefix + 'DB_HOST', '127.0.0.1') in ('127.0.0.1', 'localhost')
    return {'prefix': prefix, 'engine': engine, 'name': name, 'user': user, 'password': password, 'local': local}


def variables(engine, name, user, password, prefix=''):
    """Os nomes que as aplicações Node, PHP, Python e ASP.NET costumam ler."""
    port = ENGINES[engine]['port']
    scheme = 'postgres' if engine == 'postgresql' else 'mysql'     # postgres:// (Node pg, Prisma, Django, Rails leem os dois esquemas)
    dotnet = (f'Host=127.0.0.1;Port={port};Database={name};Username={user};Password={password}' if engine == 'postgresql'
              else f'Server=127.0.0.1;Port={port};Database={name};User ID={user};Password={password}')
    out = {prefix + 'DB_HOST': '127.0.0.1', prefix + 'DB_PORT': str(port), prefix + 'DB_NAME': name,
           prefix + 'DB_USER': user, prefix + 'DB_PASSWORD': password,
           'ConnectionStrings__' + (prefix.rstrip('_').capitalize() or 'Default'): dotnet}
    if not prefix:
        out['DATABASE_URL'] = f'{scheme}://{user}:{password}@127.0.0.1:{port}/{name}'
    return out


def statements(engine, name, user, password):
    if engine == 'postgresql':
        # a role é criada ou atualizada (uma tentativa anterior que falhou no CREATE DATABASE deixava-a órfã e bloqueava a seguinte)
        # privilégios mínimos: a conta só entra e é dona da sua base (sem superutilizador, sem criar bases ou contas);
        # PUBLIC perde CONNECT e TEMP, por isso as contas das outras aplicações não chegam a esta base
        limits = 'LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS'
        return [f'DO $xdc$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = \'{user}\') THEN ALTER ROLE "{user}" {limits} PASSWORD \'{password}\'; '
                f'ELSE CREATE ROLE "{user}" {limits} PASSWORD \'{password}\'; END IF; END $xdc$;',
                f'CREATE DATABASE "{name}" OWNER "{user}" ENCODING \'UTF8\' TEMPLATE template0;', f'REVOKE ALL ON DATABASE "{name}" FROM PUBLIC;']
    out = [f'CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;']
    for host in ('localhost', '127.0.0.1'):
        out += [f"CREATE OR REPLACE USER '{user}'@'{host}' IDENTIFIED BY '{password}';", f"GRANT ALL PRIVILEGES ON `{name}`.* TO '{user}'@'{host}';"]
    return out + ['FLUSH PRIVILEGES;']


def ensure_engine(engine, log):
    if not any(shutil.which(b) or Path('/usr/sbin', b).exists() for b in ENGINES[engine]['binaries']):
        log(f"{ENGINES[engine]['label']} não está instalado: a instalar…")
        log(system.install(engine, log))
        if engine == 'postgresql':
            from . import pgserver
            pgserver.configure(log)        # só 127.0.0.1/::1, scram-sha-256, memória pela RAM, arranque automático
    unit = 'mariadb' if engine == 'mariadb' else 'postgresql'
    system.run(['systemctl', 'enable', '--now', unit], check=False)


def repository_files(site):
    """Ficheiros .sql da publicação mais recente (mesmo que ela tenha falhado por ainda não haver base de dados)."""
    releases = deploy.site_path(site) / 'releases'
    found = sorted(p for p in releases.iterdir() if p.is_dir()) if releases.is_dir() else []
    if not found:
        return None, []
    root = found[-1]
    files = [p.relative_to(root).as_posix() for pattern in ('*.sql', 'sql/*.sql', 'database/*.sql', 'db/*.sql') for p in root.glob(pattern) if p.is_file()]
    return root, sorted(files)


@router.get('/{site_id}')
def overview(site_id: str):
    site = _site(site_id)
    env = deploy.environment(site)
    prefixes = sorted({k[:-len('DB_NAME')] for k in env if k.endswith('DB_NAME') and PREFIX.fullmatch(k[:-len('DB_NAME')])})
    links = [{k: v for k, v in found.items() if k != 'password'} for found in (connection(env, p) for p in prefixes) if found]
    return {'links': links, 'files': repository_files(site)[1]}


class CreateIn(BaseModel):
    engine: str = Field(pattern=r'^(mariadb|postgresql)$')
    name: str = Field(pattern=r'^[a-z][a-z0-9_]{1,30}$')
    prefix: str = Field(default='', max_length=22)
    overwrite: bool = False


@router.post('/{site_id}')
def create(site_id: str, data: CreateIn):
    site = _site(site_id)
    if not PREFIX.fullmatch(data.prefix):
        raise HTTPException(400, 'Prefixo inválido: maiúsculas e algarismos terminados em _ (ex.: TIM_) ou vazio.')
    if data.name in {'mysql', 'postgres', 'root', 'sys', 'information_schema', 'performance_schema'}:
        raise HTTPException(400, 'Esse nome é reservado pelo sistema.')
    existing = [k for k in (data.prefix + 'DB_NAME', data.prefix + 'DB_PASSWORD') if k in deploy.environment(site)]
    if existing and not data.overwrite:
        raise HTTPException(409, f"O projeto já tem {', '.join(existing)}. Marca «substituir a ligação» para as trocar pela base nova.")

    def perform(log):
        system.require_linux()
        ensure_engine(data.engine, log)
        label = ENGINES[data.engine]['label']
        taken = [d for d in system.databases() if not d.get('error') and not d.get('container') and d.get('name') == data.name]
        if taken:
            raise RuntimeError(f'Já existe uma base de dados chamada {data.name}. Escolhe outro nome.')
        password = secrets.token_urlsafe(24)
        target = dbexplorer.Target(data.engine, 'postgres' if data.engine == 'postgresql' else 'mysql', None, 'postgres')
        for sql in statements(data.engine, data.name, data.name, password):
            try:
                dbexplorer.execute(target.client(), stdin=sql + '\n', timeout=60)
            except RuntimeError as exc:
                raise RuntimeError(str(exc)[-600:].replace(password, '••••')) from None
        dbexplorer.forget()
        log(f'✓ {label}: base «{data.name}» criada com uma conta que só a ela chega.')
        values = variables(data.engine, data.name, data.name, password, data.prefix)
        deploy.save_environment(site, values, mode='merge')
        log('✓ Ligação guardada no .env do projeto: ' + ', '.join(values))
        try:
            deploy.restart(site, log)
        except (OSError, RuntimeError) as exc:
            log(f'Aviso: o projeto ainda não arrancou ({exc}). Importa o esquema ou os dados e volta a publicar.')

    store.audit('db.project.created', f'{site_id} · {data.engine}/{data.name}')
    return _core().enqueue(f'site.{site_id}.database', perform, unique=True)


def clean_dump(source: Path, target: Path):
    """Copia o dump sem as linhas que mudam de base de dados."""
    import gzip
    with source.open('rb') as probe:
        zipped = probe.read(2) == b'\x1f\x8b'
    size, skipped = 0, 0
    with (gzip.open if zipped else open)(source, 'rb') as reader, target.open('wb') as writer:
        while line := reader.readline(1 << 20):
            if OTHER_DATABASE.match(line):
                skipped += 1
                continue
            size += len(line)
            if size > MAX_IMPORT * 4:
                raise RuntimeError('O ficheiro descomprimido é demasiado grande.')
            writer.write(line)
    return skipped


def client_command(link):
    """Cliente como `nobody`, com a conta limitada; a palavra-passe vai pelo ambiente, nunca pela linha de comandos."""
    if link['engine'] == 'postgresql':
        return (['runuser', '-u', 'nobody', '--', 'psql', '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-h', '127.0.0.1', '-U', link['user'], '-d', link['name']],
                {'PGPASSWORD': link['password']})
    client = shutil.which('mariadb') or shutil.which('mysql') or 'mariadb'
    return (['runuser', '-u', 'nobody', '--', client, '--no-defaults', '--sandbox', '--binary-mode', '--default-character-set=utf8mb4',
             '-h', '127.0.0.1', '-u', link['user'], link['name']], {'MYSQL_PWD': link['password']})


def run_import(link, source: Path, log):
    clean = source.with_suffix('.clean')
    try:
        skipped = clean_dump(source, clean)
        if skipped:
            log(f'{skipped} linha(s) que escolhiam outra base de dados foram ignoradas.')
        command, secret = client_command(link)
        log(f"A importar para «{link['name']}»…")
        with clean.open('rb') as stdin:
            result = subprocess.run(command, stdin=stdin, capture_output=True, timeout=3600, env={**os.environ, **secret, 'HOME': '/tmp'}, cwd='/')
        if result.returncode:
            raise RuntimeError('A importação parou no primeiro erro:\n' + result.stderr.decode(errors='replace')[-2000:])
        dbexplorer.forget()
        log('✓ Importação concluída.')
    finally:
        clean.unlink(missing_ok=True)


def _link(site, prefix):
    link = connection(deploy.environment(site), prefix) if PREFIX.fullmatch(prefix) else None
    if not link or not link['local']:
        raise HTTPException(409, 'Este projeto não tem uma base de dados local ligada com esse prefixo. Cria-a primeiro em «Base de dados».')
    return link


@router.put('/{site_id}/import')
async def upload(site_id: str, request: Request, prefix: str = ''):
    """Corpo do pedido: o ficheiro .sql (ou .sql.gz) exportado, por exemplo, do phpMyAdmin."""
    site = _site(site_id)
    link = _link(site, prefix)
    folder = store.DATA / 'imports'
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / f'{site_id}-{time.time_ns()}.sql'
    size = 0
    try:
        with path.open('wb') as out:
            path.chmod(0o600)
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_IMPORT:
                    raise HTTPException(413, f'O ficheiro excede o limite de {MAX_IMPORT // 1048576} MB.')
                out.write(chunk)
        if not size:
            raise HTTPException(400, 'O ficheiro está vazio.')
    except BaseException:
        path.unlink(missing_ok=True)
        raise

    def perform(log):
        try:
            system.require_linux()
            run_import(link, path, log)
        finally:
            path.unlink(missing_ok=True)

    store.audit('db.project.imported', f'{site_id} · {link["name"]} · {size} B')
    return _core().enqueue(f'site.{site_id}.import', perform)


class RepoImportIn(BaseModel):
    file: str = Field(max_length=200)
    prefix: str = Field(default='', max_length=22)


@router.post('/{site_id}/import-repository')
def import_repository(site_id: str, data: RepoImportIn):
    site = _site(site_id)
    link = _link(site, data.prefix)
    root, files = repository_files(site)
    if not REPO_SQL.fullmatch(data.file) or data.file not in files:
        raise HTTPException(404, 'Ficheiro SQL não encontrado no repositório.')
    source = (root / data.file).resolve()
    if not source.is_relative_to(root.resolve()):
        raise HTTPException(400, 'Caminho inválido.')

    def perform(log):
        system.require_linux()
        folder = store.DATA / 'imports'
        folder.mkdir(mode=0o700, exist_ok=True)
        copy = folder / f'{site_id}-{time.time_ns()}.sql'
        try:
            shutil.copyfile(source, copy)
            copy.chmod(0o600)
            log(f'Ficheiro do repositório: {data.file}')
            run_import(link, copy, log)
        finally:
            copy.unlink(missing_ok=True)

    store.audit('db.project.imported', f'{site_id} · {link["name"]} · {data.file}')
    return _core().enqueue(f'site.{site_id}.import', perform)
