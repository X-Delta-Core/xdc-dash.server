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
DOTNET_HOME = Path('/opt/dotnet')
DOTNET_INDEX = 'https://builds.dotnet.microsoft.com/dotnet/release-metadata'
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


def install_node(log, major=DEFAULT_NODE, link=True):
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
    for binary in ('node', 'npm', 'npx', 'corepack') if link else ():
        shortcut, real = Path('/usr/local/bin') / binary, target / 'bin' / binary
        if real.exists():
            shortcut.unlink(missing_ok=True)
            shortcut.symlink_to(real)
    version = system.run([str(target / 'bin' / 'node'), '--version']).strip()
    log(f'Node.js {version} instalado em {target}')
    return target


def installed_node_major():
    try:
        found = re.match(r'v(\d+)\.', system.run(['node', '--version']).strip())
    except RuntimeError:
        return None
    return int(found[1]) if found else None


def _own_node(major):
    """Pasta `bin` de uma versão major já descarregada pelo painel em /opt/node."""
    found = sorted(NODE_HOME.glob(f'node-v{major}.*/bin/node')) if NODE_HOME.is_dir() else []
    return str(found[-1].parent) if found else None


def node_bin_for(spec):
    """Pasta `bin` a usar quando o Node do sistema não serve ao projeto; None quando o do sistema serve."""
    if not spec or not node_ready():
        return None
    current = installed_node_major()
    if current is None or _satisfies(current, spec):
        return None
    return _own_node(pick_node_major(spec))


def ensure_node(log, spec=None):
    """Garante um Node.js que sirva o projeto. Se o do sistema for de outra versão major, descarrega a certa para o lado,
    sem trocar a que os outros projetos usam, e devolve a pasta `bin` dela (None: usar a do sistema)."""
    if not node_ready():
        install_node(log, pick_node_major(spec))
        if not node_ready():
            raise RuntimeError('O Node.js foi instalado mas não está no PATH (/usr/local/bin).')
        return None
    current = installed_node_major() if spec else None
    if current is None or _satisfies(current, spec):
        return None
    wanted = pick_node_major(spec)
    if not _satisfies(wanted, spec):
        log(f'Aviso: o projeto pede Node «{spec}», que não corresponde a nenhuma versão LTS suportada; uso a {current}.')
        return None
    log(f'O projeto pede Node «{spec}» e o servidor tem a versão {current}: a preparar a {wanted} só para este projeto.')
    return _own_node(wanted) or str(install_node(log, wanted, link=False) / 'bin')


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


ICU_DIRS = ('/usr/lib', '/usr/lib64', '/lib', '/lib64', '/usr/local/lib')
ICU_PACKAGES = {'dnf': 'libicu', 'apk': 'icu-libs', 'pacman': 'icu'}


def icu_present():
    """Procura a libicuuc sem varrer o disco: primeiro a cache do ldconfig, depois as pastas de bibliotecas habituais
    e as suas subpastas diretas (ex.: /usr/lib/x86_64-linux-gnu). Um glob recursivo em /usr/lib pode demorar horas."""
    for ldconfig in ('ldconfig', '/sbin/ldconfig', '/usr/sbin/ldconfig'):
        if shutil.which(ldconfig) or Path(ldconfig).is_file():
            try:
                if 'libicuuc.so' in system.run([ldconfig, '-p'], timeout=10, check=False):
                    return True
            except RuntimeError:
                pass
            break
    return any(glob.glob(f'{base}/libicuuc.so*') or glob.glob(f'{base}/*/libicuuc.so*') for base in ICU_DIRS if Path(base).is_dir())


def icu_package(manager):
    """Nome do pacote ICU na distribuição. No Debian/Ubuntu leva a versão no nome (libicu72, libicu76…): escolhe a mais recente."""
    if manager != 'apt-get':
        return ICU_PACKAGES.get(manager)
    found = re.findall(r'(?m)^(libicu\d+)\s', system.run(['apt-cache', 'search', '--names-only', r'^libicu[0-9]+$'], check=False))
    return max(found, key=lambda name: int(name[6:])) if found else None


def ensure_icu(log):
    """O .NET aborta sem a biblioteca ICU («Couldn't find a valid ICU package»). Instala-a antes de usar o SDK."""
    if platform.system() != 'Linux' or icu_present():
        return
    manager = system.package_manager()
    if manager == 'apt-get':
        system.run_stream([manager, 'update'], log, timeout=600)
    package = icu_package(manager)
    if not package:
        raise RuntimeError('O .NET precisa da biblioteca ICU (libicu) e não a encontrei nos pacotes desta distribuição. Instala-a e volta a publicar.')
    log(f'O .NET precisa da biblioteca ICU: a instalar {package}…')
    flags = {'apt-get': ['install', '-y'], 'dnf': ['install', '-y'], 'apk': ['add'], 'pacman': ['-S', '--needed', '--noconfirm']}
    system.run_stream([manager, *flags[manager], package], log, timeout=1200)


def ensure_dotnet(log, project_text=''):
    ensure_icu(log)
    installed = dotnet_sdks()
    major = target_framework(project_text, installed)
    if major in installed:
        return
    package = f'dotnet-sdk-{major}.0'
    manager = system.package_manager()
    if manager in {'apt-get', 'dnf'}:
        log(f'Falta o SDK do .NET {major}: a instalar {package}…')
        try:
            if manager == 'apt-get':
                system.run_stream([manager, 'update'], log, timeout=600)
            system.run_stream([manager, 'install', '-y', package], log, timeout=1800)
            return
        except RuntimeError:
            log('A distribuição não tem este pacote (é o caso do Debian): uso o SDK oficial da Microsoft.')
    install_dotnet(log, major)


def dotnet_download(releases, rid):
    """(versão, endereço, SHA-512) do SDK mais recente do canal para esta arquitetura, a partir do índice da Microsoft."""
    wanted = releases.get('latest-sdk')
    for release in releases.get('releases') or []:
        for sdk in [release.get('sdk') or {}, *(release.get('sdks') or [])]:
            if sdk.get('version') != wanted:
                continue
            for item in sdk.get('files') or []:
                if item.get('rid') == rid and item.get('name') == f'dotnet-sdk-{rid}.tar.gz':
                    return wanted, item['url'], item['hash'].lower()
    return None


def install_dotnet(log, major):
    """SDK .NET oficial em /opt/dotnet, com a soma SHA-512 verificada. Várias versões convivem na mesma pasta."""
    system.require_linux()
    arch = ARCH.get(platform.machine().lower())
    if arch not in {'x64', 'arm64'}:
        raise RuntimeError(f'Não há SDK .NET oficial para a arquitetura {platform.machine()}.')
    try:
        index = httpx.get(f'{DOTNET_INDEX}/{major}.0/releases.json', timeout=60, follow_redirects=True)
        index.raise_for_status()
        found = dotnet_download(index.json(), f'linux-{arch}')
        if not found:
            raise RuntimeError(f'Não encontrei o SDK .NET {major} para linux-{arch} no índice da Microsoft.')
        version, url, expected = found
        if not url.startswith('https://builds.dotnet.microsoft.com/'):
            raise RuntimeError('Endereço de descarga inesperado para o SDK .NET.')
        log(f'A descarregar o SDK .NET {version} da Microsoft (cerca de 220 MB)…')
        with tempfile.TemporaryDirectory(prefix='xdc-dotnet-') as tmp:
            archive = Path(tmp) / 'dotnet.tar.gz'
            digest = hashlib.sha512()
            with httpx.stream('GET', url, timeout=900, follow_redirects=True) as response, archive.open('wb') as out:
                response.raise_for_status()
                for chunk in response.iter_bytes(1 << 20):
                    digest.update(chunk)
                    out.write(chunk)
            if digest.hexdigest() != expected:
                raise RuntimeError('A soma SHA-512 do SDK .NET não confere: a descarga foi rejeitada.')
            DOTNET_HOME.mkdir(parents=True, exist_ok=True)
            with tarfile.open(archive) as tar:
                tar.extractall(DOTNET_HOME, **({'filter': 'tar'} if hasattr(tarfile, 'tar_filter') else {}))
    except (httpx.HTTPError, OSError, ValueError, tarfile.TarError) as exc:
        raise RuntimeError(f'Não foi possível instalar o SDK .NET {major}: {exc}') from exc
    DOTNET_HOME.chmod(0o755)
    link = Path('/usr/local/bin/dotnet')
    link.unlink(missing_ok=True)
    link.symlink_to(DOTNET_HOME / 'dotnet')
    if major not in dotnet_sdks():
        raise RuntimeError('O SDK .NET foi descarregado mas não arranca. Instala a biblioteca ICU (libicu) e volta a publicar.')
    log(f'SDK .NET {version} instalado em {DOTNET_HOME}.')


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


PHP_EXTENSIONS = ('curl', 'mbstring')
PHP_POOL_MARK = '; xdc: afinado pelo painel'


def php_missing_extensions():
    modules = system.run(['php', '-m'], check=False).lower() if shutil.which('php') else ''
    return [x for x in PHP_EXTENSIONS if x not in modules.split()]


def php_pool_plan(text, mem_mb):
    """Valores do pool www para tráfego real. O pool de origem (pm.max_children = 5) só atende 5 pedidos PHP de cada vez:
    num pico fica tudo em fila. ~48 MB por processo, até 1/4 da memória, entre 16 e 128. Só sobe, nunca desce o que lá está."""
    children = max(16, min(128, mem_mb // 4 // 48))
    current = re.search(r'(?m)^\s*pm\.max_children\s*=\s*(\d+)', text)
    if current and int(current[1]) >= children:
        return None
    wanted = {'pm': 'dynamic', 'pm.max_children': str(children), 'pm.start_servers': str(max(4, children // 8)),
              'pm.min_spare_servers': str(max(2, children // 16)), 'pm.max_spare_servers': str(max(8, children // 4)), 'pm.max_requests': '1000'}
    for key, value in wanted.items():
        line = f'{key} = {value}'
        pattern = rf'(?m)^\s*;?\s*{re.escape(key)}\s*=.*$'
        text = re.sub(pattern, line, text, count=1) if re.search(pattern, text) else text.rstrip('\n') + '\n' + line + '\n'
    return text if PHP_POOL_MARK in text else text.rstrip('\n') + '\n' + PHP_POOL_MARK + '\n'


def tune_php_pools(log=None):
    """Sobe o pool www de cada PHP-FPM instalado (Debian/Ubuntu: /etc/php/<versão>/fpm/pool.d/www.conf) e recarrega-o."""
    try:
        mem_mb = int(re.search(r'MemTotal:\s+(\d+)', Path('/proc/meminfo').read_text())[1]) // 1024
    except (OSError, TypeError):
        return
    for pool in sorted(Path('/etc/php').glob('*/fpm/pool.d/www.conf')):
        text = pool.read_text()
        tuned = php_pool_plan(text, mem_mb)
        if not tuned:
            continue
        pool.write_text(tuned)
        version = pool.parts[3]
        binary = shutil.which(f'php-fpm{version}')
        if binary and 'test is successful' not in system.run([binary, '-t'], check=False):
            pool.write_text(text)          # configuração inválida: volta ao que estava
            continue
        system.run(['systemctl', 'reload', f'php{version}-fpm'], check=False)
        if log:
            log(f'PHP {version}: pool afinado para tráfego ({re.search(r"pm.max_children = (\d+)", tuned)[1]} processos).')


def ensure_php(log, composer=False):
    if not php_sockets():
        log('O PHP-FPM não está instalado: a instalar…')
        log(system.install('php'))
        for unit in sorted(Path('/lib/systemd/system').glob('php*-fpm.service')):
            system.run(['systemctl', 'enable', '--now', unit.stem], check=False)
    elif php_missing_extensions():
        log(f"Faltam extensões PHP ({', '.join(php_missing_extensions())}): a instalar…")
        log(system.install('php'))
        for unit in sorted(Path('/lib/systemd/system').glob('php*-fpm.service')):
            system.run(['systemctl', 'restart', unit.stem], check=False)
    tune_php_pools(log)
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
