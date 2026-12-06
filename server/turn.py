# XDC Control - (c) 2026 X Delta Core - XDC-SIG:24ab55c9f7fec58f - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""0.9.1 · Servidor TURN para videochamadas (coturn), instalado e fechado pelo painel.

Nas videochamadas WebRTC os participantes ligam-se diretamente uns aos outros. Atrás de algumas redes (4G/5G, empresas, NAT
simétrico) essa ligação direta falha e é preciso um TURN que reencaminhe o áudio e o vídeo. Este módulo põe um TURN próprio no
servidor com o mínimo de superfície e de peso:

- só TURN sobre UDP na porta 3478 e numa gama pequena de portas de reencaminhamento (por omissão 40); sem STUN público
  (`no-stun`), sem TCP, sem TLS/DTLS próprios (o áudio e o vídeo já vão cifrados ponta a ponta com DTLS-SRTP: o TURN só vê
  pacotes cifrados), sem consola (`no-cli`) e sem multicast;
- sem contas fixas: só credenciais temporárias assinadas com um segredo partilhado (`use-auth-secret`). Quem as dá é a
  aplicação (ex.: o XDC Main), e só a quem está numa reunião; fora disso o TURN recusa tudo;
- não serve de ponte para dentro: os endereços privados, loopback, link-local, CGNAT, multicast e o IP do próprio servidor
  estão vedados como destino (`denied-peer-ip`), por isso ninguém o usa para chegar ao servidor ou à rede interna;
- limites: ligações por credencial, total de ligações e largura de banda por sessão, para nunca pesar no resto do servidor.

A aplicação recebe dois valores: `XDC_TURN_URLS` (ex.: turn:exemplo.pt:3478?transport=udp) e `XDC_TURN_SECRET`. Com eles gera
`username = <expira_unix>:<identificador>` e `credential = base64(HMAC-SHA1(segredo, username))`."""
import base64
import hashlib
import hmac
import ipaddress
import os
import secrets
import shutil
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import store, system

router = APIRouter(prefix='/api')

CONF = Path('/etc/turnserver.conf')
DEFAULTS_FILE = Path('/etc/default/coturn')
UNIT = 'coturn'
DEFAULT = {'enabled': False, 'host': '', 'port': 3478, 'min_port': 49160, 'max_port': 49199, 'user_quota': 12, 'total_quota': 120,
           'max_bps': 2_000_000, 'ttl': 4 * 3600}
COMMENT = 'TURN videochamadas (XDC)'
# limites e isolamento do serviço: nunca pesa no servidor nem mexe no sistema
DROPIN = Path('/etc/systemd/system/coturn.service.d/xdc.conf')
DROPIN_TEXT = '''# Managed by XDC Control: limites e isolamento do servidor TURN.
[Service]
MemoryMax=256M
CPUQuota=60%
CPUWeight=50
TasksMax=64
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX AF_NETLINK
RuntimeDirectory=turnserver
ReadWritePaths=-/var/lib/turn -/var/log/turnserver
'''
# destinos vedados: nada de rede interna nem do próprio servidor (RFC 1918, CGNAT, loopback, link-local, ULA, multicast, reservados)
DENIED = ['0.0.0.0-0.255.255.255', '10.0.0.0-10.255.255.255', '100.64.0.0-100.127.255.255', '127.0.0.0-127.255.255.255',
          '169.254.0.0-169.254.255.255', '172.16.0.0-172.31.255.255', '192.0.0.0-192.0.0.255', '192.0.2.0-192.0.2.255',
          '192.88.99.0-192.88.99.255', '192.168.0.0-192.168.255.255', '198.18.0.0-198.19.255.255', '198.51.100.0-198.51.100.255',
          '203.0.113.0-203.0.113.255', '224.0.0.0-255.255.255.255', '::1', '::ffff:0.0.0.0-::ffff:255.255.255.255',
          '64:ff9b::-64:ff9b::ffff:ffff', '100::-100::ffff:ffff:ffff:ffff', '2001:db8::-2001:db8:ffff:ffff:ffff:ffff:ffff:ffff',
          'fc00::-fdff:ffff:ffff:ffff:ffff:ffff:ffff:ffff', 'fe80::-febf:ffff:ffff:ffff:ffff:ffff:ffff:ffff', 'ff00::-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff']


def config():
    return {**DEFAULT, **(store.setting('turn:config') or {})}


def secret(create=False):
    value = store.setting('turn:secret') or ''
    if not value and create:
        value = secrets.token_urlsafe(32)
        store.set_setting('turn:secret', value)
    return value


def credentials(shared, label='teste', ttl=3600, now=None):
    """O que a aplicação faz para cada participante (aqui só para o teste do painel)."""
    username = f'{int((now or time.time()) + ttl)}:{label}'
    password = base64.b64encode(hmac.new(shared.encode(), username.encode(), hashlib.sha1).digest()).decode()
    return {'username': username, 'credential': password, 'ttl': ttl}


def _host_ips():
    from . import features
    out = set()
    try:
        out.update(features.server_ips())
    except Exception:
        pass
    for entry in system.host().get('addresses', []) if system.LINUX else []:
        out.add(str(entry.get('address', '')).split('%')[0])
    return sorted(ip for ip in out if _valid_ip(ip))


def _valid_ip(ip):
    try:
        ipaddress.ip_address(ip)
        return True
    except ValueError:
        return False


def _public(ip):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_global


def conf_text(cfg, shared, ips):
    """O ficheiro /etc/turnserver.conf inteiro (o painel é dono dele)."""
    public = [ip for ip in ips if _public(ip) and ':' not in ip]
    private = [ip for ip in ips if not _public(ip) and ':' not in ip and not ipaddress.ip_address(ip).is_loopback]
    realm = cfg.get('host') or (public[0] if public else 'xdc-turn')
    lines = ['# Managed by XDC Control: servidor TURN das videochamadas. Muda-o em Rede → Videochamadas (TURN); alterações à mão são substituídas.',
             f"listening-port={int(cfg['port'])}", 'no-tcp', 'no-tls', 'no-dtls', 'no-tcp-relay', 'no-stun', 'no-cli', 'no-multicast-peers',
             'no-rfc5780', 'no-stun-backward-compatibility', 'response-origin-only-with-rfc5780', 'fingerprint', 'use-auth-secret',
             f'static-auth-secret={shared}', f'realm={realm}', f'server-name={realm}',
             f"min-port={int(cfg['min_port'])}", f"max-port={int(cfg['max_port'])}",
             f"user-quota={int(cfg['user_quota'])}", f"total-quota={int(cfg['total_quota'])}", f"max-bps={int(cfg['max_bps'])}",
             'stale-nonce=600', 'max-allocate-lifetime=3600', 'channel-lifetime=600', 'permission-lifetime=300',
             'no-software-attribute', 'syslog', 'no-stdout-log', 'simple-log', 'pidfile=/run/turnserver/turnserver.pid',
             'proc-user=turnserver', 'proc-group=turnserver']
    if public and private:                         # atrás de um router: anuncia o IP público para o IP local
        lines.append(f'external-ip={public[0]}/{private[0]}')
    elif public:
        lines.append(f'external-ip={public[0]}')
    lines += [f'denied-peer-ip={r}' for r in DENIED]
    lines += [f'denied-peer-ip={ip}' for ip in ips]   # o próprio servidor nunca é destino
    return '\n'.join(lines) + '\n'


def urls(cfg, ips=None):
    host = cfg.get('host') or next((ip for ip in (ips if ips is not None else _host_ips()) if _public(ip) and ':' not in ip), '')
    return f"turn:{host}:{int(cfg['port'])}?transport=udp" if host else ''


def status():
    cfg = config()
    installed = system.LINUX and bool(shutil.which('turnserver'))
    active = system.run(['systemctl', 'is-active', UNIT], check=False).strip() == 'active' if installed else False
    ips = _host_ips() if system.LINUX else []
    return {'config': cfg, 'installed': installed, 'active': active, 'linux': system.LINUX, 'secret_set': bool(secret()),
            'urls': urls(cfg, ips), 'relay_ports': f"{cfg['min_port']}-{cfg['max_port']}", 'calls_capacity': max(1, (int(cfg['max_port']) - int(cfg['min_port']) + 1) // 2),
            'firewall': ['%s/udp' % cfg['port'], '%s:%s/udp' % (cfg['min_port'], cfg['max_port'])],
            'env': {'XDC_TURN_URLS': urls(cfg, ips), 'XDC_TURN_SECRET': '••••••••' if secret() else ''}}


def _firewall(cfg, allow, log):
    from . import features
    engine = features.fw_engine()
    if not engine:
        log('Sem firewall gerida (ufw/firewalld): abre à mão a porta %s/udp e as portas %s-%s/udp.' % (cfg['port'], cfg['min_port'], cfg['max_port']))
        return
    for port in (f"{cfg['port']}/udp", f"{cfg['min_port']}:{cfg['max_port']}/udp"):
        if allow:
            features.fw_apply_rule({'action': 'allow', 'port': port, 'source': 'any'}, COMMENT)
            log(f'Firewall: {port} aberta (só UDP).')
        elif engine == 'ufw':
            p, proto = port.split('/')
            system.run(['ufw', '--force', 'delete', 'allow', 'from', 'any', 'to', 'any', 'port', p, 'proto', proto], check=False)
            log(f'Firewall: {port} fechada.')
        else:
            from . import firewalld
            try:
                firewalld.remove_rule('port:' + port.replace(':', '-'))
            except Exception:
                pass
            log(f'Firewall: {port} fechada.')


def _write(path, text, mode=0o640, group='turnserver'):
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
    tmp.write_text(text, encoding='utf-8')
    os.chmod(tmp, mode)
    try:
        shutil.chown(tmp, 'root', group)
    except (LookupError, OSError):
        pass
    os.replace(tmp, path)


def apply(log=print):
    """Instala (se faltar), escreve a configuração, abre só as portas UDP e (re)arranca o serviço."""
    system.require_linux()
    cfg = config()
    if not shutil.which('turnserver'):
        log('A instalar o coturn (servidor TURN)…')
        system.install('coturn', log)
    shared = secret(create=True)
    ips = _host_ips()
    _write(CONF, conf_text(cfg, shared, ips))
    log('Configuração escrita: só UDP, sem STUN público, só credenciais temporárias, rede interna e o próprio servidor vedados.')
    if DEFAULTS_FILE.exists():                   # Debian/Ubuntu: o serviço só arranca com esta linha
        kept = [line for line in DEFAULTS_FILE.read_text().splitlines() if 'TURNSERVER_ENABLED' not in line]
        _write(DEFAULTS_FILE, '\n'.join(kept + ['TURNSERVER_ENABLED=1']) + '\n', 0o644, 'root')
    DROPIN.parent.mkdir(parents=True, exist_ok=True)
    _write(DROPIN, DROPIN_TEXT, 0o644, 'root')
    system.run(['systemctl', 'daemon-reload'], check=False)
    log('Serviço isolado: máx. 256 MB de memória e 60% de um núcleo, sem acesso a /home nem escrita no sistema.')
    _firewall(cfg, True, log)
    system.run(['systemctl', 'enable', UNIT], check=False)
    system.run(['systemctl', 'restart', UNIT], timeout=60)
    state = system.run(['systemctl', 'is-active', UNIT], check=False).strip()
    if state != 'active':
        raise RuntimeError(f'O coturn não arrancou ({state}). Vê os registos em Monitorização → Logs (unidade coturn).')
    store.set_setting('turn:config', {**cfg, 'enabled': True})
    log(f"✓ TURN ligado em {urls(cfg, ips) or 'porta %s/udp' % cfg['port']}. Copia XDC_TURN_URLS e XDC_TURN_SECRET para a aplicação das reuniões.")


def disable(log=print):
    system.require_linux()
    cfg = config()
    system.run(['systemctl', 'disable', '--now', UNIT], check=False)
    _firewall(cfg, False, log)
    DROPIN.unlink(missing_ok=True)
    system.run(['systemctl', 'daemon-reload'], check=False)
    store.set_setting('turn:config', {**cfg, 'enabled': False})
    log('✓ TURN desligado e portas fechadas. As chamadas continuam a funcionar com ligação direta.')


# ---------------------------------------------------------------- API
class TurnIn(BaseModel):
    host: str = Field('', max_length=253, pattern=r'^$|^[A-Za-z0-9.-]+$')
    port: int = Field(3478, ge=1024, le=65535)
    min_port: int = Field(49160, ge=10000, le=65000)
    max_port: int = Field(49199, ge=10000, le=65535)
    user_quota: int = Field(12, ge=1, le=100)
    total_quota: int = Field(120, ge=2, le=2000)
    max_bps: int = Field(2_000_000, ge=128_000, le=50_000_000)


def _core():
    from . import app
    return app


@router.get('/turn')
def turn_status():
    return status()


@router.post('/turn')
def turn_save(data: TurnIn):
    if data.max_port - data.min_port < 3 or data.max_port - data.min_port > 2000:
        raise HTTPException(400, 'A gama de portas de reencaminhamento tem de ter entre 4 e 2000 portas.')
    if data.min_port <= data.port <= data.max_port:
        raise HTTPException(400, 'A porta do TURN não pode estar dentro da gama de reencaminhamento.')
    store.set_setting('turn:config', {**config(), **data.model_dump()})
    store.audit('turn.config', f'{data.port}/udp · {data.min_port}-{data.max_port}')
    return _core().enqueue('turn.apply', apply, unique=True)


@router.post('/turn/disable')
def turn_disable():
    store.audit('turn.disable')
    return _core().enqueue('turn.disable', disable, unique=True)


@router.post('/turn/rotate')
def turn_rotate():
    """Segredo novo: as credenciais já dadas deixam de valer. A aplicação tem de receber o segredo novo."""
    store.set_setting('turn:secret', secrets.token_urlsafe(32))
    store.audit('turn.rotate')
    if config().get('enabled') and system.LINUX:
        return _core().enqueue('turn.apply', apply, unique=True)
    return {'ok': True}


@router.post('/turn/reveal')
def turn_reveal(request: Request):
    from fastapi.responses import JSONResponse
    from . import accounts
    user = accounts.current_user(request) or {}
    store.audit('turn.secret.revealed', actor=user.get('username') or 'admin')
    cfg = config()
    return JSONResponse({'XDC_TURN_URLS': urls(cfg), 'XDC_TURN_SECRET': secret(create=True)}, headers={'Cache-Control': 'no-store'})


class TurnLinkIn(BaseModel):
    site: str = Field(..., max_length=63)
    restart: bool = True


@router.post('/turn/link')
def turn_link(data: TurnLinkIn):
    """Escreve XDC_TURN_URLS e XDC_TURN_SECRET no `.env` de um projeto (sem os mostrar) e reinicia-o."""
    from . import deploy
    site = store.site(data.site)
    if not site:
        raise HTTPException(404, 'Projeto não encontrado.')
    value = urls(config())
    if not value:
        raise HTTPException(409, 'Ainda não há endereço público para o TURN: indica o domínio em «Endereço».')
    deploy.save_environment(site, {'XDC_TURN_URLS': value, 'XDC_TURN_SECRET': secret(create=True)}, 'merge')
    store.audit('turn.link', data.site)
    if data.restart:
        return _core().enqueue(f'site.{data.site}.restart', lambda log: deploy.restart(store.site(data.site) or site, log), unique=True)
    return {'ok': True}
