# XDC Control - (c) 2026 X Delta Core - XDC-SIG:5dff05100303bc4b - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Aplicações completas: vários componentes no mesmo repositório (por exemplo React ou Node no frontend e ASP.NET no
backend), cada um construído, verificado e arrancado à sua maneira, atrás do mesmo endereço.

Um componente é `{id, kind, dir, path}` mais o que o seu tipo precisa:
- `static`: ficheiros servidos pelo Nginx (`build` corre `npm run build`; `output` é a pasta publicada);
- `node`: processo `npm start` na porta `port`;
- `dotnet`: `dotnet publish` do `project` (.csproj) e processo na porta `port`;
- `python`: ambiente virtual e `start_command`."""
import json
import re
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import runtimes, system

KINDS = ('static', 'node', 'dotnet', 'python')
ID = re.compile(r'[a-z][a-z0-9]{0,11}')
PATH = re.compile(r'/|(?:/[A-Za-z0-9_-]{1,40}){1,3}')
RELATIVE = re.compile(r'[A-Za-z0-9_./ -]{1,160}')
HEALTH = re.compile(r'/[A-Za-z0-9_./-]{0,120}')


def _relative(value, label):
    value = (value or '.').strip().replace('\\', '/').rstrip('/') or '.'
    if not RELATIVE.fullmatch(value) or value.startswith(('/', '-')) or '..' in value.split('/'):
        raise ValueError(f'{label} inválida: usa um caminho relativo dentro do repositório.')
    return value


def validate(components, start_pattern):
    """Valida e normaliza a lista de componentes."""
    if not isinstance(components, list) or not 1 <= len(components) <= 4:
        raise ValueError('Uma aplicação completa tem entre 1 e 4 componentes.')
    out, ids, paths, ports = [], set(), set(), set()
    for raw in components:
        if not isinstance(raw, dict):
            raise ValueError('Componente inválido.')
        kind, cid = raw.get('kind'), str(raw.get('id') or '')
        if kind not in KINDS:
            raise ValueError('Tipo de componente não suportado (static, node, dotnet ou python).')
        if not ID.fullmatch(cid) or cid in ids:
            raise ValueError('Cada componente precisa de um nome curto e único (letras minúsculas e números).')
        path = str(raw.get('path') or '/').rstrip('/') or '/'
        if not PATH.fullmatch(path) or path in paths:
            raise ValueError('Cada componente precisa de um caminho único no endereço, por exemplo / ou /api.')
        item = {'id': cid, 'kind': kind, 'path': path, 'dir': _relative(raw.get('dir'), 'Pasta do componente')}
        if kind == 'static':
            if path != '/':
                raise ValueError('Os ficheiros estáticos são sempre servidos no endereço principal (/).')
            item['build'] = bool(raw.get('build', True))
            item['output'] = _relative(raw.get('output'), 'Pasta publicada')
        else:
            try:
                port = int(raw.get('port') or 0)
            except (TypeError, ValueError):
                port = 0
            if not 1024 <= port <= 65535 or port in ports:
                raise ValueError('Cada processo precisa de uma porta interna própria entre 1024 e 65535.')
            ports.add(port)
            health = str(raw.get('health') or '/')
            if not HEALTH.fullmatch(health):
                raise ValueError('Caminho de verificação inválido.')
            item.update(port=port, health=health, strip=bool(raw.get('strip', False)))
        if kind == 'node':
            item['build'] = bool(raw.get('build', True))
        if kind == 'dotnet':
            project = str(raw.get('project') or '').strip()
            if project:
                project = _relative(project, 'Projeto .NET')
                if not project.endswith('.csproj'):
                    raise ValueError('O projeto .NET é um ficheiro .csproj.')
            item['project'] = project
        if kind == 'python':
            command = str(raw.get('start_command') or '')
            if not start_pattern.fullmatch(command):
                raise ValueError('Indica o comando de arranque do componente Python (sem ; | & ou aspas).')
            item['start_command'] = command
        ids.add(cid)
        paths.add(path)
        out.append(item)
    if '/' not in paths:
        raise ValueError('Um dos componentes tem de responder no endereço principal (/).')
    return out


def ports(site):
    return [c['port'] for c in site.get('components') or [] if c.get('port')]


def processes(site):
    return [c for c in site.get('components') or [] if c['kind'] != 'static']


def unit_name(site, component):
    return f"xdc-site-{site['id']}-{component['id']}"


def folder(release: Path, relative: str):
    target = release / relative
    if not target.is_dir() or not target.resolve().is_relative_to(release.resolve()):
        raise RuntimeError(f'A pasta «{relative}» não existe no repositório.')
    return target


# ---------------------------------------------------------------- dependências Node
def package_json(directory: Path):
    try:
        data = json.loads((directory / 'package.json').read_text(encoding='utf-8-sig'))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def install_command(directory: Path, production=False):
    """Comando de instalação conforme o ficheiro de bloqueio presente (npm ci falha sem package-lock.json)."""
    if (directory / 'pnpm-lock.yaml').exists():
        return ['corepack', 'pnpm', 'install', '--frozen-lockfile', *(['--prod'] if production else [])]
    if (directory / 'yarn.lock').exists():
        return ['corepack', 'yarn', 'install', '--frozen-lockfile', *(['--production'] if production else [])]
    verb = 'ci' if (directory / 'package-lock.json').exists() or (directory / 'npm-shrinkwrap.json').exists() else 'install'
    return ['npm', verb, *(['--omit=dev'] if production else [])]


def build_node(directory, user, log, run, build, needs_start):
    """`run(user, args, cwd, timeout, env)` é o executor como utilizador isolado."""
    package = package_json(directory)
    if package is None:
        raise RuntimeError(f'Falta um package.json válido em «{directory.name}».')
    scripts = package.get('scripts') or {}
    if needs_start and 'start' not in scripts:
        raise RuntimeError('O package.json não tem o script «start»: sem ele o serviço não sabe como arrancar. Acrescenta-o e volta a publicar.')
    runtimes.ensure_node(log, (package.get('engines') or {}).get('node'))
    will_build = build and 'build' in scripts
    command = install_command(directory, production=not will_build)
    log(' '.join(command) + '…')
    log(run(user, command, cwd=directory, timeout=1800, env={'COREPACK_ENABLE_DOWNLOAD_PROMPT': '0'}))
    if will_build:
        log('npm run build…')
        log(run(user, ['npm', 'run', 'build'], cwd=directory, timeout=1800))


# ---------------------------------------------------------------- construção
def find_project(directory: Path, chosen=''):
    if chosen:
        path = directory / chosen
        if not path.is_file():
            raise RuntimeError(f'Não encontrei o projeto .NET «{chosen}».')
        return path
    found = [p for p in sorted(directory.rglob('*.csproj')) if 'test' not in p.stem.lower()]
    web = [p for p in found if 'Microsoft.NET.Sdk.Web' in p.read_text(errors='replace')]
    if len(web) != 1 and len(found) != 1:
        raise RuntimeError('Há vários projetos .csproj (ou nenhum): indica qual publicar no componente .NET.')
    return (web or found)[0]


def build(site, release: Path, user, log, run):
    for component in site['components']:
        directory = folder(release, component['dir'])
        log(f"── Componente «{component['id']}» ({component['kind']}) em {component['dir']}")
        shared = release.parent.parent / 'shared' / '.env'
        if shared.exists() and not (directory / '.env').exists():
            (directory / '.env').symlink_to(shared)
        kind = component['kind']
        if kind == 'node':
            build_node(directory, user, log, run, component['build'], needs_start=True)
        elif kind == 'static':
            if component['build']:
                build_node(directory, user, log, run, True, needs_start=False)
            output = folder(directory, component['output'])
            if not (output / 'index.html').exists():
                raise RuntimeError(f"A pasta publicada «{component['output']}» não tem index.html: confirma a pasta de saída do build.")
        elif kind == 'dotnet':
            project = find_project(directory, component.get('project'))
            runtimes.ensure_dotnet(log, project.read_text(errors='replace'))
            target = release / '.xdc' / component['id']
            log(f'dotnet publish {project.name} (Release)…')
            log(run(user, ['dotnet', 'publish', str(project), '-c', 'Release', '-o', str(target), '--nologo'], cwd=directory, timeout=1800,
                    env={'DOTNET_CLI_TELEMETRY_OPTOUT': '1', 'DOTNET_NOLOGO': '1'}))
            entry_assembly(target, project.stem)
        else:
            runtimes.ensure_python_venv(log)
            log(run(user, ['python3', '-m', 'venv', '.venv'], cwd=directory, timeout=300))
            if (directory / 'requirements.txt').exists():
                log(run(user, ['.venv/bin/pip', 'install', '-q', '-r', 'requirements.txt'], cwd=directory, timeout=1800))


def entry_assembly(output: Path, preferred=''):
    """Nome da DLL que arranca a aplicação publicada: a que tem runtimeconfig.json."""
    names = sorted(p.name.removesuffix('.runtimeconfig.json') for p in output.glob('*.runtimeconfig.json'))
    if not names:
        raise RuntimeError('O dotnet publish não produziu uma aplicação executável (falta *.runtimeconfig.json). O projeto é uma biblioteca?')
    return (preferred if preferred in names else names[0]) + '.dll'


# ---------------------------------------------------------------- arranque
def unit_text(site, component, base: Path, user, home, quote):
    current = base / 'current'
    directory = current / component['dir']
    environment = [f"PORT={component['port']}", 'HOST=127.0.0.1', f'HOME={home}']
    if component['kind'] == 'dotnet':
        directory = current / '.xdc' / component['id']
        project = Path(component.get('project') or '').stem
        executable = f"{shutil.which('dotnet') or '/usr/bin/dotnet'} {directory}/{entry_assembly(directory, project)}"
        environment += [f"ASPNETCORE_URLS=http://127.0.0.1:{component['port']}", 'ASPNETCORE_ENVIRONMENT=Production', 'DOTNET_ROLL_FORWARD=Minor', 'DOTNET_CLI_TELEMETRY_OPTOUT=1']
    elif component['kind'] == 'node':
        environment.append('NODE_ENV=production')
        executable = f"{shutil.which('npm') or '/usr/bin/npm'} start"
    else:
        executable = '/bin/sh -c ' + quote('exec ' + component['start_command'])
    lines = '\n'.join(f'Environment="{x}"' for x in environment)
    return f'''[Unit]
Description=XDC site {site['id']} · {component['id']}
After=network.target
[Service]
Type=simple
User={user}
Group={user}
WorkingDirectory={directory}
EnvironmentFile=-{base}/shared/.env
{lines}
ExecStart={executable}
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths={base} {home}
CPUAccounting=true
MemoryAccounting=true
TasksMax=512
[Install]
WantedBy=multi-user.target
'''


def wait_healthy(port, path='/', seconds=90, unit=None, log=None):
    """Está pronto quando responde por HTTP sem erro de servidor. Um 404 ou 401 numa API conta como arrancada."""
    deadline = time.monotonic() + seconds
    last = 'sem resposta'
    while time.monotonic() < deadline:
        time.sleep(1)
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{port}{path}', timeout=3) as response:
                last = f'HTTP {response.status}'
                return
        except urllib.error.HTTPError as exc:
            last = f'HTTP {exc.code}'
            if exc.code < 500:
                return
        except Exception as exc:
            last = str(exc)
        if unit and system.run(['systemctl', 'is-failed', unit], check=False).strip() == 'failed':
            break
    journal = system.run(['journalctl', '-u', unit, '-n', '40', '--no-pager'], check=False) if unit else ''
    raise RuntimeError(f'A aplicação não ficou pronta em 127.0.0.1:{port}{path} ({last}). Confirma que escuta na porta indicada.'
                       + (f'\n\nÚltimas linhas do serviço {unit}:\n{journal}' if journal else ''))


# ---------------------------------------------------------------- Nginx
def _proxy(port, suffix=''):
    return f'''        proxy_pass http://127.0.0.1:{port}{suffix};
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 300s;
'''


def locations(site, base: Path):
    """Blocos `location` (e `root`) de uma aplicação completa."""
    out = []
    for c in sorted(site['components'], key=lambda c: -len(c['path'])):
        if c['kind'] == 'static':
            parts = [p for p in (c['dir'], c['output']) if p != '.']
            root = '/'.join([f'{base.as_posix()}/current', *parts])
            out.append(f'root "{root}";\n    index index.html;\n    location / {{ try_files $uri $uri/ /index.html; }}')
        elif c['path'] == '/':
            out.append(f"location / {{\n{_proxy(c['port'])}    }}")
        else:
            suffix = '/' if c['strip'] else ''
            out.append(f"location = {c['path']} {{\n{_proxy(c['port'], suffix)}    }}\n    location ^~ {c['path']}/ {{\n{_proxy(c['port'], suffix)}    }}")
    return '\n    '.join(out)


# ---------------------------------------------------------------- análise do repositório
def analyze(paths, read):
    """Procura uma aplicação .NET ou um par frontend + backend em qualquer pasta do repositório.
    `paths`: todos os ficheiros; `read(path)`: texto. Devolve um candidato «app» ou None."""
    paths = [p for p in paths if not re.search(r'(^|/)(node_modules|bin|obj|dist|build|\.git|\.next|vendor)/', p) and p.count('/') <= 4]
    names = set(paths)
    folder_of = lambda p: p.rsplit('/', 1)[0] if '/' in p else '.'
    projects = [p for p in paths if p.endswith('.csproj') and 'test' not in p.rsplit('/', 1)[-1].lower()][:8]
    web_projects = [p for p in projects if 'Microsoft.NET.Sdk.Web' in (read(p) or '')]
    frontends, servers = [], []
    for path in [p for p in paths if p.rsplit('/', 1)[-1] == 'package.json' and p.count('/') <= 2][:8]:
        try:
            package = json.loads(read(path) or '{}')
            deps = {**(package.get('dependencies') or {}), **(package.get('devDependencies') or {})}
            scripts = package.get('scripts') or {}
        except (ValueError, AttributeError, TypeError):
            continue
        info = {'dir': folder_of(path), 'deps': deps, 'scripts': scripts}
        if {'next', 'nuxt'} & set(deps):
            frontends.append({**info, 'kind': 'node'})
        elif {'express', 'fastify', 'koa', '@nestjs/core', 'hono'} & set(deps):
            servers.append(info)
        elif {'vite', 'react-scripts', '@angular/core', 'astro'} & set(deps):
            output = 'build' if 'react-scripts' in deps else 'dist'
            frontends.append({**info, 'kind': 'static', 'output': output})
    if not web_projects and not (frontends and servers):
        return None
    components, checks, notes = [], [], []
    check = lambda ok, text: checks.append({'ok': bool(ok), 'text': text})
    has_front = bool(frontends)
    if has_front:
        front = frontends[0]
        prefix = '' if front['dir'] == '.' else front['dir'] + '/'
        item = {'id': 'web', 'kind': front['kind'], 'dir': front['dir'], 'path': '/', 'build': 'build' in front['scripts']}
        if front['kind'] == 'static':
            item['output'] = front['output']
        else:
            item['port'] = 3000
            check('start' in front['scripts'], f"{prefix}package.json tem o script «start»")
        components.append(item)
        check('build' in front['scripts'], f"{prefix}package.json tem o script «build»")
        check(any(prefix + lock in names for lock in ('package-lock.json', 'pnpm-lock.yaml', 'yarn.lock')), f'{prefix or "raiz: "}ficheiro de bloqueio de dependências')
    if web_projects:
        project = web_projects[0]
        directory = folder_of(project)
        prefix = '' if directory == '.' else directory + '/'
        components.append({'id': 'api', 'kind': 'dotnet', 'dir': directory, 'project': project.rsplit('/', 1)[-1], 'path': '/api' if has_front else '/', 'port': 5080, 'health': '/'})
        target = re.search(r'<TargetFrameworks?>\s*net(\d+\.\d+)', read(project) or '')
        check(True, f'Projeto ASP.NET: {project}' + (f' (.NET {target[1]})' if target else ''))
        check(prefix + 'Program.cs' in names, f'{prefix}Program.cs (arranque)')
        check(prefix + 'appsettings.json' in names, f'{prefix}appsettings.json')
        if len(web_projects) > 1:
            notes.append(f'Há {len(web_projects)} projetos web; escolhi {project}. Muda o componente se for outro.')
        notes.append('Define as ligações à base de dados em Ambiente, por exemplo ConnectionStrings__Default.')
    elif servers:
        server = servers[0]
        components.append({'id': 'api', 'kind': 'node', 'dir': server['dir'], 'path': '/api', 'port': 3001, 'build': 'build' in server['scripts'], 'health': '/'})
        check('start' in server['scripts'], f"{server['dir']}/package.json tem o script «start»")
    if has_front and len(components) > 1:
        notes.append('O frontend responde em / e o backend em /api, no mesmo endereço.')
    examples = [p for p in paths if p.rsplit('/', 1)[-1] in ('.env.example', '.env.sample')]
    variables = []
    for path in examples[:3]:
        variables += re.findall(r'(?m)^\s*([A-Za-z_]\w*)\s*=', read(path) or '')
    if variables:
        notes.append('Variáveis esperadas: ' + ', '.join(dict.fromkeys(variables[:30])) + '.')
    stack_names = {'dotnet': 'ASP.NET', 'node': 'Node.js', 'static': 'Frontend', 'python': 'Python'}
    return {'id': 'app', 'label': 'Aplicação completa: ' + ' + '.join(stack_names[c['kind']] for c in components), 'framework': 'Aplicação completa',
            'runtime': 'app', 'build': 'none', 'public_dir': '.', 'start_command': '', 'compose_file': 'docker-compose.yml', 'confidence': 97,
            'reason': 'Ficheiros de arranque encontrados no repositório', 'notes': notes, 'checks': checks, 'components': components}
