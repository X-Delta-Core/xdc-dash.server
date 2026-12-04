# XDC Control - (c) 2026 X Delta Core - XDC-SIG:4f47f933425cf225 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Nginx virtual hosts fully owned by the panel (APIs and subdomains).

The panel writes complete server blocks — including TLS once a certificate exists — and
issues certificates with certbot's webroot mode, so regenerating a file never loses
Certbot edits. Every write is validated with `nginx -t` and rolled back on failure."""
import re
from pathlib import Path

from . import store, system

CONF = Path('/etc/nginx/conf.d')
ACME = Path('/var/www/xdc-acme')
SAFE = re.compile(r'[a-z0-9.-]{1,253}')


LIVE = Path('/etc/letsencrypt/live')
CREDENTIALS = Path('/etc/letsencrypt/xdc')


def _pair(directory):
    if (directory / 'fullchain.pem').is_file() and (directory / 'privkey.pem').is_file():
        return directory / 'fullchain.pem', directory / 'privkey.pem'
    return None


def cert_paths(domain):
    """Certificado próprio do domínio ou, se existir, o wildcard `wildcard.<domínio-pai>` que o cobre
    (um único certificado para todos os subdomínios de um domínio principal)."""
    own = _pair(LIVE / domain)
    if own:
        return own
    labels = domain.split('.')
    for i in range(1, len(labels) - 1):
        parent = _pair(LIVE / ('wildcard.' + '.'.join(labels[i:])))
        if parent:
            return parent
    return None


def server(names, body, log_name, extra_http=''):
    """HTTP block (ACME + redirect when TLS exists) and HTTPS block when a certificate is present."""
    for n in names:
        if not SAFE.fullmatch(n):
            raise ValueError('Nome de domínio inválido para o Nginx.')
    from . import tunnel
    if tunnel.covers(names[0]):   # o HTTPS é feito pela Cloudflare: redirecionar aqui criaria um ciclo sem fim
        cert, body = None, tunnel.REAL_IP + body.replace('X-Forwarded-Proto $scheme', 'X-Forwarded-Proto https')
    else:
        cert = cert_paths(names[0])
    acme = f'    location ^~ /.well-known/acme-challenge/ {{ root {ACME}; default_type text/plain; }}\n'
    fmt = ' xdc_combined' if Path('/etc/nginx/conf.d/xdc-00-logformat.conf').is_file() else ''   # ver deploy.LOG_FORMAT
    logs = f'    access_log /var/log/nginx/xdc-{log_name}.access.log{fmt};\n    error_log /var/log/nginx/xdc-{log_name}.error.log;\n'
    common = '    server_tokens off;\n    add_header X-Content-Type-Options nosniff always;\n    add_header Referrer-Policy strict-origin-when-cross-origin always;\n'
    names_txt = ' '.join(names)
    if not cert:
        return f'{extra_http}server {{\n    listen 80;\n    listen [::]:80;\n    server_name {names_txt};\n{logs}{common}{acme}{body}\n}}\n'
    options = '    include /etc/letsencrypt/options-ssl-nginx.conf;\n' if Path('/etc/letsencrypt/options-ssl-nginx.conf').exists() else '    ssl_protocols TLSv1.2 TLSv1.3;\n'
    return (f'{extra_http}server {{\n    listen 80;\n    listen [::]:80;\n    server_name {names_txt};\n{acme}    location / {{ return 301 https://$host$request_uri; }}\n}}\n'
            f'server {{\n    listen 443 ssl;\n    listen [::]:443 ssl;\n    http2 on;\n    server_name {names_txt};\n'
            f'    ssl_certificate {cert[0]};\n    ssl_certificate_key {cert[1]};\n{options}'
            f'    add_header Strict-Transport-Security "max-age=31536000" always;\n{logs}{common}{acme}{body}\n}}\n')


def write(name, text):
    """Write /etc/nginx/conf.d/<name>.conf, validate and reload; restore the previous file on failure."""
    system.require_linux()
    if not re.fullmatch(r'xdc-[a-z0-9.-]{1,200}', name):
        raise ValueError('Nome de configuração inválido.')
    ACME.mkdir(parents=True, exist_ok=True)
    path = CONF / f'{name}.conf'
    previous = path.read_text() if path.exists() else None
    path.write_text(text)
    try:
        system.run(['nginx', '-t'])
        system.run(['systemctl', 'reload', 'nginx'])
    except Exception:
        if previous is None:
            path.unlink(missing_ok=True)
        else:
            path.write_text(previous)
        raise
    return str(path)


def remove(name):
    system.require_linux()
    path = CONF / f'{name}.conf'
    if path.exists():
        path.unlink()
        system.run(['nginx', '-t'])
        system.run(['systemctl', 'reload', 'nginx'])


def issue(names, email, log):
    """Let's Encrypt via webroot. The vhost must already serve /.well-known/acme-challenge/."""
    system.require_linux()
    email = email or store.setting('acme_email', '')
    if not re.fullmatch(r'[A-Za-z0-9._+%-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', email or ''):
        raise ValueError('Define um email válido para certificados em Definições → Geral.')
    ACME.mkdir(parents=True, exist_ok=True)
    args = ['certbot', 'certonly', '--webroot', '-w', str(ACME), '--non-interactive', '--agree-tos', '-m', email, '--cert-name', names[0], '--expand']
    for n in names:
        args += ['-d', n]
    log(system.run(args, timeout=300))


def issue_wildcard(zone, token, email, log):
    """Certificado wildcard (*.zona + zona) por DNS-01 na Cloudflare. As credenciais ficam num ficheiro 0600 de root,
    necessário para a renovação automática pelo certbot."""
    system.require_linux()
    email = email or store.setting('acme_email', '')
    if not re.fullmatch(r'[A-Za-z0-9._+%-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', email or ''):
        raise ValueError('Define um email válido para certificados em Definições → Geral.')
    if not SAFE.fullmatch(zone) or not re.fullmatch(r'[A-Za-z0-9_-]{20,120}', token or ''):
        raise ValueError('Domínio ou token inválido.')
    if 'dns-cloudflare' not in system.run(['certbot', 'plugins'], check=False):
        log('A instalar o plugin certbot-dns-cloudflare…')
        log(system.install('python3-certbot-dns-cloudflare'))
    CREDENTIALS.mkdir(parents=True, exist_ok=True)
    CREDENTIALS.chmod(0o700)
    ini = CREDENTIALS / f'cloudflare-{zone}.ini'
    ini.write_text(f'dns_cloudflare_api_token = {token}\n')
    ini.chmod(0o600)
    args = ['certbot', 'certonly', '--dns-cloudflare', '--dns-cloudflare-credentials', str(ini), '--dns-cloudflare-propagation-seconds', '30',
            '--non-interactive', '--agree-tos', '-m', email, '--cert-name', 'wildcard.' + zone, '-d', zone, '-d', '*.' + zone]
    log(system.run(args, timeout=600))
    return cert_paths('x.' + zone)
