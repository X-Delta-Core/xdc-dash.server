# XDC Control - (c) 2026 X Delta Core - XDC-SIG:403fecdf052efb96 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Ecrã de estado para o monitor ligado ao servidor (consola de texto, sem interface gráfica).

É só de leitura: não aceita comandos e não mostra segredos. Três modos:
  python -m server.screen            recolhe e desenha (serviço xdc-screen no tty1, como root)
  python -m server.screen --publish  recolhe e grava um instantâneo em /run/xdc-screen (servidores com ambiente gráfico)
  python -m server.screen --view     desenha a partir do instantâneo (qualquer utilizador, numa janela de terminal)
  python -m server.screen --once     desenha uma vez e termina
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import textwrap
import threading
import time
from collections import deque
from pathlib import Path

SNAPSHOT = Path(os.environ.get('XDC_SCREEN_SNAPSHOT', '/run/xdc-screen/status.json'))
RESET, BOLD, DIM = '\033[0m', '\033[1m', '\033[2m'
RED, GREEN, YELLOW, BLUE, MAGENTA, CYAN, WHITE = (f'\033[{n}m' for n in range(31, 38))
BAR_TITLE = '\033[1;37;44m'

TEXT = {
    'en': {'cpu': 'CPU', 'mem': 'Memory', 'disk': 'Disk', 'swap': 'Swap', 'net': 'Network', 'in': 'in', 'out': 'out', 'up': 'up', 'load': 'load',
           'sites': 'SITES & MONITORS', 'services': 'SERVICES', 'containers': 'Containers', 'running': 'running', 'stopped': 'stopped',
           'backups': 'BACKUPS', 'alerts': 'ALERTS', 'ok': ' OK ', 'down': 'DOWN', 'wait': ' .. ', 'warn': 'WARN',
           'no_sites': 'No sites or monitors yet.', 'all_good': 'Everything within limits.', 'more': 'more',
           'bk_off': 'Auto backups are OFF', 'bk_never': 'No backup made yet', 'bk_last': 'Last backup', 'bk_next': 'Next',
           'bk_failed': 'Last backup FAILED', 'bk_old': 'Backups are overdue', 'bk_local': 'Copy only on this server: add another disk or cloud.',
           'ago': '{} ago', 'access': 'Panel', 'panel_down': 'The panel service is not responding.',
           'waiting': 'Waiting for the first reading...',
           'disks': 'DISKS', 'free': 'free', 'procs': 'TOP PROCESSES', 'temp': 'Temp', 'fan': 'Fan', 'updates': 'updates', 'uptodate': 'System up to date', 'security': 'security',
           'reboot': 'Restart pending', 'fw_on': 'Firewall on', 'fw_off': 'Firewall off'},
    'pt': {'cpu': 'CPU', 'mem': 'Memória', 'disk': 'Disco', 'swap': 'Swap', 'net': 'Rede', 'in': 'entra', 'out': 'sai', 'up': 'ligado há', 'load': 'carga',
           'sites': 'SITES E MONITORES', 'services': 'SERVIÇOS', 'containers': 'Containers', 'running': 'a correr', 'stopped': 'parados',
           'backups': 'BACKUPS', 'alerts': 'AVISOS', 'ok': ' OK ', 'down': 'FALHA', 'wait': ' .. ', 'warn': 'AVISO',
           'no_sites': 'Ainda não há sites nem monitores.', 'all_good': 'Tudo dentro dos limites.', 'more': 'mais',
           'bk_off': 'Backup automático OFF', 'bk_never': 'Sem backups feitos', 'bk_last': 'Último backup', 'bk_next': 'Próximo',
           'bk_failed': 'O último backup FALHOU', 'bk_old': 'Há backups em atraso', 'bk_local': 'Só há cópia neste servidor: junta outro disco ou a nuvem.',
           'ago': 'há {}', 'access': 'Painel', 'panel_down': 'O serviço do painel não responde.',
           'waiting': 'À espera da primeira leitura...',
           'disks': 'DISCOS', 'free': 'livres', 'procs': 'PROCESSOS PRINCIPAIS', 'temp': 'Temp', 'fan': 'Ventoinha', 'updates': 'atualizações', 'uptodate': 'Sistema atualizado', 'security': 'de segurança',
           'reboot': 'Reinício pendente', 'fw_on': 'Firewall ativa', 'fw_off': 'Firewall desligada'},
}
TEXT['pt-br'] = {**TEXT['pt'], 'running': 'rodando', 'reboot': 'Reinicialização pendente', 'fw_on': 'Firewall ativo', 'fw_off': 'Firewall desligado', 'bk_local': 'Só há cópia neste servidor: adicione outro disco ou a nuvem.', 'waiting': 'Aguardando a primeira leitura...'}


def words(lang):
    return TEXT.get(lang) or TEXT['en']


# ---------------------------------------------------------------- formatação
def size(n):
    n = float(n or 0)
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if n < 1024 or unit == 'TB':
            return f'{n:.0f} {unit}' if unit in ('B', 'KB') or n >= 100 else f'{n:.1f} {unit}'
        n /= 1024


def span(seconds):
    s = int(max(0, seconds))
    d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
    return f'{d}d {h}h' if d else f'{h}h {m}min' if h else f'{m}min' if m else f'{s}s'


def tone(percent, warn=75, crit=90):
    return RED if percent >= crit else YELLOW if percent >= warn else GREEN


def visible(text):
    out, skip = 0, False
    for c in text:
        if skip:
            skip = c != 'm'
        elif c == '\033':
            skip = True
        else:
            out += 1
    return out


def fit(text, width):
    """Corta ou completa até à largura exata, sem contar os códigos de cor."""
    if visible(text) <= width:
        return text + ' ' * (width - visible(text))
    out, count, skip = '', 0, False
    for c in text:
        if skip:
            skip = c != 'm'
        elif c == '\033':
            skip = True
        else:
            if count >= width - 1:
                break
            count += 1
        out += c
    return out + '~' + RESET + ' ' * max(0, width - count - 1)


def clean(value):
    """Texto vindo de fora (nomes, respostas) nunca pode mexer no terminal."""
    return ''.join(c for c in str(value) if c.isprintable())


def bar(percent, width, color):
    filled = int(round(max(0, min(100, percent)) / 100 * width))
    return color + '█' * filled + RESET + DIM + '░' * (width - filled) + RESET


def graph(values, width, height, top=100.0, color=CYAN):
    """Gráfico de colunas com meio bloco: duas alturas por linha, legível com o tipo de letra da consola."""
    data = list(values)[-width:]
    data = [0.0] * (width - len(data)) + data
    top = max(top or max(data, default=0), 1e-9)
    levels = [min(height * 2, max(1 if v > 0 else 0, int(round(v / top * height * 2)))) for v in data]
    rows = []
    for row in range(height - 1, -1, -1):
        rows.append(color + ''.join('█' if n >= row * 2 + 2 else '▄' if n == row * 2 + 1 else ' ' for n in levels) + RESET)
    return rows


def badge(t, state):
    key, color = {True: ('ok', '\033[1;37;42m'), False: ('down', '\033[1;37;41m'), 'warn': ('warn', '\033[1;30;43m')}.get(state, ('wait', '\033[1;30;47m'))
    return f'{color}{t[key]:^5}{RESET}'


def heading(text, width):
    return f'{BOLD}{BLUE}{text}{RESET} ' + DIM + '─' * max(0, width - len(text) - 1) + RESET


def listing(rows, height, t):
    if len(rows) <= height:
        return rows + [''] * (height - len(rows))
    return rows[:height - 1] + [f'{DIM}+{len(rows) - height + 1} {t["more"]}{RESET}']


def columns(left, right, wl, wr):
    return [fit(a, wl) + '  ' + fit(b, wr) for a, b in zip(left, right)]


def health_line(data, t):
    """Uma linha com o estado físico e de manutenção: temperatura, ventoinha, atualizações, reinício e firewall."""
    h, parts = data.get('health') or {}, []
    if h.get('temp') is not None:
        parts.append(f'{t["temp"]} {tone(h["temp"], 70, 85)}{h["temp"]:.0f}°C{RESET}')
    if h.get('fan'):
        parts.append(f'{t["fan"]} {h["fan"]:.0f} rpm')
    if h.get('updates') is not None:
        extra = f' ({h["security"]} {t["security"]})' if h.get('security') else ''
        parts.append(f'{YELLOW}{h["updates"]} {t["updates"]}{extra}{RESET}' if h['updates'] else f'{GREEN}{t["uptodate"]}{RESET}')
    if h.get('reboot'):
        parts.append(f'{YELLOW}{t["reboot"]}{RESET}')
    if h.get('firewall') is not None:
        parts.append(f'{GREEN}{t["fw_on"]}{RESET}' if h['firewall'] else f'{RED}{t["fw_off"]}{RESET}')
    return f' {DIM}|{RESET} '.join(parts)


def disk_lines(disks, t, width):
    bw = max(8, width - 40)
    return [f'{fit(clean(d["mount"]), 14)} {bar(d["percent"], bw, tone(d["percent"], 80, 90))} {d["percent"]:3.0f}% {DIM}{size(d["free"])} {t["free"]}{RESET}' for d in disks]


def process_lines(processes, width):
    return [f'{fit(clean(p["name"]), max(10, width - 22))} {p["cpu"]:5.1f}% {DIM}{size(p["memory"])}{RESET}' for p in processes]


# ---------------------------------------------------------------- desenho
def render(data, history, cols=80, rows=25):
    """Devolve exatamente `rows` linhas com `cols` colunas visíveis."""
    t = words(data.get('lang'))
    now = data.get('time') or time.time()
    cols, rows = max(60, cols), max(20, rows)
    width = cols - 2
    left = (width - 2) // 2
    right = width - 2 - left
    clock = time.strftime('%d/%m/%Y %H:%M:%S', time.localtime(now))
    title = f' XDC CONTROL {data.get("version", "")}  {clean(data.get("hostname", ""))}'
    out = [BAR_TITLE + fit(title, cols - len(clock) - 1) + BAR_TITLE + clock + ' ' + RESET]
    m = data.get('metric')
    info = [clean(data.get('ip') or ''), clean(data.get('os') or '')]
    if m:
        info.append(f'{t["up"]} {span(m.get("uptime", 0))}')
        if m.get('load'):
            info.append(f'{t["load"]} ' + ' '.join(f'{v:.2f}' for v in m['load']))
    out.append(' ' + fit(DIM + '  ·  '.join(i for i in info if i) + RESET, width))
    if not m:
        out += ['', ' ' + t['waiting']]
        return [fit(line, cols) for line in (out + [''] * rows)[:rows]]

    health = health_line(data, t)
    if health:
        out.append(' ' + fit(health, width))
    tall = rows >= 32
    gh = 6 if rows >= 56 else 4 if tall else 2
    cpu, mem = m['cpu'], m['memory']['percent']

    def head(label, percent, extra):
        return f'{BOLD}{label}{RESET} {tone(percent)}{percent:5.1f}%{RESET} {DIM}{extra}{RESET}'
    out += [' ' + line for line in columns([head(t['cpu'], cpu, f'{m.get("cores", "")} cores')], [head(t['mem'], mem, f'{size(m["memory"]["used"])} / {size(m["memory"]["total"])}')], left, right)]
    out += [' ' + line for line in columns(graph(history['cpu'], left, gh, 100, CYAN), graph(history['mem'], right, gh, 100, MAGENTA), left, right)]
    disk, swap = m['disk'], m['swap']
    bw = max(8, left - 30)
    out.append(' ' + columns([f'{BOLD}{t["disk"]:<7}{RESET} {bar(disk["percent"], bw, tone(disk["percent"], 80, 90))} {disk["percent"]:4.0f}% {DIM}{size(disk["free"])}{RESET}'],
                             [f'{BOLD}{t["swap"]:<7}{RESET} {bar(swap["percent"], max(8, right - 30), tone(swap["percent"], 50, 80))} {swap["percent"]:4.0f}% {DIM}{size(swap["total"])}{RESET}'], left, right)[0])
    net = m['network']
    netline = f'{BOLD}{t["net"]:<7}{RESET} {GREEN}{t["in"]} {size(net["rx"])}/s{RESET}  {YELLOW}{t["out"]} {size(net["tx"])}/s{RESET}'
    if tall:
        peak = max(1024.0, *history['rx'], *history['tx']) if history['rx'] else 1024.0
        out.append(' ' + netline)
        out += [' ' + line for line in columns(graph(history['rx'], left, 2, peak, GREEN), graph(history['tx'], right, 2, peak, YELLOW), left, right)]
    else:
        out.append(' ' + netline)

    footer = 2
    disks, processes = data.get('disks') or [], data.get('processes') or []
    extra = 5 if rows >= 56 else 3 if rows >= 32 else 0
    if extra and (disks or processes):
        out.append(' ' + columns([heading(t['disks'], left)], [heading(t['procs'], right)], left, right)[0])
        out += [' ' + line for line in columns(listing(disk_lines(disks, t, left), extra, t), listing(process_lines(processes[:extra], right), extra, t), left, right)]
    remaining = rows - len(out) - footer
    block = max(7, remaining)
    low = max(3, min(7, block // 3))          # linhas para backups e avisos
    top = max(3, block - low - 2)             # linhas para sites e serviços

    sites = []
    for s in sorted(data.get('sites') or [], key=lambda s: (s.get('up') is True, s.get('name', ''))):
        extra = f' {DIM}{s["latency"]} ms{RESET}' if s.get('up') and s.get('latency') is not None else f' {DIM}{clean(s.get("detail") or "")}{RESET}'
        sites.append(f'{badge(t, s.get("up"))} {clean(s.get("name", ""))}{extra}')
    services = [f'{badge(t, s["up"])} {clean(s["name"])}' for s in data.get('services') or []]
    c = data.get('containers')
    if c:
        services.insert(0, f'{badge(t, True if not c["stopped"] else "warn")} {t["containers"]}: {c["running"]} {t["running"]}, {c["stopped"]} {t["stopped"]}')
    out.append(' ' + columns([heading(t['sites'], left)], [heading(t['services'], right)], left, right)[0])
    out += [' ' + line for line in columns(listing(sites or [DIM + t['no_sites'] + RESET], top, t), listing(services, top, t), left, right)]

    b = data.get('backup') or {}
    backups = []
    if b.get('failed'):
        backups.append(f'{badge(t, False)} {t["bk_failed"]}')
    if not b.get('enabled'):
        backups.append(f'{badge(t, "warn")} {t["bk_off"]}')
    elif b.get('overdue'):
        backups.append(f'{badge(t, "warn")} {t["bk_old"]}')
    if b.get('last'):
        good = not (b.get('failed') or b.get('overdue'))
        backups.append(f'{badge(t, True if good else "warn")} {t["bk_last"]}: {t["ago"].format(span(now - b["last"]))}')
    else:
        backups.append(f'{badge(t, "warn")} {t["bk_never"]}')
    if b.get('next'):
        backups.append(f'{DIM}{t["bk_next"]}: {time.strftime("%d/%m %H:%M", time.localtime(b["next"]))}{RESET}')
    if b.get('local_only'):
        backups += [f'{DIM}{line}{RESET}' for line in textwrap.wrap(t['bk_local'], left)]
    alerts = [f'{badge(t, False if a.get("level") == "danger" else "warn")} {clean(a.get("title", ""))}' for a in data.get('alerts') or []]
    if data.get('panel') is False:
        alerts.insert(0, f'{badge(t, False)} {t["panel_down"]}')
    out.append(' ' + columns([heading(t['backups'], left)], [heading(t['alerts'], right)], left, right)[0])
    out += [' ' + line for line in columns(listing(backups, low, t), listing(alerts or [f'{badge(t, True)} {t["all_good"]}'], low, t), left, right)]

    out = out[:rows - footer]
    out += [''] * (rows - footer - len(out))
    out.append(' ' + DIM + '─' * width + RESET)
    out.append(' ' + fit(f'{t["access"]}: {BOLD}{clean(data.get("access", ""))}{RESET}', width))
    return [fit(line, cols) for line in out]


# ---------------------------------------------------------------- recolha
class Collector:
    """Lê o servidor em segundo plano: o desenho nunca fica à espera de uma verificação lenta."""

    def __init__(self):
        self.data = {'lang': os.environ.get('XDC_LANG') or 'en'}
        self.history = {k: deque(maxlen=400) for k in ('cpu', 'mem', 'rx', 'tx')}
        self.lock = threading.Lock()
        self.updates = (0, 0, 0)

    def seed(self):
        from . import store
        for row in store.query('SELECT cpu, memory, rx, tx FROM metric_points WHERE time>? ORDER BY time', (time.time() - 1800,))[-400:]:
            for key, column in (('cpu', 'cpu'), ('mem', 'memory'), ('rx', 'rx'), ('tx', 'tx')):
                self.history[key].append(row[column] or 0)

    def fast(self):
        from . import system
        m = system.sample()
        with self.lock:
            self.data.update(metric=m, time=time.time())
            for key, value in (('cpu', m['cpu']), ('mem', m['memory']['percent']), ('rx', m['network']['rx']), ('tx', m['network']['tx'])):
                self.history[key].append(value or 0)

    def slow(self):
        for part in (self._identity, self._health, self._processes, self._sites, self._services, self._backup, self._alerts):
            try:
                result = part()
            except Exception as exc:   # uma verificação que falha não apaga o ecrã
                print(f'xdc-screen: {part.__name__}: {exc}', file=sys.stderr)
                continue
            with self.lock:
                self.data.update(result)

    def _identity(self):
        from . import app, system
        host = system.host()
        ip = next((a['address'] for a in host['addresses'] if '.' in a['address'] and not a['address'].startswith('127.') and not system.is_virtual_nic(a['interface'])), '')
        port = os.environ.get('XDC_PORT', '8095')
        try:
            with socket.create_connection(('127.0.0.1', int(port)), timeout=3):
                panel = True
        except OSError:
            panel = False
        access = f'ssh -L {port}:127.0.0.1:{port} user@{ip or "SERVER"}  ->  http://127.0.0.1:{port}' if app.tunnel_only() else f'http://{ip or "SERVER"}:{port}'
        disks = [{'mount': d['mount'], 'percent': d['percent'], 'free': d['free']} for d in host['disks']
                 if not d['mount'].startswith(('/boot', '/snap', '/var/lib/docker', '/run'))]
        return {'hostname': host['hostname'], 'os': host['os'], 'ip': ip, 'version': 'v' + app.VERSION, 'access': access, 'panel': panel, 'lang': app.default_language() or 'en', 'disks': disks[:6]}

    def _health(self):
        from . import features, hardware, system
        t = hardware.temperatures()
        cpu = [s['current'] for s in t['sensors'] if s['group'] == 'Processador'] or [s['current'] for s in t['sensors'][:1]]
        health = {'temp': max(cpu) if cpu else None, 'fan': max((f['rpm'] for f in t['fans'] if f['rpm']), default=None),
                  'reboot': bool(system.host_extra().get('reboot_required')), 'updates': None, 'security': 0, 'firewall': None}
        if system.LINUX:
            if time.time() - self.updates[0] > 3600:      # perguntar ao gestor de pacotes é lento: uma vez por hora chega
                rows = features.list_updates()
                self.updates = (time.time(), len(rows), sum(r['security'] for r in rows))
            health.update(updates=self.updates[1], security=self.updates[2])
            fw = features.firewall()
            if fw['engine']:
                health['firewall'] = fw['active']
        return {'health': health}

    def _processes(self):
        import psutil
        found = []
        for p in psutil.process_iter(['name', 'memory_info', 'cpu_percent']):
            memory = p.info['memory_info']
            if memory and p.pid:
                found.append({'name': p.info['name'] or '?', 'cpu': (p.info['cpu_percent'] or 0) / (psutil.cpu_count() or 1), 'memory': memory.rss})
        found.sort(key=lambda p: (p['cpu'] >= 1, p['cpu'], p['memory']), reverse=True)
        return {'processes': found[:6]}

    def _sites(self):
        from . import ops, store
        state, found, seen = ops._state(), [], set()
        for monitor in ops.monitors():
            if not monitor['enabled']:
                continue
            s = state.get(monitor['id'], {})
            found.append({'name': monitor['name'], 'up': s.get('up'), 'latency': s.get('latency'), 'detail': s.get('detail', '')})
            seen.add(monitor['target'].split('//')[-1].strip('/'))
        domains = [(s['name'], s['domain']) for s in store.sites() if s.get('domain')]
        try:
            from . import discovery
            domains += [(d['domain'], d['domain']) for d in discovery.snapshot()['domains'] if not d.get('managed')]
        except Exception:
            pass
        for name, domain in domains[:30]:
            if domain in seen or '*' in domain:
                continue
            seen.add(domain)
            up, ms, detail = ops.check_monitor({'kind': 'http', 'target': 'https://' + domain})
            found.append({'name': name, 'up': up, 'latency': ms, 'detail': detail if len(detail) < 20 else detail[:19]})
        return {'sites': found}

    def _services(self):
        from . import system
        wanted = ('xdc-panel', 'nginx', 'apache2', 'docker', 'ssh', 'sshd', 'cron', 'crond', 'postgresql', 'mariadb', 'mysql', 'fail2ban', 'ufw')
        listed = system.services()
        services = [{'name': s['name'].removesuffix('.service'), 'up': True if s['active'] == 'active' else False if s['active'] == 'failed' else 'warn'}
                    for s in listed if s['name'].removesuffix('.service') in wanted or s['active'] == 'failed']
        services.sort(key=lambda s: (s['up'] is True, s['name']))
        out = {'services': services}
        if shutil.which('docker'):
            states = system.run(['docker', 'ps', '-a', '--format', '{{.State}}'], check=False).split()
            out['containers'] = {'running': states.count('running'), 'stopped': len(states) - states.count('running')}
        return out

    def _backup(self):
        from . import backupsets
        return {'backup': backupsets.status()}

    def _alerts(self):
        from . import features
        rows = [n for n in features.notifications() if n['level'] in ('danger', 'warning')]
        rows.sort(key=lambda n: n['level'] != 'danger')
        return {'alerts': [{'level': n['level'], 'title': n['title']} for n in rows]}

    def view(self):
        with self.lock:
            return dict(self.data), {k: list(v) for k, v in self.history.items()}


def publish(data, history, path=SNAPSHOT):
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix('.partial')
    partial.write_text(json.dumps({'data': data, 'history': history}), encoding='utf-8')
    if os.name != 'nt':
        partial.chmod(0o644)
    partial.replace(path)


def load(path=SNAPSHOT):
    try:
        saved = json.loads(path.read_text(encoding='utf-8'))
        return saved['data'], saved['history']
    except (OSError, ValueError, KeyError):
        return {'lang': os.environ.get('XDC_LANG') or 'en'}, {k: [] for k in ('cpu', 'mem', 'rx', 'tx')}


# ---------------------------------------------------------------- terminal
ASCII = str.maketrans({'█': '#', '▄': '=', '░': '.', '─': '-', '·': '|'})


def paint(lines, stream=sys.stdout):
    text = '\033[H' + '\n'.join(line + '\033[K' for line in lines) + '\033[J'
    if 'utf' not in (stream.encoding or '').lower():
        text = text.translate(ASCII).encode('ascii', 'replace').decode()
    stream.write(text)
    stream.flush()


BIG_FONTS = ('Uni2-TerminusBold32x16', 'Lat15-TerminusBold32x16', 'Uni3-TerminusBold32x16', 'ter-v32b', 'ter-132b', 'latarcyrheb-sun32', 'sun12x22')


def monitor_width(root=Path('/sys/class/drm')):
    """Largura em píxeis do primeiro monitor ligado, ou 0 se não houver nenhum."""
    for status in sorted(root.glob('card*-*/status')):
        try:
            if status.read_text().strip() == 'connected':
                return int((status.parent / 'modes').read_text().split('x', 1)[0])
        except (OSError, ValueError):
            continue
    return 0


class Console:
    """Na consola do Linux escolhe uma letra grande em ecrãs grandes; volta a escolher quando o monitor muda."""

    def __init__(self):
        self.width = None

    def adjust(self):
        if os.environ.get('TERM') != 'linux' or not shutil.which('setfont'):
            return False
        width = monitor_width()
        if width == self.width:
            return False
        self.width = width
        if width >= 1900:
            for font in BIG_FONTS:
                if subprocess.run(['setfont', font], capture_output=True).returncode == 0:
                    break
        elif width:
            subprocess.run(['setfont'], capture_output=True)
        sys.stdout.write('\033[2J')
        return True


def prepare_terminal():
    """Esconde o cursor, impede o ecrã de apagar e ignora o que se escrever no teclado."""
    sys.stdout.write('\033[?25l\033[9;0]\033[14;0]\033[2J')
    try:
        import termios
        attrs = termios.tcgetattr(sys.stdin)
        attrs[3] &= ~(termios.ECHO | termios.ICANON)
        termios.tcsetattr(sys.stdin, termios.TCSANOW, attrs)
    except Exception:
        pass


def main(argv=None):
    parser = argparse.ArgumentParser(prog='xdc-screen', description='XDC Control status screen')
    parser.add_argument('--publish', action='store_true')
    parser.add_argument('--view', action='store_true')
    parser.add_argument('--once', action='store_true')
    parser.add_argument('--every', type=float, default=3.0)
    args = parser.parse_args(argv)
    collector = None
    if not args.view:
        collector = Collector()
        collector.seed()
        collector.fast()
        if args.once:
            collector.slow()
        else:
            def loop():
                while True:
                    collector.slow()
                    time.sleep(45)
            threading.Thread(target=loop, daemon=True).start()
    console = None
    if not (args.publish or args.once):
        prepare_terminal()
        console = Console()
    try:
        while True:
            if console:
                console.adjust()
            data, history = collector.view() if collector else load()
            if args.publish:
                publish(data, history)
            else:
                terminal = shutil.get_terminal_size((80, 25))
                lines = render(data, history, terminal.columns, terminal.lines)
                if args.once:
                    text = '\n'.join(lines)
                    if 'utf' not in (sys.stdout.encoding or '').lower():
                        text = text.translate(ASCII).encode('ascii', 'replace').decode()
                    print(text)
                    return 0
                paint(lines)
            if args.once:
                return 0
            time.sleep(args.every)
            if collector:
                collector.fast()
    except KeyboardInterrupt:
        return 0
    finally:
        if not (args.publish or args.once):
            sys.stdout.write('\033[?25h' + RESET + '\n')


if __name__ == '__main__':
    sys.exit(main())
