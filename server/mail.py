# XDC Keel - (c) 2026 X Delta Core - XDC-SIG:ad7307888991ccaf - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server
"""E-mail automático (4/4): as rotas. Duas famílias:

* `/api/mail/v1/…`, a API pública para os sites e servidores. Autentica com `Authorization: Bearer xdcm_…` (chave criada no painel,
  guardada só com hash), não usa cookie nem CSRF e responde sempre `{"error": {"code", "message"}}` com códigos estáveis.
  Só aceita pedidos de fora desta máquina se «Aceitar pedidos de outros servidores» estiver ligado (e a chave pode limitar os IPs).
* `/api/mail/…` (sem /v1), o painel: só para administradores (accounts.ADMIN_ONLY), com sessão e CSRF como o resto.
Ver docs/mail.md."""
import asyncio
import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import cfmanage, mailcheck, mailcore, mailqueue, store, zones
from .mailcore import MailError

public = APIRouter(prefix='/api/mail/v1')
router = APIRouter(prefix='/api/mail')


# ---------------------------------------------------------------- API pública
def _error(exc):
    body = {'code': exc.code, 'message': exc.message}
    if exc.field:
        body['field'] = exc.field
    body.update(getattr(exc, 'extra', {}) or {})
    headers = {'Retry-After': '60'} if exc.code == 'rate_limited' else {}
    return JSONResponse({'error': body}, status_code=exc.status, headers=headers)


def _client_ip(request):
    from . import app
    return app.client_address(request)


def _authenticate(request):
    from . import app
    ip = _client_ip(request)
    if not app.is_loopback(request.client.host if request.client else '') and not mailqueue.remote_api_allowed():
        raise MailError('remote_disabled', 'A API de e-mail só aceita pedidos desta máquina (ativa «Aceitar pedidos de outros servidores» no painel).', None, 403)
    header = request.headers.get('authorization', '')
    scheme, _, token = header.partition(' ')
    return mailqueue.authenticate(token.strip() if scheme.lower() == 'bearer' else '', ip)


@public.post('/send', status_code=202)
async def api_send(request: Request):
    try:
        key = await asyncio.to_thread(_authenticate, request)
        limit = mailqueue.config()['max_size_kb'] * 1024 + 4096
        if int(request.headers.get('content-length') or 0) > limit:
            raise MailError('message_too_large', f'O pedido excede {limit // 1024} KB.', None, 413)
        raw = await request.body()
        if len(raw) > limit:
            raise MailError('message_too_large', f'O pedido excede {limit // 1024} KB.', None, 413)
        try:
            body = json.loads(raw)
        except ValueError:
            raise MailError('invalid_message', 'O corpo não é JSON válido.', None, 422)
        result = await asyncio.to_thread(mailqueue.submit, key, body)
    except MailError as exc:
        return _error(exc)
    replay = result.pop('replay', False)
    return JSONResponse(result, status_code=202, headers={'Idempotent-Replay': 'true'} if replay else {})


@public.get('/messages/{message_id}')
async def api_message(message_id: str, request: Request):
    try:
        key = await asyncio.to_thread(_authenticate, request)
        return await asyncio.to_thread(mailqueue.message_for_key, message_id[:64], key)
    except MailError as exc:
        return _error(exc)


@public.get('/health')
async def api_health(request: Request):
    try:
        await asyncio.to_thread(_authenticate, request)
        return await asyncio.to_thread(mailqueue.health)
    except MailError as exc:
        return _error(exc)


def _manage(key):
    if not key['manage_suppressions']:
        raise MailError('forbidden', 'Esta chave não pode gerir a lista de supressão.', None, 403)


@public.get('/suppressions')
async def api_suppressions(request: Request, q: str = '', limit: int = 100, offset: int = 0):
    try:
        key = await asyncio.to_thread(_authenticate, request)
        _manage(key)
        rows = await asyncio.to_thread(mailqueue.list_suppressions, q[:100], limit, offset)
        return {'suppressions': [{'address': r['address'], 'reason': r['reason'], 'created_at': mailqueue.iso(r['created'])} for r in rows]}
    except MailError as exc:
        return _error(exc)


@public.post('/suppressions', status_code=201)
async def api_suppress(request: Request):
    try:
        key = await asyncio.to_thread(_authenticate, request)
        _manage(key)
        body = await request.json()
        if not isinstance(body, dict):
            raise MailError('invalid_message', 'O corpo tem de ser um objeto JSON.', None, 422)
        reason = body.get('reason', 'complaint')
        if reason not in ('hard_bounce', 'complaint', 'manual'):
            raise MailError('invalid_message', 'reason: hard_bounce, complaint ou manual.', 'reason', 422)
        address = await asyncio.to_thread(mailqueue.add_suppression, body.get('address'), reason, f"api:{key['name']}"[:80], str(body.get('note') or '')[:200])
        return JSONResponse({'address': address, 'reason': reason}, status_code=201)
    except MailError as exc:
        return _error(exc)
    except ValueError:
        return _error(MailError('invalid_message', 'Corpo inválido.', None, 422))


@public.delete('/suppressions/{address}')
async def api_unsuppress(address: str, request: Request):
    try:
        key = await asyncio.to_thread(_authenticate, request)
        _manage(key)
        removed = await asyncio.to_thread(mailqueue.remove_suppression, address)
        if not removed:
            raise MailError('not_found', 'Esse endereço não está na lista.', None, 404)
        return {'removed': True}
    except MailError as exc:
        return _error(exc)


# ---------------------------------------------------------------- painel
class RelayIn(BaseModel):
    host: str | None = Field(default=None, max_length=253)
    port: int | None = None
    security: str | None = None
    user: str | None = Field(default=None, max_length=255)
    helo: str | None = Field(default=None, max_length=253)
    spf_include: str | None = Field(default=None, max_length=253)
    spf_optional: bool | None = None


class ProviderRecordIn(BaseModel):
    type: str = Field(max_length=8)
    name: str = Field(max_length=253)
    value: str = Field(max_length=1000)


class DirectIn(BaseModel):
    ip: str | None = Field(default=None, max_length=64)
    helo: str | None = Field(default=None, max_length=253)
    require_tls: bool | None = None


class IdentityIn(BaseModel):
    address: str = Field(max_length=254)
    name: str = Field(default='', max_length=80)


class DkimIn(BaseModel):
    selector: str | None = Field(default=None, max_length=31)
    enabled: bool | None = None


class ConfigIn(BaseModel):
    enabled: bool | None = None
    transport: str | None = None
    preset: str | None = Field(default=None, max_length=20)
    provider_records: list[ProviderRecordIn] | None = Field(default=None, max_length=10)
    relay: RelayIn | None = None
    direct: DirectIn | None = None
    smtp_password: str | None = Field(default=None, max_length=512)
    default_from: str | None = Field(default=None, max_length=254)
    identities: list[IdentityIn] | None = None
    envelope_from: str | None = Field(default=None, max_length=254)
    dkim: DkimIn | None = None
    retention_days: int | None = None
    log_days: int | None = None
    max_size_kb: int | None = None
    rate_global_per_min: int | None = None
    daily_limit: int | None = None
    max_attempts: int | None = None
    api_remote: bool | None = None
    transactional_override: bool | None = None


def _drop_none(value):
    if isinstance(value, dict):
        return {k: _drop_none(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_drop_none(v) for v in value]
    return value


@router.get('/overview')
def overview():
    cfg = mailqueue.public_config()
    counts = mailqueue.counts()
    recent = mailqueue.list_messages(status='failed', limit=5)['messages'] + mailqueue.list_messages(status='bounced', limit=5)['messages']
    return {'config': {k: cfg[k] for k in ('enabled', 'transport', 'configured', 'domain', 'default_from', 'smtp_password_set', 'api_remote', 'retention_days', 'log_days')}
            | {'relay_host': cfg['relay']['host'], 'dkim_present': cfg['dkim_info']['present'], 'dkim_enabled': cfg['dkim']['enabled']},
            'counts': counts, 'keys': len([k for k in mailqueue.list_keys() if not k['revoked']]), 'recent_failures': sorted(recent, key=lambda m: -m['created'])[:5]}


@router.get('/presets')
def presets():
    """Serviços de reencaminhamento conhecidos para as Definições e o assistente (docs/mail.md)."""
    return {'presets': mailqueue.PRESETS}


@router.get('/config')
def config_get():
    return mailqueue.public_config()


@router.put('/config')
def config_put(data: ConfigIn):
    return mailqueue.save_config(_drop_none(data.model_dump(exclude_unset=True)))


class DkimGen(BaseModel):
    selector: str | None = Field(default=None, max_length=31)


@router.post('/dkim/generate')
def dkim_generate(data: DkimGen):
    return mailqueue.dkim_generate(data.selector)


class KeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    from_addresses: list[str] = Field(default_factory=list, max_length=20)
    rate_per_min: int = 30
    ips: list[str] = Field(default_factory=list, max_length=50)
    manage_suppressions: bool = False


class KeyPatch(BaseModel):
    name: str | None = Field(default=None, max_length=60)
    from_addresses: list[str] | None = Field(default=None, max_length=20)
    rate_per_min: int | None = None
    ips: list[str] | None = Field(default=None, max_length=50)
    manage_suppressions: bool | None = None


@router.get('/keys')
def keys_list():
    return {'keys': mailqueue.list_keys(), 'identities': mailqueue.config()['identities']}


@router.post('/keys')
def key_create(data: KeyIn):
    key, secret = mailqueue.create_key(data.name, data.from_addresses, data.rate_per_min, data.ips, data.manage_suppressions)
    return {'key': key, 'secret': secret}


@router.patch('/keys/{key_id}')
def key_update(key_id: str, data: KeyPatch):
    return mailqueue.update_key(key_id[:40], data.model_dump(exclude_none=True))


@router.post('/keys/{key_id}/revoke')
def key_revoke(key_id: str):
    mailqueue.revoke_key(key_id[:40])
    return {'ok': True}


@router.delete('/keys/{key_id}')
def key_delete(key_id: str):
    mailqueue.delete_key(key_id[:40])
    return {'ok': True}


@router.get('/messages')
def messages(q: str = '', status: str = '', category: str = '', key: str = '', limit: int = 100, offset: int = 0):
    return mailqueue.list_messages(q[:100], status[:20], category[:20], key[:40], limit, offset)


@router.post('/messages/{message_id}/retry')
def message_retry(message_id: str):
    mailqueue.retry(message_id[:40])
    return {'ok': True}


@router.post('/messages/{message_id}/cancel')
def message_cancel(message_id: str):
    mailqueue.cancel(message_id[:40])
    return {'ok': True}


class SuppressIn(BaseModel):
    address: str = Field(max_length=254)
    reason: str = 'manual'
    note: str = Field(default='', max_length=200)


@router.get('/suppressions')
def suppressions(q: str = '', limit: int = 200, offset: int = 0):
    return {'suppressions': mailqueue.list_suppressions(q[:100], limit, offset), 'policy_override': mailqueue.config()['transactional_override']}


@router.post('/suppressions')
def suppression_add(data: SuppressIn):
    address = mailqueue.add_suppression(data.address, data.reason, 'panel', data.note)
    store.audit('mail.suppression.added', mailcore.mask(address))
    return {'address': address}


@router.delete('/suppressions')
def suppression_remove(address: str):
    removed = mailqueue.remove_suppression(address)
    if not removed:
        raise HTTPException(404, 'Esse endereço não está na lista.')
    store.audit('mail.suppression.removed', mailcore.mask(address))
    return {'ok': True}


class TestIn(BaseModel):
    to: str = Field(max_length=254)
    from_address: str | None = Field(default=None, max_length=254)


@router.post('/test')
def send_test(data: TestIn):
    result = mailqueue.send_test(data.to, data.from_address)
    store.audit('mail.test', mailcore.mask(data.to))
    return result


# ---------------------------------------------------------------- entregabilidade
def _inputs(domain=None):
    cfg = mailqueue.config()
    info = mailqueue.dkim_info(cfg)
    domain = (domain or mailqueue.sending_domain(cfg)).lower()
    ip = cfg['direct']['ip']
    helo = cfg['direct']['helo'] or cfg['relay']['helo']
    return cfg, info, domain, ip, helo


class CheckIn(BaseModel):
    domain: str | None = Field(default=None, max_length=253)


def _zone_for(domain):
    best = None
    for z in zones.zones_all():
        if domain == z['name'] or domain.endswith('.' + z['name']):
            if best is None or len(z['name']) > len(best['name']):
                best = z
    return best


@router.post('/check')
def check(data: CheckIn):
    cfg, info, domain, ip, helo = _inputs(data.domain)
    if not mailqueue.HOST.fullmatch(domain):
        raise ValueError('Domínio inválido.')
    rua = cfg['default_from']
    result = mailcheck.run_checks(domain, info['selector'], info['public'], cfg['transport'], cfg['relay']['spf_include'], ip, helo, rua, cfg, mailqueue.counts())
    zone = _zone_for(domain)
    existing_spf = next((r for r in (mailcheck.resolve(domain, 'TXT') or []) if r.lower().startswith('v=spf1')), None)
    records = mailcheck.desired_records(domain, info['selector'], info['public'], cfg['transport'], cfg['relay']['spf_include'], ip, rua, existing_spf, tls_rpt=True, provider_records=cfg['provider_records'])
    result['records'] = [{k: r[k] for k in ('id', 'type', 'name', 'value')} for r in records]
    result['cloudflare'] = {'available': bool(zone and zone.get('mode') == 'cloudflare' and store.setting('cf:token:' + zone['name'], '')), 'zone': zone['name'] if zone else ''}
    return result


def _clean_txt(value):
    return mailcheck._txt(value or '').strip()


def build_plan(domain, tls_rpt=False):
    cfg, info, domain, ip, _ = _inputs(domain)
    zone = _zone_for(domain)
    if not zone or zone.get('mode') != 'cloudflare' or not store.setting('cf:token:' + zone['name'], ''):
        raise ValueError('Este domínio não está ligado à Cloudflare com um token (Domínios → Zonas DNS). Publica os registos à mão.')
    z, token = cfmanage._zone(zone['name'])
    existing = cfmanage._try('dns', 'GET', f"/zones/{z['zone_id']}/dns_records", token, params={'per_page': 500})
    by_name = {}
    for r in existing:
        if r.get('type') in ('TXT', 'CNAME'):
            by_name.setdefault(r['name'].lower(), []).append(r)
    spf_now = next((_clean_txt(r['content']) for r in by_name.get(domain, []) if r.get('type') == 'TXT' and _clean_txt(r['content']).lower().startswith('v=spf1')), None)
    wanted = mailcheck.desired_records(domain, info['selector'], info['public'], cfg['transport'], cfg['relay']['spf_include'], ip, cfg['default_from'], spf_now, tls_rpt, cfg['provider_records'])
    entries = []
    for record in wanted:
        current = [r for r in by_name.get(record['name'].lower(), []) if r.get('type', 'TXT') == record['type']]
        prefix = {'spf': 'v=spf1', 'dmarc': 'v=dmarc1', 'tls_rpt': 'v=tlsrptv1'}.get(record['id'])
        same = [r for r in current if not prefix or _clean_txt(r['content']).lower().startswith(prefix)]
        entry = {'id': record['id'], 'type': record['type'], 'name': record['name'], 'value': record['value'], 'before': '', 'record_id': '', 'action': 'create', 'note': ''}
        if record['id'] == 'dkim' and not info['public']:
            entry.update(action='skip', note='Gera primeiro a chave DKIM.')
        elif len(same) > 1 and record['id'] == 'spf':
            entry.update(action='skip', note='Há vários registos SPF: junta-os à mão num só.', before=' | '.join(_clean_txt(r['content']) for r in same))
        elif same:
            now = _clean_txt(same[0]['content'])
            entry.update(before=now, record_id=same[0]['id'])
            if mailcheck.same_value(record['type'], now, record['value']) or record.get('only_if_missing'):
                entry.update(action='unchanged', note='Já existe; não se altera.' if record.get('only_if_missing') and now != record['value'] else '')
            else:
                entry['action'] = 'update'
        entries.append(entry)
    return {'zone': zone['name'], 'entries': entries, 'plan_id': mailcheck.plan_id(entries), 'changes': len([e for e in entries if e['action'] in ('create', 'update')])}


class PlanIn(BaseModel):
    domain: str | None = Field(default=None, max_length=253)
    tls_rpt: bool = False


class ApplyIn(PlanIn):
    plan_id: str = Field(max_length=64)


@router.post('/dns/plan')
def dns_plan(data: PlanIn):
    return build_plan(data.domain, data.tls_rpt)


@router.post('/dns/apply')
def dns_apply(data: ApplyIn):
    plan = build_plan(data.domain, data.tls_rpt)
    if plan['plan_id'] != data.plan_id:
        raise HTTPException(409, 'Os registos DNS mudaram desde a pré-visualização. Volta a pré-visualizar e confirma.')
    z, token = cfmanage._zone(plan['zone'])
    done = []
    for e in plan['entries']:
        if e['action'] not in ('create', 'update'):
            continue
        body = {'type': e['type'], 'name': e['name'], 'content': e['value'], 'ttl': 1, 'comment': 'XDC Keel · e-mail'}
        if e['type'] == 'CNAME':
            body['proxied'] = False                      # os CNAME de DKIM nunca passam pelo proxy da Cloudflare
        if e['action'] == 'create':
            cfmanage._try('dns', 'POST', f"/zones/{z['zone_id']}/dns_records", token, json=body)
        else:
            cfmanage._try('dns', 'PUT', f"/zones/{z['zone_id']}/dns_records/{e['record_id']}", token, json=body)
        store.audit('mail.dns.' + e['action'], f"{e['type']} {e['name']}")
        done.append({'id': e['id'], 'name': e['name'], 'action': e['action']})
    return {'ok': True, 'applied': done}
