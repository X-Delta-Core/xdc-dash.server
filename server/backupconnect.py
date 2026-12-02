# XDC Control - (c) 2026 X Delta Core - XDC-SIG:e78f079d803ffda9 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Ligar destinos de cópias sem sair do painel: entrar na conta de nuvem, escolher a pasta e escolher o disco.

Nuvem com conta (Google, Dropbox, Microsoft, Box): o `rclone authorize` corre no servidor e o painel devolve a
página oficial de entrada. No fim o fornecedor envia o navegador para 127.0.0.1:53682; se esse endereço não abrir
(o navegador está noutro computador), cola-se no painel, que o entrega ao rclone. A palavra-passe da conta nunca
passa pelo painel.

Disco: lista tudo o que o Linux vê, monta um disco já formatado (unidade systemd, sobrevive ao reinício) e deixa
escolher a pasta. Nunca formata nem apaga discos."""
import base64
import http.client
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import backupsets, store, system

router = APIRouter(prefix='/api/backup/center')

OAUTH = ('drive', 'dropbox', 'onedrive', 'box')
PORT = 53682
LIFETIME = 900
UNITS = Path('/etc/systemd/system')
MOUNTS = Path('/mnt')
LINK = re.compile(r'http://(?:127\.0\.0\.1|localhost):53682/auth\?state=[A-Za-z0-9_\-=%]+')
sessions = {}
_lock = threading.Lock()


# ---------------------------------------------------------------- sessões de ligação
def drafts():
    path = store.DATA / 'drafts'
    path.mkdir(mode=0o700, exist_ok=True)
    return path


def draft_file(sid):
    return drafts() / f'{sid}.conf'


def discard(sid):
    session = sessions.pop(sid, None)
    if session and session.get('process') and session['process'].poll() is None:
        session['process'].kill()
    draft_file(sid).unlink(missing_ok=True)


def expire(now=None):
    now = now or time.time()
    for sid, session in list(sessions.items()):
        if now - session['created'] > LIFETIME:
            discard(sid)


def create(kind):
    expire()
    if len(sessions) >= 12:
        discard(min(sessions, key=lambda s: sessions[s]['created']))
    sid = secrets.token_hex(12)
    sessions[sid] = {'id': sid, 'kind': kind, 'created': time.time(), 'state': 'waiting', 'error': '', 'warning': '', 'link': threading.Event(), 'done': threading.Event()}
    return sessions[sid]


def get(sid):
    expire()
    session = sessions.get(sid)
    if not session:
        raise HTTPException(404, 'A ligação expirou. Começa de novo.')
    return session


def write_draft(sid, section):
    lines = ['[xdcdraft]'] + [f'{k} = {v}' for k, v in section.items()]
    descriptor = os.open(draft_file(sid), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
        handle.write('\n'.join(lines) + '\n')


def section_for(sid, kind):
    """Secção rclone de uma ligação concluída (relida do ficheiro: o rclone pode ter renovado o código)."""
    import configparser
    session = get(sid)
    if session['state'] != 'ready' or session['kind'] != kind:
        raise HTTPException(409, 'Conclui primeiro a ligação à conta.')
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(draft_file(sid), encoding='utf-8')
    return dict(parser['xdcdraft'])


# ---------------------------------------------------------------- entrar na conta (OAuth)
def spawn(args, env):
    """Os testes substituem-no."""
    return subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')


def local_request(path):
    """Pedido ao servidor temporário do rclone, sempre em 127.0.0.1."""
    connection = http.client.HTTPConnection('127.0.0.1', PORT, timeout=30)
    try:
        connection.request('GET', path)
        response = connection.getresponse()
        body = response.read(20000).decode(errors='replace')
        return response.status, response.getheader('Location'), body
    finally:
        connection.close()


def parse_token(text):
    """O bloco que o rclone mostra: JSON do código, ou (versões recentes) a configuração em base64."""
    text = text.strip()
    for candidate in (text, None):
        if candidate is None:
            try:
                candidate = base64.urlsafe_b64decode(text + '=' * (-len(text) % 4)).decode()
            except (ValueError, UnicodeDecodeError):
                return None
        try:
            data = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(data, dict):
            if 'access_token' in data:
                return json.dumps(data, separators=(',', ':'))
            if 'token' in data:
                return parse_token(data['token'] if isinstance(data['token'], str) else json.dumps(data['token']))
    return None


def onedrive_drive(token):
    request = urllib.request.Request('https://graph.microsoft.com/v1.0/me/drive', headers={'Authorization': 'Bearer ' + json.loads(token)['access_token']})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    return data['id'], data.get('driveType', 'personal')


def oauth_section(kind, token, extra):
    section = {'type': kind, 'token': token, **extra}
    if kind == 'drive':
        section['scope'] = 'drive'
    if kind == 'onedrive':
        section['drive_id'], section['drive_type'] = onedrive_drive(token)
    return section


def follow(session, extra):
    """Lê o que o rclone escreve: primeiro o endereço local, no fim o código."""
    process, block, tail = session['process'], None, []
    try:
        for line in process.stdout:
            tail = (tail + [line.strip()])[-6:]
            found = LINK.search(line)
            if found and not session.get('local'):
                session['local'] = found.group(0)
                session['link'].set()
            if '<---End paste' in line:
                token = parse_token(''.join(block or []))
                block = None
                if token:
                    write_draft(session['id'], oauth_section(session['kind'], token, extra))
                    session['state'] = 'ready'
                    session['done'].set()
            elif '--->' in line:
                block = []
            elif block is not None:
                block.append(line.strip())
        process.wait(timeout=10)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        tail.append(str(exc))
    if session['state'] != 'ready':
        session.update(state='error', error='A ligação não foi concluída. ' + ' '.join(t for t in tail if t and 'token' not in t.lower())[-300:])
    session['link'].set()
    session['done'].set()


def start_oauth(kind, fields):
    for sid, other in list(sessions.items()):   # só há uma porta: uma entrada de cada vez
        if other.get('process') and other['state'] == 'waiting':
            discard(sid)
    extra = {}
    client, secret = (fields.get('client_id') or '').strip(), (fields.get('client_secret') or '').strip()
    if client or secret:
        if not (re.fullmatch(r'[A-Za-z0-9_.\-]{5,200}', client) and re.fullmatch(r'[A-Za-z0-9_.\-~]{5,200}', secret)):
            raise HTTPException(400, 'Preenche o ID e o segredo da tua aplicação, ou deixa os dois vazios.')
        extra = {'client_id': client, 'client_secret': secret}
    session = create(kind)
    args = ['rclone', 'authorize', kind, *([client, secret] if client else []), '--auth-no-open-browser']
    try:
        session['process'] = spawn(args, {**os.environ, 'RCLONE_CONFIG': str(draft_file(session['id']))})
    except OSError as exc:
        discard(session['id'])
        raise HTTPException(500, f'Não foi possível executar o rclone: {exc}')
    threading.Thread(target=follow, args=(session, extra), daemon=True).start()
    timer = threading.Timer(LIFETIME, lambda: session['process'].poll() is None and session['process'].kill())
    timer.daemon = True
    timer.start()
    if not session['link'].wait(25) or not session.get('local'):
        error = session.get('error') or 'O rclone não respondeu a tempo.'
        discard(session['id'])
        raise HTTPException(502, error)
    local = urlsplit(session['local'])
    try:
        status, location, _ = local_request(f'{local.path}?{local.query}')
    except (OSError, http.client.HTTPException) as exc:
        discard(session['id'])
        raise HTTPException(502, f'Não foi possível obter a página de entrada: {exc}')
    if status not in (301, 302, 303, 307, 308) or not (location or '').startswith('https://'):
        discard(session['id'])
        raise HTTPException(502, 'O rclone não devolveu a página de entrada. Atualiza o rclone e tenta de novo.')
    session['auth_url'] = location
    return session


def finish_oauth(session, redirect):
    parts = urlsplit(redirect.strip())
    query = parse_qs(parts.query)
    if parts.scheme != 'http' or parts.netloc not in (f'127.0.0.1:{PORT}', f'localhost:{PORT}') or not ({'code', 'error'} & set(query)):
        raise HTTPException(400, 'Cola o endereço completo da barra do navegador, começado por http://127.0.0.1:53682/.')
    if session['state'] == 'waiting':
        if re.search(r'[\x00-\x20]', parts.path + parts.query):
            raise HTTPException(400, 'O endereço colado tem espaços. Copia-o outra vez.')
        try:
            local_request(f"{parts.path or '/'}?{parts.query}")
        except (OSError, http.client.HTTPException) as exc:
            raise HTTPException(502, f'O rclone já não está à espera: {exc}. Começa de novo.')
        session['done'].wait(45)
    if session['state'] != 'ready':
        raise HTTPException(502, session['error'] or 'O fornecedor ainda não confirmou. Tenta de novo.')
    return session


def public(session):
    return {'session': session['id'], 'kind': session['kind'], 'state': session['state'], 'auth_url': session.get('auth_url'), 'error': session['error'], 'warning': session['warning']}


# ---------------------------------------------------------------- pastas na nuvem
def clean_folder(value):
    value = (value or '').strip().strip('/')
    if len(value) > 200 or re.search(r'[\x00-\x1f:]', value) or any(p in ('.', '..') for p in value.split('/') if p):
        raise HTTPException(400, 'Pasta na nuvem inválida.')
    return value


def remote(source):
    """(nome do remoto, ambiente) para uma ligação em curso ou um destino já guardado."""
    if len(source) == 8:
        item = backupsets.destination(source)
        if item['kind'] == 'local':
            raise HTTPException(400, 'Este destino é um disco.')
        return 'xdc' + source, {**os.environ, 'RCLONE_CONFIG': str(backupsets.rclone_config())}
    if get(source)['state'] != 'ready':
        raise HTTPException(409, 'Conclui primeiro a ligação à conta.')
    return 'xdcdraft', {**os.environ, 'RCLONE_CONFIG': str(draft_file(source))}


def list_folders(source, path):
    name, env = remote(source)
    path = clean_folder(path)
    code, out, err = backupsets.execute(['rclone', 'lsjson', '--dirs-only', '--max-depth', '1', '--contimeout', '20s', '--retries', '1', f'{name}:{path}'], env, 75)
    if code and 'directory not found' not in (err or '').lower():
        raise HTTPException(502, 'Não foi possível ler as pastas: ' + (err or out).strip()[-400:])
    try:
        rows = json.loads(out or '[]') if not code else []
    except ValueError:
        rows = []
    return {'path': path, 'folders': sorted((r['Name'] for r in rows if r.get('IsDir')), key=str.lower)[:500]}


def space(source):
    name, env = remote(source)
    code, out, _ = backupsets.execute(['rclone', 'about', '--json', f'{name}:'], env, 45)
    try:
        data = json.loads(out) if not code else {}
    except ValueError:
        data = {}
    return {k: data.get(k) for k in ('total', 'used', 'free')}


def make_folder(source, path, new):
    name, env = remote(source)
    if not re.fullmatch(r'[^\x00-\x1f:/\\]{1,80}', new) or new.strip() in ('', '.', '..'):
        raise HTTPException(400, 'Nome de pasta inválido.')
    full = clean_folder(f'{clean_folder(path)}/{new.strip()}')
    code, out, err = backupsets.execute(['rclone', 'mkdir', f'{name}:{full}'], env, 75)
    if code:
        raise HTTPException(502, 'Não foi possível criar a pasta: ' + (err or out).strip()[-400:])
    return {'path': full}


# ---------------------------------------------------------------- discos
UNUSABLE = {'apfs': 'Formatado pelo macOS (APFS): o Linux não consegue escrever nele.',
            'hfsplus': 'Formatado pelo macOS (HFS+): o Linux só o abre em leitura.',
            'crypto_LUKS': 'Disco cifrado e bloqueado: desbloqueia-o no servidor primeiro.',
            'LVM2_member': 'Faz parte de um volume LVM: usa o volume já montado.',
            'linux_raid_member': 'Faz parte de um conjunto RAID.',
            'zfs_member': 'Faz parte de um conjunto ZFS: usa o ponto de montagem do ZFS.'}
MOUNTABLE = ('ext2', 'ext3', 'ext4', 'xfs', 'btrfs', 'ntfs', 'exfat', 'vfat', 'f2fs')


def lsblk():
    return json.loads(system.run(['lsblk', '-J', '-b', '-o', 'NAME,PATH,SIZE,TYPE,FSTYPE,LABEL,UUID,MOUNTPOINT,MODEL,TRAN,RO'], check=False) or '{}').get('blockdevices', [])


def usage(mount):
    try:
        u = shutil.disk_usage(mount)
        return {'free': u.free, 'total': u.total}
    except OSError:
        return {'free': None, 'total': None}


def classify(tree):
    """Transforma a árvore do lsblk numa lista simples do que pode (ou não) receber cópias."""
    rows = []

    def holds_root(node):
        return node.get('mountpoint') == '/' or any(holds_root(c) for c in node.get('children') or [])

    def walk(node, parent):
        info = {'model': (node.get('model') or parent.get('model') or '').strip(), 'transport': node.get('tran') or parent.get('transport'),
                'system': parent.get('system') or holds_root(node)}
        children = node.get('children') or []
        for child in children:
            walk(child, info)
        kind, fstype, mount = node.get('type'), node.get('fstype'), node.get('mountpoint')
        if kind in ('loop', 'rom') or fstype in ('swap', 'squashfs') or str(node.get('name', '')).startswith(('zram', 'ram')):
            return
        if mount and (mount.startswith(('/boot', '/snap', '/var/lib/docker', '[')) or mount in ('/efi',)):
            return
        if children and not mount:
            return
        size = int(node.get('size') or 0)
        if size < 500 * 1024 ** 2:
            return
        row = {'device': node.get('path') or '/dev/' + node.get('name', ''), 'label': node.get('label') or '', 'uuid': node.get('uuid') or '', 'fstype': fstype or '',
               'mount': mount or '', 'size': size, 'free': None, 'total': None, 'note': '', **info}
        if mount:
            row.update(state='ready', **usage(mount))
        elif fstype in MOUNTABLE and row['uuid'] and not node.get('ro'):
            row['state'] = 'mountable'
        elif fstype:
            row.update(state='unusable', note=UNUSABLE.get(fstype, f'Sistema de ficheiros «{fstype}» não suportado.'))
        else:
            row.update(state='unusable', note='Sem sistema de ficheiros. O painel nunca formata discos: formata-o no servidor se estiver vazio.')
        rows.append(row)

    for node in tree:
        walk(node, {})
    order = {'ready': 0, 'mountable': 1, 'unusable': 2}
    return sorted(rows, key=lambda r: (r['system'], order[r['state']], r['mount'] or r['device']))


def block_devices():
    if system.LINUX and shutil.which('lsblk'):
        try:
            rows = classify(lsblk())
            if rows:
                return rows
        except (ValueError, RuntimeError, OSError):
            pass
    return [{'device': d['device'], 'label': '', 'uuid': '', 'fstype': '', 'mount': d['mount'], 'size': d['total'], 'free': d['free'], 'total': d['total'],
             'note': '', 'model': '', 'transport': None, 'system': d['system'], 'state': 'ready'} for d in backupsets.disks()]


def mount_disk(uuid):
    system.require_linux()
    row = next((r for r in block_devices() if r['uuid'] == uuid), None)
    if not row or not re.fullmatch(r'[A-Fa-f0-9-]{4,40}', uuid):
        raise HTTPException(404, 'Disco não encontrado. Confirma que continua ligado.')
    if row['state'] == 'ready':
        return {'mount': row['mount']}
    if row['state'] != 'mountable':
        raise HTTPException(409, row['note'])
    base = re.sub(r'[^a-z0-9]+', '_', (row['label'] or uuid[:8]).lower()).strip('_')[:24] or uuid[:8].lower()
    for number in range(1, 20):
        slug = f'xdc_{base}' + (f'_{number}' if number > 1 else '')
        unit = UNITS / f'mnt-{slug}.mount'
        if not unit.exists() or f'/by-uuid/{uuid}' in unit.read_text(encoding='utf-8', errors='replace'):
            break
    else:
        raise HTTPException(409, 'Há demasiados discos com o mesmo nome.')
    where = (MOUNTS / slug).as_posix()
    (MOUNTS / slug).mkdir(parents=True, exist_ok=True)
    created = not unit.exists()
    unit.write_text(f'[Unit]\nDescription=XDC Control: disco de cópias {slug}\n\n[Mount]\nWhat=/dev/disk/by-uuid/{uuid}\nWhere={where}\nOptions=nofail\nTimeoutSec=60\n\n[Install]\nWantedBy=multi-user.target\n', encoding='utf-8')
    try:
        system.run(['systemctl', 'daemon-reload'])
        system.run(['systemctl', 'enable', '--now', unit.name])
    except (RuntimeError, HTTPException) as exc:
        if created:
            system.run(['systemctl', 'disable', unit.name], check=False)
            unit.unlink(missing_ok=True)
            system.run(['systemctl', 'daemon-reload'], check=False)
        raise HTTPException(502, 'Não foi possível montar o disco: ' + str(getattr(exc, 'detail', exc))[-400:])
    store.audit('backup.disk.mount', f'{row["device"]} → {where}')
    return {'mount': where}


def allowed_path(value):
    value = (value or '/').strip()
    if not value.startswith('/') and not re.match(r'[A-Za-z]:', value):
        raise HTTPException(400, 'Indica o caminho completo.')
    path = Path(value).resolve()
    text = path.as_posix()
    if text in ('/proc', '/sys', '/dev', '/run') or text.startswith(('/proc/', '/sys/', '/dev/', '/run/')) or backupsets.hidden_from_service(text):
        raise HTTPException(400, 'O painel não tem acesso a esta pasta.')
    if not path.is_dir():
        raise HTTPException(404, 'Pasta não encontrada.')
    return path


def local_folders(value):
    path = allowed_path(value)
    try:
        names = sorted((e.name for e in os.scandir(path) if e.is_dir(follow_symlinks=False) and not e.name.startswith(('.', '$')) and e.name != 'lost+found'), key=str.lower)
    except OSError as exc:
        raise HTTPException(403, f'Não foi possível abrir a pasta: {exc.strerror}')
    mount, same = backupsets.locate(str(path))
    return {'path': path.as_posix(), 'folders': names[:500], 'mount': mount, 'same_disk': same, **usage(path)}


def local_mkdir(value, new):
    path = allowed_path(value)
    if not re.fullmatch(r'[A-Za-z0-9À-ÿ][A-Za-z0-9À-ÿ ._-]{0,80}', new):
        raise HTTPException(400, 'Nome de pasta inválido.')
    target = path / new.strip()
    try:
        target.mkdir(exist_ok=True)
    except OSError as exc:
        raise HTTPException(403, f'Não foi possível criar a pasta: {exc.strerror}')
    return {'path': target.as_posix()}


# ---------------------------------------------------------------- API (tudo em POST: só administradores)
class ConnectIn(BaseModel):
    kind: str
    fields: dict[str, str] = {}


class RedirectIn(BaseModel):
    url: str = Field(min_length=10, max_length=4000)


class FolderIn(BaseModel):
    path: str = Field('', max_length=300)
    name: str = Field('', max_length=80)


class DiskIn(BaseModel):
    uuid: str = Field(min_length=4, max_length=40)


SID = r'^([0-9a-f]{24}|[0-9a-f]{8})$'


def _source(value):
    if not re.fullmatch(SID, value):
        raise HTTPException(400, 'Ligação inválida.')
    return value


@router.post('/connect')
def connect(data: ConnectIn):
    if not backupsets.tools()['rclone']:
        raise HTTPException(409, 'Instala primeiro o rclone (botão no topo desta página).')
    if data.kind in OAUTH:
        return public(start_oauth(data.kind, data.fields))
    if data.kind not in backupsets.KINDS or data.kind in ('local', 'custom'):
        raise HTTPException(400, 'Este tipo de destino não tem ligação guiada.')
    section = backupsets.remote_settings(data.kind, data.fields)
    session = create(data.kind)
    write_draft(session['id'], section)
    session['state'] = 'ready'
    try:
        list_folders(session['id'], '')
    except HTTPException as exc:
        if data.kind not in ('s3', 'b2'):
            discard(session['id'])
            raise
        # chaves limitadas a um bucket não podem listar a raiz, mas servem para copiar
        session['warning'] = f'A chave não permite listar os buckets: escreve o nome do bucket. ({str(exc.detail)[-160:]})'
    return public(session)


@router.get('/connect/{sid}')
def connect_state(sid: str):
    return public(get(_source(sid)))


@router.post('/connect/{sid}/finish')
def connect_finish(sid: str, data: RedirectIn):
    return public(finish_oauth(get(_source(sid)), data.url))


@router.post('/connect/{sid}/cancel')
def connect_cancel(sid: str):
    discard(_source(sid))
    return {'ok': True}


@router.post('/browse/{source}')
def browse(source: str, data: FolderIn):
    return list_folders(_source(source), data.path)


@router.post('/browse/{source}/space')
def browse_space(source: str):
    return space(_source(source))


@router.post('/browse/{source}/mkdir')
def browse_mkdir(source: str, data: FolderIn):
    return make_folder(_source(source), data.path, data.name)


@router.post('/disks')
def disk_list():
    return {'disks': block_devices()}


@router.post('/disks/mount')
def disk_mount(data: DiskIn):
    return mount_disk(data.uuid)


@router.post('/disks/folders')
def disk_folders(data: FolderIn):
    return local_folders(data.path)


@router.post('/disks/mkdir')
def disk_mkdir(data: FolderIn):
    return local_mkdir(data.path, data.name)
