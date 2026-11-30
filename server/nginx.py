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


def cert_paths(domain):
    live = Path('/etc/letsencrypt/live') / domain
    if (live / 'fullchain.pem').is_file() and (live / 'privkey.pem').is_file():
        return live / 'fullchain.pem', live / 'privkey.pem'
    return None


def server(names, body, log_name, extra_http=''):
    """HTTP block (ACME + redirect when TLS exists) and HTTPS block when a certificate is present."""
    for n in names:
        if not SAFE.fullmatch(n):
            raise ValueError('Nome de domínio inválido para o Nginx.')
    cert = cert_paths(names[0])
    acme = f'    location ^~ /.well-known/acme-challenge/ {{ root {ACME}; default_type text/plain; }}\n'
    logs = f'    access_log /var/log/nginx/xdc-{log_name}.access.log;\n    error_log /var/log/nginx/xdc-{log_name}.error.log;\n'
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
