# XDC Control - (c) 2026 X Delta Core - XDC-SIG:d4ac75324e8d6724 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Auditoria de segurança por projeto: uma pontuação e uma lista do que está bem, do que convém melhorar e do que é grave,
cada ponto com a explicação e a forma de corrigir.

Verifica, no endereço público: HTTPS, redirecionamento de HTTP para HTTPS, cabeçalhos de segurança, validade do certificado,
ficheiros sensíveis expostos (/.env, /.git/HEAD, cópias de segurança…) e as flags dos cookies da página inicial.
No servidor (só Linux): dependências com vulnerabilidades conhecidas na release publicada (npm audit, dotnet list package
--vulnerable, composer audit, como o utilizador isolado do projeto), permissões do shared/.env e donos dos ficheiros.
E se o projeto está na monitorização de disponibilidade.

O resultado fica em cache (`siteaudit:<id>`) e só é recalculado quando se pede (botão «Analisar agora»)."""
import json
import re
import secrets
import shutil
import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
from fastapi import APIRouter, HTTPException

from . import healthmonitor, store, system

router = APIRouter(prefix='/api')
TIMEOUT = 8
WEIGHT = {'ok': 1.0, 'warn': 0.5, 'bad': 0.0}
SENSITIVE = ('/.env', '/.env.production', '/.git/HEAD', '/.git/config', '/composer.json', '/composer.lock', '/.htpasswd', '/.DS_Store',
             '/backup.zip', '/backup.tar.gz', '/backup.sql', '/dump.sql', '/database.sql', '/db.sql', '/site.zip', '/wp-config.php.bak',
             '/config.php.bak', '/index.php.bak', '/.svn/entries', '/web.config.bak')
HSTS_MIN = 15552000            # 180 dias
UA = {'User-Agent': 'XDC-Control-Audit/1'}


def _core():
    from . import app
    return app


def item(cid, group, title, status, detail, fix=''):
    """status: ok, warn, bad ou na (indisponível: não conta para a pontuação)."""
    return {'id': cid, 'group': group, 'title': title, 'status': status, 'detail': detail, 'fix': fix if status in ('warn', 'bad') else ''}


def score(items):
    counted = [i for i in items if i['status'] in WEIGHT]
    if not counted:
        return None
    return round(100 * sum(WEIGHT[i['status']] for i in counted) / len(counted))


def grade(value):
    if value is None:
        return '—'
    return 'A' if value >= 90 else 'B' if value >= 75 else 'C' if value >= 60 else 'D' if value >= 40 else 'F'


# ================================================================ rede
def _client(follow=False):
    return httpx.Client(timeout=TIMEOUT, follow_redirects=follow, headers=UA, verify=True)


def _looks_html(body):
    head = body[:400].lstrip().lower()
    return head.startswith(b'<!doctype') or head.startswith(b'<html') or b'<head' in head or b'<body' in head


def check_https(url):
    """Devolve (item, resposta final em HTTPS ou None)."""
    host = url.split('://', 1)[1]
    try:
        with _client(follow=True) as c:
            r = c.get(f'https://{host}/')
    except httpx.ConnectError as exc:
        text = str(exc)
        if 'CERTIFICATE_VERIFY_FAILED' in text or 'certificate' in text.lower():
            return item('https', 'HTTPS', 'HTTPS acessível', 'bad', f'O certificado não é aceite pelos navegadores ({text[:140]}).',
                        'Emite um certificado válido: na página do projeto usa «Ativar HTTPS» (Let’s Encrypt) ou liga o domínio à Cloudflare.'), None
        return item('https', 'HTTPS', 'HTTPS acessível', 'bad', f'O endereço não responde em HTTPS ({text[:140]}).',
                    'Ativa o HTTPS: «Ativar HTTPS» na página do projeto (Let’s Encrypt) ou um túnel Cloudflare.'), None
    except httpx.HTTPError as exc:
        return item('https', 'HTTPS', 'HTTPS acessível', 'bad', f'Sem resposta em HTTPS ({exc.__class__.__name__}).',
                    'Confirma que o domínio aponta para este servidor e que a porta 443 está aberta na firewall.'), None
    if str(r.url).startswith('http://'):
        return item('https', 'HTTPS', 'HTTPS acessível', 'bad', 'O endereço em HTTPS redireciona de volta para HTTP.',
                    'Retira o redirecionamento para http:// na aplicação ou no Nginx.'), r
    if r.status_code == 503 and r.headers.get('x-xdc-offline'):
        return item('https', 'HTTPS', 'HTTPS acessível', 'ok', 'Responde em HTTPS com um certificado válido (o site está desligado no painel).'), r
    if r.status_code >= 500:
        return item('https', 'HTTPS', 'HTTPS acessível', 'warn', f'Responde em HTTPS, mas com erro HTTP {r.status_code}.', 'Vê os Registos do projeto: a aplicação está a falhar.'), r
    return item('https', 'HTTPS', 'HTTPS acessível', 'ok', f'Responde em HTTPS (HTTP {r.status_code}) com um certificado válido.'), r


def check_redirect(url):
    host = url.split('://', 1)[1]
    try:
        with _client() as c:
            r = c.get(f'http://{host}/')
    except httpx.HTTPError as exc:
        if any(w in str(exc).lower() for w in ('getaddrinfo', 'name resolution', 'name or service not known', 'nodename nor servname')):
            return item('redirect', 'HTTPS', 'HTTP redireciona para HTTPS', 'na', 'Indisponível: o nome do domínio não resolve.')
        return item('redirect', 'HTTPS', 'HTTP redireciona para HTTPS', 'ok', f'A porta 80 não responde ({exc.__class__.__name__}): ninguém fica em HTTP sem cifra.')
    location = r.headers.get('location', '')
    if r.status_code in (301, 302, 303, 307, 308) and location.lower().startswith('https://'):
        status = 'ok' if r.status_code in (301, 308) else 'warn'
        return item('redirect', 'HTTPS', 'HTTP redireciona para HTTPS', status,
                    f'http:// responde {r.status_code} para {location[:120]}.' + ('' if status == 'ok' else ' Um redirecionamento temporário não fica memorizado pelos navegadores.'),
                    'Usa um redirecionamento permanente (301) — o «Ativar HTTPS» do painel já o configura assim.')
    if r.status_code == 503 and r.headers.get('x-xdc-offline'):
        return item('redirect', 'HTTPS', 'HTTP redireciona para HTTPS', 'na', 'O site está desligado no painel.')
    return item('redirect', 'HTTPS', 'HTTP redireciona para HTTPS', 'bad', f'http:// responde HTTP {r.status_code} sem enviar para https://: as visitas ficam sem cifra.',
                'Ativa o HTTPS com redirecionamento («Ativar HTTPS» na página do projeto) ou, na Cloudflare, liga «Always Use HTTPS».')


def _header_items(r):
    h = r.headers
    out = []
    hsts = h.get('strict-transport-security', '')
    age = re.search(r'max-age\s*=\s*"?(\d+)', hsts, re.I)
    if not hsts:
        out.append(item('hsts', 'Cabeçalhos', 'HSTS (Strict-Transport-Security)', 'bad', 'Sem HSTS: um atacante na rede pode forçar a primeira visita a ficar em HTTP.',
                        'Acrescenta `add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;` ao Nginx do projeto (ou liga HSTS na Cloudflare).'))
    elif not age or int(age[1]) < HSTS_MIN:
        out.append(item('hsts', 'Cabeçalhos', 'HSTS (Strict-Transport-Security)', 'warn', f'HSTS com duração curta ({hsts[:80]}).', 'Usa max-age de pelo menos 15552000 (180 dias); o habitual é 31536000.'))
    else:
        out.append(item('hsts', 'Cabeçalhos', 'HSTS (Strict-Transport-Security)', 'ok', f'Ativo: {hsts[:80]}.'))
    csp = h.get('content-security-policy', '')
    if csp:
        out.append(item('csp', 'Cabeçalhos', 'Content-Security-Policy', 'ok' if "'unsafe-inline'" not in csp or 'script-src' not in csp else 'warn',
                        'Política definida.' if "'unsafe-inline'" not in csp else 'Política definida, mas permite scripts inline (\'unsafe-inline\').',
                        'Retira \'unsafe-inline\' de script-src usando nonces ou hashes.'))
    elif h.get('content-security-policy-report-only'):
        out.append(item('csp', 'Cabeçalhos', 'Content-Security-Policy', 'warn', 'Só em modo de relatório (Report-Only): ainda não bloqueia nada.', 'Quando não houver violações, passa a Content-Security-Policy.'))
    else:
        out.append(item('csp', 'Cabeçalhos', 'Content-Security-Policy', 'warn', 'Sem CSP: um script injetado (XSS) corre sem restrições.',
                        "Define uma política na aplicação ou no Nginx, por exemplo `default-src 'self'` e ajusta ao que o site carrega."))
    nosniff = h.get('x-content-type-options', '').lower()
    out.append(item('nosniff', 'Cabeçalhos', 'X-Content-Type-Options', 'ok' if nosniff == 'nosniff' else 'warn',
                    'nosniff ativo.' if nosniff == 'nosniff' else 'Em falta: o navegador pode interpretar ficheiros com um tipo diferente do enviado.',
                    'Acrescenta `add_header X-Content-Type-Options nosniff always;`.'))
    xfo = h.get('x-frame-options', '').upper()
    frame = re.search(r'frame-ancestors\s+([^;]+)', csp, re.I)
    if xfo in ('DENY', 'SAMEORIGIN') or frame:
        out.append(item('frame', 'Cabeçalhos', 'Proteção contra clickjacking', 'ok', f"{'X-Frame-Options ' + xfo if xfo else 'CSP frame-ancestors ' + frame[1].strip()[:60]}."))
    else:
        out.append(item('frame', 'Cabeçalhos', 'Proteção contra clickjacking', 'warn', 'Outro site pode mostrar este dentro de uma moldura (iframe) e enganar quem clica.',
                        "Acrescenta `add_header X-Frame-Options SAMEORIGIN always;` ou `frame-ancestors 'self'` na CSP."))
    ref = h.get('referrer-policy', '')
    out.append(item('referrer', 'Cabeçalhos', 'Referrer-Policy', 'ok' if ref and ref.lower() not in ('unsafe-url', 'no-referrer-when-downgrade') else 'warn',
                    f'{ref}.' if ref else 'Em falta: os endereços completos (com parâmetros) podem ir para outros sites.',
                    'Acrescenta `add_header Referrer-Policy strict-origin-when-cross-origin always;`.'))
    perm = h.get('permissions-policy', '')
    out.append(item('permissions', 'Cabeçalhos', 'Permissions-Policy', 'ok' if perm else 'warn', 'Definida.' if perm else 'Em falta: não limita câmara, microfone, localização… a scripts de terceiros.',
                    'Acrescenta, por exemplo, `add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;`.'))
    server, powered = h.get('server', ''), h.get('x-powered-by', '')
    leaks = [f'Server: {server}'] if re.search(r'\d', server) else []
    leaks += [f'X-Powered-By: {powered}'] if powered else []
    out.append(item('banner', 'Cabeçalhos', 'Versões do software escondidas', 'warn' if leaks else 'ok',
                    ('Revela ' + '; '.join(x[:60] for x in leaks) + '. Facilita procurar falhas conhecidas dessa versão.') if leaks else 'Não revela versões do servidor nem da framework.',
                    'No Nginx usa `server_tokens off;`; na aplicação desliga o X-Powered-By (Express: `app.disable("x-powered-by")`, PHP: `expose_php = Off`).'))
    return out


def _cookie_item(r):
    cookies = r.headers.get_list('set-cookie') if r is not None else []
    if not cookies:
        return item('cookies', 'Cookies', 'Cookies da página inicial', 'ok', 'A página inicial não define cookies.')
    problems = []
    for raw in cookies:
        name = raw.split('=', 1)[0].strip()[:40]
        attrs = {a.strip().split('=', 1)[0].lower() for a in raw.split(';')[1:]}
        missing = [flag for flag, key in (('Secure', 'secure'), ('HttpOnly', 'httponly'), ('SameSite', 'samesite')) if key not in attrs]
        if missing:
            problems.append((name, missing))
    if not problems:
        return item('cookies', 'Cookies', 'Cookies da página inicial', 'ok', f'{len(cookies)} cookie(s) com Secure, HttpOnly e SameSite.')
    bad = any('Secure' in m for _, m in problems)
    detail = '; '.join(f"{n} sem {', '.join(m)}" for n, m in problems[:5])
    return item('cookies', 'Cookies', 'Cookies da página inicial', 'bad' if bad else 'warn', detail + '.',
                'Marca os cookies de sessão com `Secure; HttpOnly; SameSite=Lax` na configuração da aplicação (sessão/autenticação).')


def check_certificate(host, port=443):
    try:
        context = ssl.create_default_context()
        with socket.create_connection((host, port), timeout=TIMEOUT) as raw:
            with context.wrap_socket(raw, server_hostname=host) as tls:
                cert = tls.getpeercert()
        expires = ssl.cert_time_to_seconds(cert['notAfter'])
    except (OSError, ssl.SSLError, ValueError, KeyError) as exc:
        return item('cert', 'HTTPS', 'Validade do certificado', 'bad', f'Não consegui ler um certificado válido ({str(exc)[:120]}).',
                    'Emite ou renova o certificado («Ativar HTTPS» na página do projeto).')
    issuer = dict(x[0] for x in cert.get('issuer', ()) if x).get('organizationName', '')
    days = int((expires - time.time()) // 86400)
    when = time.strftime('%Y-%m-%d', time.gmtime(expires))
    if days < 7:
        return item('cert', 'HTTPS', 'Validade do certificado', 'bad', f'Expira em {max(days, 0)} dia(s) ({when}).', 'Renova já: `certbot renew` ou «Ativar HTTPS» de novo. Confirma que o certbot.timer está ativo.')
    if days < 21:
        return item('cert', 'HTTPS', 'Validade do certificado', 'warn', f'Expira em {days} dias ({when}).', 'A renovação automática deveria já ter acontecido: vê `systemctl status certbot.timer`.')
    return item('cert', 'HTTPS', 'Validade do certificado', 'ok', f'Válido por mais {days} dias ({when}){" · " + issuer if issuer else ""}.')


def check_sensitive(base):
    """Ficheiros que nunca devem ser públicos. Um site de página única responde 200 com o index.html a tudo: compara com uma
    página que de certeza não existe e ignora respostas em HTML."""
    exposed = []
    try:
        with _client() as c:
            probe = c.get(f'{base}/xdc-audit-{secrets.token_hex(6)}')
            fallback = probe.content if probe.status_code == 200 else None
            for path in SENSITIVE:
                try:
                    r = c.get(base + path)
                except httpx.HTTPError:
                    continue
                if r.status_code != 200 or not r.content or (fallback is not None and r.content == fallback) or _looks_html(r.content):
                    continue
                exposed.append(path)
    except httpx.HTTPError as exc:
        return item('exposed', 'Ficheiros', 'Ficheiros sensíveis expostos', 'na', f'Indisponível: o endereço não respondeu ({exc.__class__.__name__}).')
    if exposed:
        return item('exposed', 'Ficheiros', 'Ficheiros sensíveis expostos', 'bad', 'Acessíveis por qualquer pessoa: ' + ', '.join(exposed) + '.',
                    'Tira estes ficheiros da pasta publicada (o .env vai em Variáveis, não no repositório) e bloqueia-os no Nginx: `location ~ /\\.(?!well-known) { deny all; }`. Se continham segredos, troca-os.')
    return item('exposed', 'Ficheiros', 'Ficheiros sensíveis expostos', 'ok', f'Nenhum de {len(SENSITIVE)} caminhos sensíveis (.env, .git, cópias de segurança…) responde.')


def network_checks(url):
    if not url:
        return [item('network', 'HTTPS', 'Endereço público', 'na', 'Projeto sem endereço público (só interno ou por IP e porta): as verificações de HTTPS não se aplicam.')]
    host = url.split('://', 1)[1]
    hostname, _, port = host.partition(':')
    local = url.startswith('http://')
    with ThreadPoolExecutor(max_workers=4) as pool:
        https_future = pool.submit(check_https, url) if not local else None
        redirect_future = pool.submit(check_redirect, url) if not local else None
        cert_future = pool.submit(check_certificate, hostname, int(port or 443)) if not local else None
        exposed_future = pool.submit(check_sensitive, url if local else f'https://{host}')
        out = []
        response = None
        if local:
            out.append(item('https', 'HTTPS', 'HTTPS acessível', 'na', 'Nome só da rede local: sem certificado público.'))
            try:
                with _client(follow=True) as c:
                    response = c.get(url + '/')
            except httpx.HTTPError:
                response = None
        else:
            https_item, response = https_future.result()
            out += [https_item, redirect_future.result(), cert_future.result()]
        if response is not None and response.status_code == 503 and response.headers.get('x-xdc-offline'):
            out.append(item('headers', 'Cabeçalhos', 'Cabeçalhos de segurança', 'na', 'O site está desligado no painel: liga-o para verificar os cabeçalhos da aplicação.'))
        elif response is not None:
            out += _header_items(response)
            out.append(_cookie_item(response))
        else:
            out.append(item('headers', 'Cabeçalhos', 'Cabeçalhos de segurança', 'na', 'Indisponível: a página inicial não respondeu.'))
        out.append(exposed_future.result())
    return out


# ================================================================ servidor
def _release(site):
    from . import deploy
    current = deploy.site_path(site) / 'current'
    return current.resolve() if current.exists() else None


def _find(root, name, depth=3, limit=8):
    found = []
    skip = {'node_modules', '.git', 'bin', 'obj', 'vendor', '.venv', 'dist', 'build'}

    def walk(folder, level):
        if level > depth or len(found) >= limit:
            return
        try:
            entries = sorted(folder.iterdir())
        except OSError:
            return
        for p in entries:
            if p.is_symlink():
                continue
            if p.is_file() and (p.name == name or (name.startswith('*') and p.name.endswith(name[1:]))):
                found.append(p)
            elif p.is_dir() and p.name not in skip:
                walk(p, level + 1)
    walk(root, 0)
    return found


def _as_site(site, args, cwd, timeout=120):
    """Como os comandos do deploy: o utilizador isolado do projeto, ambiente limpo, HOME próprio. Não falha com código ≠ 0
    (o npm audit e o composer audit saem com 1 quando há vulnerabilidades)."""
    from . import deploy
    user = deploy.user_for(site)
    home = deploy.user_home(user) or '/nonexistent'
    env = {'HOME': home, 'XDG_CACHE_HOME': f'{home}/.cache', 'npm_config_cache': f'{home}/.npm', 'COMPOSER_HOME': f'{home}/.composer',
           'DOTNET_CLI_TELEMETRY_OPTOUT': '1', 'DOTNET_NOLOGO': '1', 'npm_config_update_notifier': 'false'}
    return system.run(deploy.unthrottled([*deploy.clean_env(env), 'runuser', '-u', user, '--', *args]), cwd=str(cwd), timeout=timeout, check=False)


def _severity_item(cid, title, counts, tool, fix):
    critical, high = counts.get('critical', 0), counts.get('high', 0)
    total = sum(counts.values())
    if not total:
        return item(cid, 'Dependências', title, 'ok', f'{tool}: sem vulnerabilidades conhecidas.')
    parts = ', '.join(f'{n} {k}' for k, n in counts.items() if n)
    return item(cid, 'Dependências', title, 'bad' if critical or high else 'warn', f'{tool}: {total} vulnerabilidade(s) ({parts}).', fix)


def npm_counts(output):
    start = output.find('{')
    data = json.loads(output[start:]) if start >= 0 else {}
    meta = (data.get('metadata') or {}).get('vulnerabilities') or {}
    if not meta and 'error' in data:
        raise ValueError((data['error'] or {}).get('summary') or 'npm audit falhou')
    return {k: int(meta.get(k) or 0) for k in ('critical', 'high', 'moderate', 'low')}


def dotnet_counts(output):
    counts = {'critical': 0, 'high': 0, 'moderate': 0, 'low': 0}
    for sev in re.findall(r'^\s*>\s+\S+\s+.*?\b(Critical|High|Moderate|Low)\b', output, re.M | re.I):
        counts[sev.lower()] += 1
    return counts


def composer_counts(output):
    start = output.find('{')
    data = json.loads(output[start:]) if start >= 0 else {}
    counts = {'critical': 0, 'high': 0, 'moderate': 0, 'low': 0}
    for advisories in (data.get('advisories') or {}).values():
        for a in (advisories.values() if isinstance(advisories, dict) else advisories):
            sev = str((a or {}).get('severity') or 'high').lower()
            counts['moderate' if sev == 'medium' else sev if sev in counts else 'high'] += 1
    return counts


def dependency_checks(site):
    if not system.LINUX:
        return [item('deps', 'Dependências', 'Dependências vulneráveis', 'na', 'Indisponível: só num servidor Linux.')]
    release = _release(site)
    if not release:
        return [item('deps', 'Dependências', 'Dependências vulneráveis', 'na', 'Ainda sem release publicada.')]
    out = []
    locks = _find(release, 'package-lock.json')
    if locks:
        if shutil.which('npm'):
            counts, errors = {}, []
            for lock in locks:
                try:
                    for k, v in npm_counts(_as_site(site, ['npm', 'audit', '--json', '--omit=dev'], lock.parent, timeout=120)).items():
                        counts[k] = counts.get(k, 0) + v
                except (RuntimeError, ValueError) as exc:
                    errors.append(f'{lock.parent.relative_to(release) or "."}: {str(exc)[:100]}')
            if errors and not counts:
                out.append(item('deps-npm', 'Dependências', 'Pacotes npm', 'na', 'Indisponível: ' + '; '.join(errors)))
            else:
                out.append(_severity_item('deps-npm', 'Pacotes npm', counts, 'npm audit', 'Atualiza os pacotes afetados (`npm audit fix` no repositório, depois publica). Vê os detalhes com `npm audit --omit=dev`.'))
        else:
            out.append(item('deps-npm', 'Dependências', 'Pacotes npm', 'na', 'Indisponível: o npm não está instalado.'))
    projects = _find(release, '*.csproj', depth=4)
    if projects:
        if shutil.which('dotnet'):
            counts = {}
            for project in projects[:4]:
                text = _as_site(site, ['dotnet', 'list', str(project), 'package', '--vulnerable', '--include-transitive'], project.parent, timeout=180)
                for k, v in dotnet_counts(text).items():
                    counts[k] = counts.get(k, 0) + v
            out.append(_severity_item('deps-dotnet', 'Dependências', 'Pacotes NuGet (.NET)', counts, 'dotnet list package --vulnerable',
                                      'Atualiza as versões no .csproj (`dotnet add package <nome>`) e publica de novo.'))
        else:
            out.append(item('deps-dotnet', 'Dependências', 'Pacotes NuGet (.NET)', 'na', 'Indisponível: o SDK .NET não está instalado no servidor.'))
    composer = _find(release, 'composer.lock', depth=2)
    if composer:
        if shutil.which('composer'):
            try:
                counts = composer_counts(_as_site(site, ['composer', 'audit', '--format=json', '--locked', '--no-interaction'], composer[0].parent))
                out.append(_severity_item('deps-composer', 'Dependências', 'Pacotes PHP (Composer)', counts, 'composer audit', 'Atualiza os pacotes afetados (`composer update <pacote>`) e publica de novo.'))
            except ValueError as exc:
                out.append(item('deps-composer', 'Dependências', 'Pacotes PHP (Composer)', 'na', f'Indisponível: {str(exc)[:120]}'))
        else:
            out.append(item('deps-composer', 'Dependências', 'Pacotes PHP (Composer)', 'na', 'Indisponível: o Composer não está instalado.'))
    if not out:
        out.append(item('deps', 'Dependências', 'Dependências vulneráveis', 'na', 'Sem package-lock.json, .csproj nem composer.lock na release.'))
    return out


def file_checks(site):
    if not system.LINUX:
        return [item('perms', 'Ficheiros', 'Permissões e donos', 'na', 'Indisponível: só num servidor Linux.')]
    import pwd
    from . import deploy
    out = []
    base = deploy.site_path(site)
    user = deploy.user_for(site)
    try:
        uid = pwd.getpwnam(user).pw_uid
    except KeyError:
        uid = None
    env = base / 'shared' / '.env'
    if env.exists():
        st = env.stat()
        mode = st.st_mode & 0o777
        owner_ok = uid is None or st.st_uid in (uid, 0)
        if mode & 0o077:
            out.append(item('env', 'Ficheiros', 'Permissões do shared/.env', 'bad', f'Permissões {oct(mode)[2:]}: outros utilizadores do servidor conseguem ler os segredos.',
                            f'`chmod 600 {env}` (o painel grava-o assim ao guardar as Variáveis).'))
        elif not owner_ok:
            out.append(item('env', 'Ficheiros', 'Permissões do shared/.env', 'warn', 'O dono não é o utilizador do projeto.', f'`chown {user}:{user} {env}`.'))
        else:
            out.append(item('env', 'Ficheiros', 'Permissões do shared/.env', 'ok', f'{oct(mode)[2:]}, só o utilizador do projeto o lê.'))
    else:
        out.append(item('env', 'Ficheiros', 'Permissões do shared/.env', 'ok', 'O projeto não tem ficheiro .env.'))
    release = _release(site)
    if release and uid is not None:
        try:
            wrong = release.stat().st_uid != uid
            writable = system.run(['find', str(release), '-xdev', '-perm', '-o+w', '!', '-type', 'l', '-print', '-quit'], check=False, timeout=30).strip()
        except (OSError, RuntimeError):
            wrong, writable = False, ''
        if writable:
            out.append(item('owner', 'Ficheiros', 'Donos dos ficheiros do projeto', 'bad', f'Há ficheiros que qualquer utilizador pode alterar (ex.: {writable[:120]}).',
                            f'`chmod -R o-w {release}` e publica de novo.'))
        elif wrong:
            out.append(item('owner', 'Ficheiros', 'Donos dos ficheiros do projeto', 'warn', 'A release publicada não pertence ao utilizador isolado do projeto.',
                            f'`chown -R {user}:{user} {base}` ou publica de novo.'))
        else:
            out.append(item('owner', 'Ficheiros', 'Donos dos ficheiros do projeto', 'ok', f'A release pertence a {user} e ninguém mais a pode alterar.'))
    return out


def monitoring_check(site):
    rows = healthmonitor.site_monitors(site)
    if not healthmonitor.site_url(site):
        return item('uptime', 'Monitorização', 'Monitorização de disponibilidade', 'na', 'Projeto sem endereço público.')
    if not rows:
        return item('uptime', 'Monitorização', 'Monitorização de disponibilidade', 'warn', 'Ninguém é avisado se o site deixar de responder.',
                    'No separador Resumo, em «Disponibilidade», carrega em «Vigiar este projeto».')
    active = [m for m in rows if m.get('enabled')]
    if not active:
        return item('uptime', 'Monitorização', 'Monitorização de disponibilidade', 'warn', 'O monitor do projeto está em pausa.', 'Retoma-o no separador Resumo.')
    return item('uptime', 'Monitorização', 'Monitorização de disponibilidade', 'ok', f'{len(active)} monitor(es) ativo(s), com alertas quando o site cair.')


# ================================================================ auditoria
def audit(site, log=print):
    started = time.time()
    url = healthmonitor.site_url(site) if site.get('deployed_at') else None
    if site.get('deployed_at') and not url and site.get('access') != 'internal':
        log('Projeto sem domínio: só as verificações no servidor.')
    items = []
    for name, step in (('rede', lambda: network_checks(url)), ('dependências', lambda: dependency_checks(site)), ('ficheiros', lambda: file_checks(site)),
                       ('monitorização', lambda: [monitoring_check(site)])):
        log(f'A verificar: {name}…')
        try:
            items += step()
        except Exception as exc:   # noqa: BLE001 - uma verificação que falha não estraga as outras
            items.append(item(name, name.capitalize(), f'Verificação de {name}', 'na', f'Indisponível: {str(exc)[:160]}'))
    value = score(items)
    result = {'at': time.time(), 'url': url, 'score': value, 'grade': grade(value), 'items': items, 'seconds': round(time.time() - started, 1),
              'counts': {k: sum(1 for i in items if i['status'] == k) for k in ('ok', 'warn', 'bad', 'na')}}
    store.set_setting(f"siteaudit:{site['id']}", result)
    log(f"Pontuação: {value if value is not None else '—'} / 100 ({result['counts']['bad']} grave(s), {result['counts']['warn']} a melhorar).")
    return result


def cached(site_id):
    return store.setting(f'siteaudit:{site_id}')


# ---------------------------------------------------------------- API
def _site(site_id):
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Site não encontrado.')
    return site


@router.get('/sites/{site_id}/security')
def security_get(site_id: str):
    site = _site(site_id)
    running = _core().running_job(f'site.{site_id}.audit')
    return {'audit': cached(site_id), 'running': bool(running), 'job_id': running or None, 'linux': bool(system.LINUX), 'url': healthmonitor.site_url(site)}


@router.post('/sites/{site_id}/security')
def security_run(site_id: str):
    _site(site_id)
    return _core().enqueue(f'site.{site_id}.audit', lambda log: audit(store.site(site_id) or {'id': site_id}, log) and None, unique=True)


@router.get('/security/sites')
def security_summary():
    rows = []
    for s in store.sites():
        a = cached(s['id']) or {}
        rows.append({'id': s['id'], 'name': s.get('name') or s['id'], 'url': healthmonitor.site_url(s), 'deployed': bool(s.get('deployed_at')),
                     'score': a.get('score'), 'grade': a.get('grade'), 'at': a.get('at'), 'counts': a.get('counts'),
                     'worst': [i['title'] for i in a.get('items', []) if i['status'] == 'bad'][:3]})
    scored = [r['score'] for r in rows if r['score'] is not None]
    return {'sites': rows, 'average': round(sum(scored) / len(scored)) if scored else None}
