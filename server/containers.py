# XDC Control - (c) 2026 X Delta Core - XDC-SIG:4274536586e57f58 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Containers: criar containers a partir de uma imagem e publicar stacks Docker Compose.

Segurança por omissão: as portas publicam-se em 127.0.0.1 (a exposição pública passa pelo Nginx), não se aceita
modo privilegiado, rede/PID do host nem o socket do Docker. Os ficheiros Compose são validados com
`docker compose config --format json` antes de qualquer arranque."""
import json
import os
import posixpath
import re
import shutil
import subprocess
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import store, system

router = APIRouter(prefix='/api')
STACKS = Path(os.environ.get('XDC_STACKS', '/srv/xdc/stacks'))
NAME = re.compile(r'[a-z0-9][a-z0-9_.-]{1,62}')
IMAGE = re.compile(r'[a-z0-9][a-z0-9._/-]{0,200}(?::[A-Za-z0-9._-]{1,128})?(?:@sha256:[a-f0-9]{64})?')
PORT = re.compile(r'(?:(?P<host>\d{1,3}(?:\.\d{1,3}){3}):)?(?P<out>\d{1,5}):(?P<in>\d{1,5})(?:/(?:tcp|udp))?')
ENV_KEY = re.compile(r'[A-Za-z_][A-Za-z0-9_]{0,79}')
BLOCKED_MOUNTS = ('/var/run/docker.sock', '/run/docker.sock', '/etc', '/root', '/proc', '/sys', '/boot', '/dev')


def _core():
    from . import app
    return app


def _docker():
    system.require_linux()
    if not shutil.which('docker'):
        raise HTTPException(409, 'O Docker não está instalado neste servidor.')


def _bad_mount(source):
    if not source.startswith('/'):
        return False  # volume nomeado
    norm = posixpath.normpath(source)
    return norm == '/' or any(norm == b or norm.startswith(b + '/') for b in BLOCKED_MOUNTS)


# ---------------------------------------------------------------- criar container
class ContainerIn(BaseModel):
    image: str = Field(max_length=300)
    name: str = Field(max_length=63)
    ports: list[str] = Field(default_factory=list, max_length=20)
    env: dict[str, str] = Field(default_factory=dict)
    volumes: list[str] = Field(default_factory=list, max_length=20)
    restart: str = 'unless-stopped'
    memory: str = Field('', max_length=10)
    command: str = Field('', max_length=500)


def run_arguments(data: ContainerIn):
    """Valida o pedido e devolve a lista de argumentos para `docker run`. Levanta ValueError com mensagem em português."""
    if not NAME.fullmatch(data.name):
        raise ValueError('Nome inválido: letras minúsculas, números, ponto, hífen ou sublinhado (2–63).')
    if not IMAGE.fullmatch(data.image):
        raise ValueError('Imagem inválida (ex.: nginx:1.27 ou ghcr.io/org/app:latest).')
    if data.restart not in {'no', 'always', 'unless-stopped', 'on-failure'}:
        raise ValueError('Política de reinício inválida.')
    if data.memory and not re.fullmatch(r'\d{2,6}[mg]', data.memory):
        raise ValueError('Limite de memória no formato 512m ou 2g.')
    args = ['docker', 'run', '-d', '--name', data.name, '--restart', data.restart, '--label', 'xdc.managed=true']
    for port in data.ports:
        m = PORT.fullmatch(port.strip())
        if not m:
            raise ValueError(f'Porta inválida: {port}. Usa 8080:80 (publicada só em 127.0.0.1).')
        if not (1 <= int(m['out']) <= 65535 and 1 <= int(m['in']) <= 65535):
            raise ValueError(f'Porta fora do intervalo: {port}.')
        args += ['-p', f"{m['host'] or '127.0.0.1'}:{m['out']}:{m['in']}" + ('/' + port.split('/')[1] if '/' in port else '')]
    for key, value in data.env.items():
        if not ENV_KEY.fullmatch(key) or '\n' in value or '\x00' in value or len(value) > 4096:
            raise ValueError(f'Variável de ambiente inválida: {key}.')
        args += ['-e', f'{key}={value}']
    for volume in data.volumes:
        source, _, rest = volume.partition(':')
        if not rest or _bad_mount(source) or not re.fullmatch(r'[A-Za-z0-9_./-]{1,200}', source) or '..' in source:
            raise ValueError(f'Volume recusado: {volume}. Usa um volume nomeado (dados:/var/lib/app) ou uma pasta fora de áreas do sistema.')
        args += ['-v', volume]
    if data.memory:
        args += ['--memory', data.memory]
    args += ['--security-opt', 'no-new-privileges:true', '--', data.image]
    if data.command.strip():
        import shlex
        args += shlex.split(data.command)
    return args


@router.post('/containers')
def container_create(data: ContainerIn):
    _docker()
    try:
        args = run_arguments(data)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    store.audit('container.create', f'{data.name} · {data.image}')

    def perform(log):
        log(system.run(['docker', 'pull', data.image], timeout=900))
        log(system.run(args, timeout=120))
    return _core().enqueue(f'container.create.{data.name}', perform)


# ---------------------------------------------------------------- stacks Compose
def stack_path(name):
    if not NAME.fullmatch(name):
        raise HTTPException(400, 'Nome de stack inválido.')
    return STACKS / name


def lint(config: dict):
    """Examina o resultado de `docker compose config --format json`. Devolve (erros, avisos)."""
    errors, warnings = [], []
    for sname, svc in (config.get('services') or {}).items():
        if svc.get('privileged'):
            errors.append(f'{sname}: modo privilegiado não é permitido.')
        if svc.get('network_mode') == 'host' or svc.get('pid') == 'host' or svc.get('ipc') == 'host':
            errors.append(f'{sname}: rede, PID ou IPC do host não são permitidos.')
        for cap in svc.get('cap_add') or []:
            if str(cap).upper() in {'ALL', 'SYS_ADMIN', 'NET_ADMIN', 'SYS_PTRACE', 'SYS_MODULE'}:
                errors.append(f'{sname}: capacidade {cap} não é permitida.')
        for vol in svc.get('volumes') or []:
            source = vol.get('source', '') if isinstance(vol, dict) else str(vol).split(':')[0]
            is_bind = vol.get('type') == 'bind' if isinstance(vol, dict) else source.startswith('/')
            if is_bind and _bad_mount(source):
                errors.append(f'{sname}: montagem {source} não é permitida.')
        for p in svc.get('ports') or []:
            host_ip = p.get('host_ip') if isinstance(p, dict) else None
            published = p.get('published') if isinstance(p, dict) else p
            if published and host_ip not in {'127.0.0.1', '::1'}:
                warnings.append(f'{sname}: a porta {published} fica pública e contorna a firewall. Publica como 127.0.0.1:{published}:… e expõe-na pelo Nginx.')
    return errors, warnings


def compose(path: Path, *args, timeout=600):
    return system.run(['docker', 'compose', '-p', path.name, '-f', str(path / 'docker-compose.yml'), *args], timeout=timeout, cwd=str(path))


def parse_config(path: Path):
    raw = compose(path, 'config', '--format', 'json', timeout=60)
    return json.loads(raw)


class StackIn(BaseModel):
    name: str = Field(max_length=63)
    compose: str = Field(min_length=10, max_length=200_000)
    env: str = Field('', max_length=50_000)
    start: bool = True


@router.get('/stacks')
def stacks_list():
    if not (system.LINUX and shutil.which('docker')):
        return {'installed': False, 'stacks': []}
    rows = []
    if STACKS.is_dir():
        for d in sorted(p for p in STACKS.iterdir() if p.is_dir() and (p / 'docker-compose.yml').exists()):
            ps = system.run(['docker', 'compose', '-p', d.name, 'ps', '--format', 'json', '-a'], check=False, cwd=str(d))
            services = []
            for line in ps.splitlines():
                try:
                    j = json.loads(line)
                    services.append({'service': j.get('Service'), 'state': j.get('State'), 'status': j.get('Status'), 'image': j.get('Image')})
                except ValueError:
                    continue
            rows.append({'name': d.name, 'services': services, 'running': sum(1 for s in services if s['state'] == 'running'), 'compose': (d / 'docker-compose.yml').read_text(errors='replace')[:200_000]})
    return {'installed': True, 'stacks': rows, 'root': str(STACKS)}


@router.post('/stacks')
def stack_publish(data: StackIn):
    _docker()
    path = stack_path(data.name)
    if any(c in data.env for c in ['\x00']):
        raise HTTPException(400, 'Ficheiro .env inválido.')
    path.mkdir(parents=True, exist_ok=True)
    previous = (path / 'docker-compose.yml').read_text() if (path / 'docker-compose.yml').exists() else None
    (path / 'docker-compose.yml').write_text(data.compose)
    if data.env.strip():
        (path / '.env').write_text(data.env)
        (path / '.env').chmod(0o600)
    try:
        errors, warnings = lint(parse_config(path))
    except (RuntimeError, ValueError) as exc:
        _restore(path, previous)
        raise HTTPException(400, 'O ficheiro Compose é inválido: ' + str(exc)[-600:])
    if errors:
        _restore(path, previous)
        raise HTTPException(400, 'Compose recusado: ' + ' '.join(errors))
    store.audit('stack.publish', data.name)
    if not data.start:
        return {'warnings': warnings, 'job_id': None}

    def perform(log):
        log(compose(path, 'pull', timeout=1800))
        log(compose(path, 'up', '-d', '--remove-orphans', timeout=900))
    return {**_core().enqueue(f'stack.up.{data.name}', perform), 'warnings': warnings}


def _restore(path, previous):
    if previous is None:
        shutil.rmtree(path, ignore_errors=True)
    else:
        (path / 'docker-compose.yml').write_text(previous)


@router.post('/stacks/{name}/{action}')
def stack_action(name: str, action: str):
    _docker()
    path = stack_path(name)
    if not (path / 'docker-compose.yml').exists():
        raise HTTPException(404, 'Stack não encontrada.')
    commands = {'up': [['pull'], ['up', '-d', '--remove-orphans']], 'down': [['down']], 'restart': [['restart']], 'pull': [['pull']], 'stop': [['stop']]}
    if action not in commands:
        raise HTTPException(400, 'Ação inválida.')
    store.audit(f'stack.{action}', name)
    return _core().enqueue(f'stack.{action}.{name}', lambda log: [log(compose(path, *c, timeout=1800)) for c in commands[action]])


@router.get('/stacks/{name}/logs')
def stack_logs(name: str, lines: int = 200):
    _docker()
    path = stack_path(name)
    if not (path / 'docker-compose.yml').exists():
        raise HTTPException(404, 'Stack não encontrada.')
    return {'log': compose(path, 'logs', '--no-color', '--tail', str(min(max(lines, 10), 1000)), timeout=60)}


@router.delete('/stacks/{name}')
def stack_delete(name: str):
    _docker()
    path = stack_path(name)
    if not (path / 'docker-compose.yml').exists():
        raise HTTPException(404, 'Stack não encontrada.')
    store.audit('stack.delete', name)

    def perform(log):
        log(compose(path, 'down', '--remove-orphans'))
        shutil.rmtree(path, ignore_errors=True)
    return _core().enqueue(f'stack.delete.{name}', perform)
