# XDC Keel - (c) 2026 X Delta Core - XDC-SIG:13810fede3b77bf6 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server
"""Vigil: emparelhamento da aplicação (telemóvel e computador) com este painel, e a API que ela usa depois.

O contrato completo está em docs/vigil-pairing.md. Em resumo:
  1. Um administrador, depois de confirmar a palavra-passe (e o 2FA), pede uma oferta: o painel mostra um código QR com o endereço,
     um token de 120 s de uso único e a chave pública de identidade do painel (Ed25519).
  2. O telemóvel lê o QR e reclama a oferta com a chave pública do dispositivo (gerada e guardada no cofre do próprio telemóvel).
     O painel responde com um código de 6 dígitos e uma assinatura da sua chave de identidade; o telemóvel confere a assinatura
     com a chave que veio no QR (um proxy a meio do caminho não se consegue fazer passar pelo painel).
  3. O administrador confere que o código é o mesmo nos dois ecrãs e aprova.
  4. Daí em diante cada pedido do dispositivo é assinado (Ed25519), tem hora e um nonce de uso único. Não há tokens ao portador.
O painel só guarda chaves públicas. Revogar um telemóvel revoga também os computadores que ele autorizou."""
import base64
import hashlib
import ipaddress
import os
import re
import secrets
import threading
import time
from urllib.parse import quote

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import accounts, machine, qr, store, system, vault

router = APIRouter(prefix='/api/vigil')
VERSION = 1
OFFER_TTL = 120
DESKTOP_OFFER_TTL = 300   # copiar, mudar de janela e colar demora mais do que apontar a câmara
TOKEN_BYTES = 16          # 128 bits, 120 s, uso único e tentativas limitadas: chega, e mantém o QR pequeno
REQUEST_TTL = 300
CLOCK_SKEW = 60
NONCE_TTL = 600
LINK_TTL = 60
TUNNEL_START_TTL = 90
PRIVATE_LEASE_TTL = 25
MAX_OPEN_OFFERS = 3
ROLES = ('operator', 'admin')
PHONES = ('android', 'ios')
DESKTOPS = ('macos', 'windows', 'linux')
PLATFORMS = PHONES + DESKTOPS
TUNNEL_UNIT = 'xdc-vigil-tunnel'
TUNNEL_ENV = store.DATA / 'vigil-tunnel.env'
_tunnel_request_lock = threading.Lock()
# Caminhos sem sessão do painel: têm a sua própria autenticação (token da oferta, assinatura do dispositivo ou link de uso único).
PUBLIC_PATHS = ('/api/vigil/pair/claim', '/api/vigil/pair/status')
PUBLIC_PREFIXES = ('/api/vigil/v1/', '/api/vigil/open/')
B64 = re.compile(r'[A-Za-z0-9_-]+')
_lock = threading.RLock()   # reentrante: recusar um pedido (que regista a tentativa) acontece com o lock já tomado
_attempts = {}
_private_leases = {}


def is_public(path):
    return path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES)


# ---------------------------------------------------------------- utilidades
def b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def b64d(text: str, size=None) -> bytes:
    text = (text or '').strip()
    if not text or len(text) > 400 or not B64.fullmatch(text):
        raise ValueError('Valor base64url inválido.')
    data = base64.urlsafe_b64decode(text + '=' * (-len(text) % 4))
    if size is not None and len(data) != size:
        raise ValueError('Tamanho inválido.')
    return data


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def _ensure():
    with store.connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS vigil_offers(id TEXT PRIMARY KEY, token_hash TEXT UNIQUE, user_id INTEGER, role TEXT, url TEXT,
            created REAL, expires REAL, used REAL);
        CREATE TABLE IF NOT EXISTS vigil_requests(id TEXT PRIMARY KEY, offer_id TEXT, user_id INTEGER, role TEXT, device_key TEXT,
            name TEXT, platform TEXT, sas TEXT, created REAL, expires REAL, state TEXT, device_id TEXT, ip TEXT);
        CREATE TABLE IF NOT EXISTS vigil_devices(id TEXT PRIMARY KEY, public_key TEXT UNIQUE, name TEXT, platform TEXT, role TEXT,
            user_id INTEGER, parent TEXT, url TEXT, created REAL, last_seen REAL, last_ip TEXT, revoked REAL);
        CREATE TABLE IF NOT EXISTS vigil_nonces(nonce TEXT PRIMARY KEY, seen REAL);
        CREATE TABLE IF NOT EXISTS vigil_links(token_hash TEXT PRIMARY KEY, device_id TEXT, user_id INTEGER, expires REAL, used REAL);
        ''')
        # 1.1: o código também pode ser para um computador sem telemóvel (copiado e colado em vez de lido pela câmara)
        if 'target' not in {r[1] for r in db.execute('PRAGMA table_info(vigil_offers)')}:
            db.execute("ALTER TABLE vigil_offers ADD COLUMN target TEXT DEFAULT 'phone'")
        link_columns = {r[1] for r in db.execute('PRAGMA table_info(vigil_links)')}
        if 'lease_epoch' not in link_columns:
            db.execute('ALTER TABLE vigil_links ADD COLUMN lease_epoch TEXT')
        if 'window_expires' not in link_columns:
            db.execute('ALTER TABLE vigil_links ADD COLUMN window_expires REAL')


_ready = {'done': False}


def ready():
    if not _ready['done']:
        with _lock:
            if not _ready['done']:
                _ensure()
                _ready['done'] = True


def _throttle(key, limit=20, window=900):
    now = time.time()
    with _lock:
        if len(_attempts) > 20000:
            _attempts.clear()
        recent = [t for t in _attempts.get(key, []) if now - t < window]
        if len(recent) >= limit:
            _attempts[key] = recent
            raise HTTPException(429, 'Demasiados pedidos. Aguarda alguns minutos.')
        recent.append(now)
        _attempts[key] = recent


def _core():
    from . import app
    return app


def _ip(request):
    try:
        return _core().client_address(request)
    except Exception:
        return request.client.host if request.client else 'local'


# ---------------------------------------------------------------- chave de identidade do painel
def identity() -> Ed25519PrivateKey:
    """Chave Ed25519 do painel, criada na primeira utilização e guardada cifrada (vault). A pública vai em cada código QR."""
    with _lock:
        sealed = store.setting('vigil:identity')
        if sealed:
            raw = base64.b64decode(vault.unseal(sealed))
            return Ed25519PrivateKey.from_private_bytes(raw)
        key = Ed25519PrivateKey.generate()
        raw = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
        store.set_setting('vigil:identity', vault.seal(base64.b64encode(raw).decode()))
        store.audit('vigil.identity.created', '')
        return key


def identity_public(key=None) -> bytes:
    key = key or identity()
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def fingerprint(public: bytes) -> str:
    h = hashlib.sha256(public).hexdigest()[:20].upper()
    return ' '.join(h[i:i + 4] for i in range(0, 20, 4))


# ---------------------------------------------------------------- protocolo (funções puras, testadas com vetores fixos)
def transcript(token: bytes, keel_key: bytes, device_key: bytes, nonce: bytes) -> bytes:
    return sha256(b'XDC-VIGIL-PAIR-v1' + token + keel_key + device_key + nonce)


def delegation_digest(device_key: bytes, device_id: str, server: str, url: str) -> bytes:
    """O que o Keel assina ao autorizar um computador: o computador confirma que foi este Keel que aceitou a sua chave,
    neste endereço, e não alguém na rede local que se fez passar pelo telemóvel."""
    return sha256(b'XDC-VIGIL-DELEGATE-v1' + device_key + f'\n{device_id}\n{server}\n{url}'.encode())


def sas_code(digest: bytes) -> str:
    return f'{int.from_bytes(digest[:4], "big") % 1_000_000:06d}'


def request_message(method: str, path: str, timestamp: str, nonce: str, body: bytes) -> bytes:
    return f'XDC-VIGIL-REQ-v1\n{method.upper()}\n{path}\n{timestamp}\n{nonce}\n{hashlib.sha256(body).hexdigest()}'.encode()


def pair_uri(url: str, token: bytes, keel_key: bytes) -> str:
    """Curto de propósito: o código QR tem de caber na versão 10 (213 bytes) para se ler bem com a câmara de um telemóvel."""
    import urllib.parse
    return f'vigil://pair?v={VERSION}&u={urllib.parse.quote(url, safe="")}&t={b64e(token)}&k={b64e(keel_key)}'


def server_name():
    return (store.setting('branding', {}) or {}).get('server_name') or system.host().get('hostname') or 'servidor'


# ---------------------------------------------------------------- rede privada (server/privatenet.py)
# A Vigil só fala com o painel por uma rede privada entre aparelhos: Tailscale (recomendado), NetBird, ZeroTier, a rede local
# ou outra VPN. O endereço do código QR é o da rede privada e os pedidos da Vigil vindos de outro lado são recusados (app.py).
DEVICE_ROUTES = re.compile(r'^/api/vigil/(pair/claim|pair/status|v1/)')


def is_device_route(path):
    return bool(DEVICE_ROUTES.match(path))


def private_host(host):
    host = (host or '').strip('[]').lower()
    if host.endswith('.ts.net'):
        return True
    try:
        a = ipaddress.ip_address(host)
    except ValueError:
        return False
    from . import privatenet
    return privatenet.is_private_ip(a)


def panel_url(request, override=None):
    """Endereço que vai no código QR: sempre na rede privada (nunca 127.0.0.1 nem a internet)."""
    from . import privatenet
    url = (override or privatenet.vigil_url() or '').strip().rstrip('/')
    if re.fullmatch(r'https?://[A-Za-z0-9.\-\[\]:]+(?:/[A-Za-z0-9._~/-]*)?', url):
        import urllib.parse
        try:
            host = urllib.parse.urlsplit(url).hostname or ''
        except ValueError:
            host = ''
        if private_host(host):
            return url
    raise HTTPException(409, 'A aplicação Vigil só funciona pela rede privada e esta ainda não está pronta. Em Definições → Aplicação Vigil, '
                             'liga o Tailscale (recomendado) ou escolhe a tua rede privada.')

# ---------------------------------------------------------------- 1. oferta (administrador)
def _admin(request):
    user = accounts.current_user(request)
    if (user.get('role') or 'admin') != 'admin':
        raise HTTPException(403, 'Só administradores emparelham dispositivos Vigil.')
    return user


class OfferIn(BaseModel):
    password: str = Field(..., min_length=1, max_length=256)
    otp: str = Field('', max_length=20)
    role: str = Field('operator', pattern='^(operator|admin)$')
    url: str = Field('', max_length=200)
    target: str = Field('phone', pattern='^(phone|desktop)$')


@router.post('/pair/offer')
def offer(data: OfferIn, request: Request):
    ready()
    user = _admin(request)
    # Um telemóvel emparelhado abre o painel e o terminal: só com palavra-passe E segundo passo, nunca só com a palavra-passe.
    if not user.get('totp_enabled'):
        raise HTTPException(409, 'Ativa primeiro a verificação em dois passos na tua conta. '
                                 'Sem ela, quem soubesse a palavra-passe podia emparelhar um telemóvel.')
    if not (data.otp or '').strip():
        raise HTTPException(400, 'Indica o código da aplicação de autenticação.')
    if _session_from_vigil(request):
        raise HTTPException(403, 'Uma sessão aberta pela aplicação Vigil não pode emparelhar outros dispositivos. Entra no painel com a palavra-passe.')
    accounts.confirm_identity(user, data.password, data.otp)
    _throttle('offer:' + str(user['id']), limit=10)
    url = panel_url(request, data.url.strip() or None)
    now = time.time()
    store.execute('DELETE FROM vigil_offers WHERE expires<?', (now - 3600,))
    if len(store.query('SELECT id FROM vigil_offers WHERE expires>? AND used IS NULL', (now,))) >= MAX_OPEN_OFFERS:
        raise HTTPException(429, 'Já há códigos por usar. Espera que expirem (2 minutos).')
    token, offer_id = secrets.token_bytes(TOKEN_BYTES), secrets.token_hex(8)
    keel = identity_public()
    uri = pair_uri(url, token, keel)
    if len(uri.encode()) > qr.capacity(10):
        raise HTTPException(400, 'O endereço do painel é demasiado longo para caber no código QR.')
    desktop = data.target == 'desktop'
    ttl = DESKTOP_OFFER_TTL if desktop else OFFER_TTL
    store.execute('INSERT INTO vigil_offers(id,token_hash,user_id,role,url,created,expires,target) VALUES (?,?,?,?,?,?,?,?)',
                  (offer_id, hashlib.sha256(token).hexdigest(), user['id'], data.role, url, now, now + ttl, data.target))
    store.audit('vigil.offer', f'{offer_id} ({data.role}, {data.target})', actor=user['username'])
    # Para o computador o código é o mesmo URI, em texto para copiar e colar: a chave do painel vai fixada nele, como no QR.
    return {'id': offer_id, 'expires': now + ttl, 'uri': uri, 'qr': None if desktop else qr.data_uri(uri, scale=6), 'url': url,
            'fingerprint': fingerprint(keel), 'target': data.target}


# ---------------------------------------------------------------- 2. reclamação (telemóvel, sem sessão)
class ClaimIn(BaseModel):
    v: int = Field(..., ge=1, le=1)
    token: str = Field(..., max_length=64)
    device_key: str = Field(..., max_length=64)
    name: str = Field(..., min_length=1, max_length=60)
    platform: str = Field(..., pattern='^(android|ios|windows|macos|linux)$')
    nonce: str = Field(..., max_length=40)


@router.post('/pair/claim')
def claim(data: ClaimIn, request: Request):
    ready()
    ip = _ip(request)
    _throttle('claim:' + ip, limit=10)
    try:
        token, device_key, nonce = b64d(data.token, TOKEN_BYTES), b64d(data.device_key, 32), b64d(data.nonce, 16)
        Ed25519PublicKey.from_public_bytes(device_key)
    except ValueError:
        raise HTTPException(400, 'Pedido de emparelhamento inválido.')
    now = time.time()
    with _lock:   # o token gasta-se aqui, aconteça o que acontecer a seguir: nunca serve duas vezes
        rows = store.query('SELECT * FROM vigil_offers WHERE token_hash=?', (hashlib.sha256(token).hexdigest(),))
        if not rows or rows[0]['used'] or rows[0]['expires'] < now:
            store.audit('vigil.claim.refused', ip)
            raise HTTPException(410, 'Código expirado ou já usado. Gera um novo código no painel.')
        store.execute('UPDATE vigil_offers SET used=? WHERE id=?', (now, rows[0]['id']))
    o = rows[0]
    # Um código QR (telemóvel) só serve a telemóveis; um código para colar só serve a computadores. O código já ficou gasto.
    wanted = DESKTOPS if (o.get('target') or 'phone') == 'desktop' else PHONES
    if data.platform not in wanted:
        store.audit('vigil.claim.refused', f'{ip} · plataforma {data.platform} num código para {o.get("target") or "phone"}')
        raise HTTPException(403, 'Este código é para ' + ('um computador.' if wanted is DESKTOPS else 'um telemóvel.') + ' Gera um novo código no painel.')
    name = re.sub(r'[\x00-\x1f<>]', '', data.name).strip()[:60] or 'Dispositivo'
    if store.query('SELECT id FROM vigil_devices WHERE public_key=? AND revoked IS NULL', (b64e(device_key),)):
        raise HTTPException(409, 'Este dispositivo já está emparelhado com este painel.')
    key = identity()
    digest = transcript(token, identity_public(key), device_key, nonce)
    request_id, sas = secrets.token_hex(12), sas_code(digest)
    store.execute('INSERT INTO vigil_requests(id,offer_id,user_id,role,device_key,name,platform,sas,created,expires,state,ip) '
                  'VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                  (request_id, o['id'], o['user_id'], o['role'], b64e(device_key), name, data.platform, sas, now, now + REQUEST_TTL, 'pending', ip))
    store.audit('vigil.claim', f'{name} ({data.platform}) · {ip}')
    return {'request': request_id, 'sas': sas, 'keel_sig': b64e(key.sign(digest))}


# ---------------------------------------------------------------- 3. confirmação (administrador)
def _expire():
    store.execute("UPDATE vigil_requests SET state='expired' WHERE state='pending' AND expires<?", (time.time(),))


@router.get('/pair/pending')
def pending(request: Request):
    ready()
    _admin(request)
    _expire()
    rows = store.query("SELECT id,name,platform,sas,role,created,expires,ip FROM vigil_requests WHERE state='pending' ORDER BY created")
    return {'pending': rows}


@router.get('/pair/offer/{offer_id}')
def offer_state(offer_id: str, request: Request):
    """O ecrã do código QR pergunta por aqui: assim que o telemóvel o lê, mostra o pedido para aprovar."""
    ready()
    _admin(request)
    _expire()
    offers = store.query('SELECT id,expires,used FROM vigil_offers WHERE id=?', (offer_id,))
    if not offers:
        raise HTTPException(404, 'Código não encontrado.')
    reqs = store.query('SELECT id,name,platform,sas,role,state,created,ip FROM vigil_requests WHERE offer_id=?', (offer_id,))
    return {'offer': offers[0], 'request': reqs[0] if reqs else None}


class DecisionIn(BaseModel):
    approve: bool


@router.post('/pair/pending/{request_id}')
def decide(request_id: str, data: DecisionIn, request: Request):
    ready()
    user = _admin(request)
    _expire()
    with _lock:
        rows = store.query("SELECT * FROM vigil_requests WHERE id=? AND state='pending'", (request_id,))
        if not rows:
            raise HTTPException(404, 'Pedido não encontrado ou já expirou.')
        r = rows[0]
        if r['user_id'] != user['id']:
            raise HTTPException(403, 'Só o administrador que gerou o código QR pode aprovar este pedido.')
        if not data.approve:
            store.execute("UPDATE vigil_requests SET state='rejected' WHERE id=?", (request_id,))
            store.audit('vigil.rejected', f"{r['name']} ({r['platform']})", actor=user['username'])
            return {'ok': True, 'state': 'rejected'}
        device_id = 'vd_' + secrets.token_hex(10)
        url = (store.query('SELECT url FROM vigil_offers WHERE id=?', (r['offer_id'],)) or [{'url': ''}])[0]['url']
        store.execute('INSERT INTO vigil_devices(id,public_key,name,platform,role,user_id,url,created,last_seen,last_ip) VALUES (?,?,?,?,?,?,?,?,?,?)',
                      (device_id, r['device_key'], r['name'], r['platform'], r['role'], r['user_id'], url, time.time(), None, r['ip']))
        store.execute("UPDATE vigil_requests SET state='approved', device_id=? WHERE id=?", (device_id, request_id))
    store.audit('vigil.paired', f"{r['name']} ({r['platform']}, {r['role']}) {device_id}", actor=user['username'])
    return {'ok': True, 'state': 'approved', 'device': device_id}


# ---------------------------------------------------------------- 5. pedidos assinados
async def _verify(request: Request, by_key=False):
    """Confere a assinatura do pedido. Devolve (dispositivo ou chave pública, corpo)."""
    ready()
    ip = _ip(request)
    h = request.headers
    who, stamp, nonce, signature = h.get('x-vigil-device', ''), h.get('x-vigil-time', ''), h.get('x-vigil-nonce', ''), h.get('x-vigil-signature', '')
    body = await request.body()
    if len(body) > 64 * 1024:
        raise HTTPException(413, 'Pedido demasiado grande.')

    def refuse(reason):
        _throttle('sig:' + ip, limit=30)
        store.audit('vigil.request.refused', f'{reason} · {ip} · {request.url.path}')
        raise HTTPException(401, 'Pedido Vigil não autenticado.')

    if not (who and stamp.isdigit() and nonce and signature):
        refuse('cabeçalhos em falta')
    if abs(time.time() - int(stamp)) > CLOCK_SKEW:
        refuse('relógio')
    try:
        nonce_raw, sig = b64d(nonce, 16), b64d(signature, 64)
    except ValueError:
        refuse('formato')
    device = None
    if by_key:
        try:
            public = b64d(who, 32)
        except ValueError:
            refuse('chave')
    else:
        rows = store.query('SELECT * FROM vigil_devices WHERE id=?', (who,)) if re.fullmatch(r'vd_[0-9a-f]{20}', who) else []
        if not rows or rows[0]['revoked']:
            refuse('dispositivo desconhecido ou revogado')
        device = rows[0]
        public = b64d(device['public_key'], 32)
    path = request.url.path + (('?' + request.url.query) if request.url.query else '')
    try:
        Ed25519PublicKey.from_public_bytes(public).verify(sig, request_message(request.method, path, stamp, nonce, body))
    except (InvalidSignature, ValueError):
        refuse('assinatura')
    now = time.time()
    with _lock:
        store.execute('DELETE FROM vigil_nonces WHERE seen<?', (now - NONCE_TTL,))
        if store.query('SELECT nonce FROM vigil_nonces WHERE nonce=?', (b64e(nonce_raw),)):
            refuse('nonce repetido')
        store.execute('INSERT INTO vigil_nonces VALUES (?,?)', (b64e(nonce_raw), now))
    if device:
        store.execute('UPDATE vigil_devices SET last_seen=?, last_ip=? WHERE id=?', (now, ip, device['id']))
        with _lock:
            previous = _private_leases.get(device['id'])
            epoch = previous[0] if previous and previous[1] > time.monotonic() else secrets.token_hex(16)
            _private_leases[device['id']] = (epoch, time.monotonic() + PRIVATE_LEASE_TTL)
        return device, body
    return b64e(public), body


def _role(device, needed):
    if needed == 'admin' and device['role'] != 'admin':
        raise HTTPException(403, 'Este dispositivo tem acesso de operador; a ação exige administrador.')


def _json(body):
    import json
    try:
        value = json.loads(body or b'{}')
    except ValueError:
        raise HTTPException(400, 'JSON inválido.')
    if not isinstance(value, dict):
        raise HTTPException(400, 'JSON inválido.')
    return value


# ---------------------------------------------------------------- 4. conclusão (telemóvel)
@router.post('/pair/status')
async def pair_status(request: Request):
    public, body = await _verify(request, by_key=True)
    request_id = str(_json(body).get('request') or '')
    _expire()
    rows = store.query('SELECT * FROM vigil_requests WHERE id=? AND device_key=?', (request_id, public))
    if not rows:
        raise HTTPException(404, 'Pedido não encontrado.')
    r = rows[0]
    if r['state'] != 'approved':
        return {'state': r['state']}
    url = (store.query('SELECT url FROM vigil_devices WHERE id=?', (r['device_id'],)) or [{'url': ''}])[0]['url']
    return {'state': 'approved', 'device': r['device_id'], 'role': r['role'],
            'server': {'id': server_id(), 'name': server_name(), 'url': url, 'hardware': machine.hardware()}}


def server_id():
    return 'ks_' + hashlib.sha256(identity_public()).hexdigest()[:20]


# ---------------------------------------------------------------- 6. API do dispositivo
@router.get('/v1/summary')
async def summary(request: Request):
    device, _ = await _verify(request)
    core = _core()
    metric = core.latest or system.sample()
    sites = store.sites()
    site_items = sites[:50]
    operations = _project_operations(site_items)
    try:
        from . import features
        notes = features.cached('notifications', 15, features.notifications)
    except Exception:
        notes = []
    return {'server': {'id': server_id(), 'name': server_name(), 'keel': core.VERSION, 'host': system.host(), 'hardware': machine.hardware()},
            'metrics': metric,
            'history': [[p['time'], p['cpu'], p['memory']['percent'], p['disk']['percent']] for p in core.metrics(1)],
            'sites': {'total': len(sites), 'published': sum(1 for s in sites if s.get('deployed_at')),
                      'items': [{'id': s['id'], 'name': s.get('name') or s['id'], 'published': bool(s.get('deployed_at')),
                                 'restartable': device['role'] == 'admin' and _restartable(s),
                                 'deployed_at': s.get('deployed_at'), 'restart_status': operations.get(s['id'])}
                                for s in site_items]},
            'alerts': {'danger': sum(1 for n in notes if n.get('level') == 'danger'), 'warning': sum(1 for n in notes if n.get('level') == 'warning')},
            'device': {'id': device['id'], 'role': device['role']}, 'tunnel': tunnel_state(),
            'pin_digits': store.setting('vigil:pin-digits', 0),
            'processes': [{key: p[key] for key in ('pid', 'name', 'cpu', 'memory')} for p in core.cached_processes[:10]]}


def _project_operations(sites):
    kinds = [f"site.{site['id']}.restart" for site in sites]
    if not kinds:
        return {}
    placeholders = ','.join('?' for _ in kinds)
    rows = store.query(f'SELECT kind,status FROM jobs WHERE rowid IN (SELECT MAX(rowid) FROM jobs '
                       f'WHERE kind IN ({placeholders}) GROUP BY kind)', tuple(kinds))
    return {row['kind'][5:-8]: row['status'] for row in rows}


@router.get('/v1/alerts')
async def device_alerts(request: Request):
    await _verify(request)
    try:
        from . import features
        notes = features.notifications()
    except Exception:
        notes = []
    return {'alerts': [{k: n.get(k) for k in ('id', 'level', 'title', 'detail')} for n in notes][:50],
            'history': (store.setting('alerts:history', []) or [])[:10]}


def _restartable(site):
    from . import deploy
    runtime = site.get('runtime')
    return bool(site.get('deployed_at') and (runtime in deploy.SERVICED or runtime in ('docker', 'app')))


@router.post('/v1/sites/restart')
async def restart_site(request: Request):
    device, raw = await _verify(request)
    _role(device, 'admin')
    site_id = _json(raw).get('id')
    if not isinstance(site_id, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,62}', site_id):
        raise HTTPException(400, 'Projeto inválido.')
    site = store.site(site_id)
    if not site or not _restartable(site):
        raise HTTPException(409, 'Este projeto não está disponível para reiniciar.')

    def perform(log):
        from . import deploy
        current = store.site(site_id)
        if not current or not _restartable(current):
            raise RuntimeError('Este projeto deixou de estar disponível para reiniciar.')
        deploy.restart(current, log)

    store.audit('vigil.site.restart', f"{device['name']} · {site_id}")
    return _core().enqueue(f'site.{site_id}.restart', perform, unique=True)


@router.post('/v1/dashboard')
async def dashboard_link(request: Request):
    """Link de uso único (60 s) que abre o painel no navegador com a sessão do administrador que emparelhou o dispositivo.
    Só pelo túnel deste servidor: sem túnel aberto não há link, e o link nunca usa o endereço privado (IP do Tailscale)."""
    device, _ = await _verify(request)
    active = tunnel_state(check_running=True)
    if not active:
        raise HTTPException(409, 'O painel só abre pelo túnel deste servidor. Abra o túnel na aplicação Vigil e tente de novo.')
    token = secrets.token_urlsafe(32)
    expires = time.time() + LINK_TTL
    with _lock:
        epoch = _private_leases[device['id']][0]
    store.execute('DELETE FROM vigil_links WHERE expires<?', (time.time() - 3600,))
    store.execute('INSERT INTO vigil_links (token_hash, device_id, user_id, expires, lease_epoch, window_expires) VALUES (?,?,?,?,?,?)',
                  (hashlib.sha256(token.encode()).hexdigest(), device['id'], device['user_id'], expires, epoch, active['expires']))
    store.audit('vigil.dashboard.link', device['name'])
    return {'path': f'/api/vigil/open/{token}', 'url': f"{active['url']}/api/vigil/open/{token}", 'expires': expires}


@router.get('/open/{token}')
def open_link(token: str, request: Request):
    from . import privatenet
    ready()
    _throttle('open:' + _ip(request), limit=20)
    if not re.fullmatch(r'[A-Za-z0-9_-]{20,64}', token):
        return deny_tunnel_access(request)
    # Só pelo túnel deste servidor: aberto pelo endereço privado (IP do Tailscale, rede local) o link é recusado sem ser
    # gasto. O acesso normal ao painel (iniciar sessão no navegador) não muda.
    if not request_uses_tunnel(request):
        return HTMLResponse(_page('Só pelo túnel', 'Este link só abre pelo túnel do servidor. Abra o Keel a partir da aplicação Vigil.'), status_code=403)
    with _lock:
        rows = store.query('SELECT * FROM vigil_links WHERE token_hash=?', (hashlib.sha256(token.encode()).hexdigest(),))
        if not rows or rows[0]['used'] or rows[0]['expires'] < time.time():
            return deny_tunnel_access(request, status=410)
        link = rows[0]
        lease = _private_leases.get(link['device_id'])
        active = tunnel_state()
        if not active or active['expires'] != link['window_expires'] or not lease or (
                lease[0] != link['lease_epoch'] or lease[1] <= time.monotonic()):
            return deny_tunnel_access(request)
        store.execute('UPDATE vigil_links SET used=? WHERE token_hash=?', (time.time(), rows[0]['token_hash']))
    devices = store.query('SELECT * FROM vigil_devices WHERE id=? AND revoked IS NULL', (rows[0]['device_id'],))
    if not devices or not privatenet.device_peer_allowed(devices[0]['last_ip']):
        return deny_tunnel_access(request)
    store.audit('session.login', f"{_ip(request)} (Vigil: {devices[0]['name']})", actor=(store.query('SELECT username FROM users WHERE id=?', (rows[0]['user_id'],)) or [{'username': 'admin'}])[0]['username'])
    issued = _core().session_response(request, rows[0]['user_id'])
    _remember_vigil_session(issued.headers['set-cookie'], devices[0], link, active['host'])
    # A navegação veio de outra aplicação: o cookie SameSite=Strict só segue numa navegação iniciada por esta página,
    # por isso a página abre o painel com um refresh em vez de um redirecionamento.
    response = HTMLResponse(_page('A abrir o painel…', 'Sessão iniciada pela aplicação Vigil.', refresh=True))
    response.headers.append('set-cookie', issued.headers['set-cookie'])
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


VIGIL_SESSION_TTL = 72 * 3600


def _remember_vigil_session(set_cookie, device, link, host):
    """Marca a sessão aberta por um link do Vigil: essa sessão usa o painel, mas não emparelha novos dispositivos."""
    found = re.search(r'xdc_session=([^;]+)', set_cookie or '')
    if not found:
        return
    now = time.time()
    with _lock:
        marked = {k: v for k, v in (store.setting('vigil:sessions', {}) or {}).items()
                  if (v.get('expires', 0) if isinstance(v, dict) else v) > now}
        marked[hashlib.sha256(found[1].encode()).hexdigest()] = {
            'expires': now + VIGIL_SESSION_TTL, 'device': device['id'], 'role': device['role'], 'epoch': link['lease_epoch'],
            'window': link['window_expires'], 'host': host}
        store.set_setting('vigil:sessions', marked)


def _vigil_session(request):
    token = request.cookies.get('xdc_session', '')
    if not token:
        return None
    marked = store.setting('vigil:sessions', {}) or {}
    return marked.get(hashlib.sha256(token.encode()).hexdigest())


def _session_from_vigil(request):
    return _vigil_session(request) is not None


def session_allowed(request):
    from . import privatenet
    session = _vigil_session(request)
    if not isinstance(session, dict) or session['expires'] <= time.time():
        return False
    active = tunnel_state()
    if not active or active['expires'] != session['window'] or not request_uses_tunnel(request):
        return False
    if active.get('host') != session.get('host'):
        return False
    cookie = hashlib.sha256(request.cookies.get('xdc_session', '').encode()).hexdigest()
    with _lock:
        lease = _private_leases.get(session['device'])
        if not lease or lease[0] != session['epoch'] or lease[1] <= time.monotonic():
            return False
        rows = store.query('SELECT last_ip FROM vigil_devices, sessions WHERE vigil_devices.id=? AND revoked IS NULL '
                           'AND sessions.user_id=vigil_devices.user_id AND sessions.token=? AND sessions.expires>?',
                           (session['device'], cookie, time.time()))
    if not rows:
        return False
    if privatenet.device_peer_allowed(rows[0]['last_ip']):
        return True
    with _lock:
        if _private_leases.get(session['device']) == lease:
            _private_leases.pop(session['device'], None)
    return False


def deny_tunnel_access(request, *, status=403):
    from fastapi.responses import JSONResponse
    headers = {'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer',
               'X-Frame-Options': 'DENY', 'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'"}
    path = request.url.path
    if path == '/' or path.startswith('/api/vigil/open/'):
        try:
            ip = _ip(request)
            _throttle('tunnel-denied:' + ip, limit=1, window=300)
            proxied = request.client and _core().is_loopback(request.client.host)
            country = request.headers.get('cf-ipcountry', '') if proxied else ''
            city = ' '.join(request.headers.get('cf-ipcity', '').split())[:64] if proxied else ''
            region = ', '.join(filter(None, (city, country if re.fullmatch(r'[A-Z]{2}', country) else ''))) or '—'
            agent = ' '.join(request.headers.get('user-agent', '').split())[:180]
            store.audit('vigil.tunnel.denied', f'{ip} · {region} · {agent}', actor='vigil')
        except HTTPException:
            pass
    if path.startswith('/api/') and not path.startswith('/api/vigil/open/'):
        return JSONResponse({'detail': 'Acesso negado.', 'vigil_access_denied': True}, status_code=status, headers=headers)
    return HTMLResponse(_denied_page(), status_code=status, headers=headers)


def _denied_page():
    return """<!doctype html><html lang="pt-PT"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Acesso negado · Vigil</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100svh;display:grid;place-items:center;padding:24px;
background:radial-gradient(ellipse at 75% 15%,#412a33,transparent 58%),radial-gradient(ellipse at 12% 89%,#20263d,transparent 55%),#100e16;
color:#fff7fa;font:16px/1.6 system-ui,sans-serif}
main{width:min(100%,520px);padding:clamp(28px,7vw,56px);border:1px solid #fff3;border-radius:32px;
background:linear-gradient(145deg,#fff1,#ffffff06);box-shadow:0 28px 90px #0008;backdrop-filter:blur(24px)}
span{display:inline-block;color:#ffc6d1;background:#ef759522;border:1px solid #ef759555;border-radius:999px;
padding:5px 13px;font-size:.8rem;font-weight:650}h1{font-size:clamp(2rem,7vw,3.8rem);line-height:1;letter-spacing:-.055em;margin:28px 0 16px}
p{color:#e4ccd7;margin:0}
</style><main><span>Vigil · 403</span><h1>Acesso negado</h1><p>O acesso a este endereço está restrito.</p></main></html>"""


def is_tunnel_address(request):
    host = request.headers.get('host', '').lower().split(':')[0]
    bound = store.setting('vigil:tunnel:bound')
    return bool(host and (host == bound or tunnel_host_allowed(host)))


def _page(title, text, refresh=False):
    meta = '<meta http-equiv="refresh" content="0;url=/">' if refresh else ''
    return (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{meta}<title>XDC Keel</title>'
            f'<body style="font-family:system-ui;background:#0b0c0f;color:#f2f4f0;display:grid;place-items:center;min-height:100vh;margin:0">'
            f'<main style="max-width:480px;padding:24px;text-align:center"><h1 style="font-size:20px">{title}</h1>'
            f'<p style="color:#9aa0aa;line-height:1.6">{text}</p></main>')


# ---------------------------------------------------------------- túnel temporário de acesso ao painel
def _tunnel_invocation():
    system.run(['systemctl', 'is-active', '--quiet', TUNNEL_UNIT], timeout=3)
    return system.run(['systemctl', 'show', '-p', 'InvocationID', '--value', TUNNEL_UNIT], timeout=3).strip()


def tunnel_state(*, check_running=False):
    saved = store.setting('vigil:tunnel') or {}
    if not saved or saved.get('expires', 0) < time.time():
        return None
    if check_running and saved.get('invocation'):
        try:
            if _tunnel_invocation() != saved['invocation']:
                return None
        except RuntimeError:
            return None
    return saved


_tunnel_cache = {'at': 0.0, 'value': None}
_tunnel_running = {'at': 0.0, 'invocation': None, 'active': False}


def tunnel_host_allowed(host):
    """True se `host` é o endereço do túnel Vigil ainda dentro do prazo (o painel aceita-o mesmo em modo «só túnel SSH»).
    Corre em todos os pedidos: a leitura da base de dados fica em cache 2 s (o prazo confere-se sempre)."""
    if not host:
        return False
    if time.time() - _tunnel_cache['at'] > 2:
        try:
            _tunnel_cache['value'] = store.setting('vigil:tunnel') or None
        except Exception:
            _tunnel_cache['value'] = None
        _tunnel_cache['at'] = time.time()
    saved = _tunnel_cache['value']
    saved = saved if saved and saved.get('expires', 0) >= time.time() else None
    if not saved or saved.get('host') != host.lower().split(':')[0]:
        return False
    expected = saved.get('invocation')
    if not expected:
        return True
    now = time.monotonic()
    if _tunnel_running['invocation'] != expected or now - _tunnel_running['at'] > 2:
        try:
            active = _tunnel_invocation() == expected
        except RuntimeError:
            active = False
        _tunnel_running.update(at=now, invocation=expected, active=active)
    return _tunnel_running['active']


def request_uses_tunnel(request):
    """O cloudflared entrega o pedido à porta local do painel."""
    try:
        local = request.client and ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        return False
    return bool(local and tunnel_host_allowed(request.headers.get('host', '')))


def tunnel_configuration():
    from . import privatenet, zones
    available = [z['name'] for z in zones.zones_all() if z['mode'] == 'cloudflare' and z.get('zone_id')]
    saved = store.setting('vigil:tunnel:config') or {}
    origin = os.environ.get('XDC_ORIGIN', '').split(',')[0].strip().lower()
    primary = next((name for name in available if origin == f'https://{name}' or origin == f'https://www.{name}'), None)
    zone = saved.get('zone') or primary or next(iter(available), '')
    return {'zones': available, 'zone': zone, 'host': saved.get('host') or (f'vigil.{zone}' if zone else ''),
            'port': privatenet.port(), 'error': store.setting('vigil:tunnel:error'),
            'pin_digits': store.setting('vigil:pin-digits', 0)}


class PinPolicyIn(BaseModel):
    digits: int


@router.put('/tunnel/pin-policy')
def set_pin_policy(data: PinPolicyIn, request: Request):
    user = _admin(request)
    if data.digits not in (0, 4, 6):
        raise HTTPException(400, 'Escolhe 4 ou 6 dígitos, ou deixa o código opcional.')
    store.set_setting('vigil:pin-digits', data.digits)
    store.audit('vigil.pin.policy', str(data.digits), actor=user['username'])
    return {'digits': data.digits}


class TunnelConfigIn(BaseModel):
    zone: str = Field(max_length=253)
    host: str = Field('', max_length=253)


@router.put('/tunnel/config')
def set_tunnel_configuration(data: TunnelConfigIn, request: Request):
    from . import zones
    user = _admin(request)
    zone = data.zone.strip().lower()
    host = data.host.strip().lower().rstrip('.') or f'vigil.{zone}'
    if not zones.LABEL.fullmatch(host) or not (host == zone or host.endswith('.' + zone)):
        raise HTTPException(400, 'Escolhe um domínio Cloudflare ligado a este Keel e um endereço dentro desse domínio.')
    with _tunnel_request_lock:
        config = tunnel_configuration()
        if zone not in config['zones']:
            raise HTTPException(400, 'Escolhe um domínio Cloudflare ligado a este Keel.')
        if (zone, host) != (config['zone'], config['host']) and (
                tunnel_state() or time.time() - (store.setting('vigil:tunnel:starting') or 0) < TUNNEL_START_TTL):
            raise HTTPException(409, 'Fecha o túnel antes de mudar o endereço.')
        store.set_setting('vigil:tunnel:config', {'zone': zone, 'host': host})
        store.execute('DELETE FROM settings WHERE key=?', ('vigil:tunnel:error',))
    store.audit('vigil.tunnel.config', host, actor=user['username'])
    return tunnel_configuration()


def provision_tunnel(config, log):
    """Provisiona um túnel exclusivo da Vigil, sem alterar os túneis dos projetos."""
    from . import tunnel
    zone = tunnel._cloudflare_zone(config['zone'])
    token = tunnel._token(config['zone'])
    host = config['host']
    if store.query('SELECT 1 FROM domains WHERE name=?', (host,)) or any(
            site.get('domain') == host for site in store.sites()):
        raise ValueError(f'{host} já pertence a um projeto deste Keel. Escolhe outro endereço.')
    records_path = f"/zones/{zone['zone_id']}/dns_records"
    records = tunnel.call('GET', records_path, token, params={'name': host})
    account = tunnel.account_of(zone, token)
    base = f'/accounts/{account}/cfd_tunnel'
    name = 'xdc-vigil-' + server_id()[3:]
    found = tunnel.call('GET', base, token, params={'name': name, 'is_deleted': 'false'})
    existing = found[0]['id'] if found else None
    target = f'{existing}.cfargotunnel.com'
    routing = [r for r in records if r['type'] in {'A', 'AAAA', 'CNAME'}]
    if routing and (not existing or any(r['type'] != 'CNAME' or r['content'].rstrip('.') != target or not r.get('proxied') for r in routing)):
        raise ValueError(f'{host} já tem um registo DNS. Escolhe outro endereço ou liberta este endereço na Cloudflare.')
    tunnel_id = existing or tunnel.call('POST', base, token, json={'name': name, 'config_src': 'cloudflare'})['id']
    endpoint = f'{base}/{tunnel_id}'
    origin = f"http://127.0.0.1:{config['port']}"
    tunnel.call('PUT', f'{endpoint}/configurations', token, json={'config': {'ingress': [
        {'hostname': host, 'service': origin}, {'service': 'http_status:404'}]}})
    if not routing:
        tunnel.call('POST', records_path, token, json={
            'type': 'CNAME', 'name': host, 'content': f'{tunnel_id}.cfargotunnel.com', 'proxied': True})
    log(f'{host} → {origin}')
    return tunnel.call('GET', f'{endpoint}/token', token)


@router.get('/v1/tunnel')
async def tunnel_get(request: Request):
    await _verify(request)
    saved = tunnel_state(check_running=True)
    starting = store.setting('vigil:tunnel:starting') or 0
    if saved:
        return {'state': 'open', 'url': saved['url'], 'expires': saved['expires']}
    return {'state': 'starting' if time.time() - starting < TUNNEL_START_TTL else 'closed'}


@router.post('/v1/tunnel')
async def tunnel_open(request: Request):
    device, body = await _verify(request)
    _role(device, 'admin')
    minutes = _json(body).get('minutes', 15)
    if not isinstance(minutes, int) or not 5 <= minutes <= 120:
        raise HTTPException(400, 'A duração do túnel tem de ser entre 5 e 120 minutos.')
    system.require_linux()
    from . import tunnel
    starting_key = 'vigil:tunnel:starting'

    def start(log):
        if store.setting(starting_key) != attempt or time.time() - attempt >= TUNNEL_START_TTL:
            return
        command = tunnel.install_binary(log)
        if store.setting(starting_key) != attempt or time.time() - attempt >= TUNNEL_START_TTL:
            return
        token = provision_tunnel(config, log)
        if not tunnel.TOKEN.fullmatch(token or ''):
            raise RuntimeError('A Cloudflare não devolveu um token válido para o túnel.')
        unit = TUNNEL_UNIT
        with _tunnel_request_lock:
            if store.setting(starting_key) != attempt or time.time() - attempt >= TUNNEL_START_TTL:
                return
            env = TUNNEL_ENV
            store.set_setting('vigil:tunnel:bound', config['host'])
            with os.fdopen(os.open(env, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as stream:
                stream.write(f'TUNNEL_TOKEN={token}\n')
            (tunnel.UNIT_DIR / f'{unit}.service').write_text(tunnel._unit(
                'XDC Keel: conector de acesso Vigil',
                f'{command} tunnel --no-autoupdate run',
                f'EnvironmentFile={env.as_posix()}\n'), encoding='utf-8')
            system.run(['systemctl', 'daemon-reload'])
            system.run(['systemctl', 'enable', unit])
            system.run(['systemctl', 'restart', unit])
            expires = time.time() + minutes * 60
            invocation = _tunnel_invocation()
            if not re.fullmatch(r'[0-9a-f]{32}', invocation) or invocation == '0' * 32:
                raise RuntimeError('Não foi possível identificar o arranque do túnel.')
        while time.time() - attempt < TUNNEL_START_TTL:
            time.sleep(2)
            journal = system.run(
                ['journalctl', f'_SYSTEMD_INVOCATION_ID={invocation}', '--no-pager', '-o', 'cat'], timeout=3, check=False)
            with _tunnel_request_lock:
                if store.setting(starting_key) != attempt:
                    return
                if 'Registered tunnel connection' in journal:
                    url = 'https://' + config['host']
                    store.set_setting('vigil:tunnel', {'url': url, 'host': config['host'], 'expires': expires,
                                                       'device': device['id'], 'invocation': invocation})
                    _tunnel_cache['at'] = 0.0
                    log(f'Túnel Vigil aberto por {minutes} min: {url}')
                    return
        raise RuntimeError('O servidor não conseguiu ligar o túnel à Cloudflare a tempo.')

    def perform(log):
        try:
            start(log)
        except Exception as exc:
            with _tunnel_request_lock:
                if store.setting(starting_key) == attempt:
                    store.set_setting('vigil:tunnel:error', str(exc)[:500])
            raise
        finally:
            with _tunnel_request_lock:
                if store.setting(starting_key) == attempt:
                    store.execute('DELETE FROM settings WHERE key=?', (starting_key,))
                    if not tunnel_state() and (tunnel.UNIT_DIR / f'{TUNNEL_UNIT}.service').exists():
                        tunnel.stop_service(TUNNEL_UNIT)

    with _tunnel_request_lock:
        saved = tunnel_state(check_running=True)
        if saved:
            return {'state': 'open', 'url': saved['url'], 'expires': saved['expires']}
        if store.setting(starting_key) and (existing := _core().running_job('vigil.tunnel')):
            return {'state': 'starting', 'job': existing}
        config = tunnel_configuration()
        if config['zone'] not in config['zones'] or not config['host']:
            raise HTTPException(409, 'Configura um domínio Cloudflare em Definições → Aplicação Vigil no Keel.')
        tunnel._token(config['zone'])
        store.execute('DELETE FROM settings WHERE key=?', ('vigil:tunnel:error',))
        attempt = time.time()
        store.set_setting(starting_key, attempt)
        try:
            job = _core().enqueue('vigil.tunnel', perform, unique=False)
        except Exception:
            store.execute('DELETE FROM settings WHERE key=?', (starting_key,))
            raise
        store.audit('vigil.tunnel.open', f"{device['name']} · {minutes} min")
        return {'state': 'starting', 'job': job.get('job_id')}


def close_tunnel():
    with _tunnel_request_lock:
        store.execute('DELETE FROM settings WHERE key IN (?,?)', ('vigil:tunnel', 'vigil:tunnel:starting'))
        _tunnel_cache['at'] = 0.0
        if system.LINUX and not store.setting('vigil:tunnel:bound'):
            from . import tunnel
            if (tunnel.UNIT_DIR / f'{TUNNEL_UNIT}.service').exists():
                tunnel.stop_service(TUNNEL_UNIT)


@router.delete('/v1/tunnel')
async def tunnel_close(request: Request):
    device, _ = await _verify(request)
    _role(device, 'admin')
    close_tunnel()
    store.audit('vigil.tunnel.closed', device['name'])
    return {'state': 'closed'}


# ---------------------------------------------------------------- delegação: o telemóvel autoriza o computador
@router.post('/v1/devices')
async def delegate(request: Request):
    device, body = await _verify(request)
    _role(device, 'admin')
    if device['platform'] not in PHONES or device['parent']:
        raise HTTPException(403, 'Só um telemóvel emparelhado por código QR pode autorizar um computador.')
    data = _json(body)
    name = re.sub(r'[\x00-\x1f<>]', '', str(data.get('name') or '')).strip()[:60]
    platform = str(data.get('platform') or '')
    if not name or platform not in DESKTOPS:
        raise HTTPException(400, 'Indica o nome e a plataforma do computador (macos, windows ou linux).')
    try:
        key = b64d(str(data.get('device_key') or ''), 32)
        Ed25519PublicKey.from_public_bytes(key)
    except ValueError:
        raise HTTPException(400, 'Chave do computador inválida.')
    if store.query('SELECT id FROM vigil_devices WHERE public_key=? AND revoked IS NULL', (b64e(key),)):
        raise HTTPException(409, 'Este computador já está autorizado.')
    if len(store.query('SELECT id FROM vigil_devices WHERE parent=? AND revoked IS NULL', (device['id'],))) >= 5:
        raise HTTPException(409, 'Este telemóvel já autorizou 5 computadores. Revoga um antes de juntar outro.')
    new_id = 'vd_' + secrets.token_hex(10)
    role = 'operator' if data.get('role') == 'operator' else device['role']
    store.execute('INSERT INTO vigil_devices(id,public_key,name,platform,role,user_id,parent,url,created,last_ip) VALUES (?,?,?,?,?,?,?,?,?,?)',
                  (new_id, b64e(key), name, platform, role, device['user_id'], device['id'], device['url'], time.time(), _ip(request)))
    store.audit('vigil.delegated', f"{name} ({platform}) por {device['name']}")
    identity_key = identity()
    grant = delegation_digest(key, new_id, server_id(), device['url'])
    return {'device': new_id, 'role': role, 'server': {'id': server_id(), 'name': server_name(), 'url': device['url']},
            'keel_key': b64e(identity_public(identity_key)), 'keel_sig': b64e(identity_key.sign(grant))}


@router.delete('/v1/devices/self')
async def unpair_self(request: Request):
    device, _ = await _verify(request)
    revoke(device['id'], actor=device['name'])
    return {'ok': True}


# ---------------------------------------------------------------- gestão no painel (Definições → Vigil)
def revoke(device_id, actor='admin'):
    now = time.time()
    ids = [device_id] + [r['id'] for r in store.query('SELECT id FROM vigil_devices WHERE parent=? AND revoked IS NULL', (device_id,))]
    for i in ids:
        store.execute('UPDATE vigil_devices SET revoked=? WHERE id=? AND revoked IS NULL', (now, i))
    store.execute('DELETE FROM vigil_links WHERE device_id IN (%s)' % ','.join('?' * len(ids)), ids)
    store.audit('vigil.revoked', ', '.join(ids), actor=actor)
    return ids


@router.get('/devices')
def devices(request: Request):
    from . import tunnel

    ready()
    _admin(request)
    rows = store.query('SELECT id,name,platform,role,parent,created,last_seen,last_ip FROM vigil_devices WHERE revoked IS NULL ORDER BY created')
    keel = identity_public()
    active = tunnel_state(check_running=True)
    published_host = store.setting('vigil:tunnel:bound')
    denied = store.query("SELECT time,detail FROM audit WHERE action='vigil.tunnel.denied' ORDER BY id DESC LIMIT 1")
    return {'devices': rows, 'fingerprint': fingerprint(keel), 'server': {'id': server_id(), 'name': server_name()}, 'tunnel': tunnel_state(),
            'hardware': {'detected': machine.detect(), 'chosen': machine.chosen_kind(), 'kinds': [[k, machine.LABELS[k]] for k in machine.KINDS]},
            'two_factor': bool(accounts.current_user(request).get('totp_enabled')),
            'network': _network_brief(), 'tunnel_config': tunnel_configuration(),
            'diagnostics': {'published_host': published_host, 'window_open': bool(active),
                            'connector_running': bool(active) or bool(published_host and tunnel._active(TUNNEL_UNIT)),
                            'last_contact': max((row['last_seen'] or 0 for row in rows), default=0),
                            'last_denied': denied[0] if denied else None}}


def _network_brief():
    from . import privatenet
    try:
        return privatenet.overview()
    except Exception as exc:   # o estado da rede nunca pode impedir a página de abrir
        return {'provider': privatenet.provider(), 'url': None, 'error': str(exc)[:200], 'providers': [], 'tailscale': {}}


# ---------------------------------------------------------------- descarregar a aplicação (antes do código QR)
APP_REPOSITORY = 'X-Delta-Core/xdc-vigil.server'
APP_DOWNLOADS = {   # nomes estáveis das versões publicadas (xdc-vigil.server/.github/workflows/release.yml)
    'android': 'vigil-android.apk',
    'windows': 'Vigil-Setup-x64.exe',
    'macos': 'Vigil-macOS.dmg',
}
APP_CACHE = 1800
_app_cache = {'at': 0.0, 'value': None}


def app_release(refresh=False):
    """Última versão publicada da Vigil no GitHub (guardada 30 min). Sem versão publicada, diz isso em vez de dar links partidos."""
    if not refresh and _app_cache['value'] and time.time() - _app_cache['at'] < APP_CACHE:
        return _app_cache['value']
    value = {'available': False, 'version': None, 'published': None, 'page': f'https://github.com/{APP_REPOSITORY}/releases',
             'repository': f'https://github.com/{APP_REPOSITORY}', 'assets': {}, 'error': None}
    try:
        from . import gitops
        r = gitops.gh(f'/repos/{APP_REPOSITORY}/releases/latest', timeout=8)
        if r.status_code == 200:
            release = r.json()
            value.update(version=str(release.get('tag_name') or '').lstrip('v') or None,
                         published=release.get('published_at'))
        else:
            release = None
        if r.status_code not in (200, 404):
            value['error'] = f'O GitHub respondeu {r.status_code}.'

        def add_assets(item):
            tag = item.get('tag_name')
            if not isinstance(tag, str) or not tag or item.get('draft'):
                return
            names = {a.get('name'): a for a in item.get('assets') or [] if a.get('state', 'uploaded') == 'uploaded'}
            for platform, name in APP_DOWNLOADS.items():
                if platform not in value['assets'] and name in names:
                    url = f"https://github.com/{APP_REPOSITORY}/releases/download/{quote(tag, safe='')}/{name}"
                    value['assets'][platform] = {'name': name, 'url': url, 'size': names[name].get('size'),
                                                 'version': tag.removeprefix('v')}

        if release:
            add_assets(release)
        if len(value['assets']) < len(APP_DOWNLOADS):
            recent = gitops.gh(f'/repos/{APP_REPOSITORY}/releases', params={'per_page': 20}, timeout=8)
            if recent.status_code == 200:
                for item in recent.json():
                    add_assets(item)
                    if len(value['assets']) == len(APP_DOWNLOADS):
                        break
    except Exception as exc:   # sem internet ou GitHub em baixo: o painel continua, só sem links
        value['error'] = str(exc)[:200]
    # sem versão (ou sem resposta) volta a perguntar ao fim de 1 minuto: a primeira versão aparece logo depois de publicada
    value['available'] = bool(value['assets'])
    _app_cache.update(at=time.time() if len(value['assets']) == len(APP_DOWNLOADS) else time.time() - APP_CACHE + 60, value=value)
    return value


@router.get('/app')
def app_downloads(request: Request, refresh: bool = False):
    _admin(request)
    value = dict(app_release(refresh))
    value['links'] = {p: asset['url'] for p, asset in value['assets'].items()}
    android = value['links'].get('android')
    value['android_qr'] = qr.data_uri(android, scale=5) if android else None
    return value


class HardwareIn(BaseModel):
    kind: str = Field('', max_length=20)


@router.post('/hardware')
def hardware_choose(data: HardwareIn, request: Request):
    """O administrador corrige o tipo de máquina que o Vigil mostra («» volta à deteção automática)."""
    user = _admin(request)
    if data.kind and data.kind not in machine.KINDS:
        raise HTTPException(400, 'Tipo de máquina desconhecido.')
    store.set_setting('vigil:hardware', {'kind': data.kind} if data.kind else {})
    store.audit('vigil.hardware', data.kind or 'automático', actor=user['username'])
    return {'chosen': machine.chosen_kind(), 'hardware': machine.hardware()}


@router.delete('/devices/{device_id}')
def device_revoke(device_id: str, request: Request):
    ready()
    user = _admin(request)
    if not store.query('SELECT id FROM vigil_devices WHERE id=? AND revoked IS NULL', (device_id,)):
        raise HTTPException(404, 'Dispositivo não encontrado.')
    return {'revoked': revoke(device_id, actor=user['username'])}


@router.delete('/tunnel')
def tunnel_close_admin(request: Request):
    ready()
    user = _admin(request)
    close_tunnel()
    store.audit('vigil.tunnel.closed', 'painel', actor=user['username'])
    return {'state': 'closed'}
