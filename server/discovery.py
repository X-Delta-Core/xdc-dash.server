# XDC Control - (c) 2026 X Delta Core - XDC-SIG:4ed45277ebde3cd8 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Descobre, só em leitura, o que já está a correr no servidor antes de o painel chegar: proxies Nginx (no sistema ou
dentro do Docker, incluindo o Nginx Proxy Manager), Traefik por etiquetas, os domínios e certificados que eles servem,
e as aplicações (projetos Compose, containers soltos e serviços systemd criados pelo administrador).

Nada é alterado. Das configurações lidas só saem domínios, destinos e certificados; variáveis de ambiente e
cabeçalhos com segredos nunca são devolvidos."""
import json
import re
import shutil
import threading
import time
from pathlib import Path

from fastapi import APIRouter

from . import store, system

router = APIRouter(prefix='/api')
PROXY_IMAGE = re.compile(r'(?:^|/)(?:nginx-proxy-manager|nginx|openresty|swag|nginx-proxy|angie)(?:[:@]|$)')
_cache = {'at': 0.0, 'value': None}
_lock = threading.Lock()


# ---------------------------------------------------------------- leitor de configuração do Nginx
def _tokens(text):
    i, n, word = 0, len(text), ''
    while i < n:
        c = text[i]
        if c == '#' and not word:
            while i < n and text[i] != '\n':
                i += 1
            continue
        if c in '"\'' and not word:
            end, buf = i + 1, ''
            while end < n and text[end] != c:
                if text[end] == '\\' and end + 1 < n:
                    buf += text[end]
                    end += 1
                buf += text[end]
                end += 1
            yield buf
            i = end + 1
            continue
        if c == '$' and i + 1 < n and text[i + 1] == '{':
            end = text.find('}', i)
            if end > 0:
                word += text[i:end + 1]
                i = end + 1
                continue
        if c in ' \t\r\n':
            if word:
                yield word
                word = ''
        elif c in '{};':
            if word:
                yield word
                word = ''
            yield (c,)
        else:
            word += c
        i += 1
    if word:
        yield word


def parse_nginx(text):
    """Árvore simples: lista de (palavras, filhos|None). Tolera saídas de `nginx -T`, com vários ficheiros seguidos."""
    root, stack, words = [], [], []
    current = root
    for token in _tokens(text):
        if token == ('{',):
            children = []
            current.append((words, children))
            stack.append(current)
            current, words = children, []
        elif token == ('}',):
            current = stack.pop() if stack else root
            words = []
        elif token == (';',):
            if words:
                current.append((words, None))
            words = []
        else:
            words.append(token)
    return root


def _walk(nodes):
    for words, children in nodes:
        yield words, children
        if children is not None:
            yield from _walk(children)


def _public_name(name):
    name = name.lower().lstrip('.')
    return ('.' in name and not name.startswith(('~', '$')) and not name.endswith(('.localhost', '.local.invalid'))
            and not re.fullmatch(r'[\d.]+', name) and bool(re.fullmatch(r'(?:\*\.)?[a-z0-9_.-]+', name)))


def _substitute(value, variables):
    return re.sub(r'\$\{?([A-Za-z_]\w*)\}?', lambda m: variables.get(m[1], m[0]), value)


def server_blocks(text):
    """Cada bloco `server` com nomes públicos: domínios, portas, destino (proxy ou pasta), certificado e redirecionamento."""
    tree = parse_nginx(text)
    upstreams = {}
    for words, children in _walk(tree):
        if words[:1] == ['upstream'] and children is not None and len(words) > 1:
            upstreams[words[1]] = [w[1] for w, c in children if c is None and w[0] == 'server' and len(w) > 1]
    blocks = []
    for words, children in _walk(tree):
        if words != ['server'] or children is None:
            continue
        variables, names, listen, passes, roots, cert, redirect = {}, [], [], [], [], None, None
        for w, sub in children:
            if sub is None and w[0] == 'set' and len(w) > 2:
                variables[w[1].lstrip('$')] = w[2]
            elif sub is None and w[0] == 'server_name':
                names += w[1:]
            elif sub is None and w[0] == 'listen':
                listen.append(' '.join(w[1:]))
            elif sub is None and w[0] == 'ssl_certificate' and len(w) > 1:
                cert = w[1]
            elif sub is None and w[0] == 'return' and len(w) > 2 and w[1].startswith('30'):
                redirect = w[2]
        for w, sub in _walk(children):
            if sub is None and w[0] in ('proxy_pass', 'fastcgi_pass', 'grpc_pass') and len(w) > 1:
                passes.append(w[1])
            elif sub is None and w[0] == 'root' and len(w) > 1 and not w[1].startswith('/data/letsencrypt') and 'xdc-acme' not in w[1]:
                roots.append(w[1])
        public = list(dict.fromkeys(x.lower() for x in names if _public_name(x)))
        if not public:
            continue
        target = None
        if variables.get('server') and variables.get('port'):  # Nginx Proxy Manager
            target = f"{variables.get('forward_scheme', 'http')}://{variables['server']}:{variables['port']}"
        elif passes:
            target = _substitute(passes[0], variables)
            m = re.match(r'^(\w+://)?([^/:$]+)(.*)$', target)
            if m and upstreams.get(m[2]):
                target = (m[1] or '') + upstreams[m[2]][0] + m[3]
        blocks.append({'names': public, 'listen': listen, 'target': target, 'root': roots[0] if roots else None,
                       'certificate_path': cert if cert and '$' not in cert else None,
                       'tls': bool(cert) or any('ssl' in x.split() for x in listen), 'redirect': redirect})
    return blocks


# ---------------------------------------------------------------- certificados
def parse_certificate(pem: bytes):
    from cryptography import x509
    from cryptography.x509.oid import ExtensionOID, NameOID
    cert = x509.load_pem_x509_certificate(pem)
    try:
        domains = cert.extensions.get_extension_for_oid(ExtensionOID.SUBJECT_ALTERNATIVE_NAME).value.get_values_for_type(x509.DNSName)
    except x509.ExtensionNotFound:
        domains = [a.value for a in cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)]
    issuer = ' '.join(a.value for oid in (NameOID.ORGANIZATION_NAME, NameOID.COMMON_NAME) for a in cert.issuer.get_attributes_for_oid(oid)[:1])
    end = getattr(cert, 'not_valid_after_utc', None)
    if end is None:
        from datetime import timezone
        end = cert.not_valid_after.replace(tzinfo=timezone.utc)
    expires = end.timestamp()
    return {'domains': list(domains), 'issuer': issuer.strip(), 'expires': expires, 'days': int((expires - time.time()) // 86400),
            'self_signed': cert.issuer == cert.subject}


# ---------------------------------------------------------------- containers
def inspect_containers():
    """Dados úteis de todos os containers, sem variáveis de ambiente."""
    rows = system.containers()
    if not rows:
        return []
    try:
        raw = system.run(['docker', 'inspect', *[r['ID'] for r in rows]], timeout=30)
        details = json.loads(raw[raw.index('['):])
    except (RuntimeError, ValueError):
        return []
    out = []
    for info in details:
        config, network = info.get('Config') or {}, info.get('NetworkSettings') or {}
        aliases, addresses = {info.get('Name', '').lstrip('/')}, set()
        mode = (info.get('HostConfig') or {}).get('NetworkMode') or ''
        for net in (network.get('Networks') or {}).values():
            aliases.update(net.get('Aliases') or [])
            addresses.add(net.get('IPAddress') or '')
        labels = config.get('Labels') or {}
        if labels.get('com.docker.compose.service'):
            aliases.add(labels['com.docker.compose.service'])
        published, internal = [], []
        for spec, bindings in (network.get('Ports') or {}).items():
            internal.append(int(spec.split('/')[0]))
            for b in bindings or []:
                published.append({'ip': b.get('HostIp') or '0.0.0.0', 'port': int(b.get('HostPort') or 0), 'container_port': int(spec.split('/')[0])})
        state = info.get('State') or {}
        out.append({'id': info.get('Id', '')[:12], 'name': info.get('Name', '').lstrip('/'), 'image': config.get('Image') or '',
                    'state': state.get('Status') or 'unknown', 'health': (state.get('Health') or {}).get('Status'),
                    'started': state.get('StartedAt'), 'exit_code': state.get('ExitCode'),
                    'restart': ((info.get('HostConfig') or {}).get('RestartPolicy') or {}).get('Name') or 'no',
                    'aliases': sorted(a for a in aliases if a), 'addresses': sorted(a for a in addresses if a), 'published': published, 'internal': internal,
                    'networks': sorted(set(network.get('Networks') or {}) | ({'host'} if mode == 'host' else set())),
                    'mounts': [{'source': m.get('Source') or '', 'target': m.get('Destination') or '', 'type': m.get('Type') or ''} for m in info.get('Mounts') or []],
                    'entry': [str(x) for x in (config.get('Entrypoint') or []) + (config.get('Cmd') or [])][:3],
                    'labels': {k: v for k, v in labels.items() if k.startswith(('com.docker.compose.project', 'com.docker.compose.service', 'traefik.http.routers', 'xdc.'))}})
    return out


def technology(container):
    image, entry = container['image'].lower(), ' '.join(container['entry']).lower()
    for pattern, label in [(r'nginx-proxy-manager', 'Nginx Proxy Manager'), (r'portainer', 'Portainer'), (r'traefik', 'Traefik'), (r'(^|/)postgres', 'PostgreSQL'),
                           (r'mariadb', 'MariaDB'), (r'(^|/)mysql', 'MySQL'), (r'mssql', 'SQL Server'), (r'mongo', 'MongoDB'), (r'redis|valkey', 'Redis'),
                           (r'uptime-kuma', 'Uptime Kuma'), (r'grafana', 'Grafana'), (r'(^|/)nginx|openresty', 'Nginx')]:
        if re.search(pattern, image):
            return label
    if entry.startswith('dotnet') or '.dll' in entry or 'dotnet' in image or 'aspnet' in image:
        return 'ASP.NET (.NET)'
    if re.search(r'(^|/)node[:@]|^node |npm |\.m?js\b', image + ' ' + entry):
        return 'Node.js'
    if 'python' in image or re.search(r'python|gunicorn|uvicorn', entry):
        return 'Python'
    if 'php' in image:
        return 'PHP'
    return 'Container'


def role(tech):
    if tech in {'Nginx Proxy Manager', 'Traefik', 'Nginx'}:
        return 'proxy'
    if tech in {'PostgreSQL', 'MariaDB', 'MySQL', 'SQL Server', 'MongoDB', 'Redis'}:
        return 'database'
    if tech in {'Portainer', 'Uptime Kuma', 'Grafana'}:
        return 'tool'
    return 'app'


# ---------------------------------------------------------------- proxies e domínios
def _container_file(container_id, path):
    return system.run(['docker', 'exec', container_id, 'cat', '--', path], timeout=15).encode()


def _certificate(reader, path, cache):
    if path not in cache:
        try:
            cache[path] = parse_certificate(reader(path))
        except (RuntimeError, ValueError, OSError):
            cache[path] = None
    return cache[path]


def _match_container(target, containers):
    """Liga o destino de um proxy (nome, IP do Docker ou porta publicada) ao container que responde."""
    m = re.match(r'^(?:\w+://)?(\[[^\]]+\]|[^/:]+)(?::(\d+))?', target or '')
    if not m:
        return None
    host, port = m[1], int(m[2]) if m[2] else None
    for c in containers:
        if host in c['aliases'] or host in c['addresses']:
            return c['name']
    local = {a['address'] for a in system.host().get('addresses', [])} | {'127.0.0.1', 'localhost', 'host.docker.internal', '172.17.0.1'}
    if port and host in local:
        for c in containers:
            if any(p['port'] == port for p in c['published']):
                return c['name']
    return None


def _proxy_domains(proxy, blocks, containers, reader):
    certificates, found = {}, {}
    for b in blocks:
        key = b['names'][0]
        item = found.setdefault(key, {'domain': key, 'aliases': b['names'][1:], 'proxy': proxy, 'tls': False, 'target': None, 'root': None,
                                      'redirect': None, 'container': None, 'certificate': None})
        item['tls'] = item['tls'] or b['tls']
        item['target'] = item['target'] or b['target']
        item['root'] = item['root'] or b['root']
        item['redirect'] = item['redirect'] or (b['redirect'] if not b['target'] else None)
        if b['certificate_path'] and not item['certificate']:
            info = _certificate(reader, b['certificate_path'], certificates)
            if info:
                item['certificate'] = {**info, 'path': b['certificate_path']}
    for item in found.values():
        item['container'] = _match_container(item['target'], containers)
        if item['target']:
            item['redirect'] = None
    return list(found.values())


def scan_proxies(containers):
    proxies, domains, errors = [], [], []
    if shutil.which('nginx'):
        proxy = {'kind': 'host', 'name': 'nginx', 'label': 'Nginx do sistema', 'running': True, 'admin': None}
        try:
            domains += _proxy_domains(proxy, server_blocks(system.run(['nginx', '-T'], timeout=20)), containers, lambda p: Path(p).read_bytes())
        except RuntimeError as exc:
            errors.append('Nginx do sistema: ' + str(exc)[-300:])
        proxies.append(proxy)
    for c in containers:
        tech = technology(c)
        if tech == 'Traefik':
            proxies.append({'kind': 'container', 'name': c['name'], 'id': c['id'], 'label': 'Traefik', 'running': c['state'] == 'running', 'admin': None})
        if not PROXY_IMAGE.search(c['image'].lower()):
            continue
        admin = next((p for p in c['published'] if p['container_port'] == 81), None) if tech == 'Nginx Proxy Manager' else None
        proxy = {'kind': 'container', 'name': c['name'], 'id': c['id'], 'label': tech if tech != 'Container' else 'Nginx', 'running': c['state'] == 'running',
                 'admin': {'ip': admin['ip'], 'port': admin['port']} if admin else None}
        published = {p['container_port'] for p in c['published']}
        if c['state'] != 'running':
            continue
        try:
            blocks = server_blocks(system.run(['docker', 'exec', c['id'], 'nginx', '-T'], timeout=25))
        except RuntimeError as exc:
            errors.append(f"{c['name']}: {str(exc)[-300:]}")
            continue
        found = _proxy_domains(proxy, blocks, containers, lambda p, cid=c['id']: _container_file(cid, p))
        # um Nginx que só serve ficheiros dentro da própria aplicação, sem portas nem domínios, não é um proxy
        if found or published & {80, 443}:
            proxies.append(proxy)
            domains += found
    for c in containers:
        for key, value in c['labels'].items():
            if key.startswith('traefik.http.routers.') and key.endswith('.rule'):
                for name in re.findall(r'`([^`]+)`', ' '.join(re.findall(r'Host\(([^)]*)\)', value))):
                    if _public_name(name):
                        tls = any(k.startswith(key[:-5] + '.tls') for k in c['labels'])
                        domains.append({'domain': name.lower(), 'aliases': [], 'proxy': {'kind': 'labels', 'name': 'traefik', 'label': 'Traefik'}, 'tls': tls,
                                        'target': None, 'root': None, 'redirect': None, 'container': c['name'], 'certificate': None})
    from . import proxyscan
    more_proxies, more_domains, more_errors = proxyscan.scan(containers)
    for found in more_domains:
        found['container'] = _match_container(found['target'], containers)
    return proxies + more_proxies, domains + more_domains, errors + more_errors


# ---------------------------------------------------------------- domínio → pasta no servidor
SYSTEM_MOUNT = re.compile(r'^/(var/run|run|etc|proc|sys|dev)(/|$)|docker\.sock$|letsencrypt')


def host_folder(path, container):
    """Traduz um caminho de dentro de um container para a pasta correspondente no servidor."""
    best = None
    for m in container.get('mounts', []):
        if path == m['target'] or path.startswith(m['target'].rstrip('/') + '/'):
            if not best or len(m['target']) > len(best['target']):
                best = m
    return best['source'].rstrip('/') + path[len(best['target'].rstrip('/')):] if best else None


def app_folder(container):
    """A pasta que melhor identifica uma aplicação: a do projeto Compose, senão a primeira pasta de dados ligada."""
    working = container.get('labels', {}).get('com.docker.compose.project.working_dir')
    if working:
        return working
    return next((m['source'] for m in container.get('mounts', []) if m['type'] == 'bind' and not SYSTEM_MOUNT.search(m['source'])), None)


def link_folders(domains, containers):
    by_name = {c['name']: c for c in containers}
    for item in domains:
        folder = None
        proxy = by_name.get(item['proxy'].get('name')) if item['proxy']['kind'] == 'container' else None
        if item.get('container') in by_name:
            folder = app_folder(by_name[item['container']])
        elif item.get('root') and not item.get('target'):
            folder = host_folder(item['root'], proxy) if proxy else item['root']
        item['folder'] = folder
    return domains


# ---------------------------------------------------------------- aplicações
def group_apps(containers, domains):
    groups = {}
    for c in containers:
        project = c['labels'].get('com.docker.compose.project')
        groups.setdefault(('compose', project) if project else ('container', c['name']), []).append(c)
    apps = []
    for (kind, name), members in groups.items():
        running = [c for c in members if c['state'] == 'running']
        live_files = {c['labels'].get('com.docker.compose.project.config_files') for c in running}
        rows = []
        for c in members:
            tech = technology(c)
            # restos de uma versão anterior: parado e criado a partir de outro ficheiro Compose que o que está a correr
            leftover = bool(running) and c['state'] != 'running' and kind == 'compose' and c['labels'].get('com.docker.compose.project.config_files') not in live_files
            rows.append({**{k: c[k] for k in ('id', 'name', 'image', 'state', 'health', 'started', 'exit_code', 'restart', 'published', 'internal')},
                         'tech': tech, 'role': role(tech), 'service': c['labels'].get('com.docker.compose.service'), 'leftover': leftover})
        active = [r for r in rows if not r['leftover']]
        up = sum(1 for r in active if r['state'] == 'running')
        main = next((r for wanted in ('app', 'tool', 'proxy', 'database') for r in active if r['role'] == wanted), rows[0])
        names = {c['name'] for c in members}
        first = (running or members)[0]['labels']
        apps.append({'id': name, 'name': name, 'kind': kind, 'managed': name.startswith('xdc-') or any('xdc.managed' in c['labels'] for c in members),
                     'state': 'running' if up == len(active) and up else 'partial' if up else 'stopped', 'running': up, 'total': len(active),
                     'role': main['role'], 'tech': list(dict.fromkeys(r['tech'] for r in active)), 'containers': rows,
                     'working_dir': first.get('com.docker.compose.project.working_dir'), 'config_files': first.get('com.docker.compose.project.config_files'),
                     'domains': [{'domain': d['domain'], 'tls': d['tls']} for d in domains if d.get('container') in names]})
    order = {'app': 0, 'tool': 1, 'proxy': 2, 'database': 3}
    return sorted(apps, key=lambda a: (order[a['role']], a['name']))


def custom_services():
    """Serviços systemd escritos pelo administrador (aplicações que arrancam diretamente no sistema)."""
    if not system.capabilities()['systemd']:
        return []
    rows = []
    for path in sorted(system.CUSTOM_UNITS.glob('*.service')):
        name = path.stem
        if not system.custom_unit(name):
            continue
        try:
            text = path.read_text(errors='replace')
        except OSError:
            continue
        field = lambda key: next(iter(re.findall(rf'(?m)^{key}=(.+)$', text)), '')
        command = field('ExecStart')
        program = command.split()[0].lstrip('-@+!') if command.split() else ''
        tech = 'ASP.NET (.NET)' if 'dotnet' in command else 'Node.js' if re.search(r'\b(node|npm|pnpm|yarn)\b', command) else 'Python' if re.search(r'python|gunicorn|uvicorn', command) else 'Serviço'
        active = system.run(['systemctl', 'is-active', name], check=False).strip()
        rows.append({'name': name, 'description': field('Description'), 'tech': tech, 'program': program, 'working_dir': field('WorkingDirectory'), 'active': active})
    return rows


def _read():
    if not system.LINUX:
        return {'proxies': [], 'domains': [], 'apps': [], 'services': [], 'errors': [], 'time': time.time()}
    containers = inspect_containers() if shutil.which('docker') else []
    proxies, domains, errors = scan_proxies(containers)
    link_folders(domains, containers)
    managed = {s.get('domain') for s in store.sites() if s.get('domain')}
    managed |= {r['name'] for r in store.query('SELECT name FROM domains')}
    for d in domains:
        d['managed'] = d['domain'] in managed
    domains.sort(key=lambda d: d['domain'])
    return {'proxies': proxies, 'domains': domains, 'apps': group_apps(containers, domains), 'services': custom_services(), 'errors': errors, 'time': time.time()}


def snapshot(force=False):
    with _lock:
        if not force and _cache['value'] is not None and time.monotonic() - _cache['at'] < 20:
            return _cache['value']
        _cache.update(value=_read(), at=time.monotonic())
        return _cache['value']


def invalidate():
    _cache['at'] = 0.0


def external_domains():
    """Domínios servidos por proxies que o painel não gere."""
    return [d for d in snapshot()['domains'] if not d['managed']]


def external_certificates():
    seen = {}
    for d in snapshot()['domains']:
        cert = d.get('certificate')
        if not cert or d['proxy']['kind'] == 'host' and '/etc/letsencrypt/live/' in cert['path']:
            continue
        key = (d['proxy']['name'], cert['path'])
        item = seen.setdefault(key, {'name': d['domain'], 'domains': cert['domains'], 'expires': cert['expires'], 'days': cert['days'], 'issuer': cert['issuer'],
                                     'self_signed': cert['self_signed'], 'external': True, 'source': f"{d['proxy']['label']} · {d['proxy']['name']}", 'used_by': []})
        item['used_by'].append(d['domain'])
    return list(seen.values())


@router.get('/discovery')
def discovery(refresh: bool = False):
    return snapshot(refresh)
