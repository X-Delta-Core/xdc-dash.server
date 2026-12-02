# XDC Control - (c) 2026 X Delta Core - XDC-SIG:212d64ea8f481a6e - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Cópias de segurança do servidor inteiro, para vários destinos ao mesmo tempo (outro disco e/ou nuvem).

Motor: `restic` — só envia o que mudou (deduplicação), comprime, cifra tudo antes de sair do servidor e permite
voltar a qualquer data. A nuvem é alcançada através do `rclone` (Google Drive, Dropbox, OneDrive, S3, Backblaze,
Nextcloud/WebDAV, SFTP e qualquer outro serviço que o rclone conheça).

O que entra numa cópia: dumps de todas as bases de dados, a base e as chaves do painel, sites e stacks,
configuração do Nginx e certificados, e as pastas que o administrador juntar. Dependências que se voltam a
instalar (node_modules, caches) ficam de fora, para a cópia ser o mais leve possível."""
import configparser
import io
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import threading
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import backups, store, system

router = APIRouter(prefix='/api/backup/center')

ID = re.compile(r'[0-9a-f]{8}')
SNAP = re.compile(r'[0-9a-f]{8,64}')
KINDS = ('local', 'drive', 'dropbox', 'onedrive', 'box', 'mega', 's3', 'b2', 'webdav', 'sftp', 'custom')
EXCLUDES = ('node_modules', '.cache', '__pycache__', '.npm', '.venv', 'vendor/bundle', '*.tmp', '*.partial', '*.sock')
DEFAULT = {'enabled': False, 'every': 'daily', 'at': '03:00', 'weekday': 6,
           'include': {'databases': True, 'panel': True, 'sites': True, 'web': True, 'volumes': False, 'paths': []},
           'keep': {'daily': 7, 'weekly': 4, 'monthly': 6}}
_busy = threading.Lock()


def _core():
    from . import app
    return app


def plan():
    saved = store.setting('backup:plan', {}) or {}
    return {**DEFAULT, **saved, 'include': {**DEFAULT['include'], **saved.get('include', {})}, 'keep': {**DEFAULT['keep'], **saved.get('keep', {})}}


def destinations():
    return store.setting('backup:destinations', []) or []


def state():
    return store.setting('backup:state', {}) or {}


def destination(dest_id):
    found = next((d for d in destinations() if d['id'] == dest_id), None)
    if not found:
        raise HTTPException(404, 'Destino não encontrado.')
    return found


# ---------------------------------------------------------------- chave e ferramentas
def key():
    value = store.setting('backup:key')
    if not value:
        value = '-'.join(secrets.token_hex(3) for _ in range(5))
        store.set_setting('backup:key', value)
    return value


def tools():
    return {name: bool(shutil.which(name)) for name in ('restic', 'rclone')}


def rclone_config():
    return store.DATA / 'rclone.conf'


def environment(dest):
    cache = store.DATA / 'cache'
    cache.mkdir(mode=0o700, exist_ok=True)
    return {**os.environ, 'RESTIC_REPOSITORY': repository(dest), 'RESTIC_PASSWORD': key(), 'RCLONE_CONFIG': str(rclone_config()),
            'XDG_CACHE_HOME': str(cache), 'RESTIC_PROGRESS_FPS': '0'}


def repository(dest):
    if dest['kind'] == 'local':
        return str(Path(dest['path']) / 'xdc-backups')
    return f"rclone:xdc{dest['id']}:{dest.get('folder') or 'xdc-backups'}"


def execute(args, env=None, timeout=3600, stdin=None):
    """Ponto único de execução (sem shell); os testes substituem-no."""
    try:
        result = subprocess.run(args, env=env, input=stdin, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f'{args[0]} excedeu o tempo limite.')
    except OSError as exc:
        raise RuntimeError(f'Não foi possível executar {args[0]}: {exc}')
    return result.returncode, result.stdout.decode(errors='replace'), result.stderr.decode(errors='replace')


def restic(dest, *args, timeout=3600):
    code, out, err = execute(['restic', *args], environment(dest), timeout)
    # 3 = cópia criada, mas algum ficheiro não pôde ser lido
    if code not in (0, 3):
        raise RuntimeError(f'restic {args[0]}: ' + (err or out).strip()[-1500:])
    return out


def check_mounted(dest):
    """Um disco externo desligado deixa a pasta vazia no disco do sistema: nunca copiar para lá sem avisar."""
    if dest['kind'] != 'local':
        return
    mount = dest.get('mount')
    if mount and mount != '/' and system.LINUX and not os.path.ismount(mount):
        raise RuntimeError(f'O disco montado em {mount} não está ligado. Liga-o e monta-o antes de copiar.')


def ensure_repository(dest, log):
    check_mounted(dest)
    code, out, err = execute(['restic', 'cat', 'config'], environment(dest), 300)
    if code == 0:
        return
    text = (err or out).lower()
    if 'wrong password' in text or 'no key found' in text:
        raise RuntimeError('Este destino já tem cópias feitas com outra chave. Importa a chave de recuperação dessas cópias.')
    if not any(sign in text for sign in ('is there a repository', 'unable to open config', 'does not exist', 'not found')):
        raise RuntimeError('Não foi possível aceder ao destino: ' + (err or out).strip()[-800:])
    log(f"A preparar o destino «{dest['name']}» pela primeira vez…")
    restic(dest, 'init', timeout=600)


# ---------------------------------------------------------------- o que entra na cópia
def staging():
    return store.DATA / 'backup-staging'


def _safe_name(value):
    return re.sub(r'[^A-Za-z0-9_.-]+', '_', value)[:80]


def dump_databases(folder, log):
    """Nomes estáveis e SQL sem compressão: assim o restic só guarda as linhas que mudaram."""
    folder.mkdir(parents=True, exist_ok=True)
    made, failed = [], []
    for d in system.databases() if system.LINUX else []:
        name = d.get('name', '')
        if not backups.NAME.fullmatch(name):
            continue
        engine = 'postgres' if d['engine'] == 'PostgreSQL' else 'mariadb'
        file = folder / f"{engine}--{_safe_name(d.get('instance') or 'host')}--{name}.sql"
        try:
            with file.open('wb') as handle:
                result = subprocess.run(backups.dump_command(d['engine'], name, d.get('container'), d.get('user')), stdout=handle, stderr=subprocess.PIPE, timeout=1800)
            if result.returncode:
                raise RuntimeError(result.stderr.decode(errors='replace').strip()[-600:])
            made.append(file.name)
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as exc:
            file.unlink(missing_ok=True)
            failed.append(name)
            log(f'✗ Base de dados {name}: {exc}')
    log(f'Bases de dados copiadas: {len(made)}' + (f' · falharam: {", ".join(failed)}' if failed else ''))
    return made, failed


def copy_panel(folder, log):
    folder.mkdir(parents=True, exist_ok=True)
    source, target = sqlite3.connect(store.DATA / 'panel.sqlite'), sqlite3.connect(folder / 'panel.sqlite')
    try:
        source.backup(target)   # cópia consistente mesmo com o painel a escrever
        target.execute('DELETE FROM sessions')
        target.execute('DELETE FROM metrics')
        target.commit()
    finally:
        source.close()
        target.close()
    for extra in (store.DATA / 'secret.key', rclone_config(), Path('/etc/xdc-panel/panel.env')):
        if extra.is_file():
            shutil.copy2(extra, folder / extra.name)
    log('Configuração e chaves do painel copiadas.')


def volume_paths():
    if not (system.LINUX and shutil.which('docker')):
        return []
    names = system.run(['docker', 'volume', 'ls', '-q'], check=False).split()
    if not names:
        return []
    return system.run(['docker', 'volume', 'inspect', '--format', '{{.Mountpoint}}', *names[:200]], check=False).split()


def file_paths(include):
    paths = []
    if include['sites']:
        paths += [os.environ.get(k, d) for k, d in (('XDC_SITES', '/srv/xdc/sites'), ('XDC_APIS', '/srv/xdc/apis'), ('XDC_WWW', '/srv/xdc/www'), ('XDC_STACKS', '/srv/xdc/stacks'))]
    if include['web']:
        paths += ['/etc/nginx', '/etc/letsencrypt', '/etc/cron.d']
    if include['volumes']:
        paths += volume_paths()
    paths += include.get('paths', [])
    seen = []
    for p in paths:
        if p and os.path.exists(p) and p not in seen:
            seen.append(p)
    return seen


def prepare(include, log):
    folder = staging()
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(mode=0o700)
    failed = []
    if include['databases']:
        failed = dump_databases(folder / 'databases', log)[1]
    if include['panel']:
        copy_panel(folder / 'panel', log)
    return [str(folder), *file_paths(include)], failed


# ---------------------------------------------------------------- execução
def summary(output):
    for line in reversed(output.splitlines()):
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if data.get('message_type') == 'summary':
            return data
    return {}


def copy_to(dest, paths, keep, log):
    ensure_repository(dest, log)
    log(f"A enviar para «{dest['name']}»…")
    restic(dest, 'unlock', timeout=300)
    excludes = [x for pattern in EXCLUDES for x in ('--exclude', pattern)]
    own = ['--exclude', str(store.DATA / 'cache'), '--exclude', str(store.DATA / 'backups'), '--exclude', str(store.DATA / 'restores')]
    if dest['kind'] == 'local':
        own += ['--exclude', repository(dest)]
    done = summary(restic(dest, 'backup', '--json', '--tag', 'xdc', '--exclude-caches', *excludes, *own, *paths, timeout=6 * 3600))
    log(f"✓ «{dest['name']}»: {done.get('total_files_processed', '?')} ficheiros, {_size(done.get('total_bytes_processed'))} analisados, só {_size(done.get('data_added'))} novos.")
    restic(dest, 'forget', '--tag', 'xdc', '--group-by', 'host,tags', '--prune',
           '--keep-daily', str(keep['daily']), '--keep-weekly', str(keep['weekly']), '--keep-monthly', str(keep['monthly']), '--keep-last', '3', timeout=3 * 3600)
    return {'snapshot': (done.get('snapshot_id') or '')[:8], 'size': done.get('total_bytes_processed'), 'added': done.get('data_added'), 'files': done.get('total_files_processed')}


def _size(n):
    if n is None:
        return '?'
    n = float(n)
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if n < 1024 or unit == 'TB':
            return f'{n:.1f} {unit}'
        n /= 1024


def run(log=print, only=None):
    if not tools()['restic']:
        raise RuntimeError('O restic não está instalado. Instala-o em Definições → Backups.')
    targets = [d for d in destinations() if d.get('enabled', True) and (only is None or d['id'] == only)]
    if not targets:
        raise RuntimeError('Não há nenhum destino ativo. Adiciona um disco ou uma conta de nuvem.')
    if not _busy.acquire(blocking=False):
        raise RuntimeError('Já há uma cópia de segurança a correr.')
    started = time.time()
    results, failed_db = {}, []
    try:
        paths, failed_db = prepare(plan()['include'], log)
        for dest in targets:
            try:
                results[dest['id']] = {'time': time.time(), 'ok': True, **copy_to(dest, paths, plan()['keep'], log)}
            except (RuntimeError, OSError) as exc:
                log(f"✗ «{dest['name']}»: {exc}")
                results[dest['id']] = {'time': time.time(), 'ok': False, 'error': str(exc)[:600]}
    finally:
        shutil.rmtree(staging(), ignore_errors=True)   # os dumps em claro não ficam no disco
        _busy.release()
        current = state()
        good = bool(results) and all(r['ok'] for r in results.values()) and not failed_db
        current.update(last_attempt=started, ok=good, failed_databases=failed_db, destinations={**current.get('destinations', {}), **results})
        if any(r['ok'] for r in results.values()):
            current['last_ok'] = started
        store.set_setting('backup:state', current)
        if not good:
            _warn(results, failed_db)
    if not good:
        raise RuntimeError('A cópia de segurança terminou com falhas. Consulta o registo acima.')
    log(f'Cópia de segurança concluída em {int(time.time() - started)} s.')


def _warn(results, failed_db):
    try:
        from . import alerts
        cfg = alerts.config()
        if cfg.get('enabled'):
            bad = [r.get('error', '') for r in results.values() if not r['ok']]
            alerts.dispatch('Falha na cópia de segurança', '\n'.join(bad + failed_db) or 'Consulta o painel.', cfg)
    except Exception:
        pass


# ---------------------------------------------------------------- agenda
def slots(p, now):
    """O último momento agendado que já passou e o próximo."""
    if p['every'] == 'hourly':
        base = now - now % 3600
        return base, base + 3600
    hh, mm = (int(x) for x in p['at'].split(':'))
    t = time.localtime(now)
    today = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, hh, mm, 0, 0, 0, -1))
    step = 86400
    if p['every'] == 'weekly':
        today -= ((t.tm_wday - p['weekday']) % 7) * 86400
        step = 7 * 86400
    last = today if today <= now else today - step
    return last, last + step


def due(p, current, now=None):
    now = now or time.time()
    if not p['enabled']:
        return False
    return max(current.get('last_attempt', 0), current.get('armed', 0)) < slots(p, now)[0]


def tick():
    """Chamado a cada minuto pelo ciclo de fundo."""
    p, current = plan(), state()
    if not system.LINUX or not due(p, current):
        return False
    current['last_attempt'] = time.time()
    store.set_setting('backup:state', current)
    _core().enqueue('backup.run', run, unique=True)
    return True


def status(now=None):
    """Resumo para o painel, os avisos e o ecrã do servidor. Considera também a agenda antiga só de bases de dados."""
    now = now or time.time()
    p, current = plan(), state()
    legacy, legacy_last = backups.config(), store.setting('backup:last') or {}
    last = current.get('last_ok') or (legacy_last.get('time') if legacy_last.get('count') else None)
    out = {'enabled': bool(p['enabled'] or legacy['enabled']), 'last': last, 'failed': current.get('ok') is False, 'overdue': False, 'next': None, 'local_only': False}
    if p['enabled']:
        previous, following = slots(p, now)
        gap = following - previous
        reference = current.get('last_ok') or current.get('armed') or now
        out.update(next=following, overdue=now - reference > gap + 6 * 3600)
    active = [d for d in destinations() if d.get('enabled', True)]
    out['local_only'] = bool(active) and all(d['kind'] == 'local' and d.get('same_disk') for d in active)
    return out


# ---------------------------------------------------------------- destinos
def disks():
    rows = []
    try:
        root_device = os.stat('/').st_dev
    except OSError:
        root_device = None
    for part in system.partitions():
        if part.mountpoint.startswith(('/boot', '/snap', '/tmp', '/var/tmp')):
            continue
        try:
            usage = shutil.disk_usage(part.mountpoint)
            same = os.stat(part.mountpoint).st_dev == root_device
        except OSError:
            continue
        rows.append({'mount': part.mountpoint, 'device': part.device, 'free': usage.free, 'total': usage.total, 'system': same})
    return rows


def locate(path):
    """Ponto de montagem onde a pasta vive e se é o mesmo disco do sistema."""
    probe = Path(path)
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    mount = probe.resolve()
    while system.LINUX and not os.path.ismount(mount) and mount != mount.parent:
        mount = mount.parent
    try:
        same = os.stat(probe).st_dev == os.stat(Path(probe.anchor or '/')).st_dev
    except OSError:
        same = True
    return str(mount), same


def hidden_from_service(path):
    """O serviço corre com ProtectHome: estas pastas aparecem-lhe vazias e a cópia ficaria sem nada, sem aviso."""
    return any(path == root or path.startswith(root + '/') for root in ('/home', '/root', '/run/user'))


def _one_line(value, label, limit=4000):
    value = (value or '').strip()
    if '\n' in value or '\r' in value or len(value) > limit:
        raise HTTPException(400, f'O campo «{label}» não pode ter várias linhas.')
    return value


def obscure(secret):
    code, out, err = execute(['rclone', 'obscure', '-'], dict(os.environ), 30, secret.encode())
    if code:
        raise HTTPException(500, 'O rclone não conseguiu proteger a palavra-passe: ' + err[-200:])
    return out.strip()


def token(value):
    value = (value or '').strip()
    start, end = value.find('{'), value.rfind('}')
    try:
        parsed = json.loads(value[start:end + 1])
    except ValueError:
        parsed = None
    if start < 0 or not isinstance(parsed, dict) or 'access_token' not in parsed:
        raise HTTPException(400, 'Cola o código completo que o «rclone authorize» mostrou (começa por {"access_token").')
    return json.dumps(parsed, separators=(',', ':'))


def remote_settings(kind, fields, previous=None):
    """Converte o formulário na secção rclone do destino. Campos secretos em branco mantêm o valor anterior."""
    previous = previous or {}
    def need(name, label):
        value = _one_line(fields.get(name), label)
        if not value:
            raise HTTPException(400, f'Preenche o campo «{label}».')
        return value
    if kind == 'custom' or (kind == 'onedrive'):
        text = (fields.get('config') or '').strip()
        if not text and previous:
            return previous
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read_string(text if text.startswith('[') else '[remote]\n' + text)
            section = dict(parser[parser.sections()[0]])
        except (configparser.Error, IndexError):
            raise HTTPException(400, 'Cola o bloco de configuração tal como o «rclone config show» o mostra.')
        if not section.get('type') or section['type'] in ('local', 'alias'):
            raise HTTPException(400, 'A configuração tem de indicar um serviço de nuvem (linha «type = …»).')
        return section
    if kind in ('drive', 'dropbox', 'box'):
        if not (fields.get('token') or '').strip() and previous.get('token'):
            return previous
        section = {'type': kind, 'token': token(fields.get('token'))}
        if kind == 'drive':
            section['scope'] = 'drive'
        for name in ('client_id', 'client_secret'):
            if fields.get(name):
                section[name] = _one_line(fields[name], name)
        return section
    if kind == 's3':
        section = {'type': 's3', 'provider': _one_line(fields.get('provider'), 'Fornecedor') or 'Other', 'access_key_id': need('access_key_id', 'Chave de acesso'),
                   'secret_access_key': _one_line(fields.get('secret_access_key'), 'Chave secreta') or previous.get('secret_access_key') or need('secret_access_key', 'Chave secreta')}
        for name in ('region', 'endpoint'):
            if fields.get(name):
                section[name] = _one_line(fields[name], name)
        return section
    if kind == 'b2':
        return {'type': 'b2', 'account': need('account', 'ID da chave'), 'key': _one_line(fields.get('key'), 'Chave') or previous.get('key') or need('key', 'Chave'), 'hard_delete': 'true'}
    secret = _one_line(fields.get('password'), 'Palavra-passe')
    if kind == 'mega':
        section = {'type': 'mega', 'user': need('user', 'Email')}
        section['pass'] = obscure(secret) if secret else previous.get('pass') or need('password', 'Palavra-passe')
        return section
    if kind == 'webdav':
        url = need('url', 'Endereço')
        if not re.match(r'https?://', url):
            raise HTTPException(400, 'O endereço WebDAV começa por https://.')
        section = {'type': 'webdav', 'url': url, 'vendor': _one_line(fields.get('vendor'), 'Tipo') or 'other', 'user': need('user', 'Utilizador')}
        section['pass'] = obscure(secret) if secret else previous.get('pass') or need('password', 'Palavra-passe')
        return section
    section = {'type': 'sftp', 'host': need('host', 'Servidor'), 'user': need('user', 'Utilizador'), 'port': str(int(fields.get('port') or 22)), 'shell_type': 'unix'}
    key_file = _one_line(fields.get('key_file'), 'Chave SSH')
    if key_file:
        section['key_file'] = key_file
    elif secret:
        section['pass'] = obscure(secret)
    elif previous.get('pass') or previous.get('key_file'):
        section.update({k: previous[k] for k in ('pass', 'key_file') if k in previous})
    else:
        raise HTTPException(400, 'Indica a palavra-passe ou o caminho da chave SSH.')
    return section


def read_remotes():
    parser = configparser.ConfigParser(interpolation=None)
    if rclone_config().is_file():
        parser.read(rclone_config(), encoding='utf-8')
    return parser


def write_remote(dest_id, section):
    parser = read_remotes()
    name = 'xdc' + dest_id
    parser.remove_section(name)
    if section:
        parser[name] = section
    buffer = io.StringIO()
    parser.write(buffer)
    path = rclone_config()
    partial = path.with_suffix('.partial')
    descriptor = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
        handle.write(buffer.getvalue())
    partial.replace(path)


# ---------------------------------------------------------------- restauro
def snapshots(dest):
    check_mounted(dest)
    rows = json.loads(restic(dest, 'snapshots', '--json', '--tag', 'xdc', timeout=600) or '[]')
    return [{'id': r['short_id'], 'time': r['time'], 'host': r.get('hostname'), 'paths': r.get('paths', []),
             'size': (r.get('summary') or {}).get('total_bytes_processed')} for r in reversed(rows)]


def snapshot_databases(dest, snap):
    out = restic(dest, 'ls', '--json', snap, (staging() / 'databases').as_posix(), timeout=600)
    found = []
    for line in out.splitlines():
        try:
            node = json.loads(line)
        except ValueError:
            continue
        if node.get('type') == 'file' and node.get('name', '').endswith('.sql'):
            parts = node['name'][:-4].split('--')
            if len(parts) == 3:
                found.append({'file': node['name'], 'path': node['path'], 'engine': parts[0], 'instance': parts[1], 'database': parts[2], 'size': node.get('size')})
    return found


def restore_folder():
    path = store.DATA / 'restores'
    path.mkdir(mode=0o700, exist_ok=True)
    return path


def extract(dest, snap, include, log):
    target = restore_folder() / f"{time.strftime('%Y%m%d-%H%M%S')}-{snap}"
    args = ['restore', snap, '--target', str(target)]
    if include:
        args += ['--include', include]
    log(f'A recuperar para {target}…')
    restic(dest, *args, timeout=6 * 3600)
    log(f'✓ Ficheiros recuperados em {target}. Nada foi substituído no servidor.')
    return target


def restore_database(dest, snap, item, target, log):
    folder = extract(dest, snap, item['path'], log)
    try:
        found = next(folder.rglob(item['file']), None)
        if not found:
            raise RuntimeError('O ficheiro da base de dados não veio na cópia.')
        backups.restore(found, target['engine'], target['name'], target.get('container'), target.get('user'), log)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


# ---------------------------------------------------------------- API
class IncludeIn(BaseModel):
    databases: bool = True
    panel: bool = True
    sites: bool = True
    web: bool = True
    volumes: bool = False
    paths: list[str] = Field([], max_length=40)


class KeepIn(BaseModel):
    daily: int = Field(7, ge=1, le=90)
    weekly: int = Field(4, ge=0, le=52)
    monthly: int = Field(6, ge=0, le=60)


class PlanIn(BaseModel):
    enabled: bool = False
    every: str = Field('daily', pattern=r'^(hourly|daily|weekly)$')
    at: str = Field('03:00', pattern=r'^([01]\d|2[0-3]):[0-5]\d$')
    weekday: int = Field(6, ge=0, le=6)
    include: IncludeIn = IncludeIn()
    keep: KeepIn = KeepIn()


class DestinationIn(BaseModel):
    id: str | None = Field(None, pattern=r'^[0-9a-f]{8}$')
    name: str = Field(min_length=1, max_length=60)
    kind: str
    enabled: bool = True
    path: str = Field('', max_length=300)
    folder: str = Field('xdc-backups', max_length=200)
    fields: dict[str, str] = {}
    session: str | None = Field(None, pattern=r'^[0-9a-f]{24}$')


def overview():
    current = state()
    return {'plan': plan(), 'destinations': [{**d, 'last': current.get('destinations', {}).get(d['id']), 'repository': repository(d)} for d in destinations()],
            'state': {k: current.get(k) for k in ('last_attempt', 'last_ok', 'ok', 'failed_databases')}, 'status': status(), 'tools': tools(), 'disks': disks(),
            'running': _core().running_job('backup.run'), 'has_key': bool(store.setting('backup:key')), 'key_saved': bool(store.setting('backup:key_saved'))}


@router.get('')
def center():
    return overview()


@router.post('/plan')
def plan_save(data: PlanIn):
    value = data.model_dump()
    for p in value['include']['paths']:
        if not re.fullmatch(r'/[^\x00\n]{0,250}', p) or p.rstrip('/') in ('', '/proc', '/sys', '/dev', '/run'):
            raise HTTPException(400, f'Pasta inválida: {p[:80]}')
        if hidden_from_service(p):
            raise HTTPException(400, 'O painel não tem acesso a /home nem a /root. Move os ficheiros para /srv ou /var/www.')
    if value['enabled'] and not any(d.get('enabled', True) for d in destinations()):
        raise HTTPException(409, 'Adiciona primeiro um destino: outro disco ou uma conta de nuvem.')
    before = plan()
    store.set_setting('backup:plan', value)
    if value['enabled'] and (not before['enabled'] or any(before[k] != value[k] for k in ('every', 'at', 'weekday'))):
        current = state()
        current['armed'] = time.time()   # a primeira cópia é na próxima hora marcada, não já
        store.set_setting('backup:state', current)
    store.audit('backup.plan', f"{'ativa' if value['enabled'] else 'desativada'} · {value['every']} {value['at']}")
    return overview()


@router.post('/destinations')
def destination_save(data: DestinationIn):
    if data.kind not in KINDS:
        raise HTTPException(400, 'Tipo de destino desconhecido.')
    rows = destinations()
    old = next((d for d in rows if d['id'] == data.id), None) if data.id else None
    if data.id and not old:
        raise HTTPException(404, 'Destino não encontrado.')
    if old and old['kind'] != data.kind:
        raise HTTPException(400, 'Para mudar o tipo, cria um destino novo.')
    if not old and len(rows) >= 8:
        raise HTTPException(400, 'Máximo de 8 destinos.')
    item = {'id': old['id'] if old else secrets.token_hex(4), 'name': data.name.strip(), 'kind': data.kind, 'enabled': data.enabled}
    if data.kind == 'local':
        path = data.path.strip().rstrip('/')
        if not re.fullmatch(r'(/|[A-Za-z]:)[^\x00\n]{1,250}', path) or path.startswith(('/proc', '/sys', '/dev', '/run/')):
            raise HTTPException(400, 'Indica a pasta completa no outro disco, por exemplo /mnt/backup.')
        if hidden_from_service(path):
            raise HTTPException(400, 'O painel não tem acesso a /home nem a /root. Monta o disco em /mnt ou /srv.')
        item['path'] = path
        item['mount'], item['same_disk'] = locate(path)
    else:
        if not tools()['rclone']:
            raise HTTPException(409, 'Instala primeiro o rclone (botão no topo desta página).')
        folder = data.folder.strip().strip('/') or 'xdc-backups'
        if not re.fullmatch(r'[^\x00\n:]{1,200}', folder):
            raise HTTPException(400, 'Pasta na nuvem inválida.')
        item['folder'] = folder
        name = 'xdc' + item['id']
        parser = read_remotes()
        previous = dict(parser[name]) if parser.has_section(name) else None
        if data.session:
            from . import backupconnect
            write_remote(item['id'], backupconnect.section_for(data.session, data.kind))
            backupconnect.discard(data.session)
        elif not (previous and not data.fields):   # só mudou a pasta ou o nome: a ligação mantém-se
            write_remote(item['id'], remote_settings(data.kind, data.fields, previous))
    key()   # a chave existe a partir do primeiro destino
    store.set_setting('backup:destinations', [item if d['id'] == item['id'] else d for d in rows] if old else rows + [item])
    store.audit('backup.destination', f"{item['name']} · {item['kind']}")
    return {**overview(), 'saved': item['id']}


@router.delete('/destinations/{dest_id}')
def destination_delete(dest_id: str):
    item = destination(dest_id)
    store.set_setting('backup:destinations', [d for d in destinations() if d['id'] != dest_id])
    if item['kind'] != 'local':
        write_remote(dest_id, None)
    current = state()
    current.get('destinations', {}).pop(dest_id, None)
    store.set_setting('backup:state', current)
    if not any(d.get('enabled', True) for d in destinations()):
        store.set_setting('backup:plan', {**plan(), 'enabled': False})
    store.audit('backup.destination.delete', item['name'])
    return overview()


@router.post('/destinations/{dest_id}/test')
def destination_test(dest_id: str):
    item = destination(dest_id)
    if not tools()['restic']:
        raise HTTPException(409, 'Instala primeiro o restic.')
    return _core().enqueue(f'backup.test.{dest_id}', lambda log: (ensure_repository(item, log), log(f"✓ «{item['name']}» está ligado e pronto.")) and None, unique=True)


class RunIn(BaseModel):
    destination: str | None = Field(None, pattern=r'^[0-9a-f]{8}$')


@router.post('/run')
def run_now(data: RunIn):
    system.require_linux()
    if data.destination:
        destination(data.destination)
    return _core().enqueue('backup.run', lambda log: run(log, data.destination), unique=True)


@router.get('/destinations/{dest_id}/snapshots')
def snapshot_list(dest_id: str):
    try:
        return snapshots(destination(dest_id))
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(502, str(exc))


@router.get('/destinations/{dest_id}/snapshots/{snap}')
def snapshot_contents(dest_id: str, snap: str):
    if not SNAP.fullmatch(snap):
        raise HTTPException(400, 'Cópia inválida.')
    try:
        return {'databases': snapshot_databases(destination(dest_id), snap)}
    except RuntimeError as exc:
        raise HTTPException(502, str(exc))


class RestoreIn(BaseModel):
    destination: str = Field(pattern=r'^[0-9a-f]{8}$')
    snapshot: str = Field(pattern=r'^[0-9a-f]{8,64}$')
    include: str = Field('', max_length=300)
    database_file: str = Field('', max_length=200)
    engine: str = ''
    database: str = ''
    container: str | None = None
    confirm: str = ''


@router.post('/restore')
def restore(data: RestoreIn):
    system.require_linux()
    dest = destination(data.destination)
    if not data.database_file:
        if data.include and not data.include.startswith('/'):
            raise HTTPException(400, 'Indica o caminho completo, começado por «/».')
        return _core().enqueue('backup.restore.files', lambda log: extract(dest, data.snapshot, data.include, log) and None)
    if data.confirm != data.database:
        raise HTTPException(400, 'Escreve o nome da base de dados para confirmar o restauro.')
    found = next((d for d in system.databases() if d.get('name') == data.database and d['engine'] == data.engine and d.get('container') == data.container), None)
    if not found:
        raise HTTPException(404, 'Base de dados não encontrada.')
    item = next((x for x in snapshot_databases(dest, data.snapshot) if x['file'] == data.database_file), None)
    if not item:
        raise HTTPException(404, 'Essa base de dados não está nesta cópia.')
    if item['engine'] != ('postgres' if data.engine == 'PostgreSQL' else 'mariadb'):
        raise HTTPException(400, 'A cópia é de outro motor de base de dados.')
    return _core().enqueue(f'backup.restore.{data.database}', lambda log: restore_database(dest, data.snapshot, item, found, log))


class KeyIn(BaseModel):
    password: str = Field(min_length=1, max_length=256)
    key: str = Field('', max_length=200)


def _confirm_password(request, password):
    from . import accounts
    user = accounts.current_user(request)
    if not secrets.compare_digest(store.password_hash(password, user['salt']), user['password']):
        raise HTTPException(403, 'Palavra-passe incorreta.')
    if (user.get('role') or 'admin') != 'admin':
        raise HTTPException(403, 'Esta ação exige uma conta de administrador.')


@router.post('/key')
def key_reveal(data: KeyIn, request: Request):
    _confirm_password(request, data.password)
    store.set_setting('backup:key_saved', True)
    store.audit('backup.key.reveal', '')
    return {'key': key()}


@router.post('/key/import')
def key_import(data: KeyIn, request: Request):
    _confirm_password(request, data.password)
    if len(data.key.strip()) < 8:
        raise HTTPException(400, 'Chave de recuperação demasiado curta.')
    store.set_setting('backup:key', data.key.strip())
    store.set_setting('backup:key_saved', True)
    store.audit('backup.key.import', '')
    return {'ok': True}
