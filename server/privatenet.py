# XDC Keel - (c) 2026 X Delta Core - XDC-SIG:478fa84a70c2df99 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server
"""Rede privada do servidor (Definições → Rede privada): por onde tu, o teu computador e a aplicação Vigil chegam ao painel
sem o abrir à internet.

Recomendado: Tailscale. O painel instala-o e liga-o como no terminal: `tailscale up` dá um link de login, entras com a tua
conta (Google, Microsoft, GitHub, email…) e o servidor fica na tua tailnet. Também por chave de autenticação, sem browser.
Depois publica o painel por HTTPS só dentro da tailnet (Tailscale Serve). Também: NetBird, ZeroTier, a rede local ou outra
VPN (WireGuard, Headscale…). Pela rede privada o painel abre (com login e 2FA); a Vigil só funciona por ela."""
import ipaddress
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import store, system

router = APIRouter(prefix='/api/privatenet')   # só administradores (accounts.ADMIN_ONLY / ADMIN_READ)

PROVIDERS = {
    'tailscale': {'label': 'Tailscale', 'recommended': True, 'interfaces': ('tailscale',), 'ranges': ('100.64.0.0/10', 'fd7a:115c:a1e0::/48')},
    'netbird': {'label': 'NetBird', 'interfaces': ('wt', 'netbird'), 'ranges': ('100.64.0.0/10',)},
    'zerotier': {'label': 'ZeroTier', 'interfaces': ('zt',), 'ranges': ()},          # cada rede ZeroTier tem o seu intervalo: lê-se da interface
    'lan': {'label': 'Rede local', 'interfaces': (), 'ranges': ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', 'fc00::/7')},
    'other': {'label': 'Outra VPN (WireGuard, Headscale…)', 'interfaces': ('wg', 'tun'), 'ranges': ()},
}
INSTALL_SCRIPT = 'https://tailscale.com/install.sh'      # script oficial do Tailscale (repositório do pacote para a distribuição)
AUTHKEY = re.compile(r'tskey-(auth|client)-[A-Za-z0-9_-]{10,200}')
HOSTNAME = re.compile(r'[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?')
_cache = {'at': 0.0, 'value': None}


def config():
    return store.setting('privatenet', {}) or {}


def provider():
    p = config().get('provider') or 'tailscale'
    return p if p in PROVIDERS else 'tailscale'


def port():
    return int(os.environ.get('XDC_PORT', '8095'))


def addresses():
    """[(interface, ipaddress)] deste servidor, sem loopback."""
    out = []
    for entry in system.host().get('addresses', []):
        try:
            a = ipaddress.ip_address(entry['address'].split('%')[0])
        except (ValueError, KeyError):
            continue
        if not a.is_loopback:
            out.append((entry.get('interface', ''), a))
    return out


def tailscale_status():
    """Estado do Tailscale: instalado, ligado, IP 100.x, nome MagicDNS e se o HTTPS (Serve) está ativo."""
    out = {'installed': bool(shutil.which('tailscale')), 'running': False, 'ip': None, 'dns': None, 'tailnet': None, 'login_url': None, 'serve': False}
    if not out['installed'] or not system.LINUX:
        return out
    try:
        status = json.loads(system.run(['tailscale', 'status', '--json'], check=False, timeout=10) or '{}')
    except (ValueError, RuntimeError):
        return out
    me = status.get('Self') or {}
    out['running'] = status.get('BackendState') == 'Running'
    out['ip'] = next((ip for ip in me.get('TailscaleIPs') or [] if ':' not in ip), None)
    out['dns'] = (me.get('DNSName') or '').strip('.') or None
    out['tailnet'] = ((status.get('CurrentTailnet') or {}).get('Name')) or None
    out['login_url'] = status.get('AuthURL') or None
    try:
        serve = json.loads(system.run(['tailscale', 'serve', 'status', '--json'], check=False, timeout=10) or '{}')
        out['serve'] = bool((serve.get('TCP') or {}).get('443'))
    except (ValueError, RuntimeError):
        pass
    return out


def interface_address(names):
    """Primeiro IPv4 de uma interface cujo nome começa por um destes prefixos (ZeroTier zt…, NetBird wt…, WireGuard wg…)."""
    for interface, a in addresses():
        if a.version == 4 and interface.startswith(names):
            return interface, a
    return None, None


def ranges():
    """Intervalos aceites para a Vigil com o fornecedor escolhido (mais os que o administrador acrescentou)."""
    p = provider()
    found = list(PROVIDERS[p]['ranges'])
    if p in ('zerotier', 'other', 'netbird'):
        for interface, a in addresses():
            if interface.startswith(PROVIDERS[p]['interfaces']):
                for entry in system.host().get('addresses', []):
                    if entry.get('interface') == interface and entry.get('netmask'):
                        try:
                            found.append(str(ipaddress.ip_network(f"{a}/{entry['netmask']}", strict=False)))
                        except ValueError:
                            pass
    found += [c for c in (config().get('cidrs') or []) if valid_cidr(c)]
    return found


# Só estes intervalos contam como rede privada (o is_private do Python inclui intervalos de documentação, que aqui não servem).
PRIVATE = tuple(ipaddress.ip_network(n) for n in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '100.64.0.0/10', 'fc00::/7'))


def is_private_ip(a):
    return any(a.version == n.version and a in n for n in PRIVATE)


def valid_cidr(text):
    try:
        net = ipaddress.ip_network(str(text).strip(), strict=False)
    except ValueError:
        return False
    return net.prefixlen >= 8 and any(net.version == n.version and net.subnet_of(n) for n in PRIVATE)   # nunca a internet


def peer_allowed(peer):
    """O pedido vem da rede privada da Vigil? (o endereço real: já com o do proxy local resolvido em app.py)"""
    return in_ranges(peer)


_tailnet_peers = (0.0, frozenset())


def device_peer_allowed(peer):
    """For Tailscale, a CGNAT address alone is not proof of tailnet membership."""
    if provider() != 'tailscale' or not system.LINUX:
        return peer_allowed(peer)
    try:
        ip = ipaddress.ip_address((peer or '').split('%')[0])
        address = str(getattr(ip, 'ipv4_mapped', None) or ip)
    except (AttributeError, ValueError):
        return False
    global _tailnet_peers
    now = time.monotonic()
    if now >= _tailnet_peers[0]:
        try:
            data = json.loads(system.run(['tailscale', 'status', '--json'], timeout=2))
            peers = [data.get('Self') or {}, *(data.get('Peer') or {}).values()] if data.get('BackendState') == 'Running' else ()
            allowed = frozenset(ip for node in peers for ip in node.get('TailscaleIPs') or ())
        except (OSError, RuntimeError, ValueError):
            allowed = frozenset()
        _tailnet_peers = (now + 3, allowed)
    return address in _tailnet_peers[1]


def in_ranges(peer):
    try:
        a = ipaddress.ip_address((peer or '').split('%')[0])
    except ValueError:
        return False
    if a.is_loopback:
        return True
    for c in ranges():
        try:
            if a in ipaddress.ip_network(c, strict=False):
                return True
        except ValueError:
            continue
    return False


def vigil_url():
    """Endereço que vai no código QR: na rede privada, nunca na internet. None se a rede privada ainda não estiver pronta."""
    p, cfg = provider(), config()
    if cfg.get('address'):
        return cfg['address']
    if p == 'tailscale':
        ts = tailscale_status()
        if not ts['running']:
            return None
        if ts['serve'] and ts['dns']:
            return f"https://{ts['dns']}"
        bind = os.environ.get('XDC_BIND', '0.0.0.0')
        if bind not in ('0.0.0.0', '::', ts['ip']):
            return None
        return f"http://{ts['ip']}:{port()}" if ts['ip'] else None
    if p == 'lan':
        lan = next((a for i, a in addresses() if a.version == 4 and is_private_ip(a) and not str(a).startswith('100.')
                    and not re.match(r'(docker|br-|veth|virbr|tailscale|wg|tun|tap|zt|wt)', i)), None)
        return f'http://{lan}:{port()}' if lan else None
    _, a = interface_address(PROVIDERS[p]['interfaces'])
    return f'http://{a}:{port()}' if a else None


def overview():
    p = provider()
    out = {'provider': p, 'providers': [{'id': k, 'label': v['label'], 'recommended': bool(v.get('recommended'))} for k, v in PROVIDERS.items()],
           'url': vigil_url(), 'ranges': ranges(), 'cidrs': config().get('cidrs') or [], 'address': config().get('address') or '',
           'tailscale': tailscale_status()}
    for key in ('netbird', 'zerotier', 'other'):
        interface, a = interface_address(PROVIDERS[key]['interfaces'])
        out[key] = {'interface': interface, 'ip': str(a) if a else None}
    return out


def save(data):
    """Escolha do fornecedor, intervalos extra (outra VPN) e, opcionalmente, o endereço exato que a aplicação deve usar."""
    p = data.get('provider')
    if p not in PROVIDERS:
        raise ValueError('Fornecedor de rede privada desconhecido.')
    cidrs = [c.strip() for c in data.get('cidrs') or [] if str(c).strip()][:10]
    bad = [c for c in cidrs if not valid_cidr(c)]
    if bad:
        raise ValueError(f'Intervalo inválido ou público: {bad[0]}. Usa um intervalo privado (por exemplo 10.147.17.0/24).')
    address = (data.get('address') or '').strip().rstrip('/')
    if address:
        m = re.fullmatch(r'(https?)://([A-Za-z0-9.\-\[\]:]+?)(?::\d{1,5})?', address)
        if not m:
            raise ValueError('Endereço inválido. Exemplo: http://10.147.17.5:8095 ou https://servidor.tailnet.ts.net')
        host = m.group(2).strip('[]').lower()
        private = host.endswith('.ts.net')
        try:
            private = private or is_private_ip(ipaddress.ip_address(host))
        except ValueError:
            pass
        if not private:
            raise ValueError('A aplicação só fala com o servidor pela rede privada: usa um IP privado ou um nome *.ts.net.')
    panel = data.get('panel')
    if panel is None:
        panel = config().get('panel')
    saved = {'provider': p, 'cidrs': cidrs, 'address': address}
    if panel is not None:
        saved['panel'] = panel
    store.set_setting('privatenet', saved)
    return overview()


# ---------------------------------------------------------------- Tailscale: instalar, ligar, HTTPS
def install_tailscale(log):
    """Instala com o script oficial (acrescenta o repositório do Tailscale ao gestor de pacotes da distribuição)."""
    system.require_linux()
    if shutil.which('tailscale'):
        log('Tailscale já instalado.')
        return
    log('A instalar o Tailscale (script oficial de tailscale.com)…')
    script = store.DATA / 'tailscale-install.sh'
    import httpx
    response = httpx.get(INSTALL_SCRIPT, timeout=60, follow_redirects=True)
    response.raise_for_status()
    script.write_text(response.text)
    try:
        log(system.run(['sh', str(script)], timeout=900)[-1500:])
    finally:
        script.unlink(missing_ok=True)
    system.run(['systemctl', 'enable', '--now', 'tailscaled'], check=False)
    if not shutil.which('tailscale'):
        raise RuntimeError('O Tailscale não ficou instalado. Consulta o registo acima.')
    log('✓ Tailscale instalado.')


def connect_tailscale(authkey, hostname, serve, log):
    """Liga o servidor à tailnet com a chave de autenticação (a chave vai num ficheiro 0600, nunca na linha de comandos)."""
    system.require_linux()
    if not AUTHKEY.fullmatch(authkey or ''):
        raise ValueError('Chave de autenticação inválida (começa por tskey-auth-). Cria-a em login.tailscale.com → Settings → Keys.')
    if hostname and not HOSTNAME.fullmatch(hostname):
        raise ValueError('Nome inválido: só letras minúsculas, números e hífen.')
    keyfile = store.DATA / 'tailscale-authkey'
    keyfile.write_text(authkey)
    keyfile.chmod(0o600)
    try:
        args = ['tailscale', 'up', f'--auth-key=file:{keyfile}', '--accept-dns=false']   # o DNS do servidor fica como está
        if hostname:
            args.append(f'--hostname={hostname}')
        log(system.run(args, timeout=120) or 'Ligado à tailnet.')
    finally:
        keyfile.unlink(missing_ok=True)
    if serve:
        enable_serve(log)
    ts = tailscale_status()
    log(f"✓ Ligado: {ts['dns'] or ts['ip']}")


def enable_serve(log):
    """Publica o painel na tailnet por HTTPS (certificado da tailnet). Precisa de MagicDNS e HTTPS ativos na consola do Tailscale."""
    out = system.run(['tailscale', 'serve', '--bg', '--https=443', f'http://127.0.0.1:{port()}'], check=False, timeout=60)
    if not tailscale_status()['serve']:
        raise RuntimeError('O Tailscale não ativou o HTTPS. Na consola do Tailscale ativa MagicDNS e «HTTPS Certificates» '
                           '(DNS → HTTPS Certificates) e tenta outra vez. ' + (out or '')[-300:])
    log('✓ HTTPS na tailnet ativo (Tailscale Serve).')


def disable_serve(log):
    system.run(['tailscale', 'serve', '--https=443', 'off'], check=False, timeout=30)
    log('HTTPS na tailnet desligado.')


def panel_allowed():
    """O Tailscale fica reservado à API Vigil por omissão. Respeita a escolha gravada para o painel."""
    cfg = config()
    if 'panel' in cfg:
        return bool(cfg['panel'])
    return bool(cfg) and provider() != 'tailscale'


_login = {'proc': None, 'started': 0.0}


def start_login(hostname, log):
    """Como no terminal: `tailscale up` sem chave pede login no browser. Fica a correr (até 10 min) à espera que entres
    com a tua conta; o link aparece no estado (AuthURL) e no painel, com código QR."""
    install_tailscale(log)
    if hostname and not HOSTNAME.fullmatch(hostname):
        raise ValueError('Nome inválido: só letras minúsculas, números e hífen.')
    if tailscale_status()['running']:
        log('O servidor já está ligado à tailnet.')
        return
    old = _login.get('proc')
    if old and old.poll() is None:
        old.kill()
    args = ['tailscale', 'up', '--accept-dns=false', '--timeout=600s'] + ([f'--hostname={hostname}'] if hostname else [])
    _login['proc'] = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    _login['started'] = time.time()
    for _ in range(30):
        url = tailscale_status()['login_url']
        if url:
            log(f'Abre este link e entra com a tua conta do Tailscale: {url}')
            return
        time.sleep(1)
    log('O Tailscale ainda não deu o link de login. Atualiza a página dentro de momentos.')


# ---------------------------------------------------------------- rotas (Definições → Rede privada)
class SaveIn(BaseModel):
    provider: str = Field('tailscale', pattern='^(tailscale|netbird|zerotier|lan|other)$')
    cidrs: list[str] = Field([], max_length=10)
    address: str = Field('', max_length=200)
    panel: bool | None = None


@router.get('')
def overview_route():
    out = overview()
    out['panel'] = panel_allowed()
    ts = out['tailscale']
    if ts.get('login_url'):
        from . import qr
        out['login_qr'] = qr.data_uri(ts['login_url'], scale=5)
    return out


@router.post('')
def save_route(data: SaveIn):
    try:
        save(data.model_dump())
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    store.audit('privatenet.saved', f"{data.provider}{'' if panel_allowed() else ' (sem painel)'}")
    return overview_route()


class LoginIn(BaseModel):
    hostname: str = Field('', max_length=63)


def _core():
    from . import app as core
    return core


@router.post('/tailscale/login')
def tailscale_login(data: LoginIn):
    if data.hostname and not HOSTNAME.fullmatch(data.hostname):
        raise HTTPException(400, 'Nome inválido: só letras minúsculas, números e hífen.')
    store.set_setting('privatenet', {**config(), 'provider': 'tailscale'})
    store.audit('privatenet.tailscale.login', data.hostname or '(nome do servidor)')
    return _core().enqueue('privatenet.tailscale', lambda log: start_login(data.hostname, log), unique=True)


class KeyIn(BaseModel):
    authkey: str = Field(..., min_length=10, max_length=300)
    hostname: str = Field('', max_length=63)
    serve: bool = True


@router.post('/tailscale/key')
def tailscale_key(data: KeyIn):
    key = data.authkey.strip()
    if not AUTHKEY.fullmatch(key):
        raise HTTPException(400, 'Chave de autenticação inválida (começa por tskey-auth-). Cria-a em login.tailscale.com → Settings → Keys.')
    if data.hostname and not HOSTNAME.fullmatch(data.hostname):
        raise HTTPException(400, 'Nome inválido: só letras minúsculas, números e hífen.')
    store.set_setting('privatenet', {**config(), 'provider': 'tailscale'})
    store.audit('privatenet.tailscale.key', data.hostname or '(nome do servidor)')

    def perform(log):
        install_tailscale(log)
        connect_tailscale(key, data.hostname, data.serve, log)
    return _core().enqueue('privatenet.tailscale', perform, unique=True)


class ServeIn(BaseModel):
    on: bool


@router.post('/tailscale/serve')
def tailscale_serve(data: ServeIn):
    store.audit('privatenet.tailscale.serve', 'ligado' if data.on else 'desligado')
    return _core().enqueue('privatenet.serve', (lambda log: enable_serve(log)) if data.on else (lambda log: disable_serve(log)), unique=True)
