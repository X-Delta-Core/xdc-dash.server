# XDC Keel - (c) 2026 X Delta Core - XDC-SIG:9f14d03434674350 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server
"""Ligações de rede com failover automático: cabo, Wi-Fi e modem 4G/5G USB.

- Deteta as interfaces (NetworkManager/nmcli; sem ele, /sys/class/net e ip) e mostra estado, IP, gateway, sinal e métrica.
- A ordem de prioridade (por exemplo cabo > Wi-Fi > 4G/5G) aplica-se com métricas de rota (nmcli device modify, sem derrubar ligações).
- Um monitor testa a internet real em cada interface (ping com -I, vários alvos). Só troca após N falhas seguidas e só volta
  à principal após M sucessos seguidos (histerese). O modem pode ser «só reserva»: sondado raramente, para poupar dados,
  com contador mensal e aviso de limite.
- Cada troca fica no histórico (de, para, motivo, duração do corte) e segue pelos alertas existentes.
- Ações que podem cortar o acesso exigem palavra-passe, ficam na auditoria e têm reversão automática em 60 s se não forem confirmadas.
- A palavra-passe do Wi-Fi vai ao nmcli por stdin: nunca em argumentos, registos nem auditoria."""
import hashlib
import ipaddress
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import accounts, store, system

router = APIRouter(prefix='/api/netfo')   # tudo só para administradores (accounts.ADMIN_ONLY / ADMIN_READ)
KEY, HISTORY_KEY, DATA_KEY = 'netfo:config', 'netfo:history', 'netfo:data'
TARGETS = ('1.1.1.1', '8.8.8.8', '9.9.9.9')
HTTP_CHECK = 'http://connectivitycheck.gstatic.com/generate_204'
KINDS = ('ethernet', 'wifi', 'modem')
KIND_LABEL = {'ethernet': 'Cabo', 'wifi': 'Wi-Fi', 'modem': 'Modem 4G/5G'}
DEFAULTS = {'enabled': False, 'order': list(KINDS), 'modem_backup_only': True, 'limit_mb': 0, 'fails': 3, 'recover': 6, 'interval': 5}
ROLLBACK_SECONDS = 60
HISTORY_MAX = 100
_lock = threading.Lock()
_runtime = {'active': None, 'fails': {}, 'oks': {}, 'down_since': {}, 'last_probe': {}, 'health': {}, 'thread': None}
_pending = {}


def supported():
    return bool(system.LINUX and (shutil.which('nmcli') or Path('/sys/class/net').exists()))


# ---------------------------------------------------------------- execução
def _run(args, timeout=15, stdin=None):
    """Corre um comando e devolve (código, saída). Nunca levanta exceção."""
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout, input=stdin)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, str(exc)


def _out(args, timeout=15):
    code, out = _run(args, timeout)
    return out if code == 0 else ''


# ---------------------------------------------------------------- leitura (funções puras, testadas com saídas simuladas)
def split_terse(line):
    """Divide uma linha do `nmcli -t`: separador «:» com «\\:» e «\\\\» escapados."""
    parts, cur, i = [], '', 0
    while i < len(line):
        c = line[i]
        if c == '\\' and i + 1 < len(line):
            cur += line[i + 1]
            i += 2
            continue
        if c == ':':
            parts.append(cur)
            cur = ''
        else:
            cur += c
        i += 1
    parts.append(cur)
    return parts


def kind_of(name, nm_type='', driver=''):
    n = name.lower()
    if nm_type == 'gsm' or driver in ('rndis_host', 'cdc_ether', 'cdc_ncm', 'qmi_wwan', 'cdc_mbim', 'huawei_cdc_ncm') or re.match(r'^(ww|usb)', n):
        return 'modem'
    if nm_type == 'wifi' or n.startswith(('wl', 'wlan')):
        return 'wifi'
    return 'ethernet'


def parse_devices(text):
    """`nmcli -t -f DEVICE,TYPE,STATE,CONNECTION device` -> lista de dicionários."""
    rows = []
    for line in text.splitlines():
        p = split_terse(line)
        if len(p) < 4 or p[0].startswith('t2_') or p[1] in ('loopback', 'bridge', 'tun', 'wireguard', 'veth', 'dummy', 'bond', 'vlan', 'wifi-p2p') or system.is_virtual_nic(p[0]):
            continue
        rows.append({'name': p[0], 'nm_type': p[1], 'state': p[2], 'connection': p[3]})
    return rows


def parse_wifi_list(text):
    """`nmcli -t -f IN-USE,SSID,SIGNAL,SECURITY,BSSID dev wifi list` -> redes únicas (a melhor por SSID)."""
    best = {}
    for line in text.splitlines():
        p = split_terse(line)
        if len(p) < 4 or not p[1]:
            continue
        net = {'in_use': p[0].strip() == '*', 'ssid': p[1], 'signal': int(p[2] or 0), 'security': p[3] or 'Aberta'}
        old = best.get(net['ssid'])
        if not old or net['in_use'] or (not old['in_use'] and net['signal'] > old['signal']):
            best[net['ssid']] = net
    return sorted(best.values(), key=lambda n: (not n['in_use'], -n['signal']))


def parse_routes(text):
    """`ip route show default` -> {interface: {'gateway', 'metric'}}."""
    routes = {}
    for line in text.splitlines():
        m = re.match(r'default(?: via (\S+))? dev (\S+)(?:.*?metric (\d+))?', line.strip())
        if m:
            routes.setdefault(m.group(2), {'gateway': m.group(1) or '', 'metric': int(m.group(3) or 0)})
    return routes


def parse_addrs(text):
    """`ip -4 -o addr show` -> {interface: 'a.b.c.d/24'}."""
    addrs = {}
    for line in text.splitlines():
        m = re.match(r'\d+:\s+(\S+)\s+inet\s+(\S+)', line.strip())
        if m:
            addrs.setdefault(m.group(1), m.group(2))
    return addrs


def _sys_driver(name):
    try:
        return Path(f'/sys/class/net/{name}/device/driver').resolve().name
    except OSError:
        return ''


def _sys_devices():
    """Sem NetworkManager: interfaces a partir de /sys/class/net."""
    rows = []
    base = Path('/sys/class/net')
    if not base.exists():
        return rows
    for p in sorted(base.iterdir()):
        if p.name == 'lo' or system.is_virtual_nic(p.name):
            continue
        try:
            up = (p / 'operstate').read_text().strip() == 'up'
        except OSError:
            up = False
        rows.append({'name': p.name, 'nm_type': 'wifi' if (p / 'wireless').exists() else 'ethernet', 'state': 'connected' if up else 'disconnected', 'connection': ''})
    return rows


def order_interfaces(items, cfg):
    rank = {k: i for i, k in enumerate(cfg['order'])}
    return sorted(items, key=lambda i: (rank.get(i['kind'], 9), i['name']))


def interfaces(cfg=None):
    cfg = cfg or config()
    if not supported():
        return []
    nm = bool(shutil.which('nmcli'))
    devices = parse_devices(_out(['nmcli', '-t', '-f', 'DEVICE,TYPE,STATE,CONNECTION', 'device'])) if nm else _sys_devices()
    if nm and not devices:
        devices = _sys_devices()
    addrs, routes = parse_addrs(_out(['ip', '-4', '-o', 'addr', 'show'])), parse_routes(_out(['ip', 'route', 'show', 'default']))
    counters = {}
    try:
        import psutil
        counters = psutil.net_io_counters(pernic=True)
    except Exception:
        pass
    signal = {}
    if nm and any(d['nm_type'] == 'wifi' for d in devices):
        for n in parse_wifi_list(_out(['nmcli', '-t', '-f', 'IN-USE,SSID,SIGNAL,SECURITY', 'dev', 'wifi', 'list'])):
            if n['in_use']:
                signal['wifi'] = {'ssid': n['ssid'], 'signal': n['signal']}
    items = []
    for d in devices:
        name = d['name']
        if d['nm_type'] == 'gsm' and name not in addrs:
            continue                      # porta de controlo do modem (cdc-wdm0): a interface com IP é a wwan0
        kind = kind_of(name, d['nm_type'], _sys_driver(name))
        ip, route, c = addrs.get(name, ''), routes.get(name), counters.get(name)
        items.append({'name': name, 'kind': kind, 'label': KIND_LABEL[kind], 'state': d['state'], 'connection': d['connection'], 'ip': ip,
                      'gateway': (route or {}).get('gateway', ''), 'metric': (route or {}).get('metric'), 'has_default': bool(route),
                      'signal': signal.get('wifi', {}).get('signal') if kind == 'wifi' and d['state'].startswith('connected') else None,
                      'ssid': signal.get('wifi', {}).get('ssid') if kind == 'wifi' and d['state'].startswith('connected') else None,
                      'rx': c.bytes_recv if c else 0, 'tx': c.bytes_sent if c else 0})
    return order_interfaces(items, cfg)


def wifi_list():
    if not supported() or not shutil.which('nmcli'):
        return []
    _run(['nmcli', 'dev', 'wifi', 'rescan'], 8)
    return parse_wifi_list(_out(['nmcli', '-t', '-f', 'IN-USE,SSID,SIGNAL,SECURITY', 'dev', 'wifi', 'list']))


def saved_wifi():
    """Redes Wi-Fi guardadas, com a prioridade de ligação automática."""
    if not shutil.which('nmcli'):
        return []
    rows = []
    for line in _out(['nmcli', '-t', '-f', 'NAME,TYPE,AUTOCONNECT-PRIORITY,ACTIVE', 'connection', 'show']).splitlines():
        p = split_terse(line)
        if len(p) >= 4 and p[1] == '802-11-wireless':
            rows.append({'name': p[0], 'priority': int(p[2] or 0), 'active': p[3] == 'yes'})
    return sorted(rows, key=lambda r: -r['priority'])


# ---------------------------------------------------------------- configuração, histórico, dados móveis
def config():
    saved = store.setting(KEY) or {}
    cfg = {**DEFAULTS, **{k: v for k, v in saved.items() if k in DEFAULTS}}
    order = [k for k in cfg['order'] if k in KINDS]
    cfg['order'] = order + [k for k in KINDS if k not in order]
    for k, lo, hi in (('fails', 1, 20), ('recover', 1, 60), ('interval', 3, 120), ('limit_mb', 0, 10_000_000)):
        cfg[k] = max(lo, min(hi, int(cfg[k] or 0)))
    return cfg


def history():
    return store.setting(HISTORY_KEY) or []


def log_switch(src, dst, reason, outage=0, now=None):
    now = now or time.time()
    event = {'ts': int(now), 'from': src, 'to': dst, 'reason': reason, 'outage': int(outage)}
    store.set_setting(HISTORY_KEY, (history() + [event])[-HISTORY_MAX:])
    return event


def month_key(now=None):
    return time.strftime('%Y-%m', time.localtime(now or time.time()))


def data_usage(totals, now=None, state=None):
    """Soma mensal dos bytes do modem. `totals` = {interface: rx+tx}. Trata o reinício dos contadores."""
    d = state if state is not None else (store.setting(DATA_KEY) or {})
    if d.get('month') != month_key(now):
        d = {'month': month_key(now), 'bytes': 0, 'last': d.get('last', {}), 'warned': False}
    last = d.setdefault('last', {})
    for name, total in totals.items():
        delta = total - last[name] if name in last and total >= last[name] else (total if name in last else 0)
        d['bytes'] = d.get('bytes', 0) + delta
        last[name] = total
    return d


# ---------------------------------------------------------------- decisão (pura)
def decide(cfg, rt, ranked, results, now=None):
    """Atualiza contadores com `results` {interface: bool} e devolve (nova_ativa, motivo|None, corte_s).
    `ranked` = nomes por prioridade. Falha só após cfg['fails'] seguidas; regresso só após cfg['recover'] sucessos seguidos."""
    now = now or time.time()
    for name, ok in results.items():
        if ok:
            rt['fails'][name] = 0
            rt['oks'][name] = rt['oks'].get(name, 0) + 1
            rt['down_since'].pop(name, None)
        else:
            rt['oks'][name] = 0
            rt['fails'][name] = rt['fails'].get(name, 0) + 1
            if rt['fails'][name] == 1:
                rt['down_since'][name] = now
    healthy = lambda n: rt['fails'].get(n, 0) < cfg['fails'] and n in rt['oks']
    active = rt.get('active')
    good = [n for n in ranked if healthy(n)]
    if active not in ranked:
        if good:
            return good[0], 'primeira deteção', 0
        return active, None, 0
    if not healthy(active):
        if good:
            return good[0], f'{active} sem internet ({rt["fails"].get(active, 0)} falhas seguidas)', int(now - rt['down_since'].get(active, now))
        return active, None, 0
    best = good[0] if good else active
    if best != active and ranked.index(best) < ranked.index(active) and rt['oks'].get(best, 0) >= cfg['recover']:
        return best, f'{best} recuperou ({rt["oks"][best]} testes seguidos)', 0
    return active, None, 0


def metrics_for(ranked, active):
    """Métricas de rota: a ativa fica com 50; as outras 100, 200, ... pela ordem de prioridade."""
    out = {}
    for i, name in enumerate(ranked):
        out[name] = 50 if name == active else 100 * (i + 1)
    if active not in out and active:
        out[active] = 50
    return out


def apply_metrics(ranked, active):
    for name, metric in metrics_for(ranked, active).items():
        if shutil.which('nmcli'):
            _run(['nmcli', 'device', 'modify', name, 'ipv4.route-metric', str(metric)], 10)
        else:
            gw = (parse_routes(_out(['ip', 'route', 'show', 'default', 'dev', name])).get(name) or {}).get('gateway')
            if gw:
                _run(['ip', 'route', 'replace', 'default', 'via', gw, 'dev', name, 'metric', str(metric)], 10)


# ---------------------------------------------------------------- sondagem
def probe_interface(name, targets=TARGETS):
    """Internet real por esta interface: ping -I a vários alvos; se falhar, um pedido HTTP também por ela."""
    for t in targets:
        if _run(['ping', '-I', name, '-c', '1', '-W', '1', t], 4)[0] == 0:
            return True
    return _run(['curl', '-s', '-o', os.devnull, '--interface', name, '-m', '3', HTTP_CHECK], 5)[0] == 0


def tick(now=None):
    """Um ciclo do monitor: sonda, decide, troca, regista e alerta. Devolve o evento da troca (ou None)."""
    if not supported():
        return None
    cfg = config()
    if not cfg['enabled']:
        return None
    now = now or time.time()
    items = [i for i in interfaces(cfg) if i['state'].startswith('connected') or i['ip']]
    rt = _runtime
    results = {}
    for i in items:
        backup_only = cfg['modem_backup_only'] and i['kind'] == 'modem' and rt.get('active') != i['name']
        if backup_only and now - rt['last_probe'].get(i['name'], 0) < 60:
            continue                     # reserva: sondada só de minuto a minuto, para poupar dados
        rt['last_probe'][i['name']] = now
        results[i['name']] = probe_interface(i['name'])
    rt['health'].update(results)
    # dados móveis
    modem = {i['name']: i['rx'] + i['tx'] for i in items if i['kind'] == 'modem'}
    if modem:
        usage = data_usage(modem, now)
        if cfg['limit_mb'] and usage['bytes'] >= cfg['limit_mb'] * 1048576 and not usage.get('warned'):
            usage['warned'] = True
            _alert('Limite de dados móveis atingido', f'O modem 4G/5G já consumiu {usage["bytes"] // 1048576} MB este mês (limite {cfg["limit_mb"]} MB).')
        store.set_setting(DATA_KEY, usage)
    ranked = [i['name'] for i in items]
    new, reason, outage = decide(cfg, rt, ranked, results, now)
    event = None
    if new and new != rt.get('active'):
        old = rt.get('active')
        rt['active'] = new
        apply_metrics(ranked, new)
        if old:
            event = log_switch(old, new, reason, outage, now)
            store.audit('netfo.switch', f'{old} -> {new} · {reason}', actor='sistema')
            _alert('Ligação à internet trocada', f'{old} → {new}. Motivo: {reason}. Corte: {outage} s.')
    return event


def _alert(subject, body):
    try:
        from . import alerts
        alerts.dispatch(subject, body, level='warning')
    except Exception:
        pass


def _loop():
    while True:
        try:
            tick()
        except Exception:
            pass
        time.sleep(config()['interval'])


def start():
    """Arranca o monitor (uma vez, só em Linux). Fica inativo enquanto a opção estiver desligada."""
    if not supported() or _runtime['thread']:
        return
    _runtime['thread'] = threading.Thread(target=_loop, name='netfailover', daemon=True)
    _runtime['thread'].start()


# ---------------------------------------------------------------- reversão automática
def begin_rollback(revert, description):
    """Guarda como desfazer a alteração e desfaz sozinho em 60 s se o painel não a confirmar."""
    token = hashlib.sha256(os.urandom(16)).hexdigest()[:12]
    with _lock:
        timer = _pending.get('timer')
        if timer:
            timer.cancel()
        t = threading.Timer(ROLLBACK_SECONDS, _rollback, args=(token,))
        t.daemon = True
        _pending.clear()
        _pending.update({'token': token, 'deadline': time.time() + ROLLBACK_SECONDS, 'revert': revert, 'description': description, 'timer': t})
        t.start()
    return token


def _rollback(token):
    with _lock:
        if _pending.get('token') != token:
            return
        revert, description = _pending['revert'], _pending['description']
        _pending.clear()
    try:
        revert()
    finally:
        store.audit('netfo.rollback', description, actor='sistema')
        _alert('Alteração de rede revertida', f'O painel não confirmou em {ROLLBACK_SECONDS} s: «{description}» foi desfeita.')


def confirm_pending():
    with _lock:
        timer = _pending.get('timer')
        if timer:
            timer.cancel()
        had = bool(_pending)
        _pending.clear()
    return had


def pending_info():
    with _lock:
        if not _pending:
            return None
        return {'description': _pending['description'], 'seconds': max(0, int(_pending['deadline'] - time.time()))}


def admin_interface(client_ip, items):
    """Interface por onde o administrador está a aceder (a que tem a sub-rede do seu IP)."""
    try:
        ip = ipaddress.ip_address(client_ip)
    except ValueError:
        return None
    for i in items:
        try:
            if i['ip'] and ip in ipaddress.ip_network(i['ip'], strict=False):
                return i['name']
        except ValueError:
            continue
    return None


# ---------------------------------------------------------------- API
def _admin(request: Request):
    token = hashlib.sha256(request.cookies.get('xdc_session', '').encode()).hexdigest()
    user = accounts.user_for_token_hash(token)
    if not user or (user.get('role') or 'admin') != 'admin':
        raise HTTPException(403, 'A gestão de ligações exige uma conta de administrador.')
    return user


class Auth(BaseModel):
    password: str = Field('', max_length=256)
    otp: str = Field('', max_length=20)
    ack: bool = False        # o administrador aceitou o aviso de que pode perder o acesso


class ConfigIn(Auth):
    enabled: bool = True
    order: list[str] = Field(default_factory=lambda: list(KINDS), max_length=3)
    modem_backup_only: bool = True
    limit_mb: int = Field(0, ge=0, le=10_000_000)
    fails: int = Field(3, ge=1, le=20)
    recover: int = Field(6, ge=1, le=60)
    interval: int = Field(5, ge=3, le=120)


class WifiIn(Auth):
    ssid: str = Field(max_length=64, min_length=1)
    psk: str = Field('', max_length=128)
    hidden: bool = False


class WifiNameIn(Auth):
    name: str = Field(max_length=128, min_length=1)
    priority: int = Field(0, ge=-999, le=999)


def _need_linux():
    if not supported():
        raise HTTPException(409, 'A gestão de ligações só está disponível num servidor Linux.')


def _guard(request, data, affects):
    """Palavra-passe (+2FA) e, se a ação pode cortar o acesso do administrador, aviso prévio (`ack`)."""
    user = _admin(request)
    _need_linux()
    accounts.confirm_identity(user, data.password, data.otp or '')
    if affects and not data.ack:
        return user, {'ok': False, 'needs_ack': True, 'message': f'Estás a aceder ao painel por {affects}. Esta alteração pode cortar a ligação. Se o painel deixar de responder, '
                      f'a alteração é desfeita automaticamente em {ROLLBACK_SECONDS} s.'}
    return user, None


def _client_iface(request, items):
    return admin_interface(request.client.host if request.client else '', items)


@router.get('/state')
def get_state(request: Request):
    _admin(request)
    cfg = config()
    items = interfaces(cfg)
    usage = store.setting(DATA_KEY) or {}
    return {'supported': supported(), 'nmcli': bool(shutil.which('nmcli')), 'config': cfg, 'interfaces': items, 'active': _runtime['active'],
            'health': _runtime['health'], 'you': _client_iface(request, items), 'history': history()[::-1][:30], 'pending': pending_info(),
            'data': {'bytes': usage.get('bytes', 0) if usage.get('month') == month_key() else 0, 'limit_mb': cfg['limit_mb']}, 'saved_wifi': saved_wifi()}


@router.post('/config')
def set_config(data: ConfigIn, request: Request):
    items = interfaces(config())
    you = _client_iface(request, items)
    old = config()
    new_order = [k for k in data.order if k in KINDS]
    first_kind = next((i['kind'] for i in order_interfaces(items, {**old, 'order': new_order + [k for k in KINDS if k not in new_order]}) if i['state'].startswith('connected')), None)
    you_kind = next((i['kind'] for i in items if i['name'] == you), None)
    affects = you if data.enabled and you and first_kind and you_kind != first_kind else ''
    user, warn = _guard(request, data, affects)
    if warn:
        return warn
    cfg = {**DEFAULTS, **data.model_dump(exclude={'password', 'otp', 'ack'})}
    cfg['order'] = new_order + [k for k in KINDS if k not in new_order]
    store.set_setting(KEY, cfg)
    store.audit('netfo.config', f'ordem {">".join(cfg["order"])} · ligado={cfg["enabled"]} · modem só reserva={cfg["modem_backup_only"]}', actor=user['username'])
    if affects:
        begin_rollback(lambda: (store.set_setting(KEY, old), _runtime.update(active=None)), 'mudança da ordem de prioridade das ligações')
    _runtime['active'] = None            # volta a decidir já no próximo ciclo
    return {'ok': True, 'pending': pending_info()}


@router.post('/confirm')
def confirm(request: Request):
    user = _admin(request)
    if confirm_pending():
        store.audit('netfo.confirm', '', actor=user['username'])
    return {'ok': True}


@router.get('/wifi')
def get_wifi(request: Request):
    _admin(request)
    _need_linux()
    return {'networks': wifi_list(), 'saved': saved_wifi()}


@router.post('/wifi/connect')
def wifi_connect(data: WifiIn, request: Request):
    items = interfaces(config())
    you = _client_iface(request, items)
    wifi_if = next((i for i in items if i['kind'] == 'wifi'), None)
    affects = you if you and wifi_if and you == wifi_if['name'] else ''
    user, warn = _guard(request, data, affects)
    if warn:
        return warn
    if not shutil.which('nmcli'):
        raise HTTPException(409, 'Sem o NetworkManager (nmcli) não é possível gerir o Wi-Fi.')
    previous = next((s['name'] for s in saved_wifi() if s['active']), '')
    args = ['nmcli', '--ask', 'device', 'wifi', 'connect', data.ssid] + (['hidden', 'yes'] if data.hidden else [])
    code, out = _run(args, 45, stdin=(data.psk + '\n') if data.psk else '\n')
    store.audit('netfo.wifi.connect', f'{data.ssid} · {"ok" if code == 0 else "falhou"}', actor=user['username'])
    if code:
        raise HTTPException(400, 'Não foi possível ligar. Confirma a palavra-passe e o sinal da rede.')
    if affects and previous:
        begin_rollback(lambda: _run(['nmcli', 'connection', 'up', previous], 30), f'ligação ao Wi-Fi «{data.ssid}»')
    _runtime['active'] = None
    return {'ok': True, 'pending': pending_info()}


@router.post('/wifi/forget')
def wifi_forget(data: WifiNameIn, request: Request):
    user, _ = _guard(request, data, '')
    names = {s['name'] for s in saved_wifi()}
    if data.name not in names:
        raise HTTPException(404, 'Rede não encontrada.')
    _run(['nmcli', 'connection', 'delete', data.name], 20)
    store.audit('netfo.wifi.forget', data.name, actor=user['username'])
    return {'ok': True}


@router.post('/wifi/priority')
def wifi_priority(data: WifiNameIn, request: Request):
    user, _ = _guard(request, data, '')
    if data.name not in {s['name'] for s in saved_wifi()}:
        raise HTTPException(404, 'Rede não encontrada.')
    _run(['nmcli', 'connection', 'modify', data.name, 'connection.autoconnect-priority', str(data.priority)], 20)
    store.audit('netfo.wifi.priority', f'{data.name} = {data.priority}', actor=user['username'])
    return {'ok': True}
