# XDC Control - (c) 2026 X Delta Core - XDC-SIG:8001d4b210eef488 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Gestão do firewalld (Fedora, RHEL, Rocky, Alma) ao mesmo nível do UFW: estado, regras, política e recomendações.

Tudo é feito com `firewall-cmd --permanent` seguido de `--reload`, sempre com lista de argumentos (nunca shell).
Cada regra tem uma chave estável (`key`) que identifica como foi criada, para poder ser removida com exatidão:
  port:80/tcp · service:ssh · rich:<regra completa>."""
import ipaddress
import re
import shutil

from . import system

PORT = re.compile(r'\d{1,5}(?::\d{1,5})?/(tcp|udp)')


def available():
    return system.LINUX and bool(shutil.which('firewall-cmd'))


def _cmd(*args, check=True, timeout=30):
    return system.run(['firewall-cmd', *args], check=check, timeout=timeout)


def running():
    return _cmd('--state', check=False).strip() == 'running'


def default_zone():
    return _cmd('--get-default-zone', check=False).strip() or 'public'


def parse_zone(text):
    """Interpreta a saída de `firewall-cmd --zone=Z --list-all`."""
    out = {'target': 'default', 'interfaces': [], 'sources': [], 'services': [], 'ports': [], 'masquerade': False, 'rich': []}
    in_rich = False
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if in_rich and not re.match(r'^[a-z-]+( [a-z-]+)*:', stripped):
            out['rich'].append(stripped)
            continue
        key, _, value = stripped.partition(':')
        value = value.strip()
        in_rich = False
        if key == 'target':
            out['target'] = value or 'default'
        elif key == 'interfaces':
            out['interfaces'] = value.split()
        elif key == 'sources':
            out['sources'] = value.split()
        elif key == 'services':
            out['services'] = value.split()
        elif key == 'ports':
            out['ports'] = value.split()
        elif key == 'masquerade':
            out['masquerade'] = value == 'yes'
        elif key == 'rich rules':
            in_rich = True
            if value:
                out['rich'].append(value)
    return out


def rich_summary(rule):
    """Converte uma regra rich em campos legíveis: ação, destino, origem."""
    action = 'DROP' if re.search(r'\bdrop\b', rule) else 'REJECT' if re.search(r'\breject\b', rule) else 'ALLOW'
    port = re.search(r'port port="([^"]+)" protocol="(tcp|udp)"', rule)
    service = re.search(r'service name="([^"]+)"', rule)
    source = re.search(r'source address="([^"]+)"', rule)
    limited = 'limit value=' in rule
    to = f'{port[1]}/{port[2]}' if port else service[1] if service else 'qualquer'
    return {'action': 'LIMIT' if limited and action == 'ALLOW' else 'DENY' if action == 'DROP' else action,
            'to': to, 'from': source[1] if source else 'any'}


def status():
    """Estado normalizado, com o mesmo formato de regras que o UFW (n, to, action, from, comment) mais a `key`."""
    zone = default_zone()
    result = {'engine': 'firewalld', 'active': running(), 'zone': zone, 'rules': [], 'defaults': {}, 'logging': None}
    if not result['active']:
        return result
    info = parse_zone(_cmd(f'--zone={zone}', '--list-all', check=False))
    target = info['target']
    result['defaults'] = {'incoming': {'DROP': 'deny', '%%REJECT%%': 'reject', 'ACCEPT': 'allow'}.get(target, 'reject'), 'outgoing': 'allow', 'routed': None}
    result['zone_info'] = {'interfaces': info['interfaces'], 'sources': info['sources'], 'masquerade': info['masquerade'], 'target': target}
    n = 0
    for service in info['services']:
        n += 1
        result['rules'].append({'n': n, 'to': service, 'action': 'ALLOW', 'from': 'any', 'comment': 'serviço firewalld', 'key': f'service:{service}'})
    for port in info['ports']:
        n += 1
        result['rules'].append({'n': n, 'to': port, 'action': 'ALLOW', 'from': 'any', 'comment': '', 'key': f'port:{port}'})
    for rule in info['rich']:
        n += 1
        result['rules'].append({'n': n, **rich_summary(rule), 'comment': 'regra avançada', 'key': f'rich:{rule}'})
    return result


def build_rich(action, port, source='any', limit=False):
    """Constrói a regra rich para `action` (allow|deny|reject|limit) numa porta `80/tcp`, com origem opcional."""
    if action not in {'allow', 'deny', 'reject', 'limit'} or not PORT.fullmatch(port):
        raise ValueError('Ação ou porta inválida.')
    number, proto = port.split('/')
    family, src = '', ''
    if source and source != 'any':
        net = ipaddress.ip_network(source, strict=False)
        family = f'family="ipv{net.version}" '
        src = f'source address="{net}" '
    verdict = {'allow': 'accept', 'limit': 'accept', 'deny': 'drop', 'reject': 'reject'}[action]
    rate = 'limit value="6/m" ' if action == 'limit' else ''
    port_text = number.replace(':', '-')
    return f'rule {family}{src}port port="{port_text}" protocol="{proto}" {rate}{verdict}'.replace('  ', ' ')


def add_rule(action, port, source='any', comment=''):
    """Aplica uma regra de forma permanente. Permitir sem origem usa --add-port (visível e removível por chave)."""
    zone = default_zone()
    if action == 'allow' and (not source or source == 'any'):
        _cmd('--permanent', f'--zone={zone}', f'--add-port={port.replace(":", "-")}')
    else:
        _cmd('--permanent', f'--zone={zone}', f'--add-rich-rule={build_rich(action, port, source)}')
    return _cmd('--reload')


def remove_rule(key):
    zone = default_zone()
    kind, _, value = key.partition(':')
    if kind == 'port' and PORT.fullmatch(value):
        _cmd('--permanent', f'--zone={zone}', f'--remove-port={value}')
    elif kind == 'service' and re.fullmatch(r'[a-z0-9-]{1,40}', value):
        _cmd('--permanent', f'--zone={zone}', f'--remove-service={value}')
    elif kind == 'rich' and value.startswith('rule '):
        _cmd('--permanent', f'--zone={zone}', f'--remove-rich-rule={value}')
    else:
        raise ValueError('Regra desconhecida.')
    return _cmd('--reload')


def set_default(incoming):
    target = {'deny': 'DROP', 'reject': '%%REJECT%%', 'allow': 'ACCEPT'}.get(incoming)
    if not target:
        raise ValueError('Política inválida.')
    _cmd('--permanent', f'--zone={default_zone()}', f'--set-target={target}')
    return _cmd('--reload')


def set_state(enabled):
    return system.run(['systemctl', 'enable' if enabled else 'disable', '--now', 'firewalld']) or ('firewalld ativado.' if enabled else 'firewalld desativado.')


def ensure_ssh(port):
    """Garante o SSH antes de mudar a política ou ativar a firewall."""
    zone = default_zone()
    if running():
        _cmd('--permanent', f'--zone={zone}', f'--add-port={port}/tcp')
        _cmd('--reload')
    else:
        system.run(['systemctl', 'enable', '--now', 'firewalld'])
        _cmd('--permanent', f'--zone={zone}', f'--add-port={port}/tcp')
        _cmd('--reload')
