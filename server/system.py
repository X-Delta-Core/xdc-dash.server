# XDC Control - (c) 2026 X Delta Core - XDC-SIG:eafc9875b384aa8a - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Host introspection and bounded Linux operations (no shell from HTTP input)."""
import collections
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import time
import threading
from pathlib import Path

import psutil

LINUX = platform.system() == 'Linux'
SERVICES = {'nginx', 'postgresql', 'mariadb', 'mysql', 'redis-server', 'redis', 'docker', 'ssh', 'sshd', 'cron', 'crond', 'chrony', 'fail2ban', 'xdc-panel'}
CUSTOM_UNITS = Path('/etc/systemd/system')  # serviços criados pelo administrador (apps próprias): também são geríveis
OUTPUT_LIMIT = 8_000_000   # saída lida para análise; os registos e as mensagens de erro são encurtados à parte
ERROR_TAIL = 24_000
# programa que prova que o componente existe, mesmo instalado por outra via (ex.: docker-ce em vez de docker.io)
BINARIES = {'restic': ('restic',), 'rclone': ('rclone',), 'nginx': ('nginx',), 'postgresql': ('psql', 'pg_ctlcluster'), 'mariadb': ('mariadbd', 'mysqld'), 'redis': ('redis-server',), 'certbot': ('certbot',),
            'fail2ban': ('fail2ban-client',), 'ufw': ('ufw',), 'nodejs': ('node',), 'docker': ('docker',), 'composer': ('composer',), 'php': ('php',), 'build-tools': ('gcc',), 'coturn': ('turnserver',)}
# componentes que o painel pode remover (nunca o python3, as ferramentas de base nem o venv do próprio painel)
REMOVABLE = {'restic', 'rclone', 'nginx', 'postgresql', 'mariadb', 'redis', 'certbot', 'certbot-cloudflare', 'fail2ban', 'ufw', 'nodejs', 'docker', 'composer', 'php', 'coturn'}
PACKAGES = {
    'restic': {k: ['restic'] for k in ['apt-get', 'dnf', 'apk', 'pacman']},
    'rclone': {k: ['rclone'] for k in ['apt-get', 'dnf', 'apk', 'pacman']},
    'nginx': {'apt-get': ['nginx'], 'dnf': ['nginx'], 'apk': ['nginx'], 'pacman': ['nginx']},
    'postgresql': {'apt-get': ['postgresql', 'postgresql-client'], 'dnf': ['postgresql-server'], 'apk': ['postgresql', 'postgresql-client'], 'pacman': ['postgresql']},
    'mariadb': {'apt-get': ['mariadb-server'], 'dnf': ['mariadb-server'], 'apk': ['mariadb', 'mariadb-client'], 'pacman': ['mariadb']},
    'redis': {'apt-get': ['redis-server'], 'dnf': ['redis'], 'apk': ['redis'], 'pacman': ['redis']},
    'certbot': {'apt-get': ['certbot', 'python3-certbot-nginx'], 'dnf': ['certbot', 'python3-certbot-nginx'], 'apk': ['certbot', 'certbot-nginx'], 'pacman': ['certbot', 'certbot-nginx']},
    'fail2ban': {k: ['fail2ban'] for k in ['apt-get', 'dnf', 'apk', 'pacman']},
    'ufw': {k: ['ufw'] for k in ['apt-get', 'dnf', 'apk', 'pacman']},
    'unbound': {k: ['unbound'] for k in ['apt-get', 'dnf', 'apk', 'pacman']},
    'coturn': {k: ['coturn'] for k in ['apt-get', 'dnf', 'apk', 'pacman']},      # 0.9.1: TURN para videochamadas (turn.py)
    'certbot-cloudflare': {'apt-get': ['python3-certbot-dns-cloudflare'], 'dnf': ['python3-certbot-dns-cloudflare'], 'pacman': ['certbot-dns-cloudflare']},
    'nodejs': {'apt-get': ['nodejs', 'npm'], 'dnf': ['nodejs', 'npm'], 'apk': ['nodejs', 'npm'], 'pacman': ['nodejs', 'npm']},
    'docker': {'apt-get': ['docker.io', 'docker-compose-v2'], 'dnf': ['docker', 'docker-compose-plugin'], 'pacman': ['docker', 'docker-compose']},
    'python-venv': {'apt-get': ['python3-venv', 'python3-pip'], 'dnf': ['python3-pip'], 'apk': ['py3-pip'], 'pacman': ['python-pip']},
    'composer': {'apt-get': ['composer'], 'dnf': ['composer'], 'apk': ['composer'], 'pacman': ['composer']},
    'build-tools': {'apt-get': ['build-essential', 'python3'], 'dnf': ['gcc-c++', 'make', 'python3'], 'apk': ['build-base', 'python3'], 'pacman': ['base-devel', 'python']},
    # curl, mbstring e opcache: o que os sites PHP vindos da Hostinger esperam ter (chamadas a APIs, texto UTF-8, cache de bytecode)
    'php': {'apt-get': ['php-fpm', 'php-cli', 'php-mysql', 'php-curl', 'php-mbstring', 'php-xml', 'php-opcache'], 'dnf': ['php-fpm', 'php-cli', 'php-mysqlnd', 'php-mbstring', 'php-xml', 'php-opcache'],
            'apk': ['php83-fpm', 'php83', 'php83-mysqli', 'php83-curl', 'php83-mbstring', 'php83-session', 'php83-opcache'], 'pacman': ['php-fpm']},
}


def run(args, timeout=30, check=True, cwd=None, env=None):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, cwd=cwd,
                                env={**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'DEBIAN_FRONTEND': 'noninteractive', **(env or {})})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(str(exc)) from exc
    output = (result.stdout + result.stderr)[-OUTPUT_LIMIT:]
    if check and result.returncode:
        raise RuntimeError(output[-ERROR_TAIL:] or f'{args[0]} terminou com código {result.returncode}')
    return output


# percentagens do apt/dpkg que só enchem o registo, uma linha por cada 5 %
PROGRESS_NOISE = re.compile(r'^\((?:A ler a base de dados|Reading database|Lendo banco de dados)[^%]*\d+%\s*$')


def run_stream(args, log, timeout=1800, cwd=None, env=None):
    """Como `run`, mas escreve a saída no registo da operação à medida que aparece (instalações e descargas demoradas)."""
    try:
        process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, errors='replace', cwd=cwd,
                                   env={**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'DEBIAN_FRONTEND': 'noninteractive', **(env or {})})
    except OSError as exc:
        raise RuntimeError(str(exc)) from exc
    expired = threading.Event()

    def kill():
        expired.set()
        process.kill()
    timer = threading.Timer(timeout, kill)
    timer.start()
    tail, pending, last = collections.deque(maxlen=400), [], time.monotonic()
    try:
        for line in process.stdout:
            line = line.rstrip()
            if not line or PROGRESS_NOISE.match(line):
                continue
            tail.append(line)
            pending.append(line)
            if len(pending) >= 40 or time.monotonic() - last >= 1:
                log('\n'.join(pending))
                pending, last = [], time.monotonic()
        code = process.wait()
    finally:
        timer.cancel()
        if pending:
            log('\n'.join(pending))
    if expired.is_set():
        raise RuntimeError(f'{args[0]} excedeu o tempo limite de {timeout} s.')
    if code:
        raise RuntimeError('\n'.join(tail)[-ERROR_TAIL:] or f'{args[0]} terminou com código {code}')
    return ''


def plausible_temperature(value):
    """Sensores por ligar devolvem -127 °C, 255 °C e afins: não são leituras."""
    return -30 < value < 150


def require_linux():
    if not LINUX or not hasattr(os, 'geteuid') or os.geteuid() != 0:
        raise RuntimeError('Esta operação requer instalação como serviço privilegiado numa máquina Linux.')


def package_manager():
    return next((p for p in ['apt-get', 'dnf', 'apk', 'pacman'] if shutil.which(p)), None) if LINUX else None


def capabilities():
    return {'linux': LINUX, 'privileged': LINUX and os.geteuid() == 0, 'systemd': LINUX and Path('/run/systemd/system').exists(),
            'package_manager': package_manager(), 'nginx': bool(shutil.which('nginx')), 'git': bool(shutil.which('git')),
            'certbot': bool(shutil.which('certbot')), 'docker': bool(shutil.which('docker')), 'platform': platform.system(),
            'site_root': os.environ.get('XDC_SITES', '/srv/xdc/sites')}


previous_net = None
previous_io = None
_host_cache = None
_host_time = 0
_host_lock = threading.Lock()
_process_users = {}
_process_cpu = {}


VIRTUAL_NICS = ('lo', 'veth', 'docker', 'br-', 'virbr', 'vnet', 'tap', 'tun', 'wg', 'ifb', 'cni', 'flannel', 'cali', 'kube', 'podman', 'loopback')


def is_virtual_nic(name):
    low = name.lower()
    return low == 'lo' or low.startswith(VIRTUAL_NICS[1:])


def net_totals():
    """Bytes das placas reais. Somar lo, veth e pontes do Docker contava o mesmo tráfego várias vezes."""
    per = _safe(lambda: psutil.net_io_counters(pernic=True), {}) or {}
    real = [c for n, c in per.items() if not is_virtual_nic(n)] or [c for n, c in per.items() if n.lower() != 'lo']
    return NetTotals(sum(c.bytes_recv for c in real), sum(c.bytes_sent for c in real))


NetTotals = collections.namedtuple('NetTotals', 'bytes_recv bytes_sent')


def sample():
    global previous_net, previous_io
    now = time.time()
    vm, swap = psutil.virtual_memory(), psutil.swap_memory()
    net, io = net_totals(), psutil.disk_io_counters()
    disk = psutil.disk_usage('/' if LINUX else Path.cwd().anchor)
    network = {'rx': 0, 'tx': 0, 'received': net.bytes_recv, 'sent': net.bytes_sent}
    disk_io = {'read': 0, 'write': 0}
    if previous_net:
        dt = max(now - previous_net[0], .01)
        network.update(rx=max(0, net.bytes_recv - previous_net[1].bytes_recv) / dt, tx=max(0, net.bytes_sent - previous_net[1].bytes_sent) / dt)
    if previous_io and io:
        dt = max(now - previous_io[0], .01)
        disk_io.update(read=max(0, io.read_bytes - previous_io[1].read_bytes) / dt, write=max(0, io.write_bytes - previous_io[1].write_bytes) / dt)
    previous_net, previous_io = (now, net), (now, io) if io else None
    return {'time': now, 'cpu': psutil.cpu_percent(), 'per_cpu': psutil.cpu_percent(percpu=True), 'cores': psutil.cpu_count(), 'memory': {'used': vm.used, 'total': vm.total, 'percent': vm.percent, 'available': vm.available},
            'swap': {'used': swap.used, 'total': swap.total, 'percent': swap.percent},
            'disk': {'used': disk.used, 'total': disk.total, 'free': disk.free, 'percent': disk.percent},
            'network': network, 'io': disk_io, 'load': list(os.getloadavg()) if hasattr(os, 'getloadavg') else None,
            'uptime': now - psutil.boot_time(), 'process_count': len(psutil.pids())}


def host():
    global _host_cache, _host_time
    if _host_cache and time.monotonic() - _host_time < 60:
        return _host_cache
    with _host_lock:
        if _host_cache and time.monotonic() - _host_time < 60:
            return _host_cache
        result = _read_host()
        _host_cache, _host_time = result, time.monotonic()
        return result


def _read_host():
    try:
        distro = platform.freedesktop_os_release().get('PRETTY_NAME', platform.system()) if LINUX else platform.platform()
    except OSError:
        distro = platform.system()
    addresses = []
    for name, values in psutil.net_if_addrs().items():
        for a in values:
            if a.family in (socket.AF_INET, socket.AF_INET6):
                addresses.append({'interface': name, 'address': a.address, 'netmask': a.netmask})
    disks = []
    for p in partitions():
        try:
            usage = psutil.disk_usage(p.mountpoint)
            disks.append({'device': p.device, 'mount': p.mountpoint, 'filesystem': p.fstype, **usage._asdict()})
        except (OSError, PermissionError):
            pass
    return {'hostname': socket.gethostname(), 'os': distro, 'kernel': platform.release(), 'arch': platform.machine(),
            'cpu': os.environ.get('PROCESSOR_IDENTIFIER', platform.machine()), 'cores': psutil.cpu_count(), 'addresses': addresses, 'disks': disks,
            'capabilities': capabilities()}


def partitions(**options):
    """Um volume por dispositivo: montagens repetidas (por exemplo o /var/tmp privado do serviço) não são outro disco."""
    found = {}
    for p in psutil.disk_partitions(**options):
        key = p.device or p.mountpoint
        if key not in found or len(p.mountpoint) < len(found[key].mountpoint):
            found[key] = p
    return list(found.values())


_process_io = {}
CONSUMERS = {'time': 0, 'memory': [], 'cpu': [], 'io': []}


def _groups(rows):
    """Soma os processos com o mesmo nome (um navegador ou um Postgres são dezenas de processos): é o que responde a «quem pesa?»."""
    found = {}
    for r in rows:
        g = found.setdefault(r['name'], {'name': r['name'], 'count': 0, 'memory': 0, 'cpu': 0.0, 'io': 0.0})
        g['count'] += 1
        g['memory'] += r['memory']
        g['cpu'] += r['cpu']
        g['io'] += r['io']
    return list(found.values())


def processes():
    """Uma só passagem por todos os processos: memória, CPU e I/O de cada um, e os totais por aplicação em CONSUMERS."""
    rows, cores, now = [], psutil.cpu_count() or 1, time.monotonic()
    for p in psutil.process_iter(['pid', 'name', 'memory_info', 'cpu_times']):
        try:
            i = p.info
            if i['pid'] == 0:       # «System Idle Process» (Windows) é tempo livre, não uma aplicação
                continue
            t = i['cpu_times']
            cpu_time = (t.user + t.system) if t else 0
            prior = _process_cpu.get(i['pid'])
            cpu = min(100, max(0, (cpu_time - prior[1]) / max(.01, now - prior[0]) * 100 / cores)) if prior and cpu_time >= prior[1] else 0
            _process_cpu[i['pid']] = (now, cpu_time)
            io = 0.0
            try:
                counters = p.io_counters()
                total = counters.read_bytes + counters.write_bytes
                before = _process_io.get(i['pid'])
                if before and total >= before[1]:
                    io = (total - before[1]) / max(.01, now - before[0])
                _process_io[i['pid']] = (now, total)
            except (AttributeError, psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                pass
            rows.append({'pid': i['pid'], 'name': i['name'] or '?', 'user': '', 'cpu': cpu, 'io': io,
                         'memory': i['memory_info'].rss if i['memory_info'] else 0, 'status': '—'})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    groups = _groups(rows)
    CONSUMERS.update(time=time.time(), memory=sorted(groups, key=lambda g: g['memory'], reverse=True)[:10],
                     cpu=[g for g in sorted(groups, key=lambda g: g['cpu'], reverse=True)[:10] if g['cpu'] > 0],
                     io=[g for g in sorted(groups, key=lambda g: g['io'], reverse=True)[:10] if g['io'] > 0])
    # Os 50 com mais memória e ainda os mais ativos em CPU e disco, para a lista nunca esconder quem está a trabalhar.
    by_memory = sorted(rows, key=lambda r: r['memory'], reverse=True)
    top = by_memory[:50]
    chosen = {r['pid'] for r in top}
    for key in ('cpu', 'io'):
        for r in sorted(rows, key=lambda r: r[key], reverse=True)[:12]:
            if r[key] > 0 and r['pid'] not in chosen:
                top.append(r)
                chosen.add(r['pid'])
    top.sort(key=lambda r: r['memory'], reverse=True)
    # Username lookup is expensive on Windows. Resolve only visible processes, once per minute.
    for index, row in enumerate(top):
        if index >= 10:
            row['user'] = '—'
            continue
        cached = _process_users.get(row['pid'])
        if cached and now - cached[0] < 60:
            row['user'] = cached[1]
        else:
            try:
                row['user'] = psutil.Process(row['pid']).username()
            except (psutil.AccessDenied, psutil.NoSuchProcess):
                row['user'] = '—'
            _process_users[row['pid']] = (now, row['user'])
    for table in (_process_users, _process_cpu, _process_io):
        for pid in list(table):
            if now - table[pid][0] > 120:
                del table[pid]
    return top


_previous_nics = None
_previous_disks = None
psutil.cpu_times_percent(interval=None)  # prime the counter so the first details() read is meaningful
_details_cache = None
_details_time = 0
_details_lock = threading.Lock()


def _safe(callback, default=None):
    try:
        return callback()
    except (OSError, AttributeError, NotImplementedError, RuntimeError, psutil.Error):
        return default


def details():
    """Detailed, read-only host snapshot for the server page. Cached for 4 s."""
    global _details_cache, _details_time
    with _details_lock:
        if _details_cache and time.monotonic() - _details_time < 4:
            return _details_cache
        _details_cache, _details_time = _read_details(), time.monotonic()
        return _details_cache


def _read_details():
    global _previous_nics
    now = time.time()
    freq = _safe(psutil.cpu_freq)
    times = _safe(lambda: psutil.cpu_times_percent(interval=None)._asdict(), {})
    temps = []
    for chip, entries in (_safe(lambda: psutil.sensors_temperatures(), {}) or {}).items():
        for entry in entries:
            if entry.current and plausible_temperature(entry.current):
                temps.append({'chip': chip, 'label': entry.label or chip, 'current': entry.current, 'high': entry.high, 'critical': entry.critical})
    counters = _safe(lambda: psutil.net_io_counters(pernic=True), {}) or {}
    stats = _safe(psutil.net_if_stats, {}) or {}
    interfaces = []
    for name, c in counters.items():
        rx = tx = 0
        if _previous_nics and name in _previous_nics[1]:
            dt = max(now - _previous_nics[0], .01)
            prior = _previous_nics[1][name]
            rx, tx = max(0, c.bytes_recv - prior.bytes_recv) / dt, max(0, c.bytes_sent - prior.bytes_sent) / dt
        s = stats.get(name)
        interfaces.append({'name': name, 'up': bool(s and s.isup), 'speed': s.speed if s else 0, 'mtu': s.mtu if s else 0,
                           'received': c.bytes_recv, 'sent': c.bytes_sent, 'rx': rx, 'tx': tx,
                           'errors': c.errin + c.errout, 'drops': c.dropin + c.dropout})
    _previous_nics = (now, counters)
    interfaces.sort(key=lambda i: (is_virtual_nic(i['name']), not i['up'], -(i['received'] + i['sent'])))
    global _previous_disks
    disk_counters = _safe(lambda: psutil.disk_io_counters(perdisk=True), {}) or {}
    disk_io = []
    for name, c in disk_counters.items():
        if re.match(r'^(loop|ram|zram|dm-|sr)\d', name):
            continue
        read = write = 0
        if _previous_disks and name in _previous_disks[1]:
            dt = max(now - _previous_disks[0], .01)
            prior = _previous_disks[1][name]
            read, write = max(0, c.read_bytes - prior.read_bytes) / dt, max(0, c.write_bytes - prior.write_bytes) / dt
        disk_io.append({'name': name, 'read': read, 'write': write, 'read_total': c.read_bytes, 'write_total': c.write_bytes,
                        'busy_ms': getattr(c, 'busy_time', None)})
    _previous_disks = (now, disk_counters)
    users = [{'name': u.name, 'terminal': u.terminal, 'host': u.host, 'started': u.started} for u in (_safe(psutil.users, []) or [])]
    battery = _safe(lambda: psutil.sensors_battery())
    vm, swap = psutil.virtual_memory(), psutil.swap_memory()
    memory = {k: v for k, v in vm._asdict().items()}
    connections = _safe(lambda: collections.Counter(c.status for c in psutil.net_connections(kind='inet')), {}) or {}
    return {
        'time': now,
        'cpu': {'model': _cpu_model(), 'physical': psutil.cpu_count(logical=False), 'logical': psutil.cpu_count(),
                'frequency': {'current': freq.current, 'min': freq.min, 'max': freq.max} if freq else None,
                'per_cpu': [0.0] * (psutil.cpu_count() or 1), 'times': times,
                'load': list(os.getloadavg()) if hasattr(os, 'getloadavg') else None,
                'stats': _safe(lambda: psutil.cpu_stats()._asdict(), {})},
        'memory': memory, 'swap': swap._asdict(),
        'temperatures': temps[:24], 'battery': {'percent': battery.percent, 'plugged': battery.power_plugged} if battery else None,
        'interfaces': interfaces, 'connections': dict(connections), 'users': users, 'disk_io': disk_io[:16],
        'boot_time': psutil.boot_time(), 'python': platform.python_version(), 'process_count': len(psutil.pids()),
        'timezone': time.strftime('%Z'), 'extra': host_extra(),
    }


_extra_cache = None
_extra_time = 0


def _read(path, default=''):
    try:
        return Path(path).read_text(errors='replace').strip()
    except OSError:
        return default


def host_extra():
    """Slow-changing host facts (virtualisation, reboot flag, time sync, DNS, hardware, inodes). Cached 60 s."""
    global _extra_cache, _extra_time
    if _extra_cache and time.monotonic() - _extra_time < 60:
        return _extra_cache
    out = {'virtualization': None, 'reboot_required': False, 'timezone': time.tzname[0], 'ntp_synced': None, 'dns': [],
           'failed_units': None, 'vendor': None, 'product': None, 'inodes': [], 'package_manager': package_manager(), 'kernel_full': platform.version()}
    if LINUX:
        if shutil.which('systemd-detect-virt'):
            virt = run(['systemd-detect-virt'], check=False, timeout=5).strip()
            out['virtualization'] = 'Físico (bare metal)' if virt in {'', 'none'} else virt
        out['reboot_required'] = Path('/var/run/reboot-required').exists()
        if shutil.which('timedatectl'):
            info = dict(l.split('=', 1) for l in run(['timedatectl', 'show'], check=False, timeout=5).splitlines() if '=' in l)
            out['timezone'] = info.get('Timezone') or out['timezone']
            out['ntp_synced'] = info.get('NTPSynchronized') == 'yes' if info else None
        out['dns'] = re.findall(r'(?m)^\s*nameserver\s+(\S+)', _read('/etc/resolv.conf'))[:6]
        if Path('/run/systemd/system').exists():
            out['failed_units'] = len([l for l in run(['systemctl', '--failed', '--no-legend', '--plain'], check=False, timeout=8).splitlines() if l.strip()])
        out['vendor'] = _read('/sys/class/dmi/id/sys_vendor') or None
        out['product'] = _read('/sys/class/dmi/id/product_name') or None
        for p in partitions():
            try:
                st = os.statvfs(p.mountpoint)
                if st.f_files:
                    out['inodes'].append({'mount': p.mountpoint, 'total': st.f_files, 'free': st.f_ffree, 'percent': round((1 - st.f_ffree / st.f_files) * 100, 1)})
            except OSError:
                pass
    _extra_cache, _extra_time = out, time.monotonic()
    return out


def _cpu_model():
    if LINUX:
        try:
            for line in Path('/proc/cpuinfo').read_text(errors='replace').splitlines():
                if line.lower().startswith('model name'):
                    return line.split(':', 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or os.environ.get('PROCESSOR_IDENTIFIER') or platform.machine()


def process_detail(pid):
    """Read-only process inspection. No signals are sent from the panel."""
    try:
        p = psutil.Process(int(pid))
        with p.oneshot():
            info = {'pid': p.pid, 'name': p.name(), 'status': _safe(p.status, '—'), 'created': _safe(p.create_time),
                    'username': _safe(p.username, '—'), 'exe': _safe(p.exe, ''), 'cwd': _safe(p.cwd, ''),
                    'cmdline': ' '.join(_safe(p.cmdline, []) or [])[:4000], 'threads': _safe(p.num_threads),
                    'nice': _safe(p.nice), 'ppid': _safe(p.ppid), 'memory': _safe(lambda: p.memory_info()._asdict(), {}),
                    'memory_percent': _safe(p.memory_percent), 'cpu_times': _safe(lambda: p.cpu_times()._asdict(), {}),
                    'io': _safe(lambda: p.io_counters()._asdict(), None)}
        parent = _safe(p.parent)
        info['parent'] = {'pid': parent.pid, 'name': _safe(parent.name, '—')} if parent else None
        info['children'] = [{'pid': c.pid, 'name': _safe(c.name, '—')} for c in (_safe(p.children, []) or [])[:50]]
        info['connections'] = len(_safe(lambda: p.net_connections(kind='inet'), []) or [])
        info['open_files'] = len(_safe(p.open_files, []) or [])
        return info
    except (psutil.NoSuchProcess, ValueError):
        raise ValueError('Processo não encontrado.')
    except psutil.AccessDenied:
        raise ValueError('Sem permissão para inspecionar este processo.')


def services():
    if not capabilities()['systemd']:
        return []
    raw = run(['systemctl', 'list-units', '--type=service', '--all', '--no-legend', '--no-pager', '--plain'], check=False)
    rows = []
    for line in raw.splitlines():
        parts = line.split(None, 4)
        if len(parts) >= 4 and parts[0].endswith('.service'):
            name = parts[0][:-8]
            rows.append({'name': name, 'load': parts[1], 'active': parts[2], 'status': parts[3], 'description': parts[4] if len(parts) > 4 else '',
                         'custom': custom_unit(name), 'manageable': manageable(name)})
    return sorted(rows, key=lambda r: (r['active'] != 'active', r['name']))


def custom_unit(name):
    if not re.fullmatch(r'[A-Za-z0-9_.@-]{1,100}', name) or name.startswith(('xdc-', 'snap.', 'dbus')):
        return False
    path = CUSTOM_UNITS / f'{name}.service'
    return LINUX and path.is_file() and not path.is_symlink()


def manageable(name):
    return name in SERVICES or bool(re.fullmatch(r'xdc-site-[a-z0-9-]+', name)) or custom_unit(name)


def service_action(name, action):
    require_linux()
    if not manageable(name):
        raise RuntimeError('Serviço fora da lista de gestão autorizada.')
    if action not in {'start', 'stop', 'restart', 'reload', 'enable', 'disable'} or name == 'xdc-panel':
        raise RuntimeError('Operação indisponível para este serviço.')
    if name == 'nginx' and action in {'start', 'restart', 'reload'}:
        run(['nginx', '-t'])
    return run(['systemctl', action, name]) or f'{name}: {action} concluído.'


def package_names(name, manager=None):
    manager = manager or package_manager()
    return PACKAGES.get(name, {}).get(manager, [])


def _native_installed(names, manager):
    """Quais destes pacotes o gestor da distribuição tem instalados."""
    if not names or not manager:
        return set()
    if manager == 'apt-get':
        raw = run(['dpkg-query', '-W', '-f=${Package}|${db:Status-Status}\n', *names], check=False)
        return {line.split('|')[0] for line in raw.splitlines() if line.endswith('|installed')}
    query = {'dnf': ['rpm', '-q'], 'apk': ['apk', 'info', '-e'], 'pacman': ['pacman', '-Q']}[manager]
    found = set()
    for n in names:
        try:
            run([*query, n])
            found.add(n)
        except RuntimeError:
            pass
    return found


def package_status():
    """Estado de cada componente do catálogo: instalado pelo gestor de pacotes, instalado por outra via, ou ausente."""
    manager = package_manager()
    primary = {name: package_names(name, manager)[:1] for name in PACKAGES}
    native = _native_installed(sorted({p[0] for p in primary.values() if p}), manager)
    status = {}
    for name in PACKAGES:
        packaged = bool(primary[name]) and primary[name][0] in native
        present = packaged or (LINUX and any(shutil.which(b) for b in BINARIES.get(name, ())))
        status[name] = {'installed': present, 'packaged': packaged, 'supported': bool(primary[name]),
                        'removable': packaged and name in REMOVABLE}
    return status


def port_owner(port):
    """Nome do programa que está à escuta numa porta TCP (ou None)."""
    try:
        for c in psutil.net_connections(kind='inet'):
            if c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port == port:
                try:
                    return psutil.Process(c.pid).name() if c.pid else 'desconhecido'
                except psutil.Error:
                    return 'desconhecido'
    except (psutil.Error, OSError):
        pass
    return None


def web_ports_taken():
    """Programa (que não é o Nginx do sistema) a ocupar a porta 80 ou 443: por exemplo um proxy dentro do Docker."""
    for port in (80, 443):
        owner = port_owner(port)
        if owner and owner != 'nginx':
            return owner
    return None


def install(package, log=None):
    require_linux()
    manager = package_manager()
    if package not in PACKAGES or manager not in PACKAGES[package]:
        raise RuntimeError('Pacote ou distribuição sem adaptador de instalação.')
    state = package_status()[package]
    if state['installed'] and not state['packaged']:
        raise RuntimeError(f'{package} já está instalado por outra via (fora do pacote {PACKAGES[package][manager][0]}). Instalar por cima podia partir o que está a funcionar, por isso nada foi alterado.')
    flags = {'apt-get': ['install', '-y'], 'dnf': ['install', '-y'], 'apk': ['add'], 'pacman': ['-S', '--needed', '--noconfirm']}
    command = [manager, *flags[manager], *PACKAGES[package][manager]]
    if log:
        if manager == 'apt-get':
            log('A atualizar a lista de pacotes…')
            run_stream([manager, 'update'], log, timeout=600)
        log(f'A descarregar e instalar: {" ".join(PACKAGES[package][manager])}')
        return run_stream(command, log, timeout=1800) or f'{package} instalado.'
    if manager == 'apt-get':
        run([manager, 'update'], timeout=600)
    return run(command, timeout=1200)


def uninstall(package, log):
    """Remove o pacote mas mantém configurações e dados (nunca faz purge)."""
    require_linux()
    manager = package_manager()
    status = package_status().get(package)
    if not status or not status['removable']:
        raise RuntimeError('Este componente não pode ser removido pelo painel.')
    if package == 'docker' and containers():
        raise RuntimeError('Existem containers neste servidor. Elimina-os primeiro antes de remover o Docker.')
    flags = {'apt-get': ['remove', '-y'], 'dnf': ['remove', '-y'], 'apk': ['del'], 'pacman': ['-R', '--noconfirm']}
    native = _native_installed(PACKAGES[package][manager], manager)
    names = [n for n in PACKAGES[package][manager] if n in native and not n.startswith('python3-venv') and n != 'python3']
    run_stream([manager, *flags[manager], *names], log, timeout=900)
    return f'{package} removido. Configurações e dados foram mantidos.'


def databases():
    results = []
    pg_query = 'SELECT d.datname,pg_database_size(d.oid),s.numbackends FROM pg_database d LEFT JOIN pg_stat_database s ON s.datid=d.oid WHERE NOT d.datistemplate;'
    if shutil.which('psql') and LINUX:
        try:
            output = run(['runuser', '-u', 'postgres', '--', 'psql', '-At', '-F', '|', '-c',
                          pg_query])
            for line in output.strip().splitlines():
                name, size, connections = line.split('|')
                results.append({'name': name, 'engine': 'PostgreSQL', 'size': int(size), 'connections': int(connections or 0)})
        except RuntimeError as exc:
            results.append({'engine': 'PostgreSQL', 'error': str(exc)})
    mysql = shutil.which('mariadb') or shutil.which('mysql')
    if mysql and LINUX:
        try:
            # a partir de SCHEMATA: uma base acabada de criar (ainda sem tabelas) também aparece
            output = run([mysql, '--batch', '--skip-column-names', '-e', 'SELECT s.schema_name,COALESCE(SUM(t.data_length+t.index_length),0) FROM information_schema.schemata s '
                          'LEFT JOIN information_schema.tables t ON t.table_schema=s.schema_name GROUP BY s.schema_name;'])
            for line in output.strip().splitlines():
                name, size = line.split('\t')
                results.append({'name': name, 'engine': 'MariaDB / MySQL', 'size': int(size), 'connections': None})
        except RuntimeError as exc:
            results.append({'engine': 'MariaDB / MySQL', 'error': str(exc)})
    if LINUX and shutil.which('docker'):
        for container in containers():
            if container.get('State') != 'running' or not re.search(r'(^|/)postgres(?:[:@]|$)', container.get('Image', '')):
                continue
            try:
                cid = container['ID']
                info = json.loads(run(['docker', 'inspect', cid]))[0]
                environment = dict(value.split('=', 1) for value in info.get('Config', {}).get('Env', []) if '=' in value)
                user = environment.get('POSTGRES_USER', 'postgres')
                database = environment.get('POSTGRES_DB', user)
                raw = run(['docker', 'exec', cid, 'psql', '-U', user, '-d', database, '-At', '-F', '|', '-c', pg_query])
                for line in raw.strip().splitlines():
                    name, size, connections = line.split('|')
                    results.append({'name': name, 'engine': 'PostgreSQL', 'container': cid, 'instance': container['Names'],
                                    'user': user, 'size': int(size), 'connections': int(connections or 0)})
            except (RuntimeError, ValueError, KeyError, IndexError) as exc:
                results.append({'engine': 'PostgreSQL', 'instance': container.get('Names'), 'error': str(exc)})
        results += _container_mariadb()
    return results


def _container_mariadb():
    """MariaDB/MySQL dentro de containers: o cliente corre lá dentro e lê a palavra-passe de root do ambiente do container."""
    from .dbexplorer import MARIADB_IN_CONTAINER
    results = []
    query = ("SELECT s.schema_name, COALESCE(SUM(t.data_length+t.index_length),0) FROM information_schema.schemata s "
             "LEFT JOIN information_schema.tables t ON t.table_schema=s.schema_name "
             "WHERE s.schema_name NOT IN ('information_schema','performance_schema','mysql','sys') GROUP BY s.schema_name")
    for container in containers():
        if container.get('State') != 'running' or not re.search(r'(^|/)(mariadb|mysql)(?:[:@]|$)', container.get('Image', '')):
            continue
        try:
            raw = run(['docker', 'exec', container['ID'], 'sh', '-c', MARIADB_IN_CONTAINER, 'sh', '--batch', '--skip-column-names', '-e', query])
            for line in raw.strip().splitlines():
                name, size = line.split('\t')
                results.append({'name': name, 'engine': 'MariaDB / MySQL', 'container': container['ID'], 'instance': container['Names'],
                                'user': 'root', 'size': int(float(size)), 'connections': None})
        except (RuntimeError, ValueError, KeyError) as exc:
            results.append({'engine': 'MariaDB / MySQL', 'instance': container.get('Names'), 'error': str(exc)})
    return results


def nginx_inventory():
    rows = []
    if not LINUX:
        return rows
    seen = set()
    for directory in ['/etc/nginx/conf.d', '/etc/nginx/sites-enabled']:
        if not Path(directory).exists():
            continue
        for path in Path(directory).iterdir():
            try:
                if not path.is_file() or path.resolve() in seen:
                    continue
                seen.add(path.resolve())
                text = path.read_text(errors='replace')
                rows.append({'file': str(path), 'domains': re.findall(r'(?m)^\s*server_name\s+([^;]+);', text),
                             'roots': re.findall(r'(?m)^\s*root\s+([^;]+);', text),
                             'upstreams': re.findall(r'proxy_pass\s+([^;]+);', text), 'tls': bool(re.search(r'listen\s+[^;]*ssl', text))})
            except OSError:
                pass
    return rows


def containers():
    if not shutil.which('docker'):
        return []
    output = run(['docker', 'ps', '-a', '--format', '{{json .}}'], check=False)
    return [json.loads(line) for line in output.splitlines() if line.startswith('{')]


def container_detail(container_id):
    if not re.fullmatch(r'[a-f0-9]{12,64}', container_id) or not any(c['ID'] == container_id for c in containers()):
        raise ValueError('Container não encontrado.')
    info = json.loads(run(['docker', 'inspect', container_id]))[0]
    stats = None
    if info.get('State', {}).get('Running'):
        raw = run(['docker', 'stats', '--no-stream', '--format', '{{json .}}', container_id], timeout=20, check=False)
        if raw.startswith('{'):
            stats = json.loads(raw)
    return {'id': container_id, 'name': info.get('Name', '').lstrip('/'), 'image': info.get('Config', {}).get('Image'),
            'created': info.get('Created'), 'state': info.get('State'), 'restarts': info.get('RestartCount'),
            'ports': info.get('NetworkSettings', {}).get('Ports'), 'mounts': [{k: m.get(k) for k in ['Type', 'Source', 'Destination', 'RW']} for m in info.get('Mounts', [])],
            'stats': stats, 'log': run(['docker', 'logs', '--tail', '150', '--timestamps', container_id], check=False)}


def container_action(container_id, action):
    require_linux()
    if action not in {'start', 'stop', 'restart'}:
        raise ValueError('Operação não suportada.')
    if not re.fullmatch(r'[a-f0-9]{12,64}', container_id) or not any(c['ID'] == container_id for c in containers()):
        raise ValueError('Container não encontrado.')
    return run(['docker', action, container_id], timeout=90)


def recommendations(metric):
    rows = []
    for key, title, detail, threshold in [('cpu', 'CPU sob pressão', 'Inspeciona os processos e considera mais vCPUs ou limitar os workers.', 85),
                                         ('memory', 'Pouca memória disponível', 'Revê os processos, os limites dos serviços e a capacidade de RAM.', 85),
                                         ('disk', 'Disco próximo do limite', 'Revê logs, releases antigas e política de retenção dos backups.', 80)]:
        value = metric[key] if key == 'cpu' else metric[key]['percent']
        if value >= threshold:
            rows.append({'level': 'warning', 'title': title, 'detail': detail})
    if metric['swap']['percent'] > 50:
        rows.append({'level': 'warning', 'title': 'Utilização elevada de swap', 'detail': 'Confirma se existe pressão de memória prolongada antes de dimensionar o servidor.'})
    if not shutil.which('nginx'):
        rows.append({'level': 'info', 'title': 'Nginx por configurar', 'detail': 'Instala o Nginx no catálogo de serviços para publicar os teus sites.'})
    if not LINUX:
        rows.append({'level': 'info', 'title': 'Ambiente de desenvolvimento', 'detail': 'Estas são as métricas reais deste computador. A gestão Linux fica disponível após a instalação na VM.'})
    return rows
