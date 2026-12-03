# XDC Control - (c) 2026 X Delta Core - XDC-SIG:6b0189b7bcdac392 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Gestão de um domínio na Cloudflare a partir do painel: o que o token permite, definições, cache, DNS, regras de acesso,
estatísticas e proteção por email (Cloudflare Access). Só usa o token já guardado (cifrado) para a zona; nunca o devolve."""
import datetime
import ipaddress
import json
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlsplit

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import features, store, system, zones

router = APIRouter(prefix='/api/cloudflare/zones')   # escritas só para administradores (accounts.ADMIN_ONLY)

# nome como aparece no painel de tokens da Cloudflare → o que o XDC Control faz com ele.
# `template` é a chave que a Cloudflare aceita no link que abre a criação do token já preenchida; sem ela, junta-se à mão.
def _cap(key, scope, permission, use, required=False, template=None):
    return {'key': key, 'scope': scope, 'permission': permission, 'use': use, 'required': required, 'template': template}


CAPABILITIES = (
    _cap('zone', 'zone', 'Zona · Ler', 'Encontrar o domínio.', True, ('zone', 'read')),
    _cap('dns', 'zone', 'DNS · Editar', 'Subdomínios, registos DNS e DNSSEC.', True, ('dns', 'edit')),
    _cap('tunnel', 'account', 'Cloudflare Tunnel · Editar', 'Pôr o servidor online sem IP público nem portas abertas.', True),
    _cap('settings', 'zone', 'Configurações da zona (Zone Settings) · Editar', 'HTTPS obrigatório, versão TLS, desempenho e nível de segurança.', False, ('zone_settings', 'edit')),
    _cap('purge', 'zone', 'Limpeza do cache (Cache Purge) · Limpar', 'Limpar o cache, sozinho depois de cada publicação.', False, ('cache', 'purge')),
    _cap('cache_rules', 'zone', 'Cache Rules · Editar', 'Regras de cache por endereço ou caminho.'),
    _cap('firewall', 'zone', 'Serviços de firewall (Firewall Services) · Editar', 'Bloquear ou desafiar IPs, redes e países.', False, ('firewall_services', 'edit')),
    _cap('waf', 'zone', 'WAF da zona (Zone WAF) · Editar', 'Regras de firewall por caminho e limite de pedidos.'),
    _cap('analytics', 'zone', 'Análise (Analytics) · Ler', 'Visitas, países, respostas e eventos de segurança.', False, ('analytics', 'read')),
    _cap('ssl', 'zone', 'SSL e certificados · Editar', 'Ver certificados e quando expiram.', False, ('ssl_and_certificates', 'edit')),
    _cap('access', 'account', 'Access: Apps and Policies · Editar', 'Exigir login por email em áreas privadas.'),
    _cap('registrar', 'account', 'Registrar: Domains · Ler', 'Validade dos domínios registados na Cloudflare.'),
    _cap('scanner', 'account', 'Scanner de URL (URL Scanner) · Editar', 'Analisar um endereço à procura de conteúdo malicioso.'),
)
ON_OFF = ('on', 'off')
SETTINGS = {
    'ssl': ('off', 'flexible', 'full', 'strict'),
    'always_use_https': ON_OFF,
    'automatic_https_rewrites': ON_OFF,
    'min_tls_version': ('1.0', '1.1', '1.2', '1.3'),
    'tls_1_3': ('on', 'off', 'zrt'),
    'opportunistic_encryption': ON_OFF,
    'security_level': ('essentially_off', 'low', 'medium', 'high', 'under_attack'),
    'browser_check': ON_OFF,
    'email_obfuscation': ON_OFF,
    'hotlink_protection': ON_OFF,
    'http3': ON_OFF,
    'early_hints': ON_OFF,
    'websockets': ON_OFF,
    'rocket_loader': ON_OFF,
    'always_online': ON_OFF,
    'development_mode': ON_OFF,
}
DNS_TYPES = ('A', 'AAAA', 'CNAME', 'TXT', 'MX')
RULE_MODES = ('block', 'managed_challenge', 'js_challenge', 'challenge', 'whitelist')
HOST = re.compile(r'(?=.{1,253}$)(?:\*\.)?(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}')
EMAIL = re.compile(r'[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}')
RECORD_ID = re.compile(r'[A-Za-z0-9-]{1,64}')
ACCESS_PREFIX = 'XDC · '
DENIED = re.compile(r'authentication error|not authorized|unauthorized|permission|HTTP 403|10000|9109', re.I)


# o que costuma ser marcado por engano: o painel não usa, e quanto menos o token puder, menor o estrago se for roubado
UNUSED = (
    ('Registrar: Domains · Administrador', 'Permite alterar e transferir os teus domínios. Deixa só «Ler».'),
    ('Zona · Zona · Editar', 'Permite apagar ou pausar o domínio. Basta «Ler».'),
    ('Access: Apps and Policies · Revogar', 'O painel nunca revoga sessões.'),
    ('Access ao nível da zona', 'O painel usa o Access ao nível da conta.'),
    ('Apps, Logs, Observability, Ativos personalizados, Controlo de versão', 'Funções antigas ou de planos Enterprise que o painel não usa.'),
    ('Proteção DDoS, Firewall de DNS, Segurança do lado do cliente, Configurações de DNS (conta)', 'A proteção DDoS é automática; as restantes são de planos pagos.'),
    ('Verificações de integridade', 'Precisam de plano pago; o painel já vigia os sites em Disponibilidade.'),
)


def template_url():
    """Abre a criação do token na Cloudflare com o nome e as permissões que a Cloudflare aceita pré-marcar."""
    keys = [{'key': c['template'][0], 'type': c['template'][1]} for c in CAPABILITIES if c['template']]
    return ('https://dash.cloudflare.com/profile/api-tokens?permissionGroupKeys=' + quote(json.dumps(keys, separators=(',', ':')), safe='')
            + '&accountId=%2A&zoneId=all&name=XDC%20Control')


@router.get('/token-guide')
def token_guide():
    return {'url': template_url(), 'capabilities': CAPABILITIES, 'unused': [{'permission': p, 'reason': r} for p, r in UNUSED]}


def _zone(name):
    z = zones.get_zone(name)
    token = store.setting('cf:token:' + name, '')
    if z.get('mode') != 'cloudflare' or not token:
        raise HTTPException(409, 'Este domínio não está ligado à Cloudflare com um token.')
    return z, token


def _permission(key):
    c = next(c for c in CAPABILITIES if c['key'] == key)
    return f"{'Conta' if c['scope'] == 'account' else 'Zona'} · {c['permission']}"


def call(key, method, path, token, **kwargs):
    """Pedido à Cloudflare; quando é recusado por falta de permissão, diz qual acrescentar ao token."""
    try:
        return zones.cf(method, path, token, **kwargs)
    except ValueError as exc:
        message = str(exc)
        if DENIED.search(message):
            message += f' Acrescenta ao token a permissão «{_permission(key)}».'
        raise ValueError(message) from None


def _try(key, method, path, token, **kwargs):
    try:
        return call(key, method, path, token, **kwargs)
    except ValueError as exc:
        raise HTTPException(409, str(exc))


def account_id(z, token):
    account = z.get('account_id')
    if not account:
        account = (call('zone', 'GET', f"/zones/{z['zone_id']}", token).get('account') or {}).get('id')
        if not account:
            raise ValueError('A Cloudflare não disse a que conta pertence este domínio.')
        zones.save_zone({**zones.get_zone(z['name']), 'account_id': account})
    return account


def graphql(token, query, variables):
    try:
        r = httpx.post(zones.CF + '/graphql', headers={'Authorization': 'Bearer ' + token}, json={'query': query, 'variables': variables}, timeout=20)
        payload = r.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ValueError('Sem ligação à Cloudflare: ' + exc.__class__.__name__) from None
    if payload.get('errors') or not r.is_success:
        message = '; '.join(e.get('message', '') for e in payload.get('errors') or []) or f'HTTP {r.status_code}'
        raise ValueError(f"A Cloudflare recusou o pedido: {message} Acrescenta ao token a permissão «{_permission('analytics')}».")
    return payload.get('data') or {}


FIELDS = '''sum { requests cachedRequests bytes cachedBytes threats pageViews
  countryMap { clientCountryName requests threats } responseStatusMap { edgeResponseStatus requests }
  contentTypeMap { edgeResponseContentTypeName requests bytes } } uniq { uniques }'''
DAILY = '''query($zone: string, $from: Date, $to: Date) { viewer { zones(filter: {zoneTag: $zone}) {
 series: httpRequests1dGroups(limit: 31, filter: {date_geq: $from, date_leq: $to}, orderBy: [date_ASC]) { dimensions { when: date } ''' + FIELDS + ''' } } } }'''
HOURLY = '''query($zone: string, $from: Time, $to: Time) { viewer { zones(filter: {zoneTag: $zone}) {
 series: httpRequests1hGroups(limit: 25, filter: {datetime_geq: $from, datetime_leq: $to}, orderBy: [datetime_ASC]) { dimensions { when: datetime } ''' + FIELDS + ''' } } } }'''
COUNTERS = ('requests', 'cachedRequests', 'bytes', 'cachedBytes', 'threats', 'pageViews')


def _ranking(groups, field, name, limit=8):
    found = {}
    for g in groups:
        for item in g['sum'].get(field) or []:
            row = found.setdefault(item.get(name), {'name': item.get(name), 'requests': 0, 'threats': 0, 'bytes': 0})
            for k in ('requests', 'threats', 'bytes'):
                row[k] += item.get(k, 0)
    return sorted(found.values(), key=lambda r: -r['requests'])[:limit]


def analytics_data(z, token, days):
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    if days <= 1:
        query, start, end = HOURLY, (now - datetime.timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ'), now.strftime('%Y-%m-%dT%H:%M:%SZ')
    else:
        query, start, end = DAILY, str(now.date() - datetime.timedelta(days=days - 1)), str(now.date())
    data = graphql(token, query, {'zone': z['zone_id'], 'from': start, 'to': end})
    groups = ((data.get('viewer') or {}).get('zones') or [{}])[0].get('series') or []
    rows = [{'date': g['dimensions']['when'], 'uniques': (g.get('uniq') or {}).get('uniques', 0), **{k: g['sum'].get(k, 0) for k in COUNTERS}} for g in groups]
    totals = {k: sum(r.get(k, 0) for r in rows) for k in (*COUNTERS, 'uniques')}
    return {'days': rows, 'totals': totals, 'hourly': days <= 1,
            'countries': _ranking(groups, 'countryMap', 'clientCountryName', 10),
            'statuses': _ranking(groups, 'responseStatusMap', 'edgeResponseStatus', 10),
            'types': _ranking(groups, 'contentTypeMap', 'edgeResponseContentTypeName')}


def missing(exc):
    """A Cloudflare responde assim quando ainda não há nenhuma regra nessa fase: não é falta de permissão."""
    return bool(re.search(r'could not find|not found|HTTP 404', str(exc), re.I))


def probe(z, token, key):
    zid = z['zone_id']
    if key == 'zone':
        call(key, 'GET', f'/zones/{zid}', token)
    elif key == 'dns':
        call(key, 'GET', f'/zones/{zid}/dns_records', token, params={'per_page': 5})
    elif key == 'tunnel':
        call(key, 'GET', f'/accounts/{account_id(z, token)}/cfd_tunnel', token, params={'per_page': 5})
    elif key == 'settings':
        call(key, 'GET', f'/zones/{zid}/settings/ssl', token)
    elif key == 'firewall':
        call(key, 'GET', f'/zones/{zid}/firewall/access_rules/rules', token, params={'per_page': 5})
    elif key == 'analytics':
        analytics_data(z, token, 1)
    elif key == 'access':
        call(key, 'GET', f'/accounts/{account_id(z, token)}/access/apps', token, params={'per_page': 5})
    elif key in ('waf', 'cache_rules'):
        phase = 'http_request_firewall_custom' if key == 'waf' else 'http_request_cache_settings'
        try:
            call(key, 'GET', f'/zones/{zid}/rulesets/phases/{phase}/entrypoint', token)
        except ValueError as exc:
            if not missing(exc):
                raise
    elif key == 'ssl':
        call(key, 'GET', f'/zones/{zid}/ssl/certificate_packs', token)
    elif key == 'registrar':
        call(key, 'GET', f'/accounts/{account_id(z, token)}/registrar/domains', token)


@router.get('/{name}/permissions')
def permissions(name: str):
    """O que o token guardado consegue ler. A escrita só se confirma quando é usada, e aí o erro diz o que falta."""
    z, token = _zone(name)

    def check(c):
        if c['key'] == 'purge':
            return {**c, 'ok': None, 'detail': 'Confirmado quando limpares o cache.'}
        if c['key'] == 'scanner':
            return {**c, 'ok': None, 'detail': 'Confirmado quando analisares um endereço.'}
        try:
            probe(z, token, c['key'])
            return {**c, 'ok': True, 'detail': ''}
        except ValueError as exc:
            if c['key'] == 'access' and re.search(r'not.?enabled|zero ?trust|enable access|9999|access\.api\.error', str(exc), re.I):
                # a conta nunca ativou o Zero Trust: não falta permissão ao token, falta ativar o serviço (plano gratuito)
                return {**c, 'ok': None, 'pending': True, 'detail': 'Por ativar: na Cloudflare abre Zero Trust e escolhe o plano gratuito. O token não precisa de mudar.'}
            return {**c, 'ok': False, 'detail': str(exc)}

    with ThreadPoolExecutor(max_workers=4) as pool:
        found = list(pool.map(check, CAPABILITIES))
    try:
        info = zones.cf('GET', '/user/tokens/verify', token)
    except ValueError:
        info = {}   # tokens da conta não respondem aqui
    expires = info.get('expires_on') if isinstance(info, dict) else None
    left = None
    if expires:
        left = (datetime.datetime.fromisoformat(expires.replace('Z', '+00:00')) - datetime.datetime.now(datetime.timezone.utc)).days
    return {'capabilities': found, 'expires_on': expires, 'days_left': left, 'auto_purge': z.get('auto_purge', True), 'tunnel': bool(z.get('tunnel'))}


# ---------------------------------------------------------------- definições
@router.get('/{name}/settings')
def settings(name: str):
    z, token = _zone(name)

    def read(key):
        try:
            return key, call('settings', 'GET', f"/zones/{z['zone_id']}/settings/{key}", token).get('value'), ''
        except ValueError as exc:
            return key, None, str(exc)

    with ThreadPoolExecutor(max_workers=4) as pool:
        found = list(pool.map(read, SETTINGS))
    values = {k: v for k, v, _ in found if v is not None}
    if not values:
        raise HTTPException(409, found[0][2] or 'A Cloudflare não devolveu definições.')
    return {'values': values, 'options': {k: SETTINGS[k] for k in values}}


class SettingIn(BaseModel):
    key: str = Field(max_length=40)
    value: str = Field(max_length=40)


@router.patch('/{name}/settings')
def setting_save(name: str, data: SettingIn):
    z, token = _zone(name)
    if data.value not in SETTINGS.get(data.key, ()):
        raise HTTPException(400, 'Definição ou valor não suportado.')
    _try('settings', 'PATCH', f"/zones/{z['zone_id']}/settings/{data.key}", token, json={'value': data.value})
    store.audit('cloudflare.setting', f'{name} · {data.key}={data.value}')
    return {'ok': True}


# ---------------------------------------------------------------- cache
class PurgeIn(BaseModel):
    urls: list[str] = Field(default_factory=list, max_length=30)


def _inside(host, name):
    return bool(host) and (host == name or host.endswith('.' + name))


@router.post('/{name}/purge')
def purge(name: str, data: PurgeIn):
    z, token = _zone(name)
    urls = [u.strip() for u in data.urls if u.strip()]
    for url in urls:
        parts = urlsplit(url)
        if parts.scheme not in ('http', 'https') or not _inside(parts.hostname, name):
            raise HTTPException(400, f'Cada endereço tem de ser completo e pertencer a {name}.')
    _try('purge', 'POST', f"/zones/{z['zone_id']}/purge_cache", token, json={'files': urls} if urls else {'purge_everything': True})
    store.audit('cloudflare.purge', f"{name} · {len(urls) or 'tudo'}")
    return {'ok': True}


class AutoPurgeIn(BaseModel):
    enabled: bool


@router.put('/{name}/auto-purge')
def auto_purge(name: str, data: AutoPurgeIn):
    z, _ = _zone(name)
    zones.save_zone({**z, 'auto_purge': data.enabled})
    store.audit('cloudflare.auto_purge', f'{name} · {data.enabled}')
    return {'ok': True}


def purge_after_deploy(site, log):
    """Depois de publicar, tira do cache da Cloudflare o que é deste endereço. Nunca faz falhar a publicação."""
    domain = site.get('domain') or ''
    if site.get('access') == 'ip' or not domain:
        return
    z = next((z for z in zones.zones_all() if z.get('mode') == 'cloudflare' and _inside(domain, z['name'])), None)
    if not z or not z.get('auto_purge', True) or not (z.get('tunnel') or z.get('proxied')):
        return
    token = store.setting('cf:token:' + z['name'], '')
    if not token:
        return
    hosts = [domain, 'www.' + domain] if domain == z['name'] else [domain]
    try:
        call('purge', 'POST', f"/zones/{z['zone_id']}/purge_cache", token, json={'hosts': hosts})
        log(f"✓ Cache da Cloudflare limpo para {', '.join(hosts)}.")
    except ValueError as exc:
        log(f'Aviso: não limpei o cache da Cloudflare. {exc}')


# ---------------------------------------------------------------- DNS
def _record(r):
    return {**{k: r.get(k) for k in ('id', 'type', 'name', 'content', 'proxied', 'ttl', 'priority')}, 'managed': str(r.get('comment') or '').startswith('XDC Control')}


@router.get('/{name}/dns')
def dns_list(name: str):
    z, token = _zone(name)
    return {'records': [_record(r) for r in _try('dns', 'GET', f"/zones/{z['zone_id']}/dns_records", token, params={'per_page': 500})]}


class DnsIn(BaseModel):
    type: str = Field(max_length=10)
    name: str = Field(max_length=253)
    content: str = Field(min_length=1, max_length=2048)
    proxied: bool = False
    priority: int | None = Field(default=None, ge=0, le=65535)


def dns_body(data: DnsIn, zone):
    kind, host, content = data.type.upper(), data.name.strip().lower().rstrip('.'), data.content.strip()
    if host in ('@', ''):
        host = zone
    elif not _inside(host, zone):
        host = f'{host}.{zone}'
    if kind not in DNS_TYPES or not (host == zone or HOST.fullmatch(host)):
        raise HTTPException(400, 'Tipo ou nome de registo inválido.')
    if any(c in content for c in '\r\n\x00'):
        raise HTTPException(400, 'Conteúdo inválido.')
    if kind in ('A', 'AAAA'):
        try:
            address = ipaddress.ip_address(content)
        except ValueError:
            raise HTTPException(400, 'Indica um endereço IP válido.')
        if address.version != (4 if kind == 'A' else 6):
            raise HTTPException(400, 'Um registo A leva IPv4 e um AAAA leva IPv6.')
        if data.proxied and not address.is_global:
            raise HTTPException(400, 'A Cloudflare não aceita um endereço privado (ou Tailscale) com o proxy ligado. Usa o Cloudflare Tunnel.')
    body = {'type': kind, 'name': host, 'content': content, 'ttl': 1}
    if kind in ('A', 'AAAA', 'CNAME'):
        body['proxied'] = data.proxied
    if kind == 'MX':
        body['priority'] = 10 if data.priority is None else data.priority
    return body


@router.post('/{name}/dns')
def dns_create(name: str, data: DnsIn):
    z, token = _zone(name)
    body = dns_body(data, name)
    _try('dns', 'POST', f"/zones/{z['zone_id']}/dns_records", token, json=body)
    store.audit('cloudflare.dns.created', f"{body['type']} {body['name']}")
    return {'ok': True}


def _existing(z, token, record):
    if not RECORD_ID.fullmatch(record):
        raise HTTPException(404, 'Registo não encontrado.')
    return _try('dns', 'GET', f"/zones/{z['zone_id']}/dns_records/{record}", token)


@router.put('/{name}/dns/{record}')
def dns_update(name: str, record: str, data: DnsIn):
    z, token = _zone(name)
    old = _existing(z, token, record)
    body = dns_body(data, name)
    if old.get('comment'):
        body['comment'] = old['comment']
    _try('dns', 'PUT', f"/zones/{z['zone_id']}/dns_records/{record}", token, json=body)
    store.audit('cloudflare.dns.updated', f"{body['type']} {body['name']}")
    return {'ok': True}


@router.delete('/{name}/dns/{record}')
def dns_delete(name: str, record: str):
    z, token = _zone(name)
    old = _existing(z, token, record)
    if z.get('tunnel') and str(old.get('content', '')).endswith('.cfargotunnel.com') and str(old.get('comment', '')).startswith('XDC Control'):
        raise HTTPException(409, 'Este registo é do Cloudflare Tunnel do painel. Usa «Registos fora do túnel» ou «Desativar túnel».')
    _try('dns', 'DELETE', f"/zones/{z['zone_id']}/dns_records/{record}", token)
    store.audit('cloudflare.dns.deleted', f"{old.get('type')} {old.get('name')} → {old.get('content')}")
    return {'ok': True}


# ---------------------------------------------------------------- regras de acesso (IP, rede, país, ASN)
def rule_target(value):
    value = value.strip()
    if re.fullmatch(r'[A-Za-z]{2}', value):
        return 'country', value.upper()
    if re.fullmatch(r'(?i)AS\d{1,10}', value):
        return 'asn', value.upper()
    try:
        if '/' in value:
            network = ipaddress.ip_network(value, strict=False)
            allowed = (16, 24) if network.version == 4 else (32, 48, 64)
            if network.prefixlen not in allowed:
                raise HTTPException(400, 'A Cloudflare aceita redes IPv4 /16 ou /24 e IPv6 /32, /48 ou /64.')
            return 'ip_range', str(network)
        address = ipaddress.ip_address(value)
        return ('ip' if address.version == 4 else 'ip6'), str(address)
    except ValueError:
        raise HTTPException(400, 'Indica um IP, uma rede, um país (PT) ou um ASN (AS13335).')


def covers_server(target, value):
    """A regra apanharia o próprio servidor (e quem está em casa atrás do mesmo endereço)?"""
    if target not in ('ip', 'ip6', 'ip_range'):
        return False
    network = ipaddress.ip_network(value, strict=False)
    for ip in [*features.server_ips(), features.external_ip()]:
        try:
            if ip and ipaddress.ip_address(ip) in network:
                return True
        except (ValueError, TypeError):
            continue
    return False


@router.get('/{name}/rules')
def rules(name: str):
    z, token = _zone(name)
    found = _try('firewall', 'GET', f"/zones/{z['zone_id']}/firewall/access_rules/rules", token, params={'per_page': 100})
    return {'rules': [{'id': r['id'], 'mode': r.get('mode'), 'target': (r.get('configuration') or {}).get('target'),
                       'value': (r.get('configuration') or {}).get('value'), 'note': r.get('notes') or ''} for r in found]}


class RuleIn(BaseModel):
    mode: str = Field(max_length=30)
    value: str = Field(min_length=2, max_length=60)
    note: str = Field(default='', max_length=200)


@router.post('/{name}/rules')
def rule_create(name: str, data: RuleIn):
    z, token = _zone(name)
    if data.mode not in RULE_MODES:
        raise HTTPException(400, 'Ação inválida.')
    target, value = rule_target(data.value)
    if data.mode != 'whitelist' and covers_server(target, value):
        raise HTTPException(409, 'Essa regra apanha o endereço público do próprio servidor: ficavas bloqueado a partir da tua rede.')
    _try('firewall', 'POST', f"/zones/{z['zone_id']}/firewall/access_rules/rules", token,
         json={'mode': data.mode, 'configuration': {'target': target, 'value': value}, 'notes': data.note or 'XDC Control'})
    store.audit('cloudflare.rule.created', f'{name} · {data.mode} {value}')
    return {'ok': True}


@router.delete('/{name}/rules/{rule}')
def rule_delete(name: str, rule: str):
    z, token = _zone(name)
    if not RECORD_ID.fullmatch(rule):
        raise HTTPException(404, 'Regra não encontrada.')
    _try('firewall', 'DELETE', f"/zones/{z['zone_id']}/firewall/access_rules/rules/{rule}", token)
    store.audit('cloudflare.rule.deleted', f'{name} · {rule}')
    return {'ok': True}


# ---------------------------------------------------------------- estatísticas
@router.get('/{name}/analytics')
def analytics(name: str, days: int = 7):
    z, token = _zone(name)
    try:
        return analytics_data(z, token, min(30, max(1, days)))
    except ValueError as exc:
        raise HTTPException(409, str(exc))


# ---------------------------------------------------------------- Cloudflare Access (login por email)
def _apps(z, token):
    try:
        account = account_id(z, token)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return account, _try('access', 'GET', f'/accounts/{account}/access/apps', token, params={'per_page': 100})


@router.get('/{name}/access')
def access_list(name: str):
    z, token = _zone(name)
    _, found = _apps(z, token)
    return {'apps': [{'id': a['id'], 'name': a.get('name'), 'domain': a.get('domain'), 'managed': str(a.get('name', '')).startswith(ACCESS_PREFIX)}
                     for a in found if _inside(str(a.get('domain', '')).split('/')[0], name)]}


class AccessIn(BaseModel):
    host: str = Field(max_length=253)
    path: str = Field(default='', max_length=120)
    emails: list[str] = Field(default_factory=list, max_length=50)
    domains: list[str] = Field(default_factory=list, max_length=20)


def access_body(data: AccessIn, zone):
    host = data.host.strip().lower()
    path = data.path.strip().strip('/')
    if not _inside(host, zone) or not HOST.fullmatch(host) or not re.fullmatch(r'[A-Za-z0-9._/*-]{0,120}', path):
        raise HTTPException(400, f'Indica um endereço de {zone} (o caminho é opcional).')
    emails = [e.strip().lower() for e in data.emails if e.strip()]
    domains = [d.strip().lower().lstrip('@') for d in data.domains if d.strip()]
    if any(not EMAIL.fullmatch(e) for e in emails) or any(not HOST.fullmatch(d) for d in domains):
        raise HTTPException(400, 'Há um email ou domínio de email inválido.')
    if not emails and not domains:
        raise HTTPException(400, 'Indica pelo menos um email ou um domínio de email que possa entrar.')
    include = [{'email': {'email': e}} for e in emails] + [{'email_domain': {'domain': d}} for d in domains]
    address = host + ('/' + path if path else '')
    return {'name': ACCESS_PREFIX + address, 'domain': address, 'type': 'self_hosted', 'session_duration': '24h',
            'policies': [{'name': 'XDC allow', 'decision': 'allow', 'include': include}]}


@router.post('/{name}/access')
def access_create(name: str, data: AccessIn):
    z, token = _zone(name)
    body = access_body(data, name)
    account, found = _apps(z, token)
    if any(a.get('domain') == body['domain'] for a in found):
        raise HTTPException(409, 'Esse endereço já está protegido.')
    _try('access', 'POST', f'/accounts/{account}/access/apps', token, json=body)
    store.audit('cloudflare.access.created', body['domain'])
    return {'ok': True}


@router.delete('/{name}/access/{app_id}')
def access_delete(name: str, app_id: str):
    z, token = _zone(name)
    account, found = _apps(z, token)
    app = next((a for a in found if a['id'] == app_id), None)
    if not app or not str(app.get('name', '')).startswith(ACCESS_PREFIX) or not _inside(str(app.get('domain', '')).split('/')[0], name):
        raise HTTPException(404, 'Só posso retirar proteções criadas pelo painel neste domínio.')
    _try('access', 'DELETE', f'/accounts/{account}/access/apps/{app_id}', token)
    store.audit('cloudflare.access.deleted', str(app.get('domain')))
    return {'ok': True}
