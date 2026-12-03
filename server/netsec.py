# XDC Control - (c) 2026 X Delta Core - XDC-SIG:dee6649566e1e15a - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Rede: ligações ativas, fail2ban (listar, bloquear e desbloquear IPs) e inventário de interfaces."""
import collections
import ipaddress
import re
import shutil
import socket

import psutil
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import store, system

router = APIRouter(prefix='/api')
JAIL = re.compile(r'[A-Za-z0-9_.-]{1,40}')


def _core():
    from . import app
    return app


def _public(ip):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return not (a.is_private or a.is_loopback or a.is_link_local or a.is_multicast or a.is_reserved)


@router.get('/connections')
def connections():
    """Ligações TCP estabelecidas, com processo e país de rede (público/privado), mais as origens mais ativas."""
    try:
        conns = psutil.net_connections(kind='inet')
    except (psutil.AccessDenied, OSError):
        conns = []
    names, rows, states = {}, [], collections.Counter()
    for c in conns:
        if c.type == socket.SOCK_STREAM:
            states[c.status] += 1
        if c.status != psutil.CONN_ESTABLISHED or not c.raddr:
            continue
        if c.pid and c.pid not in names:
            try:
                names[c.pid] = psutil.Process(c.pid).name()
            except (psutil.Error, OSError):
                names[c.pid] = '—'
        rows.append({'local': f'{c.laddr.ip}:{c.laddr.port}', 'port': c.laddr.port, 'remote': c.raddr.ip, 'remote_port': c.raddr.port,
                     'process': names.get(c.pid, '—'), 'external': _public(c.raddr.ip)})
    top = collections.Counter(r['remote'] for r in rows if r['external'])
    return {'connections': rows[:300], 'total': len(rows), 'states': dict(states), 'external': sum(1 for r in rows if r['external']),
            'top_remotes': [{'ip': ip, 'count': n} for ip, n in top.most_common(8)]}


def _jails():
    if not (system.LINUX and shutil.which('fail2ban-client')):
        return None
    status = system.run(['fail2ban-client', 'status'], check=False)
    m = re.search(r'Jail list:\s*(.+)', status)
    return [j.strip() for j in (m[1].split(',') if m else []) if j.strip()]


def _fail2ban():
    jails = _jails()
    if jails is None:
        return {'installed': False, 'jails': []}
    out = []
    for jail in jails[:20]:
        detail = system.run(['fail2ban-client', 'status', jail], check=False)
        g = lambda label: (re.search(label + r':\s*(.*)', detail) or [None, ''])[1].strip()
        out.append({'jail': jail, 'banned': int(g('Currently banned') or 0), 'total': int(g('Total banned') or 0),
                    'failed': int(g('Currently failed') or 0), 'ips': g('Banned IP list').split()[:200]})
    return {'installed': True, 'jails': out}


@router.get('/fail2ban')
def fail2ban():
    """`fail2ban-client` é lento (um comando por jail): fica 10 s em cache; as operações (banir, desbanir) limpam-no ao terminar."""
    from . import features
    return features.cached('fail2ban', 10, _fail2ban)


class BanIn(BaseModel):
    jail: str = Field(max_length=40)
    ip: str = Field(max_length=45)


def _validated(data: BanIn):
    system.require_linux()
    if not JAIL.fullmatch(data.jail) or data.jail not in (_jails() or []):
        raise HTTPException(404, 'Jail não encontrada.')
    try:
        return str(ipaddress.ip_address(data.ip.strip()))
    except ValueError:
        raise HTTPException(400, 'Endereço IP inválido.')


@router.post('/fail2ban/ban')
def ban(data: BanIn, request: Request):
    ip = _validated(data)
    if request.client and ip == request.client.host:
        raise HTTPException(400, 'Recusado: este é o teu IP atual e ficarias sem acesso ao painel.')
    if ip.startswith('127.') or ip == '::1':
        raise HTTPException(400, 'Recusado: endereço local.')
    return _core().enqueue(f'fail2ban.ban.{ip}', lambda log: system.run(['fail2ban-client', 'set', data.jail, 'banip', ip]))


@router.post('/fail2ban/unban')
def unban(data: BanIn):
    ip = _validated(data)
    return _core().enqueue(f'fail2ban.unban.{ip}', lambda log: system.run(['fail2ban-client', 'set', data.jail, 'unbanip', ip]))
