# XDC Control - (c) 2026 X Delta Core - XDC-SIG:e7c61b43cc9f3625 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Leitura (só leitura) de outros proxies além do Nginx e do Traefik: Apache, Caddy (no sistema ou em Docker) e
Cloudflare Tunnel. Cada função devolve (proxies, domínios, erros) no mesmo formato que o `discovery`."""
import json
import re
import shutil
from pathlib import Path

from . import system

APACHE_FILES = ('/etc/apache2/sites-enabled/*', '/etc/httpd/conf.d/*.conf', '/etc/httpd/vhosts.d/*.conf')
CADDYFILE = Path('/etc/caddy/Caddyfile')
TUNNEL_FILES = (Path('/etc/cloudflared/config.yml'), Path('/etc/cloudflared/config.yaml'))
HOSTNAME = re.compile(r'(?:\*\.)?(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?\.)+[a-z][a-z0-9-]{1,}')


def public_name(name):
    name = (name or '').lower().strip().rstrip('.')
    return name if HOSTNAME.fullmatch(name) and not name.endswith(('.localhost', '.local.invalid')) else None


def item(proxy, names, **fields):
    return {'domain': names[0], 'aliases': names[1:], 'proxy': proxy, 'tls': False, 'target': None, 'root': None, 'redirect': None,
            'container': None, 'certificate': None, **fields}


# ---------------------------------------------------------------- Apache
def apache_blocks(text):
    text = re.sub(r'(?m)^\s*#.*$', '', text)
    blocks = []
    for opening, body in re.findall(r'(?is)<VirtualHost\s+([^>]+)>(.*?)</VirtualHost>', text):
        def values(key):
            return [v.strip().strip('"') for v in re.findall(rf'(?im)^\s*{key}\s+(.+?)\s*$', body)]
        names = [n.split(':')[0] for line in values('ServerName') + values('ServerAlias') for n in line.split()]
        names = list(dict.fromkeys(n for n in map(public_name, names) if n))
        if not names:
            continue
        passes = [line.split() for line in values('ProxyPass')]
        target = next((p[1].strip('"') for p in passes if len(p) > 1 and p[1] != '!' and p[0] == '/'), None) or next((p[1].strip('"') for p in passes if len(p) > 1 and p[1] != '!'), None)
        redirect = next((line.split()[-1] for line in values('Redirect') + values('RedirectPermanent') if re.search(r'https?://', line)), None)
        cert = next(iter(values('SSLCertificateFile')), None)
        blocks.append({'names': names, 'target': target, 'root': next(iter(values('DocumentRoot')), None), 'redirect': None if target else redirect,
                       'certificate_path': cert, 'tls': bool(cert) or ':443' in opening})
    return blocks


def merge(proxy, blocks, certificate=None):
    found = {}
    for b in blocks:
        entry = found.setdefault(b['names'][0], item(proxy, b['names']))
        entry['tls'] = entry['tls'] or b['tls']
        for key in ('target', 'root', 'redirect'):
            entry[key] = entry[key] or b.get(key)
        if certificate and b.get('certificate_path') and not entry['certificate']:
            entry['certificate'] = certificate(b['certificate_path'])
    for entry in found.values():
        if entry['target']:
            entry['redirect'] = None
    return list(found.values())


def _certificate(path):
    from . import discovery
    try:
        return {**discovery.parse_certificate(Path(path).read_bytes()), 'path': path}
    except (OSError, ValueError):
        return None


def scan_apache():
    if not (shutil.which('apache2') or shutil.which('httpd') or shutil.which('apachectl')):
        return [], [], []
    texts, errors = [], []
    for pattern in APACHE_FILES:
        folder, name = pattern.rsplit('/', 1)
        for path in sorted(Path(folder).glob(name)):
            try:
                texts.append(path.read_text(errors='replace'))
            except OSError as exc:
                errors.append(f'Apache: {path}: {exc.strerror}')
    proxy = {'kind': 'host', 'name': 'apache', 'label': 'Apache do sistema', 'running': True, 'admin': None}
    domains = merge(proxy, apache_blocks('\n'.join(texts)), _certificate)
    return ([proxy] if domains else []), domains, errors


# ---------------------------------------------------------------- Caddy
def caddy_blocks(config):
    """Percorre a configuração JSON do Caddy: cada rota com `host` e o que faz (proxy, ficheiros, redirecionamento)."""
    blocks = []

    def collect(handlers, out):
        for h in handlers or []:
            kind = h.get('handler')
            if kind == 'reverse_proxy' and not out.get('target'):
                dial = next((u.get('dial') for u in h.get('upstreams') or [] if u.get('dial')), None)
                out['target'] = f'http://{dial}' if dial else None
            if h.get('root') and not out.get('root'):
                out['root'] = h['root']
            if kind == 'static_response' and str(h.get('status_code', '')).startswith('3'):
                out['redirect'] = next(iter((h.get('headers') or {}).get('Location') or []), None)
            for route in h.get('routes') or []:
                collect(route.get('handle'), out)

    for server in ((config.get('apps') or {}).get('http') or {}).get('servers', {}).values():
        tls = any(str(x).endswith(':443') for x in server.get('listen') or [])
        for route in server.get('routes') or []:
            names = list(dict.fromkeys(n for m in route.get('match') or [] for n in map(public_name, m.get('host') or []) if n))
            if not names:
                continue
            out = {'names': names, 'target': None, 'root': None, 'redirect': None, 'tls': tls}
            collect(route.get('handle'), out)
            blocks.append(out)
    return blocks


def _json(text):
    start = text.find('{')
    return json.loads(text[start:text.rfind('}') + 1])


def scan_caddy(containers):
    proxies, domains, errors = [], [], []
    sources = []
    if shutil.which('caddy') and CADDYFILE.is_file():
        sources.append(({'kind': 'host', 'name': 'caddy', 'label': 'Caddy do sistema', 'running': True, 'admin': None}, ['caddy', 'adapt', '--config', str(CADDYFILE)]))
    for c in containers:
        if re.search(r'(?:^|/)caddy(?:[:@-]|$)', c['image'].lower()):
            proxy = {'kind': 'container', 'name': c['name'], 'id': c['id'], 'label': 'Caddy', 'running': c['state'] == 'running', 'admin': None}
            if c['state'] == 'running':
                sources.append((proxy, ['docker', 'exec', c['id'], 'caddy', 'adapt', '--config', '/etc/caddy/Caddyfile']))
            else:
                proxies.append(proxy)
    for proxy, command in sources:
        proxies.append(proxy)
        try:
            domains += merge(proxy, caddy_blocks(_json(system.run(command, timeout=25))))
        except (RuntimeError, ValueError) as exc:
            errors.append(f"{proxy['label']}: {str(exc)[-300:]}")
    return proxies, domains, errors


# ---------------------------------------------------------------- Cloudflare Tunnel
def tunnel_blocks(text):
    blocks, name = [], None
    for line in text.splitlines():
        host = re.match(r'\s*-?\s*hostname:\s*["\']?([^"\'\s#]+)', line)
        service = re.match(r'\s*-?\s*service:\s*["\']?([^"\'\s#]+)', line)
        if host:
            name = public_name(host[1])
        elif service and name:
            blocks.append({'names': [name], 'target': service[1], 'root': None, 'redirect': None, 'tls': True})
            name = None
    return blocks


def scan_tunnels(containers):
    proxies, domains, errors = [], [], []
    for path in TUNNEL_FILES:
        if path.is_file():
            proxy = {'kind': 'host', 'name': 'cloudflared', 'label': 'Cloudflare Tunnel', 'running': True, 'admin': None}
            try:
                domains += merge(proxy, tunnel_blocks(path.read_text(errors='replace')))
                proxies.append(proxy)
            except OSError as exc:
                errors.append(f'Cloudflare Tunnel: {exc.strerror}')
            break
    for c in containers:
        if 'cloudflared' in c['image'].lower():
            proxies.append({'kind': 'container', 'name': c['name'], 'id': c['id'], 'label': 'Cloudflare Tunnel (gerido na Cloudflare)', 'running': c['state'] == 'running', 'admin': None})
    return proxies, domains, errors


def scan(containers):
    proxies, domains, errors = [], [], []
    for found in (scan_apache(), scan_caddy(containers), scan_tunnels(containers)):
        proxies += found[0]
        domains += found[1]
        errors += found[2]
    return proxies, domains, errors
