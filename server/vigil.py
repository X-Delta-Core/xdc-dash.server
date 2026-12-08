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
import os
import re
import secrets
import threading
import time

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
MAX_OPEN_OFFERS = 3
ROLES = ('operator', 'admin')
PHONES = ('android', 'ios')
DESKTOPS = ('macos', 'windows', 'linux')
PLATFORMS = PHONES + DESKTOPS
TUNNEL_UNIT = 'xdc-vigil-tunnel'
# Caminhos sem sessão do painel: têm a sua própria autenticação (token da oferta, assinatura do dispositivo ou link de uso único).
PUBLIC_PATHS = ('/api/vigil/pair/claim', '/api/vigil/pair/status')
PUBLIC_PREFIXES = ('/api/vigil/v1/', '/api/vigil/open/')
B64 = re.compile(r'[A-Za-z0-9_-]+')
_lock = threading.RLock()   # reentrante: recusar um pedido (que regista a tentativa) acontece com o lock já tomado
_attempts = {}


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


_ready = {'done': False}


def ready():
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


# ---------------------------------------------------------------- endereço da aplicação (painel só por túnel SSH)
# Um painel «só por túnel SSH» não tem endereço que o telemóvel alcance. O endereço da aplicação é um subdomínio servido pelo
# Cloudflare Tunnel que o painel já gere (vigil-<servidor>.<domínio>): o Nginx só deixa passar as rotas assinadas da aplicação
# e o painel só as aceita nesse nome. O login, o terminal e o resto continuam fechados.
ADDRESS_NGINX = 'xdc-vigil-address'
ADDRESS_ROUTES = re.compile(r'^/api/vigil/(pair/claim|pair/status|v1/[A-Za-z0-9/_-]*)$')
_address_cache = {'at': 0.0, 'host': None}


def address():
    return store.setting('vigil:address') or None


def address_host():
    if time.time() - _address_cache['at'] > 2:
        a = address() or {}
        _address_cache.update(at=time.time(), host=(a.get('host') or '').lower() or None)
    return _address_cache['host']


def address_allowed(host, path):
    """Pedido que chega pelo endereço da aplicação: só as rotas assinadas (ou com o código de uso único) da Vigil."""
    wanted = address_host()
    return bool(wanted) and (host or '').split(':')[0].lower() == wanted and bool(ADDRESS_ROUTES.match(path))


def address_slug():
    raw = (system.host().get('hostname') or server_name() or 'servidor').lower()
    return (re.sub(r'[^a-z0-9-]+', '-', raw).strip('-') or 'servidor')[:40]


def address_vhost(host):
    port = int(os.environ.get('XDC_PORT', '8095'))
    body = ('    client_max_body_size 64k;\n'
            '    location ~ ^/api/vigil/(pair/claim|pair/status|v1/) {\n'
            f'        proxy_pass http://127.0.0.1:{port};\n'
            '        proxy_set_header Host $host;\n'
            '        proxy_set_header X-Forwarded-For $remote_addr;\n'
            '        proxy_set_header X-Forwarded-Proto $scheme;\n'
            '        proxy_read_timeout 120s;\n'
            '    }\n'
            '    location / { return 404; }\n')
    from . import nginx
    return nginx.server([host], body, 'vigil-address')


def tunnel_zones():
    try:
        from . import zones
        return [z['name'] for z in zones.zones_all() if z.get('tunnel')]
    except Exception:
        return []


def panel_url(request, override=None):
    """Endereço por onde o telemóvel chega ao painel. Nunca 127.0.0.1: esse só existe no túnel SSH de quem está ao computador."""
    if override:
        candidates = [override]            # o administrador indicou o endereço: ou serve esse, ou nenhum
    else:
        a = address()
        candidates = ([o.strip() for o in (os.environ.get('XDC_ORIGIN') or '').split(',') if o.strip()]
                      + ([f"https://{a['host']}"] if a and a.get('host') else []) + [str(request.base_url)])
    for url in candidates:
        url = (url or '').strip().rstrip('/')
        if not re.fullmatch(r'https?://[A-Za-z0-9.\-\[\]:]+(?:/[A-Za-z0-9._~/-]*)?', url):
            continue
        host = url.split('://', 1)[1].split('/', 1)[0].rsplit(':', 1)[0].strip('[]').lower()
        if host in ('127.0.0.1', 'localhost', '::1') or host.startswith('127.'):
            continue
        if url.startswith('http://') and not override:
            continue                       # sem HTTPS só se o administrador o pedir de propósito (rede privada)
        return url
    raise HTTPException(409, 'Este painel ainda não tem um endereço que a aplicação consiga alcançar. Em Definições → Aplicação Vigil, '
                             'cria o endereço da aplicação (usa o Cloudflare Tunnel de um domínio teu).')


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
    try:
        from . import features
        notes = features.notifications()
    except Exception:
        notes = []
    return {'server': {'id': server_id(), 'name': server_name(), 'keel': core.VERSION, 'host': system.host(), 'hardware': machine.hardware()},
            'metrics': metric, 'sites': {'total': len(sites), 'published': sum(1 for s in sites if s.get('deployed_at'))},
            'alerts': {'danger': sum(1 for n in notes if n.get('level') == 'danger'), 'warning': sum(1 for n in notes if n.get('level') == 'warning')},
            'device': {'id': device['id'], 'role': device['role']}, 'tunnel': tunnel_state()}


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


@router.post('/v1/dashboard')
async def dashboard_link(request: Request):
    """Link de uso único (60 s) que abre o painel no navegador com a sessão do administrador que emparelhou o dispositivo."""
    device, _ = await _verify(request)
    tunnel_url = (tunnel_state() or {}).get('url')
    if not tunnel_url and address_host() and (device['url'] or '').lower() == f'https://{address_host()}':
        # o endereço da aplicação não serve o painel no navegador (só as rotas assinadas): é preciso o túnel temporário
        raise HTTPException(409, 'Este painel só abre no navegador pelo túnel. Abre primeiro o túnel temporário na aplicação.')
    token = secrets.token_urlsafe(32)
    store.execute('DELETE FROM vigil_links WHERE expires<?', (time.time() - 3600,))
    store.execute('INSERT INTO vigil_links VALUES (?,?,?,?,NULL)', (hashlib.sha256(token.encode()).hexdigest(), device['id'], device['user_id'], time.time() + LINK_TTL))
    store.audit('vigil.dashboard.link', device['name'])
    base = tunnel_url or device['url'] or ''
    return {'path': f'/api/vigil/open/{token}', 'url': f'{base}/api/vigil/open/{token}' if base else None, 'expires': time.time() + LINK_TTL}


@router.get('/open/{token}')
def open_link(token: str, request: Request):
    ready()
    _throttle('open:' + _ip(request), limit=20)
    if not re.fullmatch(r'[A-Za-z0-9_-]{20,64}', token):
        raise HTTPException(404, 'Link inválido.')
    with _lock:
        rows = store.query('SELECT * FROM vigil_links WHERE token_hash=?', (hashlib.sha256(token.encode()).hexdigest(),))
        if not rows or rows[0]['used'] or rows[0]['expires'] < time.time():
            return HTMLResponse(_page('Link expirado', 'Este link já foi usado ou expirou. Pede um novo na aplicação Vigil.'), status_code=410)
        store.execute('UPDATE vigil_links SET used=? WHERE token_hash=?', (time.time(), rows[0]['token_hash']))
    devices = store.query('SELECT * FROM vigil_devices WHERE id=? AND revoked IS NULL', (rows[0]['device_id'],))
    if not devices:
        return HTMLResponse(_page('Dispositivo revogado', 'Este dispositivo já não tem acesso a este painel.'), status_code=403)
    store.audit('session.login', f"{_ip(request)} (Vigil: {devices[0]['name']})", actor=(store.query('SELECT username FROM users WHERE id=?', (rows[0]['user_id'],)) or [{'username': 'admin'}])[0]['username'])
    issued = _core().session_response(request, rows[0]['user_id'])
    _remember_vigil_session(issued.headers['set-cookie'])
    # A navegação veio de outra aplicação: o cookie SameSite=Strict só segue numa navegação iniciada por esta página,
    # por isso a página abre o painel com um refresh em vez de um redirecionamento.
    response = HTMLResponse(_page('A abrir o painel…', 'Sessão iniciada pela aplicação Vigil.', refresh=True))
    response.headers.append('set-cookie', issued.headers['set-cookie'])
    response.headers['Cache-Control'] = 'no-store'
    return response


VIGIL_SESSION_TTL = 72 * 3600


def _remember_vigil_session(set_cookie):
    """Marca a sessão aberta por um link do Vigil: essa sessão usa o painel, mas não emparelha novos dispositivos."""
    found = re.search(r'xdc_session=([^;]+)', set_cookie or '')
    if not found:
        return
    now = time.time()
    with _lock:
        marked = {k: v for k, v in (store.setting('vigil:sessions', {}) or {}).items() if v > now}
        marked[hashlib.sha256(found[1].encode()).hexdigest()] = now + VIGIL_SESSION_TTL
        store.set_setting('vigil:sessions', marked)


def _session_from_vigil(request):
    token = request.cookies.get('xdc_session', '')
    if not token:
        return False
    marked = store.setting('vigil:sessions', {}) or {}
    return marked.get(hashlib.sha256(token.encode()).hexdigest(), 0) > time.time()


def _page(title, text, refresh=False):
    meta = '<meta http-equiv="refresh" content="0;url=/">' if refresh else ''
    return (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{meta}<title>XDC Keel</title>'
            f'<body style="font-family:system-ui;background:#0b0c0f;color:#f2f4f0;display:grid;place-items:center;min-height:100vh;margin:0">'
            f'<main style="max-width:480px;padding:24px;text-align:center"><h1 style="font-size:20px">{title}</h1>'
            f'<p style="color:#9aa0aa;line-height:1.6">{text}</p></main>')


# ---------------------------------------------------------------- túnel temporário de acesso ao painel
def tunnel_state():
    saved = store.setting('vigil:tunnel') or {}
    if not saved or saved.get('expires', 0) < time.time():
        return None
    return saved


_tunnel_cache = {'at': 0.0, 'value': None}


def tunnel_host_allowed(host):
    """True se `host` é o endereço do túnel Vigil ainda dentro do prazo (o painel aceita-o mesmo em modo «só túnel SSH»).
    Corre em todos os pedidos: a leitura da base de dados fica em cache 2 s (o prazo confere-se sempre)."""
    if not host or not host.endswith('.trycloudflare.com'):
        return False
    if time.time() - _tunnel_cache['at'] > 2:
        try:
            _tunnel_cache['value'] = store.setting('vigil:tunnel') or None
        except Exception:
            _tunnel_cache['value'] = None
        _tunnel_cache['at'] = time.time()
    saved = _tunnel_cache['value']
    saved = saved if saved and saved.get('expires', 0) >= time.time() else None
    return bool(saved and host and saved.get('host') == host.lower().split(':')[0])


@router.get('/v1/tunnel')
async def tunnel_get(request: Request):
    await _verify(request)
    saved = tunnel_state()
    starting = store.setting('vigil:tunnel:starting') or 0
    if saved:
        return {'state': 'open', 'url': saved['url'], 'expires': saved['expires']}
    return {'state': 'starting' if time.time() - starting < 90 else 'closed'}


@router.post('/v1/tunnel')
async def tunnel_open(request: Request):
    device, body = await _verify(request)
    _role(device, 'admin')
    minutes = _json(body).get('minutes', 15)
    if not isinstance(minutes, int) or not 5 <= minutes <= 120:
        raise HTTPException(400, 'A duração do túnel tem de ser entre 5 e 120 minutos.')
    system.require_linux()
    from . import tunnel
    store.set_setting('vigil:tunnel:starting', time.time())

    def perform(log):
        command = tunnel.install_binary(log)
        port = int(os.environ.get('XDC_PORT', '8095'))
        unit = TUNNEL_UNIT
        (tunnel.UNIT_DIR / f'{unit}.service').write_text(tunnel._unit('XDC Keel: túnel temporário pedido pela aplicação Vigil',
                                                                     f'{command} tunnel --no-autoupdate --url http://127.0.0.1:{port}',
                                                                     f'RuntimeMaxSec={minutes * 60}\n'))
        system.run(['systemctl', 'daemon-reload'])
        since = int(time.time()) - 1
        system.run(['systemctl', 'restart', unit])
        for _ in range(30):
            time.sleep(2)
            found = tunnel.QUICK_URL.findall(system.run(['journalctl', '-u', unit, '--since', f'@{since}', '--no-pager', '-o', 'cat'], check=False))
            if found:
                url = found[-1]
                store.set_setting('vigil:tunnel', {'url': url, 'host': url.split('://', 1)[1].lower(), 'expires': time.time() + minutes * 60,
                                                   'device': device['id']})
                _tunnel_cache['at'] = 0.0
                log(f'Túnel Vigil aberto por {minutes} min: {url}')
                return
        tunnel.stop_service(unit)
        raise RuntimeError('A Cloudflare não devolveu um endereço para o túnel.')

    store.audit('vigil.tunnel.open', f"{device['name']} · {minutes} min")
    job = _core().enqueue('vigil.tunnel', perform, unique=True)
    return {'state': 'starting', 'job': job.get('job_id')}


def close_tunnel():
    if system.LINUX:
        from . import tunnel
        if (tunnel.UNIT_DIR / f'{TUNNEL_UNIT}.service').exists():
            tunnel.stop_service(TUNNEL_UNIT)
    store.execute('DELETE FROM settings WHERE key IN (?,?)', ('vigil:tunnel', 'vigil:tunnel:starting'))
    _tunnel_cache['at'] = 0.0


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
    ready()
    _admin(request)
    rows = store.query('SELECT id,name,platform,role,parent,created,last_seen,last_ip FROM vigil_devices WHERE revoked IS NULL ORDER BY created')
    keel = identity_public()
    return {'devices': rows, 'fingerprint': fingerprint(keel), 'server': {'id': server_id(), 'name': server_name()}, 'tunnel': tunnel_state(),
            'hardware': {'detected': machine.detect(), 'chosen': machine.chosen_kind(), 'kinds': [[k, machine.LABELS[k]] for k in machine.KINDS]},
            'two_factor': bool(accounts.current_user(request).get('totp_enabled')),
            'reach': reach(request)}


def reach(request):
    """Por onde a aplicação chega a este painel: o endereço público declarado, o endereço da aplicação ou nenhum (só túnel SSH)."""
    origin = next((o.strip().rstrip('/') for o in (os.environ.get('XDC_ORIGIN') or '').split(',')
                   if o.strip().startswith('https://') and '127.0.0.1' not in o and 'localhost' not in o), None)
    a = address()
    try:
        url = panel_url(request)
    except HTTPException:
        url = None
    return {'url': url, 'origin': origin, 'address': a, 'zones': tunnel_zones(), 'slug': address_slug()}


# ---------------------------------------------------------------- descarregar a aplicação (antes do código QR)
APP_REPOSITORY = 'X-Delta-Core/xdc-vigil.server'
APP_DOWNLOADS = {   # nomes estáveis das versões publicadas (xdc-vigil.server/.github/workflows/release.yml)
    'android': 'vigil-android.apk',
    'windows': 'Vigil-Setup-x64.exe',
    'macos': 'Vigil-macOS.dmg',
}
APP_CACHE = 1800
_app_cache = {'at': 0.0, 'value': None}


def latest_url(name):
    return f'https://github.com/{APP_REPOSITORY}/releases/latest/download/{name}'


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
            names = {a.get('name'): a for a in release.get('assets') or []}
            for platform, name in APP_DOWNLOADS.items():
                if name in names:
                    value['assets'][platform] = {'name': name, 'url': latest_url(name), 'size': names[name].get('size')}
            value.update(available=bool(value['assets']), version=str(release.get('tag_name') or '').lstrip('v') or None,
                         published=release.get('published_at'), page=release.get('html_url') or value['page'])
        elif r.status_code != 404:
            value['error'] = f'O GitHub respondeu {r.status_code}.'
    except Exception as exc:   # sem internet ou GitHub em baixo: o painel continua, só sem links
        value['error'] = str(exc)[:200]
    _app_cache.update(at=time.time(), value=value)
    return value


@router.get('/app')
def app_downloads(request: Request, refresh: bool = False):
    _admin(request)
    value = dict(app_release(refresh))
    android = value['assets'].get('android')
    # O telemóvel lê este código com a câmara e descarrega o APK diretamente do GitHub (nunca passa pelo painel).
    value['android_qr'] = qr.data_uri(android['url'], scale=5) if android else None
    return value


class AddressIn(BaseModel):
    zone: str = Field(..., min_length=3, max_length=200)


@router.post('/address')
def address_create(data: AddressIn, request: Request):
    """Cria o endereço da aplicação num domínio com Cloudflare Tunnel: vigil-<servidor>.<domínio>, só com as rotas da Vigil."""
    user = _admin(request)
    zone = data.zone.strip().lower()
    if zone not in tunnel_zones():
        raise HTTPException(400, 'Esse domínio não usa o Cloudflare Tunnel deste painel. Ativa o túnel em Domínios primeiro.')
    host = f'vigil-{address_slug()}.{zone}'
    from . import tunnel
    if not tunnel.covers(host):
        raise HTTPException(400, f'O túnel de {zone} não cobre {host}.')
    try:
        from . import nginx
        nginx.write(ADDRESS_NGINX, address_vhost(host))
    except Exception as exc:
        raise HTTPException(502, f'Não foi possível configurar o Nginx: {str(exc)[:300]}')
    store.set_setting('vigil:address', {'host': host, 'zone': zone, 'created': time.time()})
    _address_cache['at'] = 0.0
    store.audit('vigil.address', host, actor=user['username'])
    return {'address': address(), 'url': f'https://{host}'}


@router.delete('/address')
def address_remove(request: Request):
    user = _admin(request)
    current = address()
    if not current:
        return {'address': None}
    try:
        from . import nginx
        nginx.remove(ADDRESS_NGINX)
    except Exception as exc:
        raise HTTPException(502, f'Não foi possível retirar a configuração do Nginx: {str(exc)[:300]}')
    store.execute("DELETE FROM settings WHERE key='vigil:address'")
    _address_cache['at'] = 0.0
    store.audit('vigil.address.removed', current.get('host') or '', actor=user['username'])
    return {'address': None}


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
