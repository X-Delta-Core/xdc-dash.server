# XDC Control - (c) 2026 X Delta Core - XDC-SIG:9fd32963c314b950 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Verificação de saúde por projeto: na primeira publicação de um projeto com endereço público, o painel cria sozinho um monitor
de disponibilidade (ops.py) para a página inicial e, se o projeto declarar um caminho de saúde (por exemplo /health ou /api/health),
outro para esse caminho. Só se cria se ainda não houver um monitor para esse endereço; sai quando o projeto é eliminado.

Os monitores são os de Servidor → Monitorização: os alertas (email/Telegram) e o histórico são os mesmos. Um site desligado
de propósito no painel responde com `X-XDC-Offline` e não conta como falha (ops.check_monitor).
O registo `health:sites` guarda, por projeto, os monitores criados automaticamente: se o utilizador apagar um, as publicações
seguintes não o voltam a criar."""
import re
import secrets
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import ops, store

router = APIRouter(prefix='/api')
REGISTRY = 'health:sites'
LOCAL_SUFFIXES = ('.local', '.lan', '.home', '.internal', '.localhost', '.test', '.home.arpa')
HOST = re.compile(r'[A-Za-z0-9.-]+(:\d{1,5})?')
MAX_MONITORS = 50


# ---------------------------------------------------------------- endereços
def site_host(site):
    """Nome público do projeto (sem esquema), ou None para projetos só internos ou só por IP e porta."""
    if not site or site.get('access') == 'internal':
        return None
    if site.get('access') == 'ip':
        try:
            from . import zones
            linked = zones.linked_hosts(site['id'])
        except Exception:
            linked = site.get('linked') or []
        host = linked[0] if linked else None
    else:
        host = site.get('domain')
    host = (host or '').strip().lower()
    return host if host and HOST.fullmatch(host) and '.' in host else None


def site_url(site):
    """Endereço público (https, ou http para nomes só da rede local)."""
    host = site_host(site)
    if not host:
        return None
    scheme = 'http' if host.split(':')[0].endswith(LOCAL_SUFFIXES) else 'https'
    return f'{scheme}://{host}'


def health_paths(site):
    """Caminhos de saúde que o projeto declara, como ficam no endereço público (sem o «/»)."""
    paths = []
    own = str(site.get('health_path') or site.get('health') or '').strip()
    if own.startswith('/') and own != '/':
        paths.append(own)
    for c in site.get('components') or []:
        health = str(c.get('health') or '/')
        if c.get('kind') == 'static' or health == '/' or not health.startswith('/'):
            continue
        prefix = (c.get('path') or '/').rstrip('/')
        if prefix and c.get('strip'):
            public = prefix + health          # o Nginx tira o prefixo antes de passar à aplicação
        elif not prefix or health == prefix or health.startswith(prefix + '/'):
            public = health
        else:
            continue                          # a aplicação recebe o prefixo e o caminho de saúde não o tem: não é público
        paths.append(public)
    return list(dict.fromkeys(p for p in paths if re.fullmatch(r'/[A-Za-z0-9._~/-]{0,200}', p)))


def normalize(target):
    parts = urlsplit((target or '').strip())
    return f"{parts.scheme.lower()}://{(parts.netloc or '').lower()}{parts.path.rstrip('/')}"


def _host_of(target):
    return (urlsplit(target or '').netloc or '').lower()


def local_targets(site):
    """Projetos só internos (por exemplo a API .NET atrás de outra API): vigiados no próprio servidor. Cada componente com
    porta é verificado no caminho de saúde que declara (http://127.0.0.1:5080/health); sem caminho de saúde, só se a porta
    aceita ligações (tcp). Devolve [(rótulo, endereço, tipo)]."""
    if not site or site.get('access') != 'internal' or site.get('runtime') not in ('node', 'python', 'docker', 'app'):
        return []                                         # estáticos e PHP não têm processo próprio para vigiar
    out = []
    for c in site.get('components') or []:
        port, health = c.get('port'), str(c.get('health') or '')
        if c.get('kind') == 'static' or not isinstance(port, int) or not 0 < port < 65536:
            continue
        if health.startswith('/') and health != '/' and re.fullmatch(r'/[A-Za-z0-9._~/-]{0,200}', health):
            out.append((health, f'http://127.0.0.1:{port}{health}', 'http'))
        else:
            out.append((f'porta {port}', f'127.0.0.1:{port}', 'tcp'))
    port = site.get('port')
    if not out and isinstance(port, int) and 0 < port < 65536:
        out.append((f'porta {port}', f'127.0.0.1:{port}', 'tcp'))
    return list({t: (label, t, kind) for label, t, kind in out}.values())


def wanted(site):
    """Monitores que o projeto deve ter: [(nome, endereço, tipo)]."""
    name = (site.get('name') or site['id'])[:60]
    url = site_url(site)
    if not url:
        return [(f'{name} · {label}'[:80], target, kind) for label, target, kind in local_targets(site)]
    return [(name, url + '/', 'http')] + [(f'{name} · {p}'[:80], url + p, 'http') for p in health_paths(site)]


# ---------------------------------------------------------------- registo
def registry():
    return store.setting(REGISTRY, {}) or {}


def _save_registry(value):
    store.set_setting(REGISTRY, value)


def create(site, log=lambda message: None, force=False):
    """Cria os monitores que faltam. Devolve os ids criados. Sem `force`, só na primeira vez (o registo ainda não tem o projeto)."""
    reg = registry()
    if site['id'] in reg and not force:
        return []
    targets = wanted(site)
    if not targets:
        return []
    rows = ops.monitors()
    have = {normalize(m['target']) for m in rows}
    created = []
    for name, target, kind in targets:
        if normalize(target) in have:
            log(f'Monitorização: já existe um monitor para {target}.')
            continue
        if len(rows) >= MAX_MONITORS:
            log('Monitorização: o limite de 50 monitores foi atingido; não foi criado um monitor novo.')
            break
        item = {'id': secrets.token_hex(4), 'name': name, 'kind': kind, 'target': target, 'interval': 2, 'enabled': True}
        rows.append(item)
        have.add(normalize(target))
        created.append(item['id'])
        log(f'Monitorização: {target} passa a ser verificado a cada 2 minutos (alertas quando deixar de responder).')
    if created:
        store.set_setting('ops:uptime', rows)
        store.audit('uptime.auto', f"{site['id']} · {len(created)} monitor(es)")
    reg[site['id']] = list(dict.fromkeys([*reg.get(site['id'], []), *created]))
    _save_registry(reg)
    return created


def after_deploy(site, log=print):
    """Chamado no fim de cada publicação; nunca faz falhar o deploy."""
    try:
        create(store.site(site['id']) or site, log)
    except Exception as exc:   # noqa: BLE001 - a monitorização é um extra
        log(f'Aviso: não consegui criar a monitorização ({exc}).')


def forget(site_id):
    """O projeto foi eliminado: tira os monitores criados para ele (e o seu histórico)."""
    reg = registry()
    ids = set(reg.pop(site_id, []) or [])
    if ids:
        store.set_setting('ops:uptime', [m for m in ops.monitors() if m['id'] not in ids])
        state = store.setting('ops:uptime_state', {}) or {}
        for mid in ids:
            state.pop(mid, None)
        store.set_setting('ops:uptime_state', state)
    _save_registry(reg)
    return len(ids)


def site_monitors(site):
    """Monitores do projeto: os criados para ele e quaisquer outros que vigiem o mesmo endereço."""
    own = set(registry().get(site['id'], []))
    host = site_host(site)
    return [m for m in ops.monitors() if m['id'] in own or (host and m.get('kind') == 'http' and _host_of(m['target']) == host)]


def summary(site):
    state = store.setting('ops:uptime_state', {}) or {}
    own = set(registry().get(site['id'], []))
    rows = []
    for m in site_monitors(site):
        s = state.get(m['id'], {})
        hist = s.get('history', [])
        rows.append({**m, 'auto': m['id'] in own, 'up': s.get('up'), 'since': s.get('since'), 'latency': s.get('latency'), 'detail': s.get('detail', ''),
                     'last': s.get('last'), 'history': hist[-120:], 'uptime': round(100 * sum(h[1] for h in hist) / len(hist), 2) if hist else None})
    missing = [t for _, t, _ in wanted(site) if normalize(t) not in {normalize(r['target']) for r in rows}]
    return {'url': site_url(site), 'monitors': rows, 'missing': missing, 'deployed': bool(site.get('deployed_at'))}


# ---------------------------------------------------------------- API
def _site(site_id):
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Site não encontrado.')
    return site


def _owned(site, monitor_id):
    m = next((x for x in site_monitors(site) if x['id'] == monitor_id), None)
    if not m:
        raise HTTPException(404, 'Monitor não encontrado neste projeto.')
    return m


@router.get('/sites/{site_id}/health')
def health_get(site_id: str):
    return summary(_site(site_id))


@router.post('/sites/{site_id}/health')
def health_create(site_id: str):
    site = _site(site_id)
    if not wanted(site):
        raise HTTPException(400, 'Este projeto não tem endereço público nem porta interna para vigiar.')
    created = create(site, log=lambda m: None, force=True)
    return {'ok': True, 'created': len(created), **summary(site)}


class HealthPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    target: str | None = Field(None, min_length=8, max_length=300)
    interval: int | None = Field(None, ge=1, le=60)
    enabled: bool | None = None


@router.patch('/sites/{site_id}/health/{monitor_id}')
def health_patch(site_id: str, monitor_id: str, data: HealthPatch):
    site = _site(site_id)
    m = dict(_owned(site, monitor_id))
    if data.target is not None and data.target.strip() != m['target']:
        target = data.target.strip()
        # só endereços deste projeto: quem não é administrador não pode pôr o servidor a pedir páginas de outros sítios
        if site.get('access') == 'internal':
            ports = {int(t.rsplit(':', 1)[1].split('/')[0]) for _, t, _ in local_targets(site)}
            local = re.fullmatch(r'(?:http://)?127\.0\.0\.1:(\d{1,5})(?:/[A-Za-z0-9._~/-]{0,200})?', target)
            if not local or int(local[1]) not in ports:
                raise HTTPException(400, 'O endereço tem de ser uma porta deste projeto no próprio servidor (http://127.0.0.1:<porta>/… ou 127.0.0.1:<porta>).')
        elif not re.match(r'^https?://[^\s/]+', target) or _host_of(target) != site_host(site):
            raise HTTPException(400, f'O endereço tem de ser deste projeto (http(s)://{site_host(site)}/…).')
        m['target'] = target
    for key in ('name', 'interval', 'enabled'):
        value = getattr(data, key)
        if value is not None:
            m[key] = value.strip() if isinstance(value, str) else value
    ops.uptime_save(ops.MonitorIn(**{k: m[k] for k in ('id', 'name', 'kind', 'target', 'interval', 'enabled')}))
    return {'ok': True, **summary(site)}


@router.delete('/sites/{site_id}/health/{monitor_id}')
def health_delete(site_id: str, monitor_id: str):
    site = _site(site_id)
    _owned(site, monitor_id)
    ops.uptime_delete(monitor_id)
    reg = registry()
    if monitor_id in reg.get(site_id, []):
        reg[site_id] = [x for x in reg[site_id] if x != monitor_id]
        _save_registry(reg)
    store.audit('uptime.delete', f'{site_id} · {monitor_id}')
    return {'ok': True}


@router.post('/sites/{site_id}/health/{monitor_id}/check')
def health_check(site_id: str, monitor_id: str):
    m = _owned(_site(site_id), monitor_id)
    ok, ms, detail = ops.check_monitor(m)
    return {'ok': ok, 'latency': ms, 'detail': detail}
