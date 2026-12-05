# XDC Control - (c) 2026 X Delta Core - XDC-SIG:3175254269bb70d7 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""PostgreSQL no próprio servidor: instalar (pacote da distribuição: no Debian 13 é o 17), configurar e ver o estado.

Configuração aplicada pelo painel (ficheiro `conf.d/90-xdc.conf` do cluster, sempre substituído por inteiro):
  - escuta só em 127.0.0.1 e ::1 (as aplicações deste servidor ligam-se; de fora ninguém chega à porta 5432);
  - palavras-passe guardadas em scram-sha-256 e `pg_hba.conf` só com `peer` (socket local) e `scram-sha-256` (127.0.0.1/::1);
  - memória calculada a partir da RAM (shared_buffers, effective_cache_size, work_mem, maintenance_work_mem), com metade
    da fatia quando o MariaDB também corre no servidor (durante uma migração os dois vivem lado a lado);
  - arranque automático com o sistema (`systemctl enable postgresql`).
O `pg_hba.conf` só é reescrito quando tem apenas regras locais: regras próprias (por exemplo para uma rede Docker) ficam como
estão e o painel avisa. Antes de mudar, guarda uma cópia `pg_hba.conf.xdc-<data>`."""
import os
import re
import shutil
import time
from pathlib import Path

import psutil
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import store, system

router = APIRouter(prefix='/api/dbhub/postgres')   # /api/dbhub: só administradores (accounts.ADMIN_ONLY)
ETC = Path('/etc/postgresql')
CONF_NAME = '90-xdc.conf'
LOOPBACK = {'127.0.0.1/32', '::1/128', 'localhost', 'samehost', '127.0.0.1', '::1'}
SETTINGS = ('server_version', 'listen_addresses', 'port', 'password_encryption', 'max_connections', 'shared_buffers', 'effective_cache_size',
            'work_mem', 'maintenance_work_mem', 'data_directory', 'hba_file')
MANAGED_HBA = """# Gerido pelo XDC Control (Bases de dados → PostgreSQL). A versão anterior ficou em pg_hba.conf.xdc-*.
# TYPE  DATABASE        USER            ADDRESS                 METHOD
local   all             postgres                                peer
local   all             all                                     peer
host    all             all             127.0.0.1/32            scram-sha-256
host    all             all             ::1/128                 scram-sha-256
local   replication     all                                     peer
host    replication     all             127.0.0.1/32            scram-sha-256
host    replication     all             ::1/128                 scram-sha-256
"""


def _core():
    from . import app
    return app


# ---------------------------------------------------------------- cálculo (sem efeitos, testável em qualquer sistema)
def _mb(value):
    return f'{int(value)}MB'


def tuning(ram_bytes, cpus=1, shared_with_mariadb=False, connections=100):
    """Memória do PostgreSQL a partir da RAM. Com o MariaDB ao lado, o PostgreSQL fica com metade da fatia habitual."""
    ram = max(256, int(ram_bytes) // 1048576)                       # MB
    share = 8 if shared_with_mariadb else 4                          # 25 % sozinho, 12,5 % com o MariaDB ao lado
    shared = min(8192, max(64, ram // share))
    cache = min(ram * 3 // 4, max(128, ram // (2 if not shared_with_mariadb else 3)))
    maintenance = min(1024, max(32, ram // 16))
    work = min(64, max(4, (ram - shared) // (connections * 4)))
    return {'max_connections': str(connections), 'shared_buffers': _mb(shared), 'effective_cache_size': _mb(cache),
            'maintenance_work_mem': _mb(maintenance), 'work_mem': _mb(work), 'wal_buffers': _mb(16) if shared >= 512 else '-1',
            'checkpoint_completion_target': '0.9', 'random_page_cost': '1.1', 'effective_io_concurrency': '200',
            'max_worker_processes': str(max(2, min(16, int(cpus or 1)))),
            'max_parallel_workers_per_gather': str(max(0, min(4, int(cpus or 1) // 2)))}


def config_text(settings):
    lines = ['# Gerido pelo XDC Control (Bases de dados → PostgreSQL). Este ficheiro é substituído por inteiro a cada configuração.',
             "listen_addresses = '127.0.0.1,::1'", "password_encryption = 'scram-sha-256'"]
    for key, value in settings.items():
        lines.append(f"{key} = {value if re.fullmatch(r'-?[0-9.]+', value) else repr(value)}")
    return '\n'.join(lines) + '\n'


def hba_rules(text):
    """Regras efetivas de um pg_hba.conf: [(tipo, base, utilizador, endereço ou '', método)]."""
    rules = []
    for raw in text.splitlines():
        line = raw.split('#', 1)[0].strip()
        if not line or line.startswith('include'):
            continue
        parts = line.split()
        if parts[0] == 'local' and len(parts) >= 4:
            rules.append(('local', parts[1], parts[2], '', parts[3]))
        elif parts[0].startswith('host') and len(parts) >= 5:
            address = parts[3] if '/' in parts[3] or not re.fullmatch(r'[0-9.:a-fA-F]+', parts[3]) else f'{parts[3]}/{parts[4]}'
            method = parts[4] if '/' in parts[3] or not re.fullmatch(r'[0-9.:a-fA-F]+', parts[3]) else (parts[5] if len(parts) > 5 else '')
            rules.append((parts[0], parts[1], parts[2], address, method))
    return rules


def hba_review(text):
    """Problemas de um pg_hba.conf e se o painel o pode substituir pelo seu (só regras locais = sim)."""
    problems, custom = [], False
    for kind, _db, _user, address, method in hba_rules(text):
        host, _, mask = address.partition('/')
        if kind != 'local' and not (host in LOOPBACK and mask in ('', '32', '128', '255.255.255.255')):
            custom = True
            problems.append(f'regra {kind} para {address} ({method})')
        if method in ('trust', 'password'):
            problems.append(f"método «{method}» em {kind} {address or 'socket local'}")
        elif method == 'md5':
            problems.append(f'método md5 (antigo) em {kind} {address}')
    return {'problems': problems, 'replaceable': not custom}


# ---------------------------------------------------------------- estado do servidor
def cluster_dir():
    """/etc/postgresql/<versão>/main da versão mais recente instalada (o Debian pode ter várias lado a lado)."""
    found = [p for p in ETC.glob('*/main') if p.parent.name.replace('.', '').isdigit()] if ETC.is_dir() else []
    return max(found, key=lambda p: float(p.parent.name)) if found else None


def psql_admin(sql, db='postgres', timeout=30):
    return system.run(['runuser', '-u', 'postgres', '--', 'psql', '-X', '-At', '-F', '\t', '-d', db, '-c', sql], timeout=timeout)


def _settings():
    names = ','.join(f"'{n}'" for n in SETTINGS)
    raw = psql_admin(f'SELECT name, current_setting(name) FROM pg_settings WHERE name IN ({names})')
    return dict(line.split('\t', 1) for line in raw.strip().splitlines() if '\t' in line)


def installed():
    return bool(system.LINUX and shutil.which('psql') and (shutil.which('pg_ctlcluster') or Path('/usr/lib/postgresql').is_dir()))


def status():
    ram, cpus = psutil.virtual_memory().total, psutil.cpu_count() or 1
    mariadb = bool(shutil.which('mariadbd') or Path('/usr/sbin/mariadbd').exists() or shutil.which('mysqld'))
    out = {'linux': system.LINUX, 'installed': installed(), 'running': False, 'enabled': None, 'version': None, 'cluster': None,
           'managed': False, 'settings': {}, 'hba': None, 'md5_roles': [], 'databases': 0, 'ram': ram, 'cpus': cpus, 'mariadb': mariadb,
           'recommended': tuning(ram, cpus, mariadb), 'configured': store.setting('pgserver:configured') or None}
    if not out['installed']:
        return out
    folder = cluster_dir()
    if folder:
        out.update(cluster=str(folder), version=folder.parent.name, managed=(folder / 'conf.d' / CONF_NAME).is_file())
    if shutil.which('systemctl'):
        out['enabled'] = system.run(['systemctl', 'is-enabled', 'postgresql'], check=False).strip().startswith('enabled')
    try:
        out['settings'] = _settings()
        out['running'] = True
        out['md5_roles'] = [r for r in psql_admin("SELECT rolname FROM pg_authid WHERE rolpassword LIKE 'md5%' ORDER BY 1").split() if r][:20]
        out['databases'] = int(psql_admin("SELECT count(*) FROM pg_database WHERE NOT datistemplate AND datname <> 'postgres'").strip() or 0)
    except RuntimeError as exc:
        out['error'] = str(exc)[-300:]
    hba = Path(out['settings'].get('hba_file') or (folder / 'pg_hba.conf' if folder else ''))
    try:
        if hba.is_file():
            out['hba'] = hba_review(hba.read_text(errors='replace'))
    except OSError:
        pass
    listen = out['settings'].get('listen_addresses', '')
    out['exposed'] = bool(listen) and any(a.strip() not in ('127.0.0.1', '::1', 'localhost', '') for a in listen.split(','))
    return out


# ---------------------------------------------------------------- aplicar
def _owned_by_postgres(path):
    try:
        import pwd
        entry = pwd.getpwnam('postgres')
        os.chown(path, entry.pw_uid, entry.pw_gid)
    except (ImportError, KeyError, OSError):
        pass


def _wait_ready(log, seconds=40):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            system.run(['runuser', '-u', 'postgres', '--', 'pg_isready', '-q'], timeout=10)
            return True
        except RuntimeError:
            pass
        time.sleep(1)
    log('Aviso: o PostgreSQL ainda não responde. Consulta o registo do serviço (Serviços → postgresql).')
    return False


def configure(log):
    """Escreve a configuração do painel, ajusta o pg_hba.conf quando é seguro, ativa no arranque e reinicia."""
    system.require_linux()
    folder = cluster_dir()
    if not folder:
        raise RuntimeError('Não encontrei o cluster do PostgreSQL em /etc/postgresql/<versão>/main. Instala o pacote postgresql primeiro.')
    ram, cpus = psutil.virtual_memory().total, psutil.cpu_count() or 1
    mariadb = bool(shutil.which('mariadbd') or Path('/usr/sbin/mariadbd').exists())
    settings = tuning(ram, cpus, mariadb)
    conf_d = folder / 'conf.d'
    conf_d.mkdir(exist_ok=True)
    main = folder / 'postgresql.conf'
    text = main.read_text(errors='replace') if main.is_file() else ''
    if not re.search(r"^\s*include_dir\s*=\s*'conf\.d'", text, re.M):
        with main.open('a') as handle:
            handle.write("\ninclude_dir = 'conf.d'\t\t\t# acrescentado pelo XDC Control\n")
        log('✓ postgresql.conf passa a ler a pasta conf.d.')
    target = conf_d / CONF_NAME
    target.write_text(config_text(settings))
    target.chmod(0o644)
    _owned_by_postgres(target)
    log(f"✓ {target}: só 127.0.0.1 e ::1, scram-sha-256, shared_buffers {settings['shared_buffers']}, effective_cache_size "
        f"{settings['effective_cache_size']}, work_mem {settings['work_mem']} (RAM {ram // 1048576} MB{', MariaDB ao lado' if mariadb else ''}).")
    hba = folder / 'pg_hba.conf'
    try:
        md5 = [r for r in psql_admin("SELECT rolname FROM pg_authid WHERE rolpassword LIKE 'md5%'").split() if r]
    except RuntimeError:
        md5 = []
    review = hba_review(hba.read_text(errors='replace')) if hba.is_file() else {'replaceable': True, 'problems': []}
    if md5:
        log(f"Aviso: pg_hba.conf não foi alterado: {', '.join(md5[:8])} ainda têm a palavra-passe em md5. Repõe-na (Utilizadores → Repor) e volta a configurar.")
    elif not review['replaceable']:
        log('Aviso: pg_hba.conf tem regras próprias (' + '; '.join(review['problems'][:4]) + '): ficou como estava.')
    elif hba.is_file() and hba.read_text(errors='replace') == MANAGED_HBA:
        log('✓ pg_hba.conf já estava como o painel o deixa.')
    else:
        if hba.is_file():
            shutil.copy2(hba, hba.with_name(f"pg_hba.conf.xdc-{time.strftime('%Y%m%d-%H%M%S')}"))
        hba.write_text(MANAGED_HBA)
        hba.chmod(0o640)
        _owned_by_postgres(hba)
        log('✓ pg_hba.conf: peer no socket local e scram-sha-256 em 127.0.0.1/::1 (cópia anterior guardada ao lado).')
    system.run(['systemctl', 'enable', 'postgresql'], check=False)
    log('A reiniciar o PostgreSQL…')
    system.run(['systemctl', 'restart', 'postgresql'], timeout=120)
    _wait_ready(log)
    try:
        now = _settings()
        log(f"✓ PostgreSQL {now.get('server_version', '?')} · escuta em {now.get('listen_addresses')} · {now.get('password_encryption')}")
    except RuntimeError as exc:
        log(f'Aviso: não consegui confirmar a configuração ({str(exc)[-200:]}).')
    store.set_setting('pgserver:configured', {'at': time.time(), 'settings': settings})
    from . import dbexplorer, dbhub
    dbexplorer.forget()
    dbhub.forget_overview()


def install(log):
    system.require_linux()
    if not installed():
        log('A instalar o PostgreSQL da distribuição (no Debian 13: PostgreSQL 17)…')
        log(system.install('postgresql', log))
    else:
        log('O PostgreSQL já está instalado: só falta aplicar a configuração do painel.')
    configure(log)
    log('✓ PostgreSQL pronto. Cria uma base em «Nova base de dados» ou migra uma base MariaDB.')


# ---------------------------------------------------------------- API
@router.get('/status')
def status_api():
    return status()


@router.post('/install')
def install_api():
    system.require_linux()
    store.audit('postgres.install', 'pacote postgresql + configuração do painel')
    return _core().enqueue('postgres.install', install, unique=True)


@router.post('/configure')
def configure_api():
    if not installed():
        raise HTTPException(409, 'O PostgreSQL não está instalado.')
    store.audit('postgres.configure', 'listen 127.0.0.1/::1 · scram-sha-256 · memória pela RAM')
    return _core().enqueue('postgres.configure', configure, unique=True)


class ServiceIn(BaseModel):
    action: str


@router.post('/service')
def service_api(data: ServiceIn):
    if data.action not in ('start', 'restart', 'stop'):
        raise HTTPException(400, 'Ação inválida.')
    system.require_linux()
    store.audit('postgres.service', data.action)

    def perform(log):
        system.run(['systemctl', data.action, 'postgresql'], timeout=120)
        log(f'✓ systemctl {data.action} postgresql')
    return _core().enqueue(f'postgres.service.{data.action}', perform, unique=True)
