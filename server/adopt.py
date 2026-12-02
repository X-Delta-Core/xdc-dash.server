# XDC Control - (c) 2026 X Delta Core - XDC-SIG:a7ab0bfe8dc74564 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Aplicações Docker que já existiam no servidor passam a projetos do painel, ligados a um repositório GitHub.

O que se faz numa publicação: clonar o repositório, construir uma imagem nova a partir do Dockerfile, e recriar **apenas o
serviço escolhido** com o Compose original mais um ficheiro de sobreposição que troca a imagem. Variáveis, volumes e redes
continuam a vir do Compose original, que o painel nunca altera. Se a versão nova não ficar de pé, volta-se à anterior.
Nada acontece ao ligar: ligar só regista o projeto; desligar só o esquece."""
import json
import os
import re
import shutil
import time
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import discovery, gitops, store, system

router = APIRouter(prefix='/api/adopted')
SETTING = 'apps:linked'
PROJECT = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,62}')
RELATIVE = re.compile(r'[A-Za-z0-9_./-]{1,160}')
BRANCH = re.compile(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,100}')
KEEP = 5
# o Compose avisa quando uma variável usada no ficheiro não existe: publicar assim apagaria configuração da aplicação
UNSET = re.compile(r'variable is not set|Defaulting to a blank string', re.I)


def _core():
    from . import app
    return app


def all_linked():
    return store.setting(SETTING, {}) or {}


def get(pid):
    record = all_linked().get(pid)
    if not record:
        raise HTTPException(404, 'Projeto ligado não encontrado.')
    return record


def save(record):
    rows = all_linked()
    rows[record['id']] = record
    store.set_setting(SETTING, rows)


def folder(pid):
    return store.DATA / 'adopted' / pid


def override_path(pid):
    return folder(pid) / 'xdc-override.yml'


def slug(name):
    text = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-') or 'app'
    return text[:30]


def image_repository(image):
    """«registo:5000/loja:v2@sha256:…» → «registo:5000/loja»."""
    image = image.split('@', 1)[0]
    head, _, last = image.rpartition('/')
    last = last.split(':', 1)[0]
    return f'{head}/{last}' if head else last


def safe_relative(value, label):
    value = (value or '').strip().replace('\\', '/')
    if value in {'', '.'}:
        return '.'
    if not RELATIVE.fullmatch(value) or value.startswith('/') or '..' in value.split('/'):
        raise HTTPException(400, f'{label} inválido: usa um caminho relativo dentro do repositório.')
    return value.strip('/')


def project_of(name):
    found = next((a for a in discovery.snapshot()['apps'] if a['id'] == name), None)
    if not found:
        raise HTTPException(404, 'Aplicação não encontrada no Docker.')
    if found['kind'] != 'compose':
        raise HTTPException(409, 'Este container não foi criado com Docker Compose, por isso o painel não o consegue recriar sem perder a configuração. Cria um ficheiro Compose para ele primeiro.')
    if found['managed']:
        raise HTTPException(409, 'Esta aplicação já é gerida pelo painel.')
    return found


def service_container(record, running_only=False):
    """O container atual do serviço ligado (preferindo o que está a correr)."""
    rows = [c for c in discovery.inspect_containers()
            if c['labels'].get('com.docker.compose.project') == record['project'] and c['labels'].get('com.docker.compose.service') == record['service']]
    rows.sort(key=lambda c: c['state'] != 'running')
    if rows and (not running_only or rows[0]['state'] == 'running'):
        return rows[0]
    return None


def compose_context(record):
    """Ficheiros Compose e pasta do projeto, lidos das etiquetas do container atual (assim acompanha deploys feitos fora do painel)."""
    container = service_container(record)
    labels = (container or {}).get('labels') or {}
    ours = str(override_path(record['id']))
    files = [f for f in (labels.get('com.docker.compose.project.config_files') or '').split(',') if f and f != ours]
    files = files or record['config_files']
    working = labels.get('com.docker.compose.project.working_dir') or record['working_dir']
    missing = [f for f in files if not Path(f).is_file()]
    if missing or not Path(working).is_dir():
        raise RuntimeError('O ficheiro Compose original já não existe: ' + ', '.join(missing or [working]))
    return files, working, container


def compose(record, files, working, *args):
    command = ['docker', 'compose', '-p', record['project'], '--project-directory', working]
    for item in files:
        command += ['-f', item]
    return command + list(args)


def write_override(record, image):
    path = override_path(record['id'])
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # JSON é YAML válido: nada do que vem do repositório entra neste ficheiro
    path.write_text(json.dumps({'services': {record['service']: {'image': image}}}, indent=1), encoding='utf-8')
    return str(path)


def check_compose(record, files, working):
    output = system.run(compose(record, files, working, 'config', '--quiet'), cwd=working, timeout=90, check=False)
    if UNSET.search(output):
        raise RuntimeError('O Compose desta aplicação usa variáveis que o painel não conhece (foram definidas por quem a publicou). '
                           'Coloca-as num ficheiro .env na pasta do projeto antes de publicar:\n' + output[-1500:])
    system.run(compose(record, files, working, 'config', '--quiet'), cwd=working, timeout=90)


def wait_up(record, log, seconds=150):
    """O container novo tem de ficar a correr, sem reiniciar, saudável (se tiver healthcheck) e a responder (se houver endereço)."""
    started, stable, restarts = time.monotonic(), 0, None
    last = 'sem container'
    while time.monotonic() - started < seconds:
        container = service_container(record)
        if container:
            info = json.loads(system.run(['docker', 'inspect', container['id']], timeout=30).strip())[0]
            state = info.get('State') or {}
            count = info.get('RestartCount', 0)
            health = (state.get('Health') or {}).get('Status')
            last = f"{state.get('Status')} · saúde {health or '—'} · reinícios {count}"
            good = state.get('Running') and not state.get('Restarting') and (restarts is None or count == restarts) and health in (None, 'healthy')
            restarts = count
            if good and record.get('health_port'):
                addresses = container.get('addresses') or []
                try:
                    response = httpx.get(f"http://{addresses[0]}:{record['health_port']}{record.get('health_path') or '/'}", timeout=4)
                    good = response.status_code < 500
                    last += f' · HTTP {response.status_code}'
                except (httpx.HTTPError, IndexError) as exc:
                    good, last = False, last + f' · {exc or "sem endereço"}'
            stable = stable + 1 if good else 0
            if stable >= 4:
                log('Versão nova a responder: ' + last)
                return
            if health == 'unhealthy' or (state.get('Status') == 'exited' and time.monotonic() - started > 10):
                break
        time.sleep(3)
    logs = system.run(['docker', 'logs', '--tail', '60', container['id']], check=False) if container else ''
    raise RuntimeError(f'A versão nova não ficou de pé ({last}).\n{logs[-3000:]}')


def apply_image(record, image, log):
    files, working, _ = compose_context(record)
    override = write_override(record, image)
    check_compose(record, files + [override], working)
    log(f"A recriar o serviço «{record['service']}» com a imagem {image}…")
    system.run_stream(compose(record, files + [override], working, 'up', '-d', '--no-deps', '--no-build', '--force-recreate', record['service']), log, timeout=600, cwd=working)
    discovery.invalidate()
    wait_up(record, log)


def build_image(record, log):
    """Clona a branch e constrói a imagem. Devolve (etiqueta, commit)."""
    if not shutil.which('git'):
        raise RuntimeError('Instala o Git (catálogo de serviços) antes de publicar.')
    base = folder(record['id'])
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    source = base / 'source'
    shutil.rmtree(source, ignore_errors=True)
    try:
        env = gitops.git_env(gitops.token_for(record.get('credential')))
        log(f"A obter {record['repository'].replace('https://github.com/', '')}@{record['branch']}…")
        log(system.run(['git', 'clone', '--depth', '1', '--branch', record['branch'], '--', record['repository'], str(source)], timeout=600, env=env))
        raw = system.run(['git', '-C', str(source), 'log', '-1', '--format=%H%n%an%n%ct%n%s']).strip().split('\n')
        commit = {'sha': raw[0], 'author': raw[1] if len(raw) > 1 else '', 'date': int(raw[2]) if len(raw) > 2 and raw[2].isdigit() else None,
                  'message': raw[3][:200] if len(raw) > 3 else ''}
        shutil.rmtree(source / '.git', ignore_errors=True)
        context = (source / record['context']).resolve()
        dockerfile = (source / record['dockerfile']).resolve()
        if not context.is_dir() or not context.is_relative_to(source.resolve()):
            raise RuntimeError(f"A pasta de construção «{record['context']}» não existe no repositório.")
        if not dockerfile.is_file() or not dockerfile.is_relative_to(source.resolve()):
            raise RuntimeError(f"O ficheiro «{record['dockerfile']}» não existe no repositório.")
        tag = f"{record['image_repo']}:xdc-{time.strftime('%Y%m%d-%H%M%S')}-{commit['sha'][:7]}"
        log(f'A construir a imagem {tag} (pode demorar vários minutos)…')
        system.run_stream(['docker', 'build', '--label', f"xdc.adopted={record['id']}", '-t', tag, '-f', str(dockerfile), str(context)], log, timeout=3600)
        return tag, commit
    finally:
        shutil.rmtree(source, ignore_errors=True)


def prune(record, log):
    """Guarda as últimas versões; só apaga imagens que o próprio painel construiu."""
    extra = record['releases'][KEEP:]
    record['releases'] = record['releases'][:KEEP]
    for release in extra:
        if ':xdc-' in release['image'] and release['image'] not in {record.get('current'), record.get('previous')}:
            try:
                system.run(['docker', 'image', 'rm', release['image']], timeout=120)
                log(f"Imagem antiga removida: {release['image']}")
            except RuntimeError as exc:
                log(f"Mantida {release['image']}: {str(exc)[-200:]}")


def deploy(pid, log):
    system.require_linux()
    record = dict(all_linked().get(pid) or {})
    if not record:
        raise RuntimeError('Projeto ligado não encontrado.')
    files, working, container = compose_context(record)
    if not container:
        raise RuntimeError(f"O serviço «{record['service']}» não tem nenhum container. Arranca a aplicação uma vez antes de a publicar pelo painel.")
    check_compose(record, files, working)  # falhar antes de gastar minutos a construir
    previous = container['image']
    tag, commit = build_image(record, log)
    try:
        apply_image(record, tag, log)
    except Exception:
        log(f'A repor a versão anterior ({previous})…')
        apply_image(record, previous, log)
        raise
    record = dict(all_linked().get(pid) or record)
    history = record.get('releases') or []
    if not history:
        history = [{'image': previous, 'time': None, 'sha': None, 'message': 'Versão que já estava no servidor'}]
    history.insert(0, {'image': tag, 'time': time.time(), 'sha': commit['sha'], 'message': commit['message']})
    record.update(releases=history, current=tag, previous=previous, commit=commit['sha'], commit_info=commit, deployed_at=time.time(),
                  files_seen=files, working_dir=working, config_files=files)
    prune(record, log)
    save(record)
    store.execute('DELETE FROM settings WHERE key=?', (gitops.status_key('adopted', pid),))
    log(f"Publicado: {commit['sha'][:7]} · {commit['message']}")


def rollback(pid, image, log):
    system.require_linux()
    record = dict(all_linked().get(pid) or {})
    release = next((r for r in record.get('releases') or [] if r['image'] == image), None)
    if not release:
        raise RuntimeError('Versão desconhecida.')
    files, working, container = compose_context(record)
    current = container['image'] if container else record.get('current')
    try:
        apply_image(record, image, log)
    except Exception:
        if current and current != image:
            log(f'A repor {current}…')
            apply_image(record, current, log)
        raise
    record.update(previous=current, current=image, commit=release.get('sha') or record.get('commit'), deployed_at=time.time())
    save(record)
    store.execute('DELETE FROM settings WHERE key=?', (gitops.status_key('adopted', pid),))
    log('Versão reposta.')


def describe(record, snapshot):
    app = next((a for a in snapshot['apps'] if a['id'] == record['project']), None)
    container = next((c for c in (app or {}).get('containers', []) if c.get('service') == record['service'] and not c.get('leftover')), None)
    return {**record, 'state': (container or {}).get('state') or 'missing', 'health': (container or {}).get('health'),
            'image': (container or {}).get('image'), 'container': (container or {}).get('id'), 'domains': (app or {}).get('domains', []),
            'tech': (container or {}).get('tech'), 'services': len((app or {}).get('containers', [])),
            'git': store.setting(gitops.status_key('adopted', record['id']))}


@router.get('')
def listing():
    snapshot = discovery.snapshot()
    return [describe(r, snapshot) for r in sorted(all_linked().values(), key=lambda r: r['name'])]


def reachable(repository, branch, credential):
    info = gitops.verify(repository, branch or None, credential)
    if not info.get('ok'):
        raise HTTPException(400, info.get('message') or 'Repositório sem acesso.')
    if branch and not info.get('branch_ok'):
        raise HTTPException(400, f'A branch «{branch}» não existe neste repositório.')
    return info


class Inspect(BaseModel):
    project: str = Field(max_length=63)
    repository: str = Field('', max_length=300)
    branch: str = Field('', max_length=101)
    credential: str | None = None


@router.post('/inspect')
def inspect(data: Inspect):
    """Que serviços tem a aplicação e que Dockerfiles existem no repositório."""
    app = project_of(data.project)
    services = [{'service': c['service'], 'name': c['name'], 'image': c['image'], 'tech': c['tech'], 'role': c['role'], 'state': c['state']}
                for c in app['containers'] if c.get('service') and not c.get('leftover')]
    suggested = next((s['service'] for s in services if s['role'] == 'app'), services[0]['service'] if services else None)
    result = {'project': app['id'], 'services': services, 'suggested': suggested, 'working_dir': app['working_dir'], 'domains': app['domains'], 'dockerfiles': [], 'branch': data.branch}
    if data.repository:
        try:
            owner, repo = gitops.parse(data.repository)
            token = gitops.token_for(data.credential)
            info = reachable(data.repository, data.branch, data.credential)
            branch = info['branch'] or 'main'
            tree = gitops.gh(f'/repos/{owner}/{repo}/git/trees/{branch}', token, params={'recursive': '1'})
            if tree.status_code != 200:
                raise HTTPException(400, f'Não foi possível ler os ficheiros da branch «{branch}».')
            names = [x['path'] for x in tree.json().get('tree', []) if x.get('type') == 'blob']
        except (gitops.GitError, ValueError) as exc:
            raise HTTPException(400, str(exc))
        found = [n for n in names if re.search(r'(^|/)(Dockerfile(\.[\w.-]+)?|[\w.-]+\.Dockerfile)$', n) and 'node_modules/' not in n]
        result.update(dockerfiles=sorted(found, key=lambda n: (n.count('/'), n))[:30], branch=branch)
    return result


class Link(BaseModel):
    project: str = Field(max_length=63)
    service: str = Field(max_length=63)
    repository: str = Field(max_length=300)
    branch: str = Field('main', max_length=101)
    credential: str | None = None
    dockerfile: str = Field('Dockerfile', max_length=160)
    context: str = Field('.', max_length=160)
    auto_deploy: bool = False
    health_port: int | None = Field(None, ge=1, le=65535)
    health_path: str = Field('/', max_length=200)


def _validated(data: Link):
    if not BRANCH.fullmatch(data.branch) or '..' in data.branch:
        raise HTTPException(400, 'Branch inválida.')
    if not data.health_path.startswith('/') or any(ch.isspace() for ch in data.health_path):
        raise HTTPException(400, 'O caminho de verificação começa por / e não tem espaços.')
    try:
        gitops.parse(data.repository)
        gitops.token_for(data.credential)
        reachable(data.repository, data.branch, data.credential)
    except (gitops.GitError, ValueError) as exc:
        raise HTTPException(400, str(exc))
    return {'repository': data.repository.strip(), 'branch': data.branch, 'credential': data.credential or None,
            'dockerfile': safe_relative(data.dockerfile, 'Dockerfile'), 'context': safe_relative(data.context, 'Pasta de construção'),
            'auto_deploy': data.auto_deploy, 'health_port': data.health_port, 'health_path': data.health_path}


@router.post('')
def link(data: Link):
    system.require_linux()
    if not PROJECT.fullmatch(data.project):
        raise HTTPException(400, 'Projeto inválido.')
    app = project_of(data.project)
    container = next((c for c in app['containers'] if c.get('service') == data.service and not c.get('leftover')), None)
    if not container:
        raise HTTPException(404, 'Serviço não encontrado nesta aplicação.')
    if container['role'] in {'database', 'proxy'}:
        raise HTTPException(409, 'Escolhe o serviço da aplicação, não a base de dados nem o proxy.')
    if any(r['project'] == data.project and r['service'] == data.service for r in all_linked().values()):
        raise HTTPException(409, 'Este serviço já está ligado.')
    pid, number = slug(data.project if data.service in data.project else f'{data.project}-{data.service}'), 2
    base = pid
    while pid in all_linked():
        pid, number = f'{base}-{number}', number + 1
    files = [f for f in (app.get('config_files') or '').split(',') if f]
    if not files or not app.get('working_dir'):
        raise HTTPException(409, 'O Docker não indica o ficheiro Compose desta aplicação.')
    record = {'id': pid, 'name': data.project, 'project': data.project, 'service': data.service, 'image_repo': image_repository(container['image']),
              'working_dir': app['working_dir'], 'config_files': files, 'releases': [], 'current': None, 'previous': None,
              'commit': None, 'deployed_at': None, 'linked_at': time.time(), **_validated(data)}
    save(record)
    store.audit('app.linked', f"{data.project}/{data.service} ← {record['repository']}@{record['branch']}")
    return record


@router.put('/{pid}')
def update(pid: str, data: Link):
    record = get(pid)
    if (data.project, data.service) != (record['project'], record['service']):
        raise HTTPException(400, 'Para mudar de serviço desliga e volta a ligar.')
    record.update(_validated(data))
    save(record)
    store.execute('DELETE FROM settings WHERE key=?', (gitops.status_key('adopted', pid),))
    store.audit('app.link.updated', pid)
    return record


@router.get('/{pid}')
def detail(pid: str, refresh: bool = False):
    record = get(pid)
    status = gitops.project_status('adopted', record, force=refresh)
    return {**describe(record, discovery.snapshot(refresh)), 'git': status}


@router.get('/{pid}/logs')
def logs(pid: str, lines: int = 200):
    system.require_linux()
    container = service_container(get(pid))
    if not container:
        raise HTTPException(404, 'O serviço não tem container.')
    return {'log': system.run(['docker', 'logs', '--timestamps', '--tail', str(max(20, min(lines, 1000))), container['id']], check=False, timeout=30)}


@router.post('/{pid}/deploy')
def publish(pid: str):
    system.require_linux()
    get(pid)
    return _core().enqueue(f'adopted.{pid}.deploy', lambda log: deploy(pid, log), unique=True)


class Rollback(BaseModel):
    image: str = Field(max_length=300)


@router.post('/{pid}/rollback')
def restore(pid: str, data: Rollback):
    system.require_linux()
    if not any(r['image'] == data.image for r in get(pid).get('releases') or []):
        raise HTTPException(404, 'Versão desconhecida.')
    return _core().enqueue(f'adopted.{pid}.rollback', lambda log: rollback(pid, data.image, log), unique=True)


@router.delete('/{pid}')
def unlink(pid: str):
    """Só esquece a ligação: containers, imagens e ficheiros no servidor ficam como estão."""
    rows = all_linked()
    if not rows.pop(pid, None):
        raise HTTPException(404, 'Projeto ligado não encontrado.')
    store.set_setting(SETTING, rows)
    store.execute('DELETE FROM settings WHERE key=?', (gitops.status_key('adopted', pid),))
    store.audit('app.unlinked', pid)
    return {'ok': True}
