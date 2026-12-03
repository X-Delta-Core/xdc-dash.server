# XDC Control - (c) 2026 X Delta Core - XDC-SIG:1922a8f6e6cc04ae - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Acesso por serviço: em vez de regras soltas, cada porta em uso com «quem lhe pode chegar» e um clique para mudar.
Funciona com UFW e firewalld. O SSH e o caminho por onde estás ligado ao painel nunca são cortados."""
import ipaddress
import os
import re
import shlex
import socket

import psutil
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import discovery, firewalld, store, system

router = APIRouter(prefix='/api')
SERVICE_PORTS = {'ssh': '22/tcp', 'http': '80/tcp', 'https': '443/tcp'}
VIRTUAL = re.compile(r'(lo|docker|br-|veth|virbr|tailscale|wg|tun|tap)')


def _core():
    from . import app
    return app


def _features():
    from . import features
    return features


def ufw_added(text):
    """Regras guardadas (`ufw show added`): é a única forma de as ver com a firewall desligada."""
    rules = []
    for line in text.splitlines():
        if not line.startswith('ufw '):
            continue
        try:
            words = shlex.split(line)[1:]
        except ValueError:
            continue
        comment = ''
        if 'comment' in words:
            at = words.index('comment')
            comment, words = ' '.join(words[at + 1:]), words[:at]
        if not words or words[0] not in ('allow', 'deny', 'reject', 'limit'):
            continue
        rest = [w for w in words[1:] if w != 'in']
        value = lambda key: rest[rest.index(key) + 1] if key in rest and rest.index(key) + 1 < len(rest) else None
        if 'port' in rest:
            to = value('port') + (f"/{value('proto')}" if value('proto') else '')
        else:
            to = rest[0] if rest else ''
        source = value('from')
        rules.append({'n': len(rules) + 1, 'to': to, 'action': words[0].upper(), 'from': 'Anywhere' if source in (None, 'any') else source, 'comment': comment, 'spec': words})
    return rules


def local_networks():
    """Redes locais a que o servidor está ligado, por exemplo 192.168.1.0/24."""
    found = []
    try:
        interfaces = psutil.net_if_addrs()
    except OSError:
        return found
    for name, rows in interfaces.items():
        if VIRTUAL.match(name):
            continue
        for a in rows:
            if a.family != socket.AF_INET or not a.netmask:
                continue
            try:
                net = ipaddress.ip_network(f'{a.address}/{a.netmask}', strict=False)
            except ValueError:
                continue
            if net.is_private and not net.is_loopback and not net.is_link_local and net.prefixlen >= 8 and str(net) not in found:
                found.append(str(net))
    return found


def matches(rule, port, proto):
    to = rule['to'].replace(' (v6)', '').split(' ')[0].lower()
    to = SERVICE_PORTS.get(to, to)
    if to in (str(port), f'{port}/{proto}'):
        return True
    ranged = re.fullmatch(r'(\d+)[:-](\d+)/(tcp|udp)', to)
    return bool(ranged) and ranged[3] == proto and int(ranged[1]) <= port <= int(ranged[2])


def level(rules, port, proto, active, incoming, networks):
    if not active:
        return 'open'
    found = [r for r in rules if matches(r, port, proto)]
    anywhere = lambda r: r['from'].replace(' (v6)', '').lower() in ('anywhere', 'any')
    allowed = [r for r in found if r['action'] in ('ALLOW', 'LIMIT')]
    if any(anywhere(r) for r in allowed):
        return 'all'
    if allowed:
        def local(source):
            try:
                net = ipaddress.ip_network(source, strict=False)
                return any(net.version == 4 and net.subnet_of(ipaddress.ip_network(n)) and net.prefixlen < 32 for n in networks)
            except ValueError:
                return False
        return 'lan' if any(local(r['from']) for r in allowed) else 'some'
    if any(r['action'] in ('DENY', 'REJECT') and anywhere(r) for r in found):
        return 'none'
    return 'all' if incoming == 'allow' else 'none'


@router.get('/firewall/services')
def services(request: Request):
    features = _features()
    fw, networks = features.firewall_view(), local_networks()
    containers = {}
    for app in discovery.snapshot()['apps']:
        for c in app['containers']:
            for p in c['published']:
                containers[p['port']] = c['name']
    ssh, panel = features.ssh_port(), int(os.environ.get('XDC_PORT', '8095'))
    rows = {}
    for p in features.ports():
        proto = p['proto'].lower()
        key = (p['port'], proto)
        exposure = p['exposure']
        access = 'local' if exposure in ('local', 'tunnel') else 'docker' if exposure == 'docker' else level(fw['rules'], p['port'], proto, fw['active'], fw['defaults'].get('incoming'), networks)
        container = containers.get(p['port']) if exposure == 'docker' or p['process'].startswith('docker') else None
        name = container or ('SSH' if p['port'] == ssh else 'XDC Control' if p['port'] == panel else features.KNOWN.get(p['port']) or p['process'])
        row = {'port': p['port'], 'proto': proto, 'process': p['process'], 'name': name, 'address': p['address'], 'access': access, 'container': container,
               'locked': 'ssh' if p['port'] == ssh and proto == 'tcp' else None}
        order = {'local': 0, 'none': 1, 'some': 2, 'lan': 3, 'open': 4, 'all': 5, 'docker': 6}
        if key not in rows or order[access] > order[rows[key]['access']]:
            rows[key] = row
    return {'services': sorted(rows.values(), key=lambda r: (r['access'] == 'local', r['port'])), 'engine': fw['engine'], 'active': fw['active'],
            'networks': networks, 'your_ip': request.client.host if request.client else ''}


def sources(access, networks, me):
    if access == 'all':
        return ['any']
    if access == 'lan':
        if not networks:
            raise HTTPException(409, 'Não encontrei nenhuma rede local neste servidor.')
        return networks
    if access == 'me':
        try:
            return [str(ipaddress.ip_address(me))]
        except ValueError:
            raise HTTPException(409, 'Não consegui identificar o teu endereço.')
    return []


def keeps_me(allowed, me):
    try:
        address = ipaddress.ip_address(me)
    except ValueError:
        return False
    return address.is_loopback or any(s == 'any' or address in ipaddress.ip_network(s, strict=False) for s in allowed)


class AccessIn(BaseModel):
    port: int = Field(ge=1, le=65535)
    proto: str = Field(pattern=r'^(tcp|udp)$')
    access: str = Field(pattern=r'^(all|lan|me|none)$')


def remove_rules(engine, rules, port, proto):
    exact = {str(port), f'{port}/{proto}'}
    for r in reversed(rules):
        to = r['to'].replace(' (v6)', '').split(' ')[0].lower()
        if SERVICE_PORTS.get(to, to) not in exact:   # intervalos e perfis mais largos ficam como estão
            continue
        if engine == 'firewalld':
            firewalld.remove_rule(r['key'])
        elif r.get('spec'):
            system.run(['ufw', '--force', 'delete', *r['spec']])
        else:
            system.run(['ufw', '--force', 'delete', str(r['n'])])


@router.post('/firewall/access')
def set_access(data: AccessIn, request: Request):
    system.require_linux()
    features = _features()
    engine = features.fw_engine()
    if not engine:
        raise HTTPException(409, 'Nenhuma firewall gerida (UFW ou firewalld) está instalada.')
    if data.port == features.ssh_port() and data.proto == 'tcp':
        raise HTTPException(400, 'Recusado: a porta do SSH não se altera aqui, para não ficares sem acesso ao servidor.')
    me = request.client.host if request.client else ''
    allowed = sources(data.access, local_networks(), me)
    if data.port == int(os.environ.get('XDC_PORT', '8095')) and not keeps_me(allowed, me):
        raise HTTPException(400, 'Recusado: ficavas sem acesso ao painel. Escolhe uma opção que inclua o teu endereço, ou acede por túnel SSH.')
    port = f'{data.port}/{data.proto}'

    def perform(log):
        # números do UFW mudam a cada remoção: relê-se a lista até não sobrar nenhuma regra desta porta
        for _ in range(40):
            current = [r for r in features.firewall()['rules'] if r['to'].replace(' (v6)', '').split(' ')[0].lower() in (str(data.port), port)
                       or SERVICE_PORTS.get(r['to'].replace(' (v6)', '').lower()) == port]
            if not current:
                break
            remove_rules(engine, current[-1:], data.port, data.proto)
        for source in allowed:
            features.fw_apply_rule({'action': 'allow', 'port': port, 'source': source}, 'XDC Control')
            log(f'Permitido {port} a partir de {"qualquer lado" if source == "any" else source}.')
        if not allowed:
            if features.firewall()['defaults'].get('incoming') == 'allow':
                features.fw_apply_rule({'action': 'deny', 'port': port, 'source': 'any'}, 'XDC Control')
            log(f'Porta {port} fechada a ligações de fora.')
        if not features.firewall()['active']:
            log('Atenção: a firewall está desligada; a regra só tem efeito depois de a ativares.')
    store.audit('firewall.access', f'{port} → {data.access}')
    return _core().enqueue(f'firewall.access.{data.port}', perform, unique=True)
