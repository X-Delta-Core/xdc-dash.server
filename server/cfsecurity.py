# XDC Control - (c) 2026 X Delta Core - XDC-SIG:f8479a67389d47f3 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Proteção e saúde de um domínio na Cloudflare: diagnóstico com correções, perfis, regras de firewall e de cache,
limite de pedidos, eventos de segurança, certificados, DNSSEC, HSTS, estado do domínio e do túnel e análise de endereços."""
import datetime
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import cfmanage, store, zones
from .cfmanage import _inside, _try, _zone, account_id, call, missing

router = APIRouter(prefix='/api/cloudflare/zones')   # escritas só para administradores (accounts.ADMIN_ONLY)

PHASES = {'waf': ('waf', 'http_request_firewall_custom'), 'ratelimit': ('waf', 'http_ratelimit'), 'cache': ('cache_rules', 'http_request_cache_settings')}
PREFIX = 'XDC · '
ACTIONS = ('block', 'managed_challenge', 'js_challenge', 'challenge')
PATH = re.compile(r'/[A-Za-z0-9._~/-]{0,120}')
UUID = re.compile(r'[A-Za-z0-9-]{1,64}')
PROBES = ('/.env', '/.git', '/wp-login.php', '/xmlrpc.php', '/phpmyadmin')
STATIC = ('css', 'js', 'mjs', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'avif', 'svg', 'ico', 'woff', 'woff2')


def _gather(**tasks):
    """Corre os pedidos em paralelo; cada parte que falhe fica com o motivo, sem esconder as outras."""
    def run(item):
        name, task = item
        try:
            return name, task(), ''
        except (ValueError, HTTPException) as exc:
            return name, None, str(getattr(exc, 'detail', exc))

    with ThreadPoolExecutor(max_workers=6) as pool:
        done = list(pool.map(run, tasks.items()))
    return {n: v for n, v, _ in done}, {n: e for n, _, e in done if e}


# ---------------------------------------------------------------- regras (firewall, limite de pedidos, cache)
def ruleset(z, token, kind):
    key, phase = PHASES[kind]
    try:
        return call(key, 'GET', f"/zones/{z['zone_id']}/rulesets/phases/{phase}/entrypoint", token)
    except ValueError as exc:
        if missing(exc):
            return {'id': None, 'rules': []}
        raise


def add_rule(z, token, kind, rule):
    key, phase = PHASES[kind]
    current = ruleset(z, token, kind)
    if any(r.get('description') == rule['description'] for r in current.get('rules') or []):
        raise HTTPException(409, 'Essa regra já existe.')
    base = f"/zones/{z['zone_id']}/rulesets"
    if current.get('id'):
        _try(key, 'POST', f"{base}/{current['id']}/rules", token, json=rule)
    else:
        _try(key, 'PUT', f'{base}/phases/{phase}/entrypoint', token, json={'rules': [rule]})
    store.audit('cloudflare.rule.created', f"{z['name']} · {rule['description']}")


def _view(r):
    return {'id': r.get('id'), 'name': str(r.get('description') or '').removeprefix(PREFIX), 'action': r.get('action'), 'expression': r.get('expression'),
            'enabled': r.get('enabled', True), 'managed': str(r.get('description') or '').startswith(PREFIX)}


def host_path(zone, host, path):
    """Condição escrita pelo painel a partir de um endereço e um caminho já validados (nunca texto livre)."""
    parts = []
    host, path = host.strip().lower(), path.strip()
    if host:
        if not _inside(host, zone) or not cfmanage.HOST.fullmatch(host):
            raise HTTPException(400, f'Indica um endereço de {zone}.')
        parts.append(f'http.host eq "{host}"')
    if path:
        if not PATH.fullmatch(path):
            raise HTTPException(400, 'O caminho começa por / e só leva letras, números, ponto, traço e _.')
        parts.append(f'starts_with(http.request.uri.path, "{path}")')
    return parts


class WafIn(BaseModel):
    preset: str = Field(max_length=20)
    action: str = Field(default='managed_challenge', max_length=30)
    host: str = Field(default='', max_length=253)
    path: str = Field(default='', max_length=121)
    countries: list[str] = Field(default_factory=list, max_length=30)
    expression: str = Field(default='', max_length=1000)
    name: str = Field(default='', max_length=80)


def waf_rule(data: WafIn, zone):
    if data.action not in ACTIONS:
        raise HTTPException(400, 'Ação inválida.')
    if data.preset == 'probes':
        expression = ' or '.join(f'(http.request.uri.path contains "{p}")' for p in PROBES)
        return {'action': 'block', 'expression': expression, 'description': PREFIX + 'Bloquear sondagens', 'enabled': True}
    if data.preset in ('area', 'countries'):
        parts = host_path(zone, data.host, data.path)
        if not parts:
            raise HTTPException(400, 'Indica o endereço ou o caminho a proteger.')
        label = (data.host.strip().lower() or zone) + data.path.strip()
        if data.preset == 'countries':
            codes = sorted({c.strip().upper() for c in data.countries if c.strip()})
            if not codes or any(not re.fullmatch(r'[A-Z]{2}', c) for c in codes):
                raise HTTPException(400, 'Indica os países pelo código de duas letras, por exemplo PT.')
            parts.append('not ip.src.country in {' + ' '.join(f'"{c}"' for c in codes) + '}')
            return {'action': data.action, 'expression': ' and '.join(parts), 'description': f'{PREFIX}Só {" ".join(codes)} em {label}', 'enabled': True}
        return {'action': data.action, 'expression': ' and '.join(parts), 'description': f'{PREFIX}Proteger {label}', 'enabled': True}
    if data.preset == 'custom':
        expression = data.expression.strip()
        if not expression or not data.name.strip():
            raise HTTPException(400, 'Dá um nome à regra e escreve a expressão.')
        return {'action': data.action, 'expression': expression, 'description': PREFIX + data.name.strip(), 'enabled': True}
    raise HTTPException(400, 'Tipo de regra desconhecido.')


@router.get('/{name}/waf')
def waf_list(name: str):
    z, token = _zone(name)
    found, errors = _gather(waf=lambda: ruleset(z, token, 'waf'), ratelimit=lambda: ruleset(z, token, 'ratelimit'))
    return {**{k: [_view(r) for r in (v or {}).get('rules') or []] for k, v in found.items()}, 'errors': errors}


@router.post('/{name}/waf')
def waf_create(name: str, data: WafIn):
    z, token = _zone(name)
    add_rule(z, token, 'waf', waf_rule(data, name))
    return {'ok': True}


class RateIn(BaseModel):
    path: str = Field(max_length=121)
    requests: int = Field(ge=1, le=1000)


def rate_rule(data: RateIn, zone):
    """Os valores do plano gratuito: contagem e bloqueio de 10 segundos, por IP, escolhendo só o caminho."""
    expression = host_path(zone, '', data.path)
    if not expression:
        raise HTTPException(400, 'Indica o caminho, por exemplo /api/auth/.')
    return {'action': 'block', 'expression': expression[0], 'description': f'{PREFIX}Limite {data.requests}/10s em {data.path.strip()}', 'enabled': True,
            'ratelimit': {'characteristics': ['ip.src', 'cf.colo.id'], 'period': 10, 'requests_per_period': data.requests, 'mitigation_timeout': 10}}


@router.post('/{name}/ratelimit')
def rate_create(name: str, data: RateIn):
    z, token = _zone(name)
    add_rule(z, token, 'ratelimit', rate_rule(data, name))
    return {'ok': True}


class CacheIn(BaseModel):
    preset: str = Field(max_length=20)
    host: str = Field(default='', max_length=253)
    path: str = Field(default='', max_length=121)


def cache_rule(data: CacheIn, zone):
    parts = host_path(zone, data.host, data.path)
    label = (data.host.strip().lower() or zone) + data.path.strip()
    if data.preset == 'bypass':
        if not parts:
            raise HTTPException(400, 'Indica o endereço ou o caminho que nunca deve ficar em cache.')
        return {'action': 'set_cache_settings', 'action_parameters': {'cache': False}, 'expression': ' and '.join(parts), 'description': f'{PREFIX}Sem cache em {label}', 'enabled': True}
    if data.preset == 'static':
        parts.append('http.request.uri.path.extension in {' + ' '.join(f'"{e}"' for e in STATIC) + '}')
        return {'action': 'set_cache_settings', 'action_parameters': {'cache': True}, 'expression': ' and '.join(parts), 'description': f'{PREFIX}Cache de ficheiros estáticos em {label}', 'enabled': True}
    raise HTTPException(400, 'Tipo de regra desconhecido.')


@router.get('/{name}/cache-rules')
def cache_list(name: str):
    z, token = _zone(name)
    try:
        found = ruleset(z, token, 'cache')
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return {'rules': [_view(r) for r in found.get('rules') or []]}


@router.post('/{name}/cache-rules')
def cache_create(name: str, data: CacheIn):
    z, token = _zone(name)
    add_rule(z, token, 'cache', cache_rule(data, name))
    return {'ok': True}


def _own_rule(z, token, kind, rule):
    if kind not in PHASES or not UUID.fullmatch(rule):
        raise HTTPException(404, 'Regra não encontrada.')
    try:
        current = ruleset(z, token, kind)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    found = next((r for r in current.get('rules') or [] if r.get('id') == rule), None)
    if not found or not str(found.get('description') or '').startswith(PREFIX):
        raise HTTPException(404, 'Só posso alterar regras criadas pelo painel.')
    return current['id'], found


class ToggleIn(BaseModel):
    enabled: bool


@router.patch('/{name}/rulesets/{kind}/{rule}')
def rule_toggle(name: str, kind: str, rule: str, data: ToggleIn):
    z, token = _zone(name)
    set_id, found = _own_rule(z, token, kind, rule)
    body = {k: found[k] for k in ('action', 'action_parameters', 'expression', 'description', 'ratelimit') if k in found}
    _try(PHASES[kind][0], 'PATCH', f"/zones/{z['zone_id']}/rulesets/{set_id}/rules/{rule}", token, json={**body, 'enabled': data.enabled})
    store.audit('cloudflare.rule.toggled', f"{name} · {found.get('description')} · {data.enabled}")
    return {'ok': True}


@router.delete('/{name}/rulesets/{kind}/{rule}')
def rule_remove(name: str, kind: str, rule: str):
    z, token = _zone(name)
    set_id, found = _own_rule(z, token, kind, rule)
    _try(PHASES[kind][0], 'DELETE', f"/zones/{z['zone_id']}/rulesets/{set_id}/rules/{rule}", token)
    store.audit('cloudflare.rule.deleted', f"{name} · {found.get('description')}")
    return {'ok': True}


# ---------------------------------------------------------------- eventos de segurança
EVENTS = '''query($zone: string, $from: Time, $to: Time) { viewer { zones(filter: {zoneTag: $zone}) {
 events: firewallEventsAdaptive(limit: 200, filter: {datetime_geq: $from, datetime_leq: $to}, orderBy: [datetime_DESC]) {
  action clientIP clientCountryName clientRequestHTTPHost clientRequestPath datetime source userAgent } } } }'''


def _count(rows, key, limit=6):
    found = {}
    for r in rows:
        found[r[key]] = found.get(r[key], 0) + 1
    return [{'name': k, 'count': v} for k, v in sorted(found.items(), key=lambda i: -i[1])[:limit]]


@router.get('/{name}/events')
def events(name: str, hours: int = 24):
    z, token = _zone(name)
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    stamp = '%Y-%m-%dT%H:%M:%SZ'
    try:
        data = cfmanage.graphql(token, EVENTS, {'zone': z['zone_id'], 'from': (now - datetime.timedelta(hours=min(168, max(1, hours)))).strftime(stamp), 'to': now.strftime(stamp)})
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    found = ((data.get('viewer') or {}).get('zones') or [{}])[0].get('events') or []
    rows = [{'when': e.get('datetime'), 'action': e.get('action'), 'ip': e.get('clientIP'), 'country': e.get('clientCountryName'), 'host': e.get('clientRequestHTTPHost'),
             'path': str(e.get('clientRequestPath') or '')[:200], 'source': e.get('source'), 'agent': str(e.get('userAgent') or '')[:160]} for e in found]
    return {'events': rows[:100], 'total': len(rows), 'ips': _count(rows, 'ip'), 'countries': _count(rows, 'country'), 'actions': _count(rows, 'action')}


# ---------------------------------------------------------------- certificados, DNSSEC e HSTS
def _pack(p):
    expires = sorted(c.get('expires_on') for c in p.get('certificates') or [] if c.get('expires_on'))
    return {'type': p.get('type'), 'status': p.get('status'), 'hosts': p.get('hosts') or [], 'expires_on': expires[0] if expires else None}


@router.get('/{name}/certificates')
def certificates(name: str):
    z, token = _zone(name)
    base = f"/zones/{z['zone_id']}"
    found, errors = _gather(packs=lambda: call('ssl', 'GET', base + '/ssl/certificate_packs', token),
                            dnssec=lambda: call('dns', 'GET', base + '/dnssec', token),
                            hsts=lambda: call('settings', 'GET', base + '/settings/security_header', token))
    sec = found['dnssec'] or {}
    hsts = ((found['hsts'] or {}).get('value') or {}).get('strict_transport_security') or {}
    return {'packs': [_pack(p) for p in found['packs'] or []],
            'dnssec': {k: sec.get(k) for k in ('status', 'ds', 'key_tag', 'algorithm', 'digest_type', 'digest')} if found['dnssec'] is not None else None,
            'hsts': {'enabled': bool(hsts.get('enabled') and hsts.get('max_age'))} if found['hsts'] is not None else None,
            'errors': errors}


class SwitchIn(BaseModel):
    enabled: bool


@router.put('/{name}/dnssec')
def dnssec(name: str, data: SwitchIn):
    z, token = _zone(name)
    _try('dns', 'PATCH', f"/zones/{z['zone_id']}/dnssec", token, json={'status': 'active' if data.enabled else 'disabled'})
    store.audit('cloudflare.dnssec', f'{name} · {data.enabled}')
    return {'ok': True}


@router.put('/{name}/hsts')
def hsts(name: str, data: SwitchIn):
    """Seis meses, sem subdomínios nem pré-carregamento: dá para voltar atrás sem prender nenhum outro endereço."""
    z, token = _zone(name)
    value = {'strict_transport_security': {'enabled': data.enabled, 'max_age': 15552000 if data.enabled else 0, 'include_subdomains': False, 'preload': False, 'nosniff': True}}
    _try('settings', 'PATCH', f"/zones/{z['zone_id']}/settings/security_header", token, json={'value': value})
    store.audit('cloudflare.hsts', f'{name} · {data.enabled}')
    return {'ok': True}


# ---------------------------------------------------------------- domínio, registo e túnel
def tunnel_status(z, token):
    state = store.setting('tunnel:state', None)
    if not z.get('tunnel') or z['tunnel'].get('manual') or not isinstance(state, dict) or not state.get('id') or not state.get('account'):
        return None
    t = call('tunnel', 'GET', f"/accounts/{state['account']}/cfd_tunnel/{state['id']}", token)
    links = t.get('connections') or []
    return {'name': t.get('name'), 'status': t.get('status'), 'connections': len(links), 'places': sorted({c.get('colo_name') for c in links if c.get('colo_name')})}


def registration(z, token):
    found = call('registrar', 'GET', f"/accounts/{account_id(z, token)}/registrar/domains", token) or []
    d = next((d for d in found if z['name'] in (d.get('name'), d.get('id'))), None)
    return {'registered_here': bool(d), 'expires_at': (d or {}).get('expires_at'), 'auto_renew': (d or {}).get('auto_renew'),
            'others': [{'name': o.get('name') or o.get('id'), 'expires_at': o.get('expires_at')} for o in found if o is not d][:30]}


@router.get('/{name}/domain')
def domain(name: str):
    z, token = _zone(name)

    def zone_info():
        d = call('zone', 'GET', f"/zones/{z['zone_id']}", token)
        return {'status': d.get('status'), 'paused': d.get('paused'), 'name_servers': d.get('name_servers') or [], 'registrar': d.get('original_registrar'), 'plan': (d.get('plan') or {}).get('name')}

    found, errors = _gather(zone=zone_info, tunnel=lambda: tunnel_status(z, token), registration=lambda: registration(z, token))
    return {**found, 'errors': errors}


# ---------------------------------------------------------------- análise de um endereço (URL Scanner)
def _scanner(method, path, token, **kwargs):
    """Esta parte da API responde sem o envelope habitual {success, result}."""
    try:
        r = httpx.request(method, zones.CF + path, headers={'Authorization': 'Bearer ' + token}, timeout=20, **kwargs)
        return r.status_code, r.json() if r.content else {}
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(409, 'Sem ligação à Cloudflare: ' + exc.__class__.__name__)


def _account(z, token):
    try:
        return account_id(z, token)
    except ValueError as exc:
        raise HTTPException(409, str(exc))


class ScanIn(BaseModel):
    url: str = Field(max_length=500)


@router.post('/{name}/scan')
def scan(name: str, data: ScanIn):
    z, token = _zone(name)
    parts = urlsplit(data.url.strip())
    if parts.scheme != 'https' or not _inside(parts.hostname, name) or parts.username or parts.query:
        raise HTTPException(400, f'Indica um endereço https de {name}, sem utilizador nem parâmetros.')
    status, body = _scanner('POST', f'/accounts/{_account(z, token)}/urlscanner/v2/scan', token, json={'url': data.url.strip(), 'visibility': 'Unlisted'})
    if status != 200 or not body.get('uuid'):
        raise HTTPException(409, f'A Cloudflare não aceitou a análise (HTTP {status}). Acrescenta ao token a permissão «{cfmanage._permission("scanner")}».')
    store.audit('cloudflare.scan', data.url.strip())
    return {'id': body['uuid']}


@router.get('/{name}/scan/{scan_id}')
def scan_result(name: str, scan_id: str):
    z, token = _zone(name)
    if not UUID.fullmatch(scan_id):
        raise HTTPException(404, 'Análise não encontrada.')
    status, body = _scanner('GET', f'/accounts/{_account(z, token)}/urlscanner/v2/result/{scan_id}', token)
    if status == 404:
        return {'pending': True}
    if status != 200:
        raise HTTPException(409, f'A Cloudflare não devolveu o resultado (HTTP {status}).')
    return {'pending': False, 'malicious': bool(((body.get('verdicts') or {}).get('overall') or {}).get('malicious')), 'report': f'https://radar.cloudflare.com/scan/{scan_id}'}


# ---------------------------------------------------------------- diagnóstico e perfis
PROFILES = {
    'recommended': {'always_use_https': 'on', 'automatic_https_rewrites': 'on', 'min_tls_version': '1.2', 'tls_1_3': 'on', 'opportunistic_encryption': 'on',
                    'browser_check': 'on', 'http3': 'on', 'websockets': 'on', 'rocket_loader': 'off', 'development_mode': 'off'},
    'attack': {'security_level': 'under_attack'},
    'normal': {'security_level': 'medium', 'development_mode': 'off'},
    'development': {'development_mode': 'on'},
}


class ProfileIn(BaseModel):
    profile: str = Field(max_length=20)


@router.post('/{name}/profile')
def profile(name: str, data: ProfileIn):
    z, token = _zone(name)
    wanted = dict(PROFILES.get(data.profile) or {})
    if not wanted:
        raise HTTPException(400, 'Perfil desconhecido.')
    if data.profile == 'recommended':
        try:
            mode = call('settings', 'GET', f"/zones/{z['zone_id']}/settings/ssl", token).get('value')
        except ValueError as exc:
            raise HTTPException(409, str(exc))
        if mode in ('off', 'flexible'):
            wanted['ssl'] = 'full'

    def apply(item):
        key, value = item
        try:
            call('settings', 'PATCH', f"/zones/{z['zone_id']}/settings/{key}", token, json={'value': value})
            return {'key': key, 'value': value, 'ok': True, 'detail': ''}
        except ValueError as exc:
            return {'key': key, 'value': value, 'ok': False, 'detail': str(exc)}

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(apply, wanted.items()))
    if not any(r['ok'] for r in results):
        raise HTTPException(409, results[0]['detail'])
    store.audit('cloudflare.profile', f"{name} · {data.profile} · {sum(r['ok'] for r in results)}/{len(results)}")
    return {'results': results}


NAMES = {'off': 'Desligado', 'flexible': 'Flexível', 'full': 'Total', 'strict': 'Total (estrito)', 'essentially_off': 'Quase desligado', 'low': 'Baixo',
         'medium': 'Médio', 'high': 'Alto', 'under_attack': 'Sob ataque', 'healthy': 'saudável', 'degraded': 'degradado', 'down': 'em baixo', 'inactive': 'inativo'}


def _check(key, title, ok, detail, tab, fix=None, weight=1):
    return {'key': key, 'title': title, 'ok': ok, 'detail': detail, 'tab': tab, 'fix': None if ok else fix, 'weight': weight}


@router.get('/{name}/health')
def health(name: str):
    """O que está bem e o que falta, cada ponto com a correção de um clique quando é seguro fazê-la."""
    z, token = _zone(name)
    base = f"/zones/{z['zone_id']}"
    setting = lambda key: lambda: call('settings', 'GET', f'{base}/settings/{key}', token).get('value')
    found, errors = _gather(ssl=setting('ssl'), https=setting('always_use_https'), tls=setting('min_tls_version'), level=setting('security_level'),
                            development=setting('development_mode'), dnssec=lambda: call('dns', 'GET', base + '/dnssec', token).get('status'),
                            waf=lambda: ruleset(z, token, 'waf'), tunnel=lambda: tunnel_status(z, token))
    checks = []

    def add(source, make):
        if source in errors:
            checks.append(_check(source, 'Não foi possível verificar', None, errors[source], 'permissoes'))
        elif found[source] is not None:
            checks.append(make(found[source]))

    if not z.get('tunnel'):
        from . import tunnel as tunnel_mod
        if tunnel_mod.state().get('id') and tunnel_mod._active(tunnel_mod.UNIT):
            # o túnel do servidor já corre (noutro domínio ou só com subdomínios): não se pede para o ativar outra vez
            checks.append(_check('tunnel', 'Cloudflare Tunnel', True, 'O túnel deste servidor está ativo. Este domínio ainda não lhe foi entregue: quando quiseres, usa «Ativar túnel» no cartão do domínio para o entregar a ele.', 'dominio', weight=3))
        else:
            checks.append(_check('tunnel', 'Cloudflare Tunnel', False, 'O servidor ainda não está ligado pela Cloudflare. Ativa o túnel no cartão do domínio.', 'permissoes', weight=3))
    else:
        add('tunnel', lambda t: _check('tunnel', 'Cloudflare Tunnel', t['status'] == 'healthy', f"Estado: {NAMES.get(t['status'], t['status'])} · {t['connections']} ligações", 'dominio', weight=3))
    add('ssl', lambda v: _check('ssl', 'Ligação cifrada', v in ('full', 'strict'), f'Modo SSL: {NAMES.get(v, v)}', 'definicoes', {'type': 'setting', 'key': 'ssl', 'value': 'full'}, 3))
    add('https', lambda v: _check('https', 'HTTPS obrigatório', v == 'on', ('Quem entrar por HTTP é enviado para HTTPS.' if v == 'on' else 'Desligado: quem entra por HTTP não é enviado para HTTPS e o endereço pode abrir sem cifra.'), 'definicoes', {'type': 'setting', 'key': 'always_use_https', 'value': 'on'}, 2))
    add('tls', lambda v: _check('tls', 'TLS moderno', v in ('1.2', '1.3'), (f'Versão mínima: {v}' if v in ('1.2', '1.3') else f'Versão mínima: {v}. Falta subir para 1.2: as versões antigas têm falhas conhecidas.'), 'definicoes', {'type': 'setting', 'key': 'min_tls_version', 'value': '1.2'}, 2))
    add('level', lambda v: _check('level', 'Nível de segurança normal', v != 'under_attack' and v != 'essentially_off', f'Nível: {NAMES.get(v, v)}', 'definicoes', {'type': 'setting', 'key': 'security_level', 'value': 'medium'}))
    add('development', lambda v: _check('development', 'Modo de desenvolvimento desligado', v == 'off', ('Desligado.' if v == 'off' else 'Está ligado: os visitantes deixam de usar o cache. Desliga-o quando acabares de testar.'), 'definicoes', {'type': 'setting', 'key': 'development_mode', 'value': 'off'}))
    add('dnssec', lambda v: _check('dnssec', 'DNSSEC', v == 'active', ('Ativo: respostas DNS falsificadas são recusadas.' if v == 'active' else 'Falta ligar o DNSSEC e pôr o registo DS no registador do domínio. Só o registador o pode fazer.'), 'certificados'))
    add('waf', lambda r: _check('waf', 'Sondagens bloqueadas', any(x.get('description') == PREFIX + 'Bloquear sondagens' and x.get('enabled', True) for x in r.get('rules') or []),
                                'Pedidos a /.env, /.git, wp-login e semelhantes param na Cloudflare. Falta a regra «Bloquear sondagens» (Proteção).', 'protecao', {'type': 'waf', 'preset': 'probes'}, 2))
    known = [c for c in checks if c['ok'] is not None]
    total = sum(c['weight'] for c in known)
    return {'checks': checks, 'score': round(100 * sum(c['weight'] for c in known if c['ok']) / total) if total else None}
