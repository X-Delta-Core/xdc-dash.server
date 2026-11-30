"""Hardware, temperaturas e ajustes do servidor.

Lê o que o computador realmente tem (CPU, memória, discos, placas gráficas, BIOS, sensores) com os comandos do sistema
(lscpu, lsblk, dmidecode, lspci, smartctl, nvidia-smi, sensors, timedatectl…) e, no Windows de desenvolvimento, com CIM.
Todos os comandos usam listas de argumentos; o que não existe devolve campos vazios, nunca erros.

Os ajustes (sysctl, swap, NTP, journald, atualizações automáticas) são propostos com o valor atual e o recomendado,
aplicados só depois de confirmados, ficam num ficheiro gerido (`/etc/sysctl.d/99-xdc-tuning.conf`) e podem ser revertidos."""
import collections
import json
import os
import platform
import re
import shutil
import threading
import time
from pathlib import Path

import psutil
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import store, system

router = APIRouter(prefix='/api')
WARN_C, CRIT_C = 75.0, 90.0
_history = collections.defaultdict(lambda: collections.deque(maxlen=720))
_history_lock = threading.Lock()
_cache = {}


def _core():
    from . import app
    return app


def tool(args, timeout=8):
    """Corre um comando e devolve o texto; '' se não existir ou falhar. Nunca levanta."""
    if not shutil.which(args[0]):
        return ''
    try:
        return system.run(args, check=False, timeout=timeout)
    except RuntimeError:
        return ''


def cached(key, ttl, fn):
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < ttl:
        return hit[1]
    value = fn()
    _cache[key] = (time.monotonic(), value)
    return value


def powershell(script, timeout=15):
    if platform.system() != 'Windows':
        return None
    out = tool(['powershell', '-NoProfile', '-NonInteractive', '-Command', script], timeout)
    try:
        return json.loads(out) if out.strip() else None
    except ValueError:
        return None


def as_list(value):
    return value if isinstance(value, list) else [] if value is None else [value]


# ---------------------------------------------------------------- temperatures
def level(current, high=None, critical=None):
    """ok | warm | hot | critical, usando os limites do próprio sensor quando existem."""
    crit = critical or CRIT_C
    warn = min(high, crit) if high else WARN_C
    return 'critical' if current >= crit else 'hot' if current >= warn else 'warm' if current >= warn - 15 else 'ok'


def parse_nvidia(text):
    gpus = []
    for line in text.strip().splitlines():
        p = [x.strip() for x in line.split(',')]
        if len(p) >= 7:
            num = lambda v: float(v) if re.fullmatch(r'-?\d+(\.\d+)?', v) else None
            gpus.append({'name': p[0], 'temperature': num(p[1]), 'fan': num(p[2]), 'power': num(p[3]), 'utilization': num(p[4]),
                         'memory_used': num(p[5]), 'memory_total': num(p[6])})
    return gpus


def parse_smart_temperature(raw):
    """Temperatura de `smartctl -j -A`: campo temperature.current ou o atributo 190/194 (ATA) / Temperature (NVMe)."""
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if isinstance(data.get('temperature', {}).get('current'), (int, float)):
        return float(data['temperature']['current'])
    for attr in data.get('ata_smart_attributes', {}).get('table', []):
        if attr.get('id') in (190, 194):
            return float(attr.get('raw', {}).get('value', 0) & 0xFF)
    return None


def _thermal_zones():
    out = []
    for zone in sorted(Path('/sys/class/thermal').glob('thermal_zone*')):
        try:
            kind = (zone / 'type').read_text().strip()
            milli = int((zone / 'temp').read_text().strip())
        except (OSError, ValueError):
            continue
        out.append({'group': 'Zonas térmicas', 'label': kind or zone.name, 'current': milli / 1000, 'high': None, 'critical': None, 'source': zone.name})
    return out


def _psutil_sensors():
    out = []
    try:
        data = psutil.sensors_temperatures()
    except (AttributeError, OSError):
        data = {}
    group = {'coretemp': 'Processador', 'k10temp': 'Processador', 'zenpower': 'Processador', 'cpu_thermal': 'Processador', 'nvme': 'Discos NVMe',
             'drivetemp': 'Discos', 'acpitz': 'Placa-mãe', 'pch_': 'Chipset', 'amdgpu': 'Gráficos', 'nouveau': 'Gráficos', 'iwlwifi': 'Wi-Fi'}
    for chip, entries in (data or {}).items():
        name = next((v for k, v in group.items() if chip.startswith(k)), 'Outros sensores')
        for e in entries:
            if e.current:
                out.append({'group': name, 'label': e.label or chip, 'current': float(e.current), 'high': e.high, 'critical': e.critical, 'source': chip})
    return out


def _windows_sensors():
    data = powershell("Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction SilentlyContinue | "
                      "Select-Object InstanceName,CurrentTemperature | ConvertTo-Json -Compress")
    return [{'group': 'Zonas térmicas', 'label': re.sub(r'^.*?([A-Z0-9_]+)_\d+$', r'\1', str(d.get('InstanceName', 'ACPI'))), 'current': round(d['CurrentTemperature'] / 10 - 273.15, 1),
             'high': None, 'critical': None, 'source': 'wmi'} for d in as_list(data) if d.get('CurrentTemperature')]


def _disk_temperatures():
    out = []
    if not (system.LINUX and shutil.which('smartctl')):
        return out
    for line in tool(['lsblk', '-dn', '-o', 'NAME,TYPE'], 5).splitlines():
        name, _, kind = line.partition(' ')
        if kind.strip() != 'disk' or not re.fullmatch(r'[a-z0-9]+', name):
            continue
        t = parse_smart_temperature(tool(['smartctl', '-j', '-A', f'/dev/{name}'], 10))
        if t is not None:
            out.append({'group': 'Discos', 'label': f'/dev/{name}', 'current': t, 'high': 60.0, 'critical': 70.0, 'source': 'smartctl'})
    return out


def temperatures():
    sensors = _psutil_sensors()
    if not sensors:
        sensors = _thermal_zones() if system.LINUX else _windows_sensors()
    known = {(s['group'], s['label']) for s in sensors}
    sensors += [d for d in cached('disk-temps', 120, _disk_temperatures) if (d['group'], d['label']) not in known]
    gpus = parse_nvidia(tool(['nvidia-smi', '--query-gpu=name,temperature.gpu,fan.speed,power.draw,utilization.gpu,memory.used,memory.total', '--format=csv,noheader,nounits'], 6))
    for g in gpus:
        if g['temperature'] is not None:
            sensors.append({'group': 'Gráficos', 'label': g['name'], 'current': g['temperature'], 'high': 83.0, 'critical': 95.0, 'source': 'nvidia-smi'})
    try:
        fans = [{'chip': chip, 'label': f.label or chip, 'rpm': f.current} for chip, entries in (psutil.sensors_fans() or {}).items() for f in entries]
    except (AttributeError, OSError):
        fans = []
    for s in sensors:
        s['level'] = level(s['current'], s['high'], s['critical'])
        s['current'] = round(s['current'], 1)
    sensors.sort(key=lambda s: (-s['current']))
    peak = sensors[0] if sensors else None
    battery = None
    try:
        b = psutil.sensors_battery()
        battery = {'percent': b.percent, 'plugged': b.power_plugged} if b else None
    except (AttributeError, OSError):
        pass
    return {'sensors': sensors, 'fans': fans, 'gpus': gpus, 'battery': battery, 'peak': peak, 'level': peak['level'] if peak else None,
            'available': bool(sensors), 'virtual': bool(system.host_extra().get('virtualization')) and system.host_extra().get('virtualization') not in {'Físico (bare metal)', None},
            'help': _sensor_help(bool(sensors))}


def _sensor_help(has):
    if has:
        return None
    if system.LINUX:
        return 'Este sistema não expõe sensores. Num servidor físico instala o lm-sensors (sudo apt install lm-sensors && sudo sensors-detect) e o smartmontools para os discos. Máquinas virtuais não têm sensores reais: lê a temperatura no hipervisor.'
    return 'O Windows só expõe sensores térmicos com permissões de administrador e suporte do fabricante. Num servidor Linux estes dados aparecem automaticamente.'


def record_temperatures():
    """Chamado pelo ciclo de métricas: guarda a série de cada sensor (1 h a cada 5 s) para o gráfico."""
    data = temperatures()
    now = time.time()
    with _history_lock:
        if data['peak']:
            _history['__peak__'].append((now, data['peak']['current']))
        for s in data['sensors'][:12]:
            _history[f"{s['group']}|{s['label']}"].append((now, s['current']))
    return data


def temperature_history(label=None):
    with _history_lock:
        keys = [label] if label else ['__peak__']
        return {k: list(_history.get(k, [])) for k in keys}


@router.get('/temperatures')
def temperatures_api():
    data = temperatures()
    with _history_lock:
        series = {k: [v for _, v in vals] for k, vals in _history.items() if k != '__peak__'}
        times = [t for t, _ in _history.get('__peak__', [])]
        peak = [v for _, v in _history.get('__peak__', [])]
    return {**data, 'history': {'times': times, 'peak': peak, 'series': series}, 'thresholds': {'warm': WARN_C - 15, 'hot': WARN_C, 'critical': CRIT_C}}


# ---------------------------------------------------------------- hardware inventory
def parse_kv(text, sep=':'):
    return {k.strip(): v.strip() for k, _, v in (l.partition(sep) for l in text.splitlines() if sep in l)}


def parse_lsblk(raw):
    try:
        data = json.loads(raw)
    except ValueError:
        return []
    disks = []
    for d in data.get('blockdevices', []):
        if d.get('type') != 'disk':
            continue
        mounts = []

        def walk(n):
            for m in as_list(n.get('mountpoints')) or as_list(n.get('mountpoint')):
                if m:
                    mounts.append(m)
            for c in n.get('children', []) or []:
                walk(c)
        walk(d)
        rota = str(d.get('rota')).lower() in {'1', 'true'}
        transport = (d.get('tran') or '').lower()
        disks.append({'name': d.get('name'), 'model': (d.get('model') or '').strip() or None, 'size': int(d['size']) if str(d.get('size', '')).isdigit() else None,
                      'kind': 'NVMe' if transport == 'nvme' or str(d.get('name', '')).startswith('nvme') else 'HDD' if rota else 'SSD',
                      'transport': transport or None, 'serial': d.get('serial'), 'mounts': mounts[:8], 'removable': str(d.get('rm')).lower() in {'1', 'true'}})
    return disks


def parse_dmidecode_memory(text):
    slots = []
    for block in text.split('\n\n'):
        if 'Memory Device' not in block:
            continue
        kv = parse_kv(block)
        size = kv.get('Size', '')
        if not size or 'No Module' in size:
            slots.append({'locator': kv.get('Locator'), 'size': None})
            continue
        m = re.match(r'(\d+)\s*(MB|GB)', size)
        slots.append({'locator': kv.get('Locator'), 'size': int(m[1]) * (1024 ** 3 if m[2] == 'GB' else 1024 ** 2) if m else None, 'type': kv.get('Type'),
                      'speed': kv.get('Configured Memory Speed') or kv.get('Speed'), 'manufacturer': kv.get('Manufacturer')})
    return slots


def _linux_hardware():
    cpu = parse_kv(tool(['lscpu']))
    os_release = parse_kv(Path('/etc/os-release').read_text(errors='replace').replace('"', ''), '=') if Path('/etc/os-release').exists() else {}
    hostnamectl = parse_kv(tool(['hostnamectl']))
    dmi = lambda f: system._read(f'/sys/class/dmi/id/{f}') or None
    mem_text = tool(['dmidecode', '-t', 'memory'], 10) if os.geteuid() == 0 else ''
    gpus = [l.split(': ', 1)[-1] for l in tool(['lspci']).splitlines() if re.search(r'VGA|3D|Display', l)]
    pci = [l.split(' ', 1)[1] if ' ' in l else l for l in tool(['lspci']).splitlines()][:60]
    return {
        'system': {'vendor': dmi('sys_vendor'), 'product': dmi('product_name'), 'version': dmi('product_version'), 'chassis': hostnamectl.get('Chassis'),
                   'bios': {'vendor': dmi('bios_vendor'), 'version': dmi('bios_version'), 'date': dmi('bios_date')}, 'board': dmi('board_name'),
                   'virtualization': system.host_extra().get('virtualization'), 'machine_id': system._read('/etc/machine-id')[:8] or None},
        'os': {'name': os_release.get('PRETTY_NAME') or platform.platform(), 'id': os_release.get('ID'), 'kernel': platform.release(), 'arch': platform.machine(),
               'hostname': platform.node(), 'init': 'systemd' if system.capabilities()['systemd'] else None, 'timezone': system.host_extra().get('timezone'),
               'locale': os.environ.get('LANG') or parse_kv(tool(['localectl', 'status'])).get('System Locale')},
        'cpu': {'model': cpu.get('Model name') or system._cpu_model(), 'vendor': cpu.get('Vendor ID'), 'architecture': cpu.get('Architecture'), 'sockets': cpu.get('Socket(s)'),
                'cores_per_socket': cpu.get('Core(s) per socket'), 'threads_per_core': cpu.get('Thread(s) per core'), 'mhz_max': cpu.get('CPU max MHz'),
                'cache_l2': cpu.get('L2 cache'), 'cache_l3': cpu.get('L3 cache'), 'virtualization': cpu.get('Virtualization') or cpu.get('Hypervisor vendor'),
                'flags': [f for f in cpu.get('Flags', '').split() if f in {'aes', 'avx', 'avx2', 'avx512f', 'sse4_2', 'vmx', 'svm', 'rdrand', 'sha_ni'}]},
        'memory': {'slots': parse_dmidecode_memory(mem_text), 'ecc': bool(re.search(r'Error Correction Type:\s*(?!None|Unknown)\w', mem_text)), 'needs_root': not mem_text},
        'disks': parse_lsblk(tool(['lsblk', '-J', '-b', '-o', 'NAME,TYPE,SIZE,MODEL,SERIAL,ROTA,RM,TRAN,MOUNTPOINTS'])),
        'gpus': gpus, 'pci': pci,
    }


def _windows_hardware():
    raw = powershell("[pscustomobject]@{"
                     "cs=(Get-CimInstance Win32_ComputerSystem | Select Manufacturer,Model,TotalPhysicalMemory,HypervisorPresent);"
                     "bios=(Get-CimInstance Win32_BIOS | Select Manufacturer,SMBIOSBIOSVersion);"
                     "cpu=(Get-CimInstance Win32_Processor | Select -First 1 Name,Manufacturer,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed,L2CacheSize,L3CacheSize);"
                     "os=(Get-CimInstance Win32_OperatingSystem | Select Caption,Version,OSArchitecture);"
                     "mem=@(Get-CimInstance Win32_PhysicalMemory | Select BankLabel,Capacity,Speed,Manufacturer);"
                     "disks=@(Get-CimInstance Win32_DiskDrive | Select Model,Size,MediaType,InterfaceType,SerialNumber);"
                     "gpu=@(Get-CimInstance Win32_VideoController | Select Name)} | ConvertTo-Json -Compress -Depth 4", timeout=40) or {}
    cs, bios, cpu, osr = (raw.get(k) or {} for k in ('cs', 'bios', 'cpu', 'os'))
    mem, disks, gpu = as_list(raw.get('mem')), as_list(raw.get('disks')), as_list(raw.get('gpu'))
    return {
        'system': {'vendor': cs.get('Manufacturer'), 'product': cs.get('Model'), 'version': None, 'chassis': None, 'board': None, 'machine_id': None,
                   'bios': {'vendor': bios.get('Manufacturer'), 'version': bios.get('SMBIOSBIOSVersion'), 'date': None}, 'virtualization': 'Hyper-V ativo' if cs.get('HypervisorPresent') else None},
        'os': {'name': osr.get('Caption') or platform.platform(), 'id': 'windows', 'kernel': osr.get('Version') or platform.version(), 'arch': osr.get('OSArchitecture') or platform.machine(),
               'hostname': platform.node(), 'init': None, 'timezone': time.tzname[0], 'locale': None},
        'cpu': {'model': cpu.get('Name') or system._cpu_model(), 'vendor': cpu.get('Manufacturer'), 'architecture': platform.machine(), 'sockets': '1', 'cores_per_socket': str(cpu.get('NumberOfCores') or ''),
                'threads_per_core': '', 'mhz_max': str(cpu.get('MaxClockSpeed') or ''), 'cache_l2': f"{cpu.get('L2CacheSize')} KB" if cpu.get('L2CacheSize') else None,
                'cache_l3': f"{cpu.get('L3CacheSize')} KB" if cpu.get('L3CacheSize') else None, 'virtualization': None, 'flags': []},
        'memory': {'slots': [{'locator': m.get('BankLabel'), 'size': m.get('Capacity'), 'type': None, 'speed': f"{m.get('Speed')} MT/s" if m.get('Speed') else None, 'manufacturer': m.get('Manufacturer')} for m in mem], 'ecc': False, 'needs_root': False},
        'disks': [{'name': d.get('Model'), 'model': d.get('Model'), 'size': d.get('Size'), 'kind': 'SSD' if 'SSD' in str(d.get('MediaType', '')) or 'NVMe' in str(d.get('Model', '')) else 'HDD' if 'Fixed' in str(d.get('MediaType', '')) else None,
                   'transport': d.get('InterfaceType'), 'serial': (d.get('SerialNumber') or '').strip() or None, 'mounts': [], 'removable': False} for d in disks],
        'gpus': [g.get('Name') for g in gpu if g.get('Name')], 'pci': [],
    }


def hardware():
    data = _linux_hardware() if system.LINUX else _windows_hardware()
    data['logins'] = _logins()
    data['uptime'] = time.time() - psutil.boot_time()
    data['collected'] = time.time()
    return data


def _logins():
    if not system.LINUX:
        return {'recent': [], 'failed': [], 'sessions': [{'name': u.name, 'terminal': u.terminal, 'host': u.host, 'started': u.started} for u in psutil.users()]}
    recent = [l for l in tool(['last', '-n', '8', '-w', '-F']).splitlines() if l.strip() and not l.startswith(('wtmp', 'reboot'))][:8]
    failed = [l for l in tool(['lastb', '-n', '8', '-w', '-F']).splitlines() if l.strip() and not l.startswith('btmp')][:8] if os.geteuid() == 0 else []
    return {'recent': recent, 'failed': failed, 'sessions': [{'name': u.name, 'terminal': u.terminal, 'host': u.host, 'started': u.started} for u in psutil.users()]}


@router.get('/hardware')
def hardware_api(force: bool = False):
    if force:
        _cache.pop('hardware', None)
    return cached('hardware', 90, hardware)


# ---------------------------------------------------------------- tuning
SYSCTL_FILE = Path(os.environ.get('XDC_SYSCTL_FILE', '/etc/sysctl.d/99-xdc-tuning.conf'))
JOURNALD_FILE = Path('/etc/systemd/journald.conf.d/99-xdc.conf')
SYSCTLS = [
    # id, chave, recomendado, grupo, título, explicação, comparação (>=, ==)
    ('swappiness', 'vm.swappiness', '10', 'Memória', 'Reduzir o uso de swap', 'Mantém os dados quentes em RAM e só usa swap quando necessário. Ideal para servidores com bases de dados.', '=='),
    ('somaxconn', 'net.core.somaxconn', '4096', 'Rede', 'Fila de ligações pendentes maior', 'Evita recusar ligações em picos de tráfego (Nginx, Node, Redis).', '>='),
    ('syn-backlog', 'net.ipv4.tcp_max_syn_backlog', '4096', 'Rede', 'Fila de SYN maior', 'Aguenta rajadas de novas ligações TCP sem perder pedidos.', '>='),
    ('file-max', 'fs.file-max', '2097152', 'Sistema', 'Mais ficheiros abertos em simultâneo', 'Servidores com muitos sites, sockets e bases de dados precisam de um limite alto.', '>='),
    ('inotify', 'fs.inotify.max_user_watches', '524288', 'Sistema', 'Mais observadores de ficheiros', 'Necessário para builds Node, hot reload e ferramentas de monitorização em pastas grandes.', '>='),
    ('syncookies', 'net.ipv4.tcp_syncookies', '1', 'Segurança', 'Proteção contra SYN flood', 'Mantém o servidor a responder durante ataques de saturação de ligações.', '=='),
    ('rp-filter', 'net.ipv4.conf.all.rp_filter', '1', 'Segurança', 'Filtro de endereços falsificados', 'Descarta pacotes cuja origem não faz sentido para a interface.', '=='),
    ('redirects', 'net.ipv4.conf.all.accept_redirects', '0', 'Segurança', 'Ignorar redirecionamentos ICMP', 'Impede que um vizinho malicioso altere as rotas do servidor.', '=='),
    ('icmp-broadcast', 'net.ipv4.icmp_echo_ignore_broadcasts', '1', 'Segurança', 'Ignorar pings de broadcast', 'Evita amplificação de ataques Smurf.', '=='),
]


def _sysctl_read(key):
    return system._read('/proc/sys/' + key.replace('.', '/')) if system.LINUX else ''


def _cmp(current, recommended, op):
    try:
        return int(current) >= int(recommended) if op == '>=' else int(current) == int(recommended)
    except ValueError:
        return False


def build_plan(read=_sysctl_read, facts=None):
    """Lista de verificações com valor atual e recomendado. `facts` permite testar sem Linux."""
    f = facts or {}
    plan = []
    for cid, key, rec, group, title, detail, op in SYSCTLS:
        cur = read(key)
        if cur == '':
            plan.append({'id': cid, 'group': group, 'title': title, 'detail': detail, 'key': key, 'current': None, 'recommended': rec, 'status': 'na', 'op': 'sysctl', 'impact': 'baixo'})
            continue
        plan.append({'id': cid, 'group': group, 'title': title, 'detail': detail, 'key': key, 'current': cur, 'recommended': rec, 'op': 'sysctl', 'impact': 'baixo',
                     'status': 'ok' if _cmp(cur, rec, op) else 'todo'})
    congestion = read('net.ipv4.tcp_congestion_control')
    available = read('net.ipv4.tcp_available_congestion_control').split()
    if congestion:
        plan.append({'id': 'bbr', 'group': 'Rede', 'title': 'Controlo de congestão BBR', 'detail': 'Melhor débito e menor latência em ligações longas ou com perdas. Requer o módulo tcp_bbr.', 'key': 'net.ipv4.tcp_congestion_control',
                     'current': congestion, 'recommended': 'bbr', 'op': 'sysctl', 'impact': 'baixo', 'status': 'ok' if congestion == 'bbr' else 'todo' if ('bbr' in available or f.get('bbr_loadable')) else 'na'})
    ram, swap = f.get('ram', 0), f.get('swap', 0)
    plan.append({'id': 'swapfile', 'group': 'Memória', 'title': 'Criar uma área de swap', 'detail': 'Sem swap, um pico de memória termina processos à força. Cria /swapfile com permissões 600 e regista-o no fstab.',
                 'key': None, 'current': 'sem swap' if not swap else f'{swap // 1048576} MB', 'recommended': f'{min(2048, max(512, ram // 2 // 1048576))} MB', 'op': 'swapfile', 'impact': 'médio',
                 'status': 'ok' if swap else 'todo' if f.get('linux', True) else 'na'})
    plan.append({'id': 'ntp', 'group': 'Sistema', 'title': 'Sincronização de relógio (NTP)', 'detail': 'Certificados TLS, logs e tokens dependem de um relógio certo.', 'key': None,
                 'current': {True: 'sincronizado', False: 'desligado', None: 'desconhecido'}[f.get('ntp')], 'recommended': 'sincronizado', 'op': 'ntp', 'impact': 'baixo',
                 'status': 'ok' if f.get('ntp') else 'todo' if f.get('ntp') is False else 'na'})
    plan.append({'id': 'journald', 'group': 'Sistema', 'title': 'Limitar o tamanho dos logs do systemd', 'detail': 'Impede que o journal encha o disco. Define 500 MB no máximo e 1 mês de retenção.', 'key': None,
                 'current': 'limitado' if f.get('journald_limited') else 'sem limite', 'recommended': '500 MB', 'op': 'journald', 'impact': 'baixo',
                 'status': 'ok' if f.get('journald_limited') else 'todo' if f.get('systemd') else 'na'})
    plan.append({'id': 'fstrim', 'group': 'Discos', 'title': 'TRIM periódico para SSD', 'detail': 'Mantém o desempenho e a vida útil de SSD e NVMe. Ativa o fstrim.timer do systemd.', 'key': None,
                 'current': 'ativo' if f.get('fstrim') else 'inativo', 'recommended': 'ativo', 'op': 'fstrim', 'impact': 'baixo',
                 'status': 'ok' if f.get('fstrim') else 'todo' if f.get('ssd') and f.get('systemd') else 'na'})
    plan.append({'id': 'unattended', 'group': 'Segurança', 'title': 'Atualizações de segurança automáticas', 'detail': 'Instala sozinho as correções de segurança (Debian e Ubuntu). Não reinicia o servidor.', 'key': None,
                 'current': 'ativas' if f.get('unattended') else 'desligadas', 'recommended': 'ativas', 'op': 'unattended', 'impact': 'médio',
                 'status': 'ok' if f.get('unattended') else 'todo' if f.get('apt') else 'na'})
    for cid, title, key, bad, hint in [('ssh-root', 'SSH: login direto como root', 'permitrootlogin', {'yes'}, 'Define PermitRootLogin no (ou prohibit-password) depois de teres outro utilizador com sudo.'),
                                       ('ssh-password', 'SSH: login por palavra-passe', 'passwordauthentication', {'yes'}, 'Usa chaves SSH e define PasswordAuthentication no. Faz isto manualmente para não perderes o acesso.')]:
        value = (f.get('sshd') or {}).get(key)
        plan.append({'id': cid, 'group': 'Segurança', 'title': title, 'detail': hint, 'key': None, 'current': value or 'predefinido', 'recommended': 'no', 'op': 'manual', 'impact': 'alto',
                     'status': 'info' if value in bad or value is None else 'ok'})
    return plan


def collect_facts():
    ram = psutil.virtual_memory().total
    swap = psutil.swap_memory().total
    extra = system.host_extra()
    systemd = system.capabilities()['systemd']
    sshd = {}
    for l in system._read('/etc/ssh/sshd_config').splitlines():
        m = re.match(r'\s*(PermitRootLogin|PasswordAuthentication)\s+(\S+)', l, re.I)
        if m:
            sshd[m[1].lower()] = m[2].lower()
    ssd = any(d['kind'] in {'SSD', 'NVMe'} for d in cached('hardware', 90, hardware).get('disks', [])) if system.LINUX else False
    return {'linux': system.LINUX, 'ram': ram, 'swap': swap, 'ntp': extra.get('ntp_synced'), 'systemd': systemd, 'ssd': ssd, 'apt': bool(shutil.which('apt-get')),
            'journald_limited': JOURNALD_FILE.exists() or 'SystemMaxUse' in system._read('/etc/systemd/journald.conf'),
            'fstrim': systemd and tool(['systemctl', 'is-enabled', 'fstrim.timer'], 4).strip() == 'enabled',
            'unattended': Path('/etc/apt/apt.conf.d/20auto-upgrades').exists() and 'Unattended-Upgrade "1"' in system._read('/etc/apt/apt.conf.d/20auto-upgrades'),
            'sshd': sshd, 'bbr_loadable': bool(system.LINUX and Path('/lib/modules').exists())}


def render_sysctl(values):
    lines = ['# Managed by XDC Control. Remove este ficheiro (ou usa Reverter no painel) para voltar aos valores do sistema.']
    lines += [f'{k} = {v}' for k, v in sorted(values.items())]
    if values.get('net.ipv4.tcp_congestion_control') == 'bbr':
        lines.append('net.core.default_qdisc = fq')
    return '\n'.join(lines) + '\n'


def read_managed():
    out = {}
    if SYSCTL_FILE.exists():
        for l in SYSCTL_FILE.read_text(errors='replace').splitlines():
            if '=' in l and not l.startswith('#'):
                k, _, v = l.partition('=')
                out[k.strip()] = v.strip()
    return out


@router.get('/tuning')
def tuning_get():
    system_ok = system.LINUX
    plan = build_plan(facts=collect_facts()) if system_ok else build_plan(read=lambda k: '', facts={'linux': False})
    return {'supported': system_ok, 'privileged': system.capabilities()['privileged'], 'plan': plan, 'managed': read_managed(), 'file': str(SYSCTL_FILE),
            'pending': sum(1 for p in plan if p['status'] == 'todo')}


class ApplyIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=40)


def apply_ids(ids, plan, log):
    by_id = {p['id']: p for p in plan}
    managed = read_managed()
    previous = store.setting('tuning:previous', {}) or {}
    sysctl_changes = {}
    for cid in ids:
        p = by_id.get(cid)
        if not p or p['status'] not in {'todo'}:
            continue
        if p['op'] == 'sysctl':
            previous.setdefault(p['key'], p['current'])
            sysctl_changes[p['key']] = p['recommended']
    if sysctl_changes:
        managed.update(sysctl_changes)
        SYSCTL_FILE.parent.mkdir(parents=True, exist_ok=True)
        if 'net.ipv4.tcp_congestion_control' in sysctl_changes and sysctl_changes['net.ipv4.tcp_congestion_control'] == 'bbr':
            tool(['modprobe', 'tcp_bbr'], 10)
        SYSCTL_FILE.write_text(render_sysctl(managed))
        log(system.run(['sysctl', '-p', str(SYSCTL_FILE)]))
        store.set_setting('tuning:previous', previous)
    for cid in ids:
        p = by_id.get(cid)
        if not p or p['status'] != 'todo':
            continue
        if p['op'] == 'swapfile':
            size = min(2048, max(512, psutil.virtual_memory().total // 2 // 1048576))
            if Path('/swapfile').exists():
                raise RuntimeError('/swapfile já existe; remove-o ou ativa-o manualmente.')
            system.run(['fallocate', '-l', f'{size}M', '/swapfile'], timeout=120)
            os.chmod('/swapfile', 0o600)
            system.run(['mkswap', '/swapfile'])
            system.run(['swapon', '/swapfile'])
            fstab = Path('/etc/fstab')
            if '/swapfile' not in fstab.read_text(errors='replace'):
                with fstab.open('a') as f:
                    f.write('\n/swapfile none swap sw 0 0\n')
            log(f'Swap de {size} MB criada e ativa.')
        elif p['op'] == 'ntp':
            log(system.run(['timedatectl', 'set-ntp', 'true']) or 'NTP ativado.')
        elif p['op'] == 'journald':
            JOURNALD_FILE.parent.mkdir(parents=True, exist_ok=True)
            JOURNALD_FILE.write_text('# Managed by XDC Control\n[Journal]\nSystemMaxUse=500M\nMaxRetentionSec=1month\n')
            log(system.run(['systemctl', 'restart', 'systemd-journald']) or 'Journal limitado a 500 MB.')
        elif p['op'] == 'fstrim':
            log(system.run(['systemctl', 'enable', '--now', 'fstrim.timer']) or 'TRIM periódico ativo.')
        elif p['op'] == 'unattended':
            log(system.install('unattended-upgrades'))
            Path('/etc/apt/apt.conf.d/20auto-upgrades').write_text('APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n')
            log('Atualizações de segurança automáticas ativas.')


@router.post('/tuning/apply')
def tuning_apply(data: ApplyIn):
    system.require_linux()
    plan = build_plan(facts=collect_facts())
    valid = {p['id'] for p in plan if p['status'] == 'todo' and p['op'] != 'manual'}
    chosen = [i for i in data.ids if i in valid]
    if not chosen:
        raise HTTPException(400, 'Nada para aplicar: os ajustes escolhidos já estão ativos ou não se aplicam.')
    store.audit('tuning.apply', ', '.join(chosen))
    return _core().enqueue('tuning.apply', lambda log: apply_ids(chosen, plan, log))


@router.post('/tuning/revert')
def tuning_revert():
    system.require_linux()
    previous = store.setting('tuning:previous', {}) or {}

    def perform(log):
        SYSCTL_FILE.unlink(missing_ok=True)
        for key, value in previous.items():
            if value is not None:
                system.run(['sysctl', '-w', f'{key}={value}'], check=False)
        store.set_setting('tuning:previous', {})
        log('Ajustes revertidos para os valores anteriores.')
    store.audit('tuning.revert')
    return _core().enqueue('tuning.revert', perform)


# ---------------------------------------------------------------- CLI usada pelo instalador
SAFE_OPS = {'sysctl', 'journald', 'ntp', 'fstrim', 'swapfile'}


def apply_safe(log=print):
    """Aplica só os ajustes de baixo risco: sysctl, limite do journal, NTP, TRIM e swap (se houver espaço). Idempotente."""
    store.init()
    plan = build_plan(facts=collect_facts())
    free = shutil.disk_usage('/').free
    ids = [p['id'] for p in plan if p['status'] == 'todo' and p['op'] in SAFE_OPS and not (p['op'] == 'swapfile' and free < 6 * 1024 ** 3)]
    if not ids:
        log('Nenhum ajuste pendente: o sistema já está otimizado.')
        return []
    apply_ids(ids, plan, log)
    store.audit('tuning.install', ', '.join(ids))
    return ids


if __name__ == '__main__':
    import sys
    if '--apply-safe' in sys.argv and system.LINUX and os.geteuid() == 0:
        done = apply_safe(lambda m: print('  ' + str(m).strip().splitlines()[0] if str(m).strip() else ''))
        print(f'  {len(done)} ajuste(s) aplicado(s): {", ".join(done) or "nenhum"}')
    else:
        print('Uso: python -m server.hardware --apply-safe (como root, em Linux)')
