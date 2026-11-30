"""Release based deployments. Repository code always runs as an isolated site user."""
import hashlib
import json
import os
import re
import shutil
import time
import urllib.request
from pathlib import Path

from . import store, system

ROOT = Path(os.environ.get('XDC_SITES', '/srv/xdc/sites'))
SLUG = re.compile(r'[a-z][a-z0-9-]{1,30}')
DOMAIN = re.compile(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}')


def validate(config):
    if not SLUG.fullmatch(config.get('id', '')):
        raise ValueError('A pasta deve ter 2–31 caracteres: letras minúsculas, números e hífen; começa por uma letra.')
    if not DOMAIN.fullmatch(config.get('domain', '')):
        raise ValueError('Indica um domínio válido, sem protocolo ou caminho.')
    if not re.fullmatch(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?', config.get('repository', '')):
        raise ValueError('Usa um URL HTTPS de repositório GitHub, sem credenciais.')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,100}', config.get('branch', 'main')) or '..' in config.get('branch', ''):
        raise ValueError('Branch inválida.')
    if config.get('runtime') not in {'static', 'node', 'php'}:
        raise ValueError('Runtime não suportado.')
    if not 1024 <= int(config.get('port', 3000)) <= 65535:
        raise ValueError('A porta tem de estar entre 1024 e 65535.')
    if not re.fullmatch(r'[A-Za-z0-9_./-]{1,120}', config.get('public_dir', '.')) or '..' in Path(config.get('public_dir', '.')).parts or config.get('public_dir', '').startswith('/'):
        raise ValueError('Diretório público inválido.')
    if config.get('build', 'none') not in {'none', 'npm'}:
        raise ValueError('Build inválida.')
    if config.get('runtime') == 'php' and not re.fullmatch(r'/run/php/[a-zA-Z0-9.-]+\.sock', config.get('php_socket', '')):
        raise ValueError('Indica o socket PHP-FPM em /run/php/*.sock.')
    if config.get('credential') and not re.fullmatch(r'[0-9a-f]{12}', str(config['credential'])):
        raise ValueError('Credencial GitHub inválida.')
    config['auto_deploy'] = bool(config.get('auto_deploy', False))
    return config


def as_user(user, args, cwd=None, timeout=600, env=None):
    return system.run(['runuser', '-u', user, '--', *args], cwd=cwd, timeout=timeout, env=env)


def ensure_user(user, home=None):
    try:
        system.run(['id', '-u', user])
    except RuntimeError:
        system.run(['useradd', '--system', '--user-group', '--create-home', *(['--home-dir', home] if home else []), '--shell', '/usr/sbin/nologin', user])


def prepare_release(cfg, base, user, log, private=False):
    """Clone cfg['repository'] at cfg['branch'] into base/releases/<ns> as `user` and build it.
    Returns (release_path, commit_info). Tokens are passed through GIT_CONFIG_* env only."""
    from . import gitops
    env = gitops.git_env(gitops.token_for(cfg.get('credential')))
    (base / 'releases').mkdir(parents=True, exist_ok=True)
    (base / 'shared').mkdir(exist_ok=True)
    mode = 0o750 if private else 0o755
    for directory in [base, base / 'releases']:
        directory.chmod(mode)
    (base / 'shared').chmod(0o700)
    system.run(['chown', '-R', f'{user}:{user}', str(base / 'shared')])
    if private:
        system.run(['chown', f'root:{user}', str(base), str(base / 'releases')])
    release = base / 'releases' / str(time.time_ns())
    release.mkdir()
    release.chmod(mode)
    system.run(['chown', f'{user}:{user}', str(release)])
    log(f"A obter {cfg['repository'].replace('https://github.com/', '')}@{cfg['branch']} como utilizador isolado {user}…")
    log(as_user(user, ['git', 'clone', '--depth', '1', '--branch', cfg['branch'], '--', cfg['repository'], str(release)], env=env))
    raw = as_user(user, ['git', 'log', '-1', '--format=%H%n%an%n%ct%n%s'], cwd=release).strip().split('\n')
    info = {'sha': raw[0], 'author': raw[1] if len(raw) > 1 else '', 'date': int(raw[2]) if len(raw) > 2 and raw[2].isdigit() else None,
            'message': raw[3][:200] if len(raw) > 3 else ''}
    shutil.rmtree(release / '.git', ignore_errors=True)
    runtime, build = cfg.get('runtime'), cfg.get('build', 'none')
    if build == 'npm':
        log('npm ci && npm run build…')
        log(as_user(user, ['npm', 'ci'], cwd=release, timeout=1200))
        log(as_user(user, ['npm', 'run', 'build'], cwd=release, timeout=1200))
    elif runtime == 'node' and (release / 'package.json').exists():
        log(as_user(user, ['npm', 'ci', '--omit=dev'], cwd=release, timeout=1200))
    if runtime == 'python' and (release / 'requirements.txt').exists():
        log('A criar ambiente Python e instalar requirements.txt…')
        log(as_user(user, ['python3', '-m', 'venv', '.venv'], cwd=release, timeout=300))
        log(as_user(user, ['.venv/bin/pip', 'install', '-q', '-r', 'requirements.txt'], cwd=release, timeout=1800))
    if runtime == 'php' and (release / 'composer.json').exists() and shutil.which('composer'):
        log(as_user(user, ['composer', 'install', '--no-dev', '--no-interaction', '--optimize-autoloader'], cwd=release, timeout=1200))
    env_file = base / 'shared' / '.env'
    if env_file.exists() and not (release / '.env').exists():
        (release / '.env').symlink_to(env_file)
    return release, info


def prune_releases(base, keep=5):
    """Keep the newest releases plus whatever `current` points to."""
    releases = base / 'releases'
    if not releases.is_dir():
        return
    current = (base / 'current').resolve() if (base / 'current').exists() else None
    for old in sorted([p for p in releases.iterdir() if p.is_dir()], key=lambda p: p.name)[:-keep]:
        if old.resolve() != current:
            shutil.rmtree(old, ignore_errors=True)


def site_path(site):
    if not SLUG.fullmatch(site['id']):
        raise ValueError('Site inválido.')
    path = ROOT / site['id']
    if path.is_symlink() or path.resolve().parent != ROOT.resolve():
        raise RuntimeError('Caminho do site inválido.')
    return path


def user_for(site):
    return 'xdc-' + site['id'][:20] + '-' + hashlib.sha256(site['id'].encode()).hexdigest()[:6]


def as_site(site, args, cwd=None, timeout=600):
    return system.run(['runuser', '-u', user_for(site), '--', *args], cwd=cwd, timeout=timeout)


def provision_user(site):
    user = user_for(site)
    try:
        system.run(['id', '-u', user])
    except RuntimeError:
        system.run(['useradd', '--system', '--user-group', '--create-home', '--shell', '/usr/sbin/nologin', user])


def nginx_text(site):
    root = f"{site_path(site).as_posix()}/current/{site['public_dir']}"
    if site['runtime'] == 'node':
        location = f'''location / {{
        proxy_pass http://127.0.0.1:{site['port']};
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }}'''
    elif site['runtime'] == 'php':
        location = f'''location / {{ try_files $uri $uri/ /index.php?$query_string; }}
    location ~ \\.php$ {{
        try_files $uri =404;
        include fastcgi_params;
        fastcgi_param SCRIPT_FILENAME $realpath_root$fastcgi_script_name;
        fastcgi_pass unix:{site['php_socket']};
    }}'''
    else:
        location = 'location / { try_files $uri $uri/ =404; }'
    return f'''# Managed by XDC Server. Site: {site['id']}
server {{
    listen 80;
    server_name {site['domain']};
    root {root};
    index index.html index.php;
    access_log /var/log/nginx/xdc-{site['id']}.access.log;
    error_log /var/log/nginx/xdc-{site['id']}.error.log;
    client_max_body_size 32m;
    {location}
    location ~ /\\. {{ deny all; }}
}}
'''


def publish_nginx(site):
    path = Path('/etc/nginx/conf.d') / f"xdc-{site['id']}.conf"
    path.parent.mkdir(parents=True, exist_ok=True)
    # Preserve Certbot-managed TLS configuration on subsequent releases.
    if path.exists():
        system.run(['nginx', '-t'])
        return
    path.write_text(nginx_text(site))
    try:
        system.run(['nginx', '-t'])
        system.run(['systemctl', 'reload', 'nginx'])
    except Exception:
        path.unlink(missing_ok=True)
        raise


def node_service(site):
    user = user_for(site)
    text = f'''[Unit]
Description=XDC site {site['id']}
After=network.target
[Service]
Type=simple
User={user}
Group={user}
WorkingDirectory={site_path(site)}/current
Environment=NODE_ENV=production
Environment=PORT={site['port']}
Environment=HOST=127.0.0.1
EnvironmentFile=-{site_path(site)}/shared/.env
ExecStart={shutil.which('npm') or '/usr/bin/npm'} start
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths={site_path(site)}
CPUAccounting=true
MemoryAccounting=true
TasksMax=256
[Install]
WantedBy=multi-user.target
'''
    Path(f"/etc/systemd/system/xdc-site-{site['id']}.service").write_text(text)
    system.run(['systemctl', 'daemon-reload'])
    system.run(['systemctl', 'enable', f"xdc-site-{site['id']}"])
    system.run(['systemctl', 'restart', f"xdc-site-{site['id']}"])


def switch(link, release):
    temporary = link.parent / '.current-next'
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(release, target_is_directory=True)
    temporary.replace(link)


def deploy(site_id, log):
    system.require_linux()
    site = validate(store.site(site_id) or {})
    if not system.capabilities()['systemd'] or not shutil.which('nginx'):
        raise RuntimeError('Instala Nginx e usa um servidor com systemd antes de publicar sites.')
    base = site_path(site)
    provision_user(site)
    ROOT.mkdir(parents=True, exist_ok=True)
    ROOT.chmod(0o755)
    release, info = prepare_release(site, base, user_for(site), log)
    commit = info['sha']
    public = release / site['public_dir']
    if not public.is_dir() or not public.resolve().is_relative_to(release.resolve()):
        raise RuntimeError('O diretório público não existe ou sai da release.')
    previous = (base / 'current').resolve() if (base / 'current').exists() else None
    try:
        switch(base / 'current', release)
        if site['runtime'] == 'node':
            node_service(site)
            healthy = False
            for _ in range(20):
                time.sleep(1)
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{site['port']}/", timeout=2) as r:
                        healthy = r.status < 400
                    if healthy:
                        break
                except Exception:
                    continue
            if not healthy:
                raise RuntimeError('Health check HTTP falhou. A release anterior será restaurada, se existir.')
        publish_nginx(site)
    except Exception:
        if previous:
            switch(base / 'current', previous)
            if site['runtime'] == 'node':
                system.run(['systemctl', 'restart', f"xdc-site-{site['id']}"], check=False)
        else:
            (base / 'current').unlink(missing_ok=True)
            if site['runtime'] == 'node':
                system.run(['systemctl', 'stop', f"xdc-site-{site['id']}"], check=False)
        raise
    old_commit = site.get('commit')
    site = store.site(site_id) or site
    site.update(commit=commit, commit_info=info, previous_commit=old_commit, deployed_at=time.time(), previous=str(previous) if previous else None, status='deployed')
    store.save_site(site)
    store.execute('DELETE FROM settings WHERE key=?', (f'git:status:site:{site_id}',))
    prune_releases(base)
    log(f"Release publicada: {commit[:12]} · {info.get('message', '')}")


def rollback(site_id, log):
    system.require_linux()
    site = store.site(site_id)
    if not site or not site.get('previous'):
        raise RuntimeError('Não existe uma release anterior.')
    base = site_path(site)
    previous = Path(site['previous'])
    if not previous.resolve().is_relative_to((base / 'releases').resolve()) or not previous.is_dir():
        raise RuntimeError('Release anterior inválida.')
    current = (base / 'current').resolve()
    switch(base / 'current', previous)
    try:
        if site['runtime'] == 'node':
            system.run(['systemctl', 'restart', f"xdc-site-{site['id']}"])
        system.run(['nginx', '-t'])
        system.run(['systemctl', 'reload', 'nginx'])
    except Exception:
        switch(base / 'current', current)
        if site['runtime'] == 'node':
            system.run(['systemctl', 'restart', f"xdc-site-{site['id']}"], check=False)
        raise
    site.update(previous=str(current), commit=site.get('previous_commit') or site.get('commit'), previous_commit=site.get('commit'), deployed_at=time.time())
    store.save_site(site)
    log('Release anterior restaurada.')


def site_metrics(site):
    base = site_path(site)
    result = {'cpu_ns': None, 'memory': None, 'tasks': None, 'active': None, 'size': None, 'files': []}
    if base.exists():
        result['files'] = [{'name': p.name, 'directory': p.is_dir(), 'symlink': p.is_symlink()} for p in base.iterdir()]
    if system.capabilities()['systemd'] and site['runtime'] == 'node':
        raw = system.run(['systemctl', 'show', f"xdc-site-{site['id']}", '-p', 'CPUUsageNSec', '-p', 'MemoryCurrent', '-p', 'TasksCurrent', '-p', 'ActiveState'], check=False)
        values = dict(line.split('=', 1) for line in raw.splitlines() if '=' in line)
        for source, target in [('CPUUsageNSec', 'cpu_ns'), ('MemoryCurrent', 'memory'), ('TasksCurrent', 'tasks')]:
            value = values.get(source, '')
            result[target] = int(value) if value.isdigit() and int(value) < 2**63 else None
        result['active'] = values.get('ActiveState')
    return result


def environment_keys(site):
    path = site_path(site) / 'shared' / '.env'
    if not path.is_file() or path.is_symlink():
        return []
    return [line.split('=', 1)[0] for line in path.read_text().splitlines() if re.match(r'^[A-Z_][A-Z0-9_]*=', line)]


def save_environment(site, values):
    system.require_linux()
    if len(values) > 100:
        raise ValueError('Máximo de 100 variáveis.')
    for key, value in values.items():
        if not re.fullmatch(r'[A-Z_][A-Z0-9_]{0,79}', key) or not isinstance(value, str) or len(value) > 8192 or any(c in value for c in ['\n', '\r', '\x00']):
            raise ValueError('Variáveis inválidas: usa nomes em maiúsculas e valores numa única linha.')
        if key in {'PORT', 'HOST', 'NODE_ENV', 'PATH', 'LD_PRELOAD', 'LD_LIBRARY_PATH'}:
            raise ValueError(f'{key} é gerida pelo sistema e não pode ser alterada.')
    base = site_path(site)
    shared = base / 'shared'
    if not shared.is_dir() or shared.is_symlink():
        raise RuntimeError('Faz primeiro um deploy para criar a estrutura do site.')
    import tempfile
    fd, temporary = tempfile.mkstemp(prefix='.env-', dir=shared)
    try:
        with os.fdopen(fd, 'w') as file:
            for key, value in values.items():
                escaped = value.replace('\\', '\\\\').replace('"', '\\"')
                file.write(f'{key}="{escaped}"\n')
        Path(temporary).chmod(0o600)
        Path(temporary).replace(shared / '.env')
    finally:
        Path(temporary).unlink(missing_ok=True)


def browse(site, relative=''):
    base = site_path(site)
    if not base.exists():
        return {'path': relative, 'entries': []}
    if '\\' in relative or any(part == '..' for part in Path(relative).parts) or Path(relative).is_absolute():
        raise ValueError('Caminho inválido.')
    target = (base / relative).resolve()
    if not target.is_relative_to(base.resolve()) or not target.is_dir():
        raise ValueError('Diretório fora do site ou inexistente.')
    entries = []
    for path in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
        try:
            info = path.lstat()
            inside = path.resolve().is_relative_to(base.resolve())
            entries.append({'name': path.name, 'directory': path.is_dir() and inside, 'symlink': path.is_symlink(),
                            'size': info.st_size if not path.is_dir() else None, 'modified': info.st_mtime})
        except OSError:
            pass
        if len(entries) >= 500:
            break
    return {'path': relative, 'entries': entries}


def tls(site_id, email):
    system.require_linux()
    site = store.site(site_id)
    if not site or not site.get('deployed_at'):
        raise RuntimeError('Publica o site antes de emitir o certificado.')
    if not re.fullmatch(r'[A-Za-z0-9._+%-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', email):
        raise ValueError('Email inválido.')
    return system.run(['certbot', '--nginx', '--non-interactive', '--agree-tos', '--redirect', '-m', email, '-d', site['domain']], timeout=300)
