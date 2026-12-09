# XDC Keel - (c) 2026 X Delta Core - XDC-SIG:12ad91ab2f943e13 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server
"""Acesso de qualquer lugar sem IP público nem portas abertas, com o Cloudflare Tunnel.

Um servidor em casa ou no escritório está atrás de um router (muitas vezes com CGNAT) ou só tem Tailscale:
nenhum registo DNS que aponte para ele funciona na Internet. O `cloudflared` abre uma ligação de saída para a
Cloudflare e o tráfego entra por aí. Há três formas, da mais completa para a mais rápida:
  * domínio principal: o painel cria o túnel pela API, os registos CNAME e as regras (`*.domínio` e, se for
    pedido, o domínio principal e o `www`) e passa os virtual hosts para HTTP, porque o HTTPS fica na Cloudflare;
  * token colado: o túnel foi criado no painel da Cloudflare e aqui só se instala o serviço;
  * link temporário por projeto (`*.trycloudflare.com`), sem conta nem domínio, para testar de fora."""
import json
import platform
import re
import shutil
import socket
import time
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import deploy, nginx, store, system, zones

router = APIRouter(prefix='/api/tunnel')  # só administradores (accounts.ADMIN_ONLY)
UNIT = 'xdc-tunnel'
UNIT_DIR = Path('/etc/systemd/system')
BINARY = Path('/usr/local/bin/cloudflared')
RELEASE = 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-{arch}'
ARCHES = {'x86_64': 'amd64', 'amd64': 'amd64', 'aarch64': 'arm64', 'arm64': 'arm64', 'armv7l': 'arm', 'armv6l': 'arm'}
TOKEN = re.compile(r'[A-Za-z0-9_=+/-]{40,4000}')
QUICK_URL = re.compile(r'https://[a-z0-9]+(?:-[a-z0-9]+)+\.trycloudflare\.com')
ORIGIN = 'http://127.0.0.1:80'
# O cloudflared liga a partir do próprio servidor: o endereço do visitante vem no cabeçalho da Cloudflare. Só se confia
# nele em ligações locais, por isso quem entra pela rede local não o consegue falsificar.
REAL_IP = '    set_real_ip_from 127.0.0.1;\n    set_real_ip_from ::1;\n    real_ip_header CF-Connecting-IP;\n'
PERMISSION = ('O token da Cloudflare não tem permissão para túneis. Na Cloudflare: O meu perfil → Tokens de API → editar o token → '
              'carregar em «Adicionar nova política» → Conta e marcar «Cloudflare Tunnel · Editar» (mantendo «Zona · DNS · Editar»); depois volta a ativar o túnel.')


def state():
    return store.setting('tunnel:state') or {}


def covering_zone(domain):
    """Zona cujo túnel serve este nome (o próprio domínio e o www só quando foram entregues ao túnel)."""
    domain = (domain or '').lower()
    if not domain:
        return None
    for z in zones.zones_all():
        served = z.get('tunnel')
        if not served:
            continue
        name = z['name']
        if domain in (name, 'www.' + name):
            if served.get('apex'):
                return z
        elif domain.endswith('.' + name) and '.' not in domain[:-len(name) - 1]:
            return z
    return None


def covers(domain):
    return covering_zone(domain) is not None


def with_www(listen, domain):
    """No domínio principal entregue ao túnel o www também chega aqui: o virtual host tem de o aceitar."""
    z = covering_zone(domain)
    if z and z['name'] == domain and f'server_name {domain};' in listen:
        return listen.replace(f'server_name {domain};', f'server_name {domain} www.{domain};')
    return listen


# ---------------------------------------------------------------- cloudflared
def binary():
    return shutil.which('cloudflared') or (str(BINARY) if BINARY.is_file() else None)


def install_binary(log):
    found = binary()
    if found:
        return found
    arch = ARCHES.get(platform.machine().lower())
    if not arch:
        raise RuntimeError(f'Não há cloudflared para a arquitetura {platform.machine()}.')
    log('A descarregar o cloudflared da Cloudflare (GitHub oficial)…')
    part = BINARY.with_name('cloudflared.part')
    try:
        BINARY.parent.mkdir(parents=True, exist_ok=True)
        with httpx.stream('GET', RELEASE.format(arch=arch), follow_redirects=True, timeout=300) as response:
            response.raise_for_status()
            with part.open('wb') as out:
                for chunk in response.iter_bytes(1 << 16):
                    out.write(chunk)
        part.chmod(0o755)
        log(system.run([str(part), '--version']).strip())
        part.replace(BINARY)
    except (httpx.HTTPError, OSError) as exc:
        raise RuntimeError(f'Não foi possível instalar o cloudflared: {exc}') from exc
    finally:
        part.unlink(missing_ok=True)
    return str(BINARY)


def _unit(description, command, extra='', *, restart='always'):
    return f'''[Unit]
Description={description}
After=network-online.target
Wants=network-online.target

[Service]
{extra}ExecStart={command}
Restart={restart}
RestartSec=5
DynamicUser=yes
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
Environment=HOME=/tmp
MemoryMax=256M

[Install]
WantedBy=multi-user.target
'''


def _active(unit):
    if not system.LINUX or not shutil.which('systemctl'):
        return False
    try:
        return system.run(['systemctl', 'is-active', unit], check=False).strip().splitlines()[:1] == ['active']
    except RuntimeError:
        return False


def start_service(token, log):
    """O token fica num ficheiro 0600 lido pelo systemd: nunca aparece na linha de comandos nem nos registos."""
    if not TOKEN.fullmatch(token or ''):
        raise ValueError('Token do túnel inválido.')
    command = install_binary(log)
    env = store.DATA / 'tunnel.env'
    env.write_text(f'TUNNEL_TOKEN={token}\n')
    env.chmod(0o600)
    (UNIT_DIR / f'{UNIT}.service').write_text(_unit('XDC Cloudflare Tunnel', f'{command} tunnel --no-autoupdate run', f'EnvironmentFile={env.as_posix()}\n'))
    system.run(['systemctl', 'daemon-reload'])
    system.run(['systemctl', 'enable', UNIT])
    system.run(['systemctl', 'restart', UNIT])
    time.sleep(3)
    if not _active(UNIT):
        raise RuntimeError('O serviço do túnel não ficou ativo:\n' + system.run(['journalctl', '-u', UNIT, '-n', '30', '--no-pager', '-o', 'cat'], check=False))
    log('Serviço do túnel ativo (arranca sozinho com o servidor).')


def stop_service(unit, remove=True):
    system.run(['systemctl', 'disable', '--now', unit], check=False)
    if remove:
        (UNIT_DIR / f'{unit}.service').unlink(missing_ok=True)
        system.run(['systemctl', 'daemon-reload'], check=False)


# ---------------------------------------------------------------- API da Cloudflare
def _token(name):
    token = store.setting('cf:token:' + name, '')
    if not token:
        raise HTTPException(409, 'Token Cloudflare em falta. Atualiza o token deste domínio.')
    return token


def call(method, path, token, **kwargs):
    try:
        return zones.cf(method, path, token, **kwargs)
    except ValueError as exc:
        if path.startswith('/accounts/') and re.search(r'authenticat|authoriz|permission|HTTP 40[13]', str(exc), re.I):
            raise ValueError(PERMISSION) from exc
        raise


def account_of(z, token):
    account = (call('GET', f"/zones/{z['zone_id']}", token).get('account') or {}).get('id')
    if not account:
        raise ValueError(PERMISSION)
    return account


def ensure_tunnel(account, token, log):
    """Um túnel por servidor: reutiliza o que já existe (pelo nome) antes de criar outro."""
    base = f'/accounts/{account}/cfd_tunnel'
    current = state()
    if current.get('mode') == 'api' and current.get('account') not in (None, account) and any(z.get('tunnel') for z in zones.zones_all()):
        raise ValueError('Este servidor já tem um túnel noutra conta Cloudflare. Os domínios com túnel têm de estar na mesma conta.')
    name = 'xdc-' + (re.sub(r'[^a-z0-9-]+', '-', socket.gethostname().lower()).strip('-') or 'server')
    found = call('GET', base, token, params={'name': name, 'is_deleted': 'false'})
    if found:
        tunnel_id = found[0]['id']
        log(f'Túnel «{name}» já existe na conta: reutilizado.')
    else:
        tunnel_id = call('POST', base, token, json={'name': name, 'config_src': 'cloudflare'})['id']
        log(f'Túnel «{name}» criado na Cloudflare.')
    store.set_setting('tunnel:state', {'mode': 'api', 'account': account, 'id': tunnel_id, 'name': name})
    return tunnel_id


def hostnames(z):
    served = z.get('tunnel') or {}
    return ([z['name'], 'www.' + z['name']] if served.get('apex') else []) + ['*.' + z['name']]


def push_ingress(account, tunnel_id, token, log):
    rules = [{'hostname': host, 'service': ORIGIN} for z in zones.zones_all() if z.get('tunnel') for host in hostnames(z)]
    call('PUT', f'/accounts/{account}/cfd_tunnel/{tunnel_id}/configurations', token, json={'config': {'ingress': rules + [{'service': 'http_status:404'}]}})
    log('Regras do túnel atualizadas: ' + (', '.join(r['hostname'] for r in rules) or 'nenhuma'))


def _addresses():
    own = {a['address'].split('%')[0] for a in system.host().get('addresses', [])}
    from . import features
    return own | set(features.server_ips())


def dns_plan(records, name, apex, target):
    """O que muda no DNS. Só se tocam registos A, AAAA e CNAME dos nomes entregues ao túnel: o email (MX, TXT) fica igual."""
    own = _addresses()
    plan = []
    for host in ([name, 'www.' + name] if apex else []) + ['*.' + name]:
        existing = [r for r in records if r['name'] == host and r['type'] in ('A', 'AAAA', 'CNAME')]
        if len(existing) == 1 and existing[0]['type'] == 'CNAME' and existing[0]['content'] == target:
            continue
        foreign = [r for r in existing if r['content'] not in own and not r['content'].endswith('.cfargotunnel.com')]
        plan.append({'host': host, 'remove': existing, 'foreign': foreign})
    return plan


def apply_dns(z, token, plan, target, log):
    base = f"/zones/{z['zone_id']}/dns_records"
    served = z['tunnel']
    for step in plan:
        removed = []
        try:
            for record in step['remove']:
                call('DELETE', f"{base}/{record['id']}", token)
                removed.append(record)
                log(f"DNS: retirado {record['type']} {record['name']} → {record['content']}")
            made = call('POST', base, token, json={'type': 'CNAME', 'name': step['host'], 'content': target, 'ttl': 1, 'proxied': True, 'comment': 'XDC Control tunnel'})
        except ValueError:
            for record in removed:   # nunca deixar um nome sem registo: repõe o que lá estava
                call('POST', base, token, json=_original(record))
            raise
        served.setdefault('created', []).append(made['id'])
        served.setdefault('replaced', []).extend(_original(r) for r in step['remove'] if not r['content'].endswith('.cfargotunnel.com'))
        zones.save_zone(z)
        log(f"DNS: CNAME {step['host']} → túnel (com proxy)")


def _original(record):
    return {k: record[k] for k in ('type', 'name', 'content', 'proxied', 'ttl') if record.get(k) is not None}


def republish(z, log):
    """Reescreve os virtual hosts do domínio. Com túnel ficam em HTTP (o HTTPS é da Cloudflare); sem túnel voltam ao normal."""
    for d in zones.subdomains(z['name']):
        edge = covers(d['name'])
        if d['target'] == 'folder' and d.get('path') and not Path(d['path']).exists():
            Path(d['path']).mkdir(parents=True, mode=0o755)
            (Path(d['path']) / 'index.html').write_text(zones.PLACEHOLDER.format(name=d['name']))
        if d['target'] == 'site' and not store.site(d.get('site')):
            continue
        try:
            nginx.write(f"xdc-sub--{d['name']}", nginx.server([d['name']], zones._body(d), f"sub-{d['name']}"))
        except (OSError, RuntimeError, ValueError) as exc:   # um subdomínio com problema não pode impedir os outros
            log(f"Aviso: {d['name']} ficou como estava ({exc}).")
            continue
        if edge:
            d.update(status='active', https=True, proxied=True, tunnel=True)
        else:
            d.pop('tunnel', None)
        store.execute('INSERT OR REPLACE INTO domains VALUES (?,?)', (d['name'], json.dumps(d)))
        log(f"{d['name']}: virtual host atualizado.")
    for site in store.sites():
        domain = site.get('domain') or ''
        if site.get('access') != 'ip' and site.get('deployed_at') and (domain == z['name'] or domain.endswith('.' + z['name'])):
            path = nginx.CONF / f"xdc-{site['id']}.conf"
            if path.exists() and (covers(domain) or 'managed by Certbot' not in path.read_text()):
                try:
                    deploy._replace_vhost(path, deploy.nginx_text(site))
                    log(f'{domain}: virtual host do projeto atualizado.')
                except (OSError, RuntimeError, ValueError) as exc:
                    log(f'Aviso: {domain} ficou como estava ({exc}).')


def _drop_subdomain_records(z, token, log):
    """Registos próprios de cada subdomínio sobrepõem-se ao wildcard do túnel: os que o painel criou saem."""
    for d in zones.subdomains(z['name']):
        for record in d.pop('records', []) or []:
            try:
                call('DELETE', f"/zones/{z['zone_id']}/dns_records/{record}", token)
            except ValueError as exc:
                log(f'Aviso: {exc}')
        store.execute('INSERT OR REPLACE INTO domains VALUES (?,?)', (d['name'], json.dumps(d)))


def _ensure_nginx(log):
    if not shutil.which('nginx'):
        system.install('nginx', log)


# ---------------------------------------------------------------- rotas
@router.get('')
def overview():
    current = state()
    return {'installed': bool(binary()), 'running': _active(UNIT), 'mode': current.get('mode'), 'name': current.get('name'),
            'zones': [{'name': z['name'], 'apex': bool((z.get('tunnel') or {}).get('apex')), 'hosts': hostnames(z)} for z in zones.zones_all() if z.get('tunnel')]}


def _cloudflare_zone(name):
    z = zones.get_zone(name)
    if z['mode'] != 'cloudflare':
        raise HTTPException(400, 'Liga este domínio no modo Cloudflare para o painel gerir o túnel (ou cola o token de um túnel criado na Cloudflare).')
    return z


@router.get('/zones/{name}/preview')
def preview(name: str, apex: bool = False):
    z = _cloudflare_zone(name)
    try:
        records = call('GET', f"/zones/{z['zone_id']}/dns_records", _token(name), params={'per_page': 500})
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    plan = dns_plan(records, name, apex, 'novo.cfargotunnel.com')
    return {'changes': [{'host': s['host'], 'remove': [f"{r['type']} {r['content']}" for r in s['remove']], 'foreign': bool(s['foreign'])} for s in plan]}


class EnableIn(BaseModel):
    apex: bool = False
    replace_wildcard: bool = False


@router.post('/zones/{name}')
def enable(name: str, data: EnableIn):
    z = _cloudflare_zone(name)
    token = _token(name)

    def perform(log):
        system.require_linux()
        _ensure_nginx(log)
        account = account_of(z, token)
        tunnel_id = ensure_tunnel(account, token, log)
        target = f'{tunnel_id}.cfargotunnel.com'
        fresh = zones.get_zone(name)
        previous = fresh.get('tunnel') or {}
        apex = data.apex or bool(previous.get('apex'))
        records = call('GET', f"/zones/{fresh['zone_id']}/dns_records", token, params={'per_page': 500})
        plan = dns_plan(records, name, apex, target)
        if any(s['host'].startswith('*.') and s['foreign'] for s in plan) and not data.replace_wildcard:
            raise RuntimeError(f'O registo *.{name} aponta para outro servidor. Confirma a substituição ao ativar o túnel.')
        start_service(call('GET', f'/accounts/{account}/cfd_tunnel/{tunnel_id}/token', token), log)
        fresh['tunnel'] = {**previous, 'apex': apex}
        fresh.pop('wildcard_cert', None)
        zones.save_zone(fresh)
        push_ingress(account, tunnel_id, token, log)
        apply_dns(fresh, token, plan, target, log)
        fresh['wildcard'] = True
        zones.save_zone(fresh)
        _drop_subdomain_records(fresh, token, log)
        republish(fresh, log)
        for _ in range(12):
            status = call('GET', f'/accounts/{account}/cfd_tunnel/{tunnel_id}', token).get('status')
            if status == 'healthy':
                log('✓ Túnel ligado à Cloudflare.')
                break
            time.sleep(5)
        else:
            log('Aviso: a Cloudflare ainda não vê o túnel ligado. Confirma que o servidor pode sair para a porta 7844.')
        log(f'Pronto: qualquer subdomínio de {name} fica online com HTTPS, sem IP público nem portas abertas.')

    store.audit('tunnel.enabled', name + (' · domínio principal' if data.apex else ''))
    return zones._core().enqueue(f'tunnel.{name}.enable', perform)


@router.delete('/zones/{name}')
def disable(name: str):
    z = zones.get_zone(name)
    served = z.get('tunnel')
    if not served:
        raise HTTPException(404, 'Este domínio não usa o túnel.')

    def perform(log):
        system.require_linux()
        fresh = zones.get_zone(name)
        record = fresh.pop('tunnel', {})
        if not record.get('manual'):
            token = _token(name)
            base = f"/zones/{fresh['zone_id']}/dns_records"
            for host in list(record.get('hosts') or {}):
                try:
                    restore_host({**fresh, 'tunnel': record}, host, token, log, save=False)
                except ValueError as exc:
                    log(f'Aviso: {host}: {exc}')
            for rid in record.get('created', []):
                try:
                    call('DELETE', f'{base}/{rid}', token)
                except ValueError as exc:
                    log(f'Aviso: {exc}')
            for original in record.get('replaced', []):
                try:
                    call('POST', base, token, json=original)
                    log(f"DNS reposto: {original['type']} {original['name']} → {original['content']}")
                except ValueError as exc:
                    log(f'Aviso: {exc}')
            fresh['wildcard'] = any(r['name'].startswith('*.') for r in record.get('replaced', []))
            zones.save_zone(fresh)
            current = state()
            if current.get('id'):
                push_ingress(current['account'], current['id'], token, log)
        else:
            zones.save_zone(fresh)
        republish(fresh, log)
        if not any(x.get('tunnel') for x in zones.zones_all()):
            stop_service(UNIT)
            (store.DATA / 'tunnel.env').unlink(missing_ok=True)
            log('Nenhum domínio usa o túnel: serviço parado.')

    store.audit('tunnel.disabled', name)
    return zones._core().enqueue(f'tunnel.{name}.disable', perform)


class ManualIn(BaseModel):
    token: str = Field(min_length=40, max_length=4200)
    zone: str = ''
    apex: bool = True


@router.post('/token')
def manual(data: ManualIn):
    """Túnel criado no painel da Cloudflare: aqui instala-se o serviço; os nomes públicos configuram-se lá."""
    token = data.token.strip().split()[-1] if data.token.strip() else ''   # aceita também o comando completo colado
    if not TOKEN.fullmatch(token):
        raise HTTPException(400, 'Cola o token do túnel (o texto longo no comando «cloudflared service install …»).')
    if data.zone:
        zones.get_zone(data.zone)

    def perform(log):
        system.require_linux()
        _ensure_nginx(log)
        start_service(token, log)
        store.set_setting('tunnel:state', {'mode': 'token'})
        if data.zone:
            z = zones.get_zone(data.zone)
            z['tunnel'] = {'manual': True, 'apex': data.apex}
            z['wildcard'] = True
            zones.save_zone(z)
            republish(z, log)
        log(f'No painel da Cloudflare → Zero Trust → Networks → Tunnels → Public hostnames, aponta «*.{data.zone or "o-teu-domínio"}» para {ORIGIN} e cria o CNAME correspondente.')

    store.audit('tunnel.token', data.zone or 'sem domínio')
    return zones._core().enqueue('tunnel.token', perform)


# ---------------------------------------------------------------- nomes com registo próprio
def _api_zone(name):
    z = _cloudflare_zone(name)
    if not z.get('tunnel') or z['tunnel'].get('manual'):
        raise HTTPException(409, 'Ativa primeiro o Cloudflare Tunnel deste domínio.')
    return z


def served_here(host):
    """Há um projeto publicado ou um subdomínio com este nome neste servidor?"""
    if any(s.get('domain') == host and s.get('access') != 'ip' and s.get('deployed_at') for s in store.sites()):
        return True
    return any(d['name'] == host and d.get('status') == 'active' for d in zones.subdomains())


def overrides(records, z):
    """Registos próprios que passam à frente do wildcard do túnel (por exemplo `api` ainda no alojamento antigo)."""
    name, moved = z['name'], (z.get('tunnel') or {}).get('hosts') or {}
    found = {}
    for r in records:
        host = r['name']
        if r['type'] not in ('A', 'AAAA', 'CNAME') or not host.endswith('.' + name) or host.startswith(('*.', 'www.')):
            continue
        if '.' in host[:-len(name) - 1] or r['content'].endswith('.cfargotunnel.com'):
            continue
        found.setdefault(host, []).append(f"{r['type']} {r['content']}")
    out = [{'host': h, 'records': found[h], 'ready': served_here(h), 'moved': False} for h in sorted(found)]
    return out + [{'host': h, 'records': [f"{r['type']} {r['content']}" for r in moved[h]['replaced']], 'ready': True, 'moved': True} for h in sorted(moved)]


@router.get('/zones/{name}/hosts')
def hosts(name: str):
    z = _api_zone(name)
    try:
        records = call('GET', f"/zones/{z['zone_id']}/dns_records", _token(name), params={'per_page': 500})
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return {'hosts': overrides(records, z)}


class HostIn(BaseModel):
    host: str = Field(max_length=253)


def _host_of(z, host):
    host = host.strip().lower()
    label = host[:-len(z['name']) - 1] if host.endswith('.' + z['name']) else ''
    if not zones.LABEL.fullmatch(label) or '.' in label or label == 'www':
        raise HTTPException(400, 'Indica um subdomínio de um nível deste domínio.')
    return host


@router.post('/zones/{name}/hosts')
def move_host(name: str, data: HostIn):
    """Passa um nome para este servidor: troca o seu registo pelo do túnel, guardando o antigo para poder voltar atrás."""
    z = _api_zone(name)
    host = _host_of(z, data.host)
    if not served_here(host):
        raise HTTPException(409, f'Publica primeiro o projeto em {host}: senão o endereço deixava de responder.')
    token = _token(name)

    def perform(log):
        fresh = zones.get_zone(name)
        target = f"{state()['id']}.cfargotunnel.com"
        records = call('GET', f"/zones/{fresh['zone_id']}/dns_records", token, params={'per_page': 500})
        existing = [r for r in records if r['name'] == host and r['type'] in ('A', 'AAAA', 'CNAME')]
        if not existing or all(r['content'] == target for r in existing):
            log(f'{host} já entra pelo túnel.')
            return
        base = f"/zones/{fresh['zone_id']}/dns_records"
        removed = []
        try:
            for record in existing:
                call('DELETE', f"{base}/{record['id']}", token)
                removed.append(record)
                log(f"DNS: retirado {record['type']} {host} → {record['content']}")
            made = call('POST', base, token, json={'type': 'CNAME', 'name': host, 'content': target, 'ttl': 1, 'proxied': True, 'comment': 'XDC Control tunnel'})
        except ValueError:
            for record in removed:
                call('POST', base, token, json=_original(record))
            raise
        fresh['tunnel'].setdefault('hosts', {})[host] = {'created': made['id'], 'replaced': [_original(r) for r in removed]}
        zones.save_zone(fresh)
        log(f'✓ {host} passa a entrar pelo túnel deste servidor.')

    store.audit('tunnel.host', host)
    return zones._core().enqueue(f'tunnel.{host}.move', perform, unique=True)


def restore_host(z, host, token, log, save=True):
    saved = z['tunnel']['hosts'].pop(host)
    base = f"/zones/{z['zone_id']}/dns_records"
    call('DELETE', f"{base}/{saved['created']}", token)
    for original in saved['replaced']:
        call('POST', base, token, json=original)
        log(f"DNS reposto: {original['type']} {host} → {original['content']}")
    if save:
        zones.save_zone(z)


@router.delete('/zones/{name}/hosts/{host}')
def return_host(name: str, host: str):
    z = _api_zone(name)
    host = _host_of(z, host)
    if host not in ((z['tunnel'].get('hosts')) or {}):
        raise HTTPException(404, 'Este nome não foi movido pelo painel.')
    token = _token(name)

    def perform(log):
        restore_host(zones.get_zone(name), host, token, log)

    store.audit('tunnel.host.restored', host)
    return zones._core().enqueue(f'tunnel.{host}.restore', perform, unique=True)


class TokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=300)


@router.post('/zones/{name}/token')
def replace_token(name: str, data: TokenIn):
    z = _cloudflare_zone(name)
    token = data.token.strip()
    try:
        found = zones.cf('GET', '/zones', token, params={'name': name})
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    if not found or found[0]['id'] != z['zone_id']:
        raise HTTPException(400, 'Este token não vê esta zona.')
    store.set_setting('cf:token:' + name, token)
    store.audit('zone.token', name)
    return {'ok': True}


# ---------------------------------------------------------------- link público temporário
def quick_unit(site_id):
    return f'xdc-quick-{site_id}'


def quick_status(site_id):
    saved = store.setting('tunnel:quick:' + site_id) or {}
    active = bool(saved) and _active(quick_unit(site_id))
    return {'active': active, 'url': saved.get('url') if active else None, 'started': saved.get('started') if active else None}


def quick_origin(site):
    if site.get('access') == 'internal':
        raise ValueError('Este projeto é só interno: não se cria um link público para ele.')
    if site.get('access') == 'preview':
        raise ValueError('Projeto em pré-visualização: usa «Links de pré-visualização» na página do projeto para criar um link temporário.')
    if site.get('access') == 'ip':
        return f"--url http://127.0.0.1:{int(site['ip_port'])}"
    domain = site['domain']
    if not deploy.DOMAIN.fullmatch(domain):
        raise ValueError('Domínio inválido.')
    conf = nginx.CONF / f"xdc-{site['id']}.conf"
    if conf.exists() and 'managed by Certbot' in conf.read_text():
        return f'--url https://127.0.0.1:443 --no-tls-verify --http-host-header {domain}'
    return f'--url http://127.0.0.1:80 --http-host-header {domain}'


def stop_quick(site_id):
    if system.LINUX and (UNIT_DIR / f'{quick_unit(site_id)}.service').exists():
        stop_service(quick_unit(site_id))
    store.execute('DELETE FROM settings WHERE key=?', ('tunnel:quick:' + site_id,))


@router.post('/quick/{site_id}')
def quick_start(site_id: str):
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Site não encontrado.')
    if not site.get('deployed_at'):
        raise HTTPException(409, 'Publica o projeto antes de criar um link público.')

    def perform(log):
        system.require_linux()
        command = install_binary(log)
        unit = quick_unit(site_id)
        (UNIT_DIR / f'{unit}.service').write_text(_unit(f'XDC link público temporário de {site_id}', f'{command} tunnel --no-autoupdate {quick_origin(site)}'))
        system.run(['systemctl', 'daemon-reload'])
        since = int(time.time()) - 1
        system.run(['systemctl', 'restart', unit])
        log('A pedir um endereço público à Cloudflare…')
        for _ in range(30):
            time.sleep(2)
            found = QUICK_URL.findall(system.run(['journalctl', '-u', unit, '--since', f'@{since}', '--no-pager', '-o', 'cat'], check=False))
            if found:
                store.set_setting('tunnel:quick:' + site_id, {'url': found[-1], 'started': time.time()})
                log(f'✓ Link público: {found[-1]}')
                log('É temporário: muda se for desligado ou se o servidor reiniciar. Para um endereço fixo usa um domínio com túnel.')
                return
        output = system.run(['journalctl', '-u', unit, '-n', '20', '--no-pager', '-o', 'cat'], check=False)
        stop_service(unit)
        raise RuntimeError('A Cloudflare não devolveu um endereço:\n' + output)

    store.audit('tunnel.quick', site_id)
    return zones._core().enqueue(f'site.{site_id}.share', perform, unique=True)


@router.delete('/quick/{site_id}')
def quick_stop(site_id: str):
    if not store.site(site_id):
        raise HTTPException(404, 'Site não encontrado.')
    if system.LINUX:
        system.require_linux()
    stop_quick(site_id)
    store.audit('tunnel.quick.stopped', site_id)
    return {'ok': True}


# ---------------------------------------------------------------- endereços de um projeto
def site_addresses(site):
    """Todos os endereços por onde se chega ao projeto, cada um com quem o consegue abrir."""
    from . import features
    reach = features.reachability()
    out = []
    if site.get('access') == 'ip':
        port = site.get('ip_port')
        for kind, label, hint, ip in (
                ('public', 'Internet', 'Funciona de qualquer lugar se a firewall deixar passar a porta.', reach['public']),
                ('lan', 'Rede local', 'Só para quem está na mesma rede que o servidor.', reach['lan']),
                ('tailscale', 'Tailscale', 'De qualquer lugar, em aparelhos ligados à tua rede Tailscale.', reach['tailscale'])):
            if ip:
                out.append({'kind': kind, 'label': label, 'hint': hint, 'url': f'http://{ip}:{port}'})
    for host in zones.linked_hosts(site['id']):
        out.insert(0, {'kind': 'subdomain', 'label': 'Subdomínio', 'hint': 'Ligado a este projeto' + (' pelo Cloudflare Tunnel, de qualquer lugar.' if covers(host) else '.'),
                       'url': 'https://' + host, 'host': host, 'linked': True, 'can_primary': site.get('access') == 'ip' and covers(host)})
    if site.get('access') != 'ip' and site.get('domain'):
        edge = covers(site['domain'])
        out.append({'kind': 'tunnel' if edge else 'domain', 'label': 'Domínio', 'url': ('https://' if edge else 'http://') + site['domain'],
                    'hint': 'Pelo Cloudflare Tunnel, de qualquer lugar.' if edge else ('O servidor não tem IP público: ativa o Cloudflare Tunnel em Domínios e SSL.' if reach['behind_nat'] else 'Depende do DNS apontar para este servidor.')})
    quick = quick_status(site['id'])
    if quick['active']:
        out.insert(0, {'kind': 'quick', 'label': 'Link público temporário', 'hint': 'De qualquer lugar; muda se for desligado ou se o servidor reiniciar.', 'url': quick['url']})
    return {'list': out, 'quick': quick, 'behind_nat': reach['behind_nat']}
