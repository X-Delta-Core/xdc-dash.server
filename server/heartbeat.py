# XDC Control - (c) 2026 X Delta Core - XDC-SIG:7ebb383e5b03366c - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Vigia externo (heartbeat): avisa quando o servidor INTEIRO deixa de responder (falta de luz, internet em baixo, sistema bloqueado).

Nenhum alerta interno consegue fazê-lo: um servidor sem luz não envia emails. Por isso quem vigia está fora:

* Cloudflare Worker (recomendado, gratuito): o painel cria-o com o token Cloudflare que já tem. O servidor envia-lhe, de minuto a minuto,
  um sinal assinado (HMAC-SHA256). O Worker guarda a hora do último sinal (KV) e, de minuto a minuto (Cron Trigger), confirma que não
  passaram N minutos. Se passarem, avisa pelo Telegram; quando o servidor volta, avisa outra vez. O token do bot vai cifrado para o Worker,
  como segredo, e nunca aparece no código.
* Serviço por endereço (Healthchecks.io, Uptime Kuma, Better Stack…): o servidor visita o endereço de «ping» de minuto a minuto e é o
  serviço que avisa (por email, Telegram, SMS…) quando os pings param.

Limite do plano gratuito do Workers KV (1000 escritas por dia): o Worker só regista o sinal se o anterior tiver mais de 2 minutos."""
import hashlib
import hmac
import json
import re
import secrets
import socket
import threading
import time

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import store

router = APIRouter(prefix='/api/heartbeat')
URL = re.compile(r'https://[A-Za-z0-9.-]{3,253}(?::\d{2,5})?(?:/[A-Za-z0-9._~%/+-]*)?(?:\?[A-Za-z0-9._~%&=+-]*)?')
MIN_MINUTES, MAX_MINUTES = 5, 120
WRITE_EVERY = 120
COMPATIBILITY = '2024-09-23'
NEEDED = ('Conta · Workers Scripts · Editar', 'Conta · Workers KV Storage · Editar')
PERMISSION_HELP = ('Na Cloudflare: O meu perfil → Tokens de API → editar o token do domínio → «Adicionar mais» → Conta → '
                   '«Workers Scripts · Editar» e «Workers KV Storage · Editar». Guarda e volta aqui. O token continua com as permissões que já tinha.')
_runtime = {'last_ok': None, 'last_error': None, 'last_try': None, 'failures': 0}
_lock = threading.Lock()

WORKER = r"""// XDC Control · vigia externo. Criado pelo painel: alterações aqui são substituídas na próxima atualização.
const enc = new TextEncoder();
async function sign(key, text) {
  const k = await crypto.subtle.importKey('raw', enc.encode(key), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const s = await crypto.subtle.sign('HMAC', k, enc.encode(text));
  return [...new Uint8Array(s)].map(b => b.toString(16).padStart(2, '0')).join('');
}
function same(a, b) { if (a.length !== b.length) return false; let r = 0; for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i); return r === 0; }
async function telegram(env, text) {
  if (!env.TG_TOKEN || !env.TG_CHAT) return false;
  try {
    const r = await fetch(`https://api.telegram.org/bot${env.TG_TOKEN}/sendMessage`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ chat_id: env.TG_CHAT, text, disable_web_page_preview: true }) });
    return r.ok;
  } catch { return false; }
}
const mins = s => Math.max(1, Math.round(s / 60));
const clock = t => new Date(t * 1000).toLocaleString('pt-PT', { timeZone: 'Europe/Lisbon' });
async function read(env) { return (await env.HB.get('state', 'json')) || { last: 0, down: false, alerted: 0 }; }
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== 'POST' || !['/beat', '/status', '/test'].includes(url.pathname)) return new Response('XDC', { status: 404 });
    const body = await request.text();
    if (body.length > 2000) return new Response('too large', { status: 413 });
    const signature = request.headers.get('x-xdc-signature') || '';
    if (!same(signature, await sign(env.HMAC_KEY, url.pathname + '\n' + body))) return new Response('bad signature', { status: 401 });
    let data; try { data = JSON.parse(body); } catch { return new Response('bad json', { status: 400 }); }
    const now = Math.floor(Date.now() / 1000);
    if (!Number.isFinite(data.t) || Math.abs(now - data.t) > 300) return new Response('stale', { status: 401 });
    const st = await read(env);
    if (url.pathname === '/status') return Response.json({ ...st, now, minutes: Number(env.MINUTES) });
    if (url.pathname === '/test') {
      const ok = await telegram(env, `✅ ${env.LABEL}: teste do vigia externo.\nSe o servidor deixar de responder durante ${env.MINUTES} minutos (falta de luz ou de internet), recebes aqui um aviso.`);
      return Response.json({ ok });
    }
    if (st.down) {
      await telegram(env, `✅ ${env.LABEL} voltou a responder.\nEsteve em silêncio cerca de ${mins(now - st.last)} min (último sinal: ${clock(st.last)}).`);
      await env.HB.put('state', JSON.stringify({ last: now, down: false, alerted: 0 }));
    } else if (now - st.last >= Number(env.WRITE_EVERY || 120)) {
      await env.HB.put('state', JSON.stringify({ last: now, down: false, alerted: 0 }));
    }
    return Response.json({ ok: true, now });
  },
  async scheduled(event, env) {
    const st = await read(env), now = Math.floor(Date.now() / 1000);
    if (!st.last || now - st.last < Number(env.MINUTES || 5) * 60) return;
    if (st.down && now - (st.alerted || 0) < 6 * 3600) return;
    await telegram(env, `🔴 ${env.LABEL} não responde há ${mins(now - st.last)} min.\nÚltimo sinal: ${clock(st.last)}. Pode ser falta de luz, de internet ou o sistema bloqueado.${st.down ? ' (lembrete)' : ''}`);
    await env.HB.put('state', JSON.stringify({ ...st, down: true, alerted: now }));
  },
};
"""


def _core():
    from . import app
    return app


def config():
    return {'mode': None, 'minutes': 5, **(store.setting('heartbeat:config') or {})}


def public():
    cfg = config()
    with _lock:
        runtime = dict(_runtime)
    out = {'mode': cfg['mode'], 'minutes': cfg['minutes'], 'url': cfg.get('worker_url') if cfg['mode'] == 'worker' else None,
           'service': cfg.get('service_host'), 'zone': cfg.get('zone'), 'created': cfg.get('created'), 'tested': cfg.get('tested'),
           'runtime': runtime, 'telegram_ready': telegram_ready(), 'zones': cloudflare_zones()}
    out['level'] = level(cfg, runtime)
    return out


def level(cfg, runtime, now=None):
    """ok = o vigia recebe os sinais; warn = ligado mas os últimos sinais falharam; off = desligado."""
    now = now or time.time()
    if not cfg.get('mode'):
        return 'off'
    if runtime.get('last_ok') and now - runtime['last_ok'] < 180:
        return 'ok'
    return 'warn' if runtime.get('last_try') else 'pending'


def telegram_ready():
    from . import alerts
    return bool(store.setting('alerts:telegram_token') and alerts.config()['telegram'].get('chat_id'))


def cloudflare_zones():
    """Domínios ligados à Cloudflare com token guardado: o vigia usa a conta de um deles."""
    try:
        from . import zones
        return [z['name'] for z in zones.zones_all() if z.get('mode') == 'cloudflare' and store.setting('cf:token:' + z['name'])]
    except Exception:
        return []


# ---------------------------------------------------------------- assinatura (igual à do Worker)
def signature(key, path, body):
    return hmac.new(key.encode(), f'{path}\n{body}'.encode(), hashlib.sha256).hexdigest()


def signed_post(url, path, key, payload, timeout=10):
    body = json.dumps({**payload, 't': int(time.time())}, separators=(',', ':'))
    return httpx.post(url.rstrip('/') + path, content=body, timeout=timeout,
                      headers={'content-type': 'application/json', 'x-xdc-signature': signature(key, path, body)})


def label():
    try:
        from . import panel
        brand = panel.brand_name()
    except Exception:
        brand = 'XDC Control'
    return f'{brand} · {socket.gethostname()}'[:80]


# ---------------------------------------------------------------- Cloudflare
def _zone_token(name):
    from . import zones
    z = zones.get_zone(name)
    token = store.setting('cf:token:' + name, '')
    if z.get('mode') != 'cloudflare' or not token:
        raise HTTPException(409, 'Esse domínio não está ligado à Cloudflare com um token.')
    return z, token


def _cf(method, path, token, **kwargs):
    from . import zones
    try:
        return zones.cf(method, path, token, **kwargs)
    except ValueError as exc:
        if re.search(r'authenticat|authoriz|permission|HTTP 40[13]|10000|9109', str(exc), re.I):
            raise ValueError(f'O token não tem as permissões dos Workers. {PERMISSION_HELP}') from None
        raise


def permissions(zone):
    """Confirma o que o vigia precisa: a conta, os Workers e o KV. Devolve o que falta e como acrescentar."""
    from . import cfmanage
    z, token = _zone_token(zone)
    rows = []
    try:
        account = cfmanage.account_id(z, token)
    except ValueError as exc:
        return {'ok': False, 'rows': [{'permission': 'Zona · Ler', 'ok': False, 'detail': str(exc)}], 'help': PERMISSION_HELP}
    for permission, path in ((NEEDED[0], f'/accounts/{account}/workers/scripts'), (NEEDED[1], f'/accounts/{account}/storage/kv/namespaces')):
        try:
            _cf('GET', path, token, params={'per_page': 5} if 'kv' in path else None)
            rows.append({'permission': permission, 'ok': True, 'detail': ''})
        except ValueError as exc:
            rows.append({'permission': permission, 'ok': False, 'detail': str(exc).split(' Na Cloudflare:')[0]})
    ok = all(r['ok'] for r in rows)
    return {'ok': ok, 'rows': rows, 'help': None if ok else PERMISSION_HELP, 'account': account}


def script_name():
    host = re.sub(r'[^a-z0-9-]+', '-', socket.gethostname().lower()).strip('-')[:30] or 'server'
    return f'xdc-heartbeat-{host}'


def worker_metadata(namespace, key, minutes, chat, token, name_label):
    bindings = [{'type': 'kv_namespace', 'name': 'HB', 'namespace_id': namespace},
                {'type': 'secret_text', 'name': 'HMAC_KEY', 'text': key},
                {'type': 'secret_text', 'name': 'TG_TOKEN', 'text': token},
                {'type': 'plain_text', 'name': 'TG_CHAT', 'text': str(chat)},
                {'type': 'plain_text', 'name': 'MINUTES', 'text': str(int(minutes))},
                {'type': 'plain_text', 'name': 'WRITE_EVERY', 'text': str(WRITE_EVERY)},
                {'type': 'plain_text', 'name': 'LABEL', 'text': name_label}]
    return {'main_module': 'worker.js', 'compatibility_date': COMPATIBILITY, 'bindings': bindings}


def deploy_worker(zone, minutes, log):
    """Cria (ou atualiza) o KV, o Worker, o segredo e o Cron Trigger. Idempotente: correr outra vez só atualiza."""
    from . import alerts
    z, token = _zone_token(zone)
    check = permissions(zone)
    if not check['ok']:
        raise RuntimeError('Faltam permissões ao token: ' + ', '.join(r['permission'] for r in check['rows'] if not r['ok']) + '. ' + PERMISSION_HELP)
    account, name = check['account'], script_name()
    tg_token, chat = store.setting('alerts:telegram_token', ''), alerts.config()['telegram'].get('chat_id')
    if not (tg_token and chat):
        raise RuntimeError('Liga primeiro o Telegram em Definições → Alertas: é por lá que o vigia te avisa.')
    namespaces = _cf('GET', f'/accounts/{account}/storage/kv/namespaces', token, params={'per_page': 100})
    found = next((n for n in namespaces if n.get('title') == name), None)
    namespace = found['id'] if found else _cf('POST', f'/accounts/{account}/storage/kv/namespaces', token, json={'title': name})['id']
    log(f'Espaço KV «{name}» pronto.')
    key = store.setting('heartbeat:key') or secrets.token_hex(32)
    store.set_setting('heartbeat:key', key)
    metadata = worker_metadata(namespace, key, minutes, chat, tg_token, label())
    _cf('PUT', f'/accounts/{account}/workers/scripts/{name}', token,
        files={'metadata': (None, json.dumps(metadata), 'application/json'), 'worker.js': ('worker.js', WORKER, 'application/javascript+module')})
    log(f'Worker «{name}» publicado (o token do Telegram foi como segredo cifrado).')
    _cf('PUT', f'/accounts/{account}/workers/scripts/{name}/schedules', token, json=[{'cron': '* * * * *'}])
    log('Verificação de minuto a minuto ativa (Cron Trigger).')
    try:
        sub = _cf('GET', f'/accounts/{account}/workers/subdomain', token).get('subdomain')
    except ValueError:
        sub = None
    if not sub:
        sub = _cf('PUT', f'/accounts/{account}/workers/subdomain', token, json={'subdomain': 'xdc-' + secrets.token_hex(4)})['subdomain']
    _cf('POST', f'/accounts/{account}/workers/scripts/{name}/subdomain', token, json={'enabled': True, 'previews_enabled': False})
    url = f'https://{name}.{sub}.workers.dev'
    store.set_setting('heartbeat:config', {'mode': 'worker', 'minutes': minutes, 'zone': zone, 'account': account, 'script': name,
                                           'namespace': namespace, 'worker_url': url, 'created': time.time()})
    log(f'Endereço do vigia: {url}')
    # um endereço workers.dev novo pode levar uns segundos a existir
    for attempt in range(6):
        if beat_once():
            log('✓ O primeiro sinal chegou ao vigia.')
            break
        time.sleep(5)
    else:
        log('O primeiro sinal ainda não chegou (o endereço novo pode demorar um minuto). O painel continua a tentar a cada minuto.')
    store.audit('heartbeat.worker', f'{zone} · {minutes} min')


def remove_worker(log):
    cfg = config()
    if cfg.get('mode') != 'worker':
        return
    try:
        _, token = _zone_token(cfg['zone'])
        _cf('DELETE', f"/accounts/{cfg['account']}/workers/scripts/{cfg['script']}", token, params={'force': 'true'})
        log('Worker apagado.')
        _cf('DELETE', f"/accounts/{cfg['account']}/storage/kv/namespaces/{cfg['namespace']}", token)
        log('Espaço KV apagado.')
    except (ValueError, HTTPException) as exc:
        log(f'Não foi possível apagar na Cloudflare ({getattr(exc, "detail", exc)}). Apaga o Worker «{cfg.get("script")}» à mão se quiseres.')


# ---------------------------------------------------------------- sinal de minuto a minuto
def beat_once(now=None):
    """Envia um sinal. Devolve True se o vigia o recebeu."""
    cfg = config()
    if not cfg.get('mode'):
        return False
    now = now or time.time()
    error = None
    try:
        if cfg['mode'] == 'worker':
            r = signed_post(cfg['worker_url'], '/beat', store.setting('heartbeat:key', ''), {})
        else:
            r = httpx.post(store.setting('heartbeat:url', ''), content=b'', timeout=10)
        if not r.is_success:
            error = f'HTTP {r.status_code}'
    except httpx.HTTPError as exc:
        error = exc.__class__.__name__
    with _lock:
        _runtime['last_try'] = now
        if error:
            _runtime.update(last_error=error, failures=_runtime['failures'] + 1)
        else:
            _runtime.update(last_ok=now, last_error=None, failures=0)
    return error is None


def tick():
    """Chamado de minuto a minuto pelo painel."""
    if config().get('mode'):
        beat_once()


# ---------------------------------------------------------------- rotas
@router.get('')
def heartbeat_get():
    return public()


@router.get('/permissions')
def heartbeat_permissions(zone: str):
    try:
        return permissions(zone)
    except ValueError as exc:
        raise HTTPException(409, str(exc))


class WorkerIn(BaseModel):
    zone: str = Field(min_length=3, max_length=253)
    minutes: int = Field(5, ge=MIN_MINUTES, le=MAX_MINUTES)


@router.post('/worker')
def heartbeat_worker(data: WorkerIn):
    if data.zone not in cloudflare_zones():
        raise HTTPException(409, 'Esse domínio não está ligado à Cloudflare com um token.')
    if not telegram_ready():
        raise HTTPException(409, 'Liga primeiro o Telegram em Definições → Alertas: é por lá que o vigia te avisa.')
    return _core().enqueue('heartbeat.worker', lambda log: deploy_worker(data.zone, data.minutes, log), unique=True)


class UrlIn(BaseModel):
    url: str = Field(min_length=12, max_length=300)


@router.post('/url')
def heartbeat_url(data: UrlIn):
    url = data.url.strip()
    if not URL.fullmatch(url):
        raise HTTPException(400, 'Indica o endereço de ping completo, começado por https:// (por exemplo https://hc-ping.com/…).')
    try:
        r = httpx.post(url, content=b'', timeout=10)
    except httpx.HTTPError as exc:
        raise HTTPException(400, f'O endereço não respondeu: {exc.__class__.__name__}')
    if not r.is_success:
        raise HTTPException(400, f'O endereço respondeu HTTP {r.status_code}. Confirma que copiaste o endereço de ping.')
    old = config()
    if old.get('mode') == 'worker':
        remove_worker(lambda *_: None)
    store.set_setting('heartbeat:url', url)
    store.set_setting('heartbeat:config', {'mode': 'url', 'service_host': httpx.URL(url).host, 'created': time.time(), 'tested': time.time()})
    with _lock:
        _runtime.update(last_ok=time.time(), last_try=time.time(), last_error=None, failures=0)
    store.audit('heartbeat.url', httpx.URL(url).host)
    return public()


@router.post('/test')
def heartbeat_test():
    cfg = config()
    if cfg.get('mode') != 'worker':
        if cfg.get('mode') == 'url':
            if not beat_once():
                raise HTTPException(502, 'O serviço não recebeu o sinal. Confirma o endereço.')
            store.set_setting('heartbeat:config', {**cfg, 'tested': time.time()})
            return {'ok': True, 'detail': 'Sinal enviado. O serviço passa a avisar se os sinais pararem.'}
        raise HTTPException(409, 'O vigia está desligado.')
    try:
        r = signed_post(cfg['worker_url'], '/test', store.setting('heartbeat:key', ''), {})
        sent = r.is_success and r.json().get('ok')
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, f'O vigia não respondeu: {exc.__class__.__name__}')
    if not sent:
        raise HTTPException(502, 'O vigia respondeu, mas o Telegram recusou a mensagem. Atualiza o vigia depois de corrigir o Telegram em Alertas.')
    store.set_setting('heartbeat:config', {**cfg, 'tested': time.time()})
    return {'ok': True, 'detail': 'O vigia enviou uma mensagem de teste para o Telegram.'}


@router.get('/remote')
def heartbeat_remote():
    """O que o Worker vê: a hora do último sinal registado e se está a dar o servidor como em baixo."""
    cfg = config()
    if cfg.get('mode') != 'worker':
        raise HTTPException(409, 'O vigia não é um Worker.')
    try:
        r = signed_post(cfg['worker_url'], '/status', store.setting('heartbeat:key', ''), {})
        r.raise_for_status()
        return r.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, f'O vigia não respondeu: {exc.__class__.__name__}')


@router.delete('')
def heartbeat_off():
    cfg = config()
    if not cfg.get('mode'):
        return public()

    def perform(log):
        remove_worker(log)
        store.set_setting('heartbeat:config', None)
        store.set_setting('heartbeat:url', None)
        with _lock:
            _runtime.update(last_ok=None, last_error=None, last_try=None, failures=0)
        log('Vigia externo desligado.' + (' Se usavas um serviço por endereço, pausa-o lá para não receberes um aviso.' if cfg['mode'] == 'url' else ''))
    store.audit('heartbeat.off', cfg['mode'])
    return _core().enqueue('heartbeat.off', perform, unique=True)
