# XDC Control - (c) 2026 X Delta Core - XDC-SIG:f77e2f02cf1ad925 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Instala sozinho o que um projeto precisa para correr: Nginx, Node.js (versão certa), Python venv, PHP-FPM e Composer, Docker.

O Node.js vem do site oficial (nodejs.org), com a soma SHA-256 verificada, e fica em /opt/node sem tocar nos pacotes do sistema.
Tudo o resto usa o gestor de pacotes da distribuição. Cada passo é registado no log da operação."""
import glob
import hashlib
import json
import platform
import re
import shutil
import tarfile
import tempfile
from pathlib import Path

import httpx

from . import system

NODE_HOME = Path('/opt/node')
SUPPORTED_NODE = (24, 22, 20, 18)
DEFAULT_NODE = 22
ARCH = {'x86_64': 'x64', 'amd64': 'x64', 'aarch64': 'arm64', 'arm64': 'arm64', 'armv7l': 'armv7l'}


def _satisfies(major, spec):
    """Só compara a versão major: >=18, >20, <=22, <23, ^20, ~20.1, 20.x, 18 || 20, *"""
    for clause in str(spec).split('||'):
        ok = True
        for token in clause.split():
            m = re.fullmatch(r'(>=|<=|>|<|=|\^|~)?v?(\d+|x|\*)(?:\.[\dx*]+)*', token)
            if not m:
                continue
            op, num = m[1] or '', m[2]
            if num in {'x', '*'}:
                continue
            n = int(num)
            ok &= {'>=': major >= n, '>': major > n, '<=': major <= n, '<': major < n}.get(op, major == n)
        if ok:
            return True
    return False


def pick_node_major(spec=None):
    """Escolhe a versão major de Node a partir de «engines.node»: prefere a LTS atual (22) se servir, senão a mais recente que sirva."""
    if not spec:
        return DEFAULT_NODE
    fits = [m for m in SUPPORTED_NODE if _satisfies(m, spec)]
    return DEFAULT_NODE if DEFAULT_NODE in fits else (fits[0] if fits else DEFAULT_NODE)


def node_ready():
    return bool(shutil.which('node') and shutil.which('npm'))


def install_node(log, major=DEFAULT_NODE):
    system.require_linux()
    arch = ARCH.get(platform.machine().lower())
    if not arch:
        raise RuntimeError(f'Arquitetura {platform.machine()} sem pacote oficial de Node.js; instala-o à mão.')
    base = f'https://nodejs.org/dist/latest-v{major}.x/'
    log(f'A obter a versão LTS {major} do Node.js em nodejs.org…')
    sums = httpx.get(base + 'SHASUMS256.txt', timeout=30, follow_redirects=True).text
    m = re.search(rf'^([0-9a-f]{{64}})\s+(node-v{major}\.\d+\.\d+-linux-{arch}\.tar\.xz)$', sums, re.M)
    if not m:
        raise RuntimeError(f'Não encontrei o Node.js {major} para {arch} em nodejs.org.')
    sha, name = m[1], m[2]
    folder = name.removesuffix('.tar.xz')
    target = NODE_HOME / folder
    if not (target / 'bin' / 'node').exists():
        NODE_HOME.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='xdc-node-') as tmp:
            archive = Path(tmp) / name
            digest = hashlib.sha256()
            with httpx.stream('GET', base + name, timeout=300, follow_redirects=True) as r, archive.open('wb') as out:
                r.raise_for_status()
                for chunk in r.iter_bytes(1 << 20):
                    digest.update(chunk)
                    out.write(chunk)
            if digest.hexdigest() != sha:
                raise RuntimeError('A soma SHA-256 do Node.js descarregado não corresponde à oficial; a instalação foi cancelada.')
            log(f'{name} verificado (SHA-256). A extrair…')
            with tarfile.open(archive, 'r:xz') as tar:
                if hasattr(tarfile, 'data_filter'):
                    tar.extractall(NODE_HOME, filter='data')
                else:  # Python < 3.11.4: recusa caminhos e ligações perigosas à mão
                    safe = [t for t in tar.getmembers() if not Path(t.name).is_absolute() and '..' not in Path(t.name).parts and not (t.issym() and (Path(t.linkname).is_absolute() or '..' in Path(t.linkname).parts and not t.linkname.startswith('../lib')))]
                    tar.extractall(NODE_HOME, members=safe)
    for binary in ('node', 'npm', 'npx', 'corepack'):
        link, real = Path('/usr/local/bin') / binary, target / 'bin' / binary
        if real.exists():
            link.unlink(missing_ok=True)
            link.symlink_to(real)
    log(system.run([str(target / 'bin' / 'node'), '--version']).strip() and f"Node.js {system.run(['node', '--version']).strip()} instalado em {target}")


def ensure_node(log, spec=None):
    if node_ready():
        return
    install_node(log, pick_node_major(spec))
    if not node_ready():
        raise RuntimeError('O Node.js foi instalado mas não está no PATH (/usr/local/bin).')


def ensure_nginx(log, site=None):
    """Instala o Nginx se faltar. Se outro programa já ocupar as portas 80/443 (um proxy no Docker, por exemplo),
    nunca o disputa: os sites passam a ser publicados por IP e porta, para o proxy existente encaminhar para lá."""
    owner = system.web_ports_taken()
    if owner and site and site.get('access') == 'domain':
        raise RuntimeError(f'As portas 80/443 deste servidor pertencem a «{owner}» (já há um proxy a funcionar). Muda o acesso deste site para «IP e porta» '
                           'e, no teu proxy (por exemplo o Nginx Proxy Manager), cria um Proxy Host do domínio para o IP do servidor nessa porta.')
    if not shutil.which('nginx'):
        log('O Nginx não está instalado: a instalar…')
        try:
            log(system.install('nginx', log))
        except RuntimeError:
            if not (owner and shutil.which('nginx')):
                raise
    if owner:
        default = Path('/etc/nginx/sites-enabled/default')
        if default.is_symlink():
            default.unlink()
            log(f'Retirado o site predefinido do Nginx: a porta 80 continua com «{owner}».')
    system.run(['systemctl', 'enable', '--now', 'nginx'], check=False)


def dotnet_sdks():
    if not shutil.which('dotnet'):
        return []
    return sorted({int(m) for m in re.findall(r'(?m)^(\d+)\.\d+\.\d+', system.run(['dotnet', '--list-sdks'], check=False))})


def target_framework(project_text, installed=()):
    """Versão major do .NET pedida pelo .csproj; sem indicação usa a mais recente instalada (ou a 10)."""
    found = [int(m) for m in re.findall(r'net(\d+)\.\d+', ' '.join(re.findall(r'<TargetFrameworks?>([^<]+)<', project_text or '')))]
    return max(found) if found else max(installed or [10])


def ensure_dotnet(log, project_text=''):
    installed = dotnet_sdks()
    major = target_framework(project_text, installed)
    if major in installed:
        return
    package = f'dotnet-sdk-{major}.0'
    manager = system.package_manager()
    if manager not in {'apt-get', 'dnf'}:
        raise RuntimeError(f'Instala o SDK do .NET {major} (https://dotnet.microsoft.com) e volta a publicar.')
    log(f'Falta o SDK do .NET {major}: a instalar {package}…')
    if manager == 'apt-get':
        system.run_stream([manager, 'update'], log, timeout=600)
    try:
        system.run_stream([manager, 'install', '-y', package], log, timeout=1800)
    except RuntimeError as exc:
        raise RuntimeError(f'Não consegui instalar {package} pelos repositórios da distribuição. Instala o SDK do .NET {major} pelas instruções da Microsoft.\n{str(exc)[-600:]}') from exc


def ensure_python_venv(log):
    try:
        system.run(['python3', '-c', 'import venv, ensurepip'])
        return
    except RuntimeError:
        pass
    log('Falta o módulo venv do Python: a instalar…')
    log(system.install('python-venv'))


def php_sockets():
    return sorted(glob.glob('/run/php/php*-fpm.sock'))


def ensure_php(log, composer=False):
    if not php_sockets():
        log('O PHP-FPM não está instalado: a instalar…')
        log(system.install('php'))
        for unit in sorted(Path('/lib/systemd/system').glob('php*-fpm.service')):
            system.run(['systemctl', 'enable', '--now', unit.stem], check=False)
    if composer and not shutil.which('composer'):
        log('O Composer não está instalado: a instalar…')
        log(system.install('composer'))


def ensure_docker(log):
    if shutil.which('docker'):
        system.run(['systemctl', 'enable', '--now', 'docker'], check=False)
        return
    log('O Docker não está instalado: a instalar…')
    log(system.install('docker'))
    system.run(['systemctl', 'enable', '--now', 'docker'], check=False)
    if not shutil.which('docker'):
        raise RuntimeError('docker: command not found depois da instalação. Instala o Docker manualmente (docs.docker.com/engine/install).')


def project_needs(site):
    """Lista legível do que este projeto vai instalar se faltar (para mostrar antes de publicar)."""
    need = ['Nginx'] if not shutil.which('nginx') else []
    runtime = site.get('runtime')
    if runtime == 'node' or site.get('build') == 'npm':
        need += [] if node_ready() else ['Node.js']
    if runtime == 'python':
        need.append('Python venv')
    if runtime == 'php' and not php_sockets():
        need.append('PHP-FPM')
    if runtime == 'docker' and not shutil.which('docker'):
        need.append('Docker')
    if runtime == 'app':
        kinds = {c.get('kind') for c in site.get('components') or []}
        if kinds & {'static', 'node'} and not node_ready():
            need.append('Node.js')
        if 'dotnet' in kinds and not dotnet_sdks():
            need.append('SDK .NET')
    return need


def ensure_for(site, log, node_spec=None):
    """Garante tudo o que o projeto precisa antes de o publicar."""
    system.require_linux()
    ensure_nginx(log, site)
    runtime = site.get('runtime')
    if runtime == 'node' or site.get('build') == 'npm':
        ensure_node(log, node_spec)
    if runtime == 'python':
        ensure_python_venv(log)
    if runtime == 'php':
        ensure_php(log, composer=True)
    if runtime == 'docker':
        ensure_docker(log)
