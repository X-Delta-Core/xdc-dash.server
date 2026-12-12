# XDC Keel - (c) 2026 X Delta Core - XDC-SIG:2fc6b165aecc68fb - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server
"""Consola do servidor: terminal real (PTY) no navegador e reinício/desligar do sistema.

- Só administradores. Abrir uma consola e reiniciar exigem a palavra-passe (e o código 2FA, se ativo) e ficam na auditoria.
- A consola corre num pseudo-terminal. Como o serviço do painel é isolado pelo systemd (PrivateTmp, ProtectHome), o shell entra
  nos espaços de nomes do sistema (nsenter) para o utilizador ver o servidor real, não a vista restrita do painel.
- Sem WebSocket: a saída chega por Server-Sent Events e a entrada por pedidos POST, ambos protegidos por sessão e CSRF.
- Cada consola fecha sozinha após 20 minutos sem teclas; no máximo 3 em simultâneo."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import shutil
import struct
import subprocess
import threading
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from . import accounts, store, system

router = APIRouter(prefix='/api')
MAX_SESSIONS = 3
IDLE_SECONDS = 20 * 60
BUFFER_BYTES = 1 << 20
SESSIONS = {}
_lock = threading.Lock()
_reaper = None


def supported():
    return bool(system.LINUX and hasattr(os, 'fork'))


def _admin(request: Request):
    token = hashlib.sha256(request.cookies.get('xdc_session', '').encode()).hexdigest()
    user = accounts.user_for_token_hash(token)
    if not user or (user.get('role') or 'admin') != 'admin':
        raise HTTPException(403, 'A consola exige uma conta de administrador.')
    return user, token


def _confirm(user, password, otp=''):
    accounts.confirm_identity(user, password, otp or '')


def login_users():
    """Contas com shell de login (para escolher com que utilizador abrir a consola)."""
    try:
        import pwd
        allowed = {l.strip() for l in Path('/etc/shells').read_text().splitlines() if l.startswith('/')} if os.path.exists('/etc/shells') else set()
        users = [p.pw_name for p in pwd.getpwall() if p.pw_shell in allowed and p.pw_shell and not p.pw_shell.endswith(('nologin', 'false')) and (p.pw_uid >= 1000 or p.pw_uid == 0)]
    except (ImportError, OSError):
        users = []
    return sorted(set(users), key=lambda u: (u != 'root', u))


class Terminal:
    def __init__(self, owner, user, cols, rows):
        import fcntl
        import pty
        import termios
        self.id = secrets.token_urlsafe(12)
        self.owner, self.user, self.created, self.last_input, self.last_seen = owner, user, time.time(), time.time(), time.time()
        self.chunks, self.size, self.seq, self.alive, self.exit_code = [], 0, 0, True, None
        self.cond = threading.Condition()
        master, slave = pty.openpty()
        self.fd = master
        self.resize(cols, rows)
        root = hasattr(os, 'geteuid') and os.geteuid() == 0
        env = {'TERM': 'xterm-256color', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8', 'PATH': '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin', 'XDC_CONSOLE': '1'}
        if root and user:
            cmd = ['su', '-l', user]
            if shutil.which('nsenter'):
                cmd = ['nsenter', '-t', '1', '-m', '-u', '-i', '-n', '-p', '--'] + cmd
        else:
            cmd = [os.environ.get('SHELL') or shutil.which('bash') or '/bin/sh', '-l']
            env['HOME'] = os.path.expanduser('~')

        def child():
            os.setsid()
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)
        self.proc = subprocess.Popen(cmd, stdin=slave, stdout=slave, stderr=slave, preexec_fn=child, env=env, close_fds=True, cwd='/' if root else None)
        os.close(slave)
        threading.Thread(target=self._read, daemon=True, name=f'xdc-term-{self.id[:6]}').start()

    def _read(self):
        while True:
            try:
                data = os.read(self.fd, 65536)
            except OSError:
                break
            if not data:
                break
            with self.cond:
                self.seq += 1
                self.chunks.append((self.seq, data))
                self.size += len(data)
                while self.size > BUFFER_BYTES and len(self.chunks) > 1:
                    self.size -= len(self.chunks.pop(0)[1])
                self.cond.notify_all()
        try:
            self.exit_code = self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.exit_code = None
        with self.cond:
            self.alive = False
            self.cond.notify_all()

    def write(self, data: bytes):
        if not self.alive:
            raise HTTPException(409, 'A consola já terminou.')
        self.last_input = time.time()
        os.write(self.fd, data)

    def resize(self, cols, rows):
        import fcntl
        import termios
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack('HHHH', max(5, min(rows, 200)), max(20, min(cols, 500)), 0, 0))

    def close(self):
        import signal
        try:
            os.killpg(os.getpgid(self.proc.pid), signal.SIGHUP)
        except (OSError, ProcessLookupError):
            pass
        try:
            self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                self.proc.kill()
            except OSError:
                pass
        try:
            os.close(self.fd)
        except OSError:
            pass
        with self.cond:
            self.alive = False
            self.cond.notify_all()


def _reap():
    while True:
        time.sleep(30)
        now = time.time()
        with _lock:
            stale = [t for t in SESSIONS.values() if now - t.last_input > IDLE_SECONDS or (not t.alive and now - t.last_seen > 120)]
            open_ = [t for t in SESSIONS.values() if t not in stale]
        for t in stale:
            _drop(t.id, 'inatividade' if t.alive else 'terminada')
        # uma consola aberta só vive enquanto a sessão de quem a abriu: logout, palavra-passe mudada ou sessão terminada fecham-na
        for t in orphans(open_, now):
            _drop(t.id, 'sessão terminada')


def orphans(terminals, now=None):
    now = now or time.time()
    try:
        alive = {r['token'] for r in store.query('SELECT token FROM sessions WHERE expires>?', (now,))}
    except Exception:
        return []
    return [t for t in terminals if t.owner not in alive]


def _drop(session_id, reason=''):
    with _lock:
        t = SESSIONS.pop(session_id, None)
    if t:
        t.close()
        store.audit('terminal.close', f'{t.user} · {int(time.time() - t.created)} s' + (f' · {reason}' if reason else ''))


def _session(request: Request, session_id: str):
    user, token = _admin(request)
    t = SESSIONS.get(session_id)
    if not t or t.owner != token:
        raise HTTPException(404, 'Consola não encontrada ou já fechada.')
    t.last_seen = time.time()
    return t


@router.get('/terminal/info')
def terminal_info(request: Request):
    _admin(request)
    root = bool(hasattr(os, 'geteuid') and os.geteuid() == 0)
    users = login_users() if supported() else []
    preferred = os.environ.get('XDC_CONSOLE_USER', 'xdcadmin')
    return {'supported': supported(), 'root': root, 'users': users, 'default_user': preferred if preferred in users else (users[0] if users else 'root'), 'console_user': preferred, 'nsenter': bool(shutil.which('nsenter')),
            'active': len(SESSIONS), 'max': MAX_SESSIONS, 'idle_minutes': IDLE_SECONDS // 60, 'current_user': (os.environ.get('USER') or os.environ.get('USERNAME') or '')}


class OpenIn(BaseModel):
    password: str = Field(max_length=256)
    otp: str = Field('', max_length=20)
    user: str = Field('root', max_length=64)
    cols: int = Field(100, ge=20, le=500)
    rows: int = Field(30, ge=5, le=200)


@router.post('/terminal/sessions')
def terminal_open(data: OpenIn, request: Request):
    global _reaper
    if not supported():
        raise HTTPException(409, 'A consola está disponível em servidores Linux.')
    user, token = _admin(request)
    _confirm(user, data.password, data.otp)
    if data.user not in login_users() and os.geteuid() == 0:
        raise HTTPException(400, 'Esse utilizador não tem shell de login.')
    with _lock:
        if len(SESSIONS) >= MAX_SESSIONS:
            raise HTTPException(429, f'Já há {MAX_SESSIONS} consolas abertas. Fecha uma antes de abrir outra.')
        term = Terminal(token, data.user, data.cols, data.rows)
        SESSIONS[term.id] = term
        if not _reaper:
            _reaper = threading.Thread(target=_reap, daemon=True, name='xdc-term-reaper')
            _reaper.start()
    store.audit('terminal.open', f'{data.user} a partir de {request.client.host if request.client else "local"}', actor=user['username'])
    return {'id': term.id, 'user': data.user}


@router.get('/terminal/sessions/{session_id}/stream')
def terminal_stream(session_id: str, request: Request, after: int = 0):
    t = _session(request, session_id)
    try:
        after = max(after, int(request.headers.get('last-event-id') or 0))
    except ValueError:
        pass

    def events():
        from . import vigil
        last = after
        yield 'retry: 1000\n\n'
        while True:
            if vigil._session_from_vigil(request) and not vigil.session_allowed(request):
                return
            with t.cond:
                if t.alive and not any(s > last for s, _ in t.chunks):
                    t.cond.wait(15)
                items = [(s, d) for s, d in t.chunks if s > last]
                alive = t.alive
            if vigil._session_from_vigil(request) and not vigil.session_allowed(request):
                return
            t.last_seen = time.time()
            for s, d in items:
                last = s
                yield f'id: {s}\ndata: {base64.b64encode(d).decode()}\n\n'
            if not alive and not items:
                yield f'event: exit\ndata: {json.dumps({"code": t.exit_code})}\n\n'
                return
            if alive and not items:
                yield ': ping\n\n'
    return StreamingResponse(events(), media_type='text/event-stream', headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})


class InputIn(BaseModel):
    data: str = Field(max_length=65536)


@router.post('/terminal/sessions/{session_id}/input')
def terminal_input(session_id: str, data: InputIn, request: Request):
    _session(request, session_id).write(data.data.encode('utf-8', 'replace'))
    return {'ok': True}


class ResizeIn(BaseModel):
    cols: int = Field(ge=20, le=500)
    rows: int = Field(ge=5, le=200)


@router.post('/terminal/sessions/{session_id}/resize')
def terminal_resize(session_id: str, data: ResizeIn, request: Request):
    _session(request, session_id).resize(data.cols, data.rows)
    return {'ok': True}


@router.delete('/terminal/sessions/{session_id}')
def terminal_close(session_id: str, request: Request):
    _session(request, session_id)
    _drop(session_id, 'fechada pelo utilizador')
    return {'ok': True}


# ---------------------------------------------------------------- reiniciar e desligar
class PowerIn(BaseModel):
    action: str
    password: str = Field(max_length=256)
    otp: str = Field('', max_length=20)
    force: bool = False          # confirma o reinício mesmo com pessoas em ações críticas


@router.get('/power')
def power_state(request: Request):
    _admin(request)
    pending = False
    if system.LINUX and shutil.which('systemctl'):
        pending = system.run(['systemctl', 'is-active', 'xdc-power.timer'], check=False).strip() == 'active'
    return {'supported': bool(system.LINUX and system.capabilities()['privileged']), 'pending': pending, 'reboot_required': bool(system.host_extra().get('reboot_required')) if system.LINUX else False}


@router.post('/power')
def power(data: PowerIn, request: Request):
    """Agenda o reinício (ou desligar) para daqui a 5 segundos: dá tempo à resposta chegar ao navegador."""
    if data.action not in {'reboot', 'poweroff', 'cancel'}:
        raise HTTPException(400, 'Ação inválida.')
    system.require_linux()
    user, _ = _admin(request)
    if data.action == 'cancel':
        system.run(['systemctl', 'stop', 'xdc-power.timer'], check=False)
        store.audit('power.cancel', '', actor=user['username'])
        return {'ok': True, 'pending': False}
    _confirm(user, data.password, data.otp)
    if not system.capabilities()['privileged']:
        raise HTTPException(409, 'O painel não corre com privilégios de administrador, por isso não pode reiniciar o servidor.')
    if data.action == 'reboot':           # 0.9.3: reinício seguro (backup completo, drenagem, verificação depois do arranque)
        from . import restart
        job = restart.start(user['username'], force=data.force)
        return {'ok': True, 'pending': True, 'safe': True, **job}
    store.audit('power.' + data.action, request.client.host if request.client else 'local', actor=user['username'])
    if shutil.which('systemd-run'):
        system.run(['systemctl', 'stop', 'xdc-power.timer'], check=False)
        system.run(['systemd-run', '--unit=xdc-power', '--on-active=5s', 'systemctl', data.action])
    else:
        subprocess.Popen(['sh', '-c', f'sleep 5; shutdown {"-r" if data.action == "reboot" else "-h"} now'], start_new_session=True)
    return {'ok': True, 'pending': True, 'in': 5}
