# XDC Keel - (c) 2026 X Delta Core - XDC-SIG:87ac97a942425199 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server
"""Ligações entre projetos e verificações reais: endereços de cada projeto para os outros, teste das ligações que estão no
`.env` (sem nunca devolver os valores) e um ensaio completo do ASP.NET no próprio servidor."""
import re
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException

from . import deploy, projectdb, runtimes, store, system

router = APIRouter(prefix='/api')


def _core():
    from . import app
    return app


def _site(site_id):
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Site não encontrado.')
    return site


def internal_address(site):
    """Como outro projeto, no mesmo servidor, fala com este sem sair para a Internet."""
    if site.get('runtime') in ('node', 'python', 'docker'):
        return f"http://127.0.0.1:{site['port']}"
    if site.get('runtime') == 'app':
        servers = [c for c in site.get('components') or [] if c.get('kind') != 'static' and c.get('port')]
        if servers:
            chosen = next((c for c in servers if c['path'] == '/api'), servers[0])
            return f"http://127.0.0.1:{chosen['port']}"
    return ''


@router.get('/sites/{site_id}/neighbors')
def neighbors(site_id: str):
    _site(site_id)
    out = []
    for other in store.sites():
        if other['id'] == site_id:
            continue
        public = f"https://{other['domain']}" if other.get('access') != 'ip' and other.get('domain') else ''
        internal = internal_address(other)
        if public or internal:
            out.append({'id': other['id'], 'name': other.get('name') or other['id'], 'runtime': other.get('runtime'), 'internal': internal, 'public': public})
    return {'projects': out}


def check_url(name, value):
    parts = urlsplit(value)
    target = (parts.hostname or '') + (f':{parts.port}' if parts.port else '')   # sem utilizador, palavra-passe, caminho nem parâmetros
    started = time.monotonic()
    try:
        status = httpx.get(value, timeout=6, follow_redirects=False).status_code
    except (httpx.HTTPError, ValueError) as exc:
        return {'name': name, 'target': target, 'ok': False, 'detail': f'sem resposta ({exc.__class__.__name__})'}
    return {'name': name, 'target': target, 'ok': status < 500, 'detail': f'HTTP {status} · {int((time.monotonic() - started) * 1000)} ms'}


def check_database(link):
    label = f"{link['prefix']}DB_*"
    command, secret = projectdb.client_command(link)
    command += ['-c', 'SELECT 1'] if link['engine'] == 'postgresql' else ['-e', 'SELECT 1']
    try:
        result = subprocess.run(command, capture_output=True, timeout=15, env={**os.environ, **secret, 'HOME': '/tmp'}, cwd='/')
    except (OSError, subprocess.SubprocessError) as exc:
        return {'name': label, 'target': link['name'], 'ok': False, 'detail': exc.__class__.__name__}
    error = result.stderr.decode(errors='replace').strip().splitlines()
    return {'name': label, 'target': link['name'], 'ok': result.returncode == 0, 'detail': 'ligação aceite' if result.returncode == 0 else (error[-1][:200] if error else 'recusada')}


@router.post('/sites/{site_id}/check-links')
def check_links(site_id: str):
    """Pede, a partir do servidor, cada endereço http(s) do `.env` e entra em cada base ligada."""
    site = _site(site_id)
    env = deploy.environment(site)
    results = [check_url(k, v) for k, v in list(env.items()) if re.match(r'https?://[^\s,]+$', v)][:20]
    for key in env:
        if key.endswith('DB_NAME'):
            link = projectdb.connection(env, key[:-len('DB_NAME')])
            if link and link['local'] and system.LINUX:
                results.append(check_database(link))
    own = internal_address(site)
    if own and site.get('deployed_at'):
        results.insert(0, check_url('Este projeto (interno)', own))
    return {'results': results}


# ---------------------------------------------------------------- ensaio do ASP.NET
PROJECT = '''<Project Sdk="Microsoft.NET.Sdk.Web">
  <PropertyGroup><TargetFramework>net10.0</TargetFramework><Nullable>enable</Nullable><ImplicitUsings>enable</ImplicitUsings></PropertyGroup>
</Project>
'''
PROGRAM = '''var app = WebApplication.CreateBuilder(args).Build();
app.MapGet("/health", () => Results.Ok(new { ok = true, runtime = Environment.Version.ToString() }));
app.Run();
'''


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def dotnet_trial(log):
    """Instala o SDK se faltar, publica uma aplicação ASP.NET mínima como `nobody`, arranca-a e pede /health."""
    system.require_linux()
    runtimes.ensure_dotnet(log, PROJECT)
    dotnet = shutil.which('dotnet') or '/usr/bin/dotnet'
    # Mesmo caminho de um deploy verdadeiro: utilizador isolado do painel, com pasta pessoal própria e TMPDIR dentro dela. Com «nobody» (sem pasta
    # pessoal) o .NET não conseguia criar o mutex «NuGet-Migrations» e o ensaio falhava logo, mesmo com o SDK em ordem.
    user = 'xdc-dotnet-trial'
    deploy.ensure_user(user)
    home = Path(deploy.user_home(user))
    folder = Path(tempfile.mkdtemp(prefix='trial-', dir=home))
    process = None
    try:
        (folder / 'Trial.csproj').write_text(PROJECT)
        (folder / 'Program.cs').write_text(PROGRAM)
        system.run(['chown', '-R', f'{user}:{user}', str(folder)])
        log('A publicar uma aplicação ASP.NET de ensaio…')
        log(deploy.as_user(user, [dotnet, 'publish', 'Trial.csproj', '-c', 'Release', '-o', str(folder / 'out'), '--nologo'], cwd=str(folder), timeout=900,
                           env={'DOTNET_CLI_TELEMETRY_OPTOUT': '1', 'DOTNET_NOLOGO': '1'}))
        port = free_port()
        process = subprocess.Popen(deploy.clean_env({'HOME': str(home), 'TMPDIR': str(home / '.tmp'), 'DOTNET_CLI_TELEMETRY_OPTOUT': '1', 'DOTNET_NOLOGO': '1',
                                                      'ASPNETCORE_URLS': f'http://127.0.0.1:{port}'}) + ['runuser', '-u', user, '--', dotnet, str(folder / 'out' / 'Trial.dll')],
                                   cwd=str(folder / 'out'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        last = 'sem resposta'
        for _ in range(40):
            time.sleep(0.5)
            try:
                response = httpx.get(f'http://127.0.0.1:{port}/health', timeout=3)
                if response.status_code == 200:
                    log(f"✓ ASP.NET pronto neste servidor: .NET {response.json().get('runtime')} respondeu em /health.")
                    return
                last = f'HTTP {response.status_code}'
            except (httpx.HTTPError, ValueError) as exc:
                last = exc.__class__.__name__
        raise RuntimeError(f'A aplicação de ensaio publicou mas não respondeu ({last}).')
    finally:
        if process:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
        shutil.rmtree(folder, ignore_errors=True)


@router.post('/runtimes/dotnet/check')
def dotnet_check():
    store.audit('runtime.dotnet.check', '')
    return _core().enqueue('runtime.dotnet.check', dotnet_trial, unique=True)
