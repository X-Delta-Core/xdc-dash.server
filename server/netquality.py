# XDC Control - (c) 2026 X Delta Core - XDC-SIG:43ae7ffc5ed800ac - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Qualidade real da ligação à internet do servidor.

Mede o que importa a quem aloja sites: a velocidade de transferência (descarga e, sobretudo, envio, que é o que os visitantes
recebem), a latência, a variação (jitter) e a perda de pacotes até à internet, e a ligação física (cabo ou Wi-Fi, com sinal).
Com isso diz que qualidade tem a ligação e quantos visitantes por minuto o servidor consegue servir. As latências medem-se
de minuto a minuto (oito ligações TCP, quase sem tráfego); a velocidade mede-se de 6 em 6 horas (cerca de 40 MB) ou quando
se pede. Os resultados ficam na base de dados do painel: o ecrã do monitor lê-os de lá."""
import os
import shutil
import socket
import statistics
import subprocess
import threading
import time
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import store

router = APIRouter(prefix='/api/netquality')   # escritas só para administradores (accounts.ADMIN_ONLY)
KEY = 'netq:state'
PROBES = (('1.1.1.1', 443), ('8.8.8.8', 443), ('9.9.9.9', 443))
DOWNLOAD = 'https://speed.cloudflare.com/__down?bytes={}'
UPLOAD = 'https://speed.cloudflare.com/__up'
LATENCY_POINTS = 90          # minutos de histórico guardados
SPEED_POINTS = 30
PAGE_KB = 1024               # peso médio de uma página, para estimar a capacidade (1 MB)
USABLE = 0.8                 # a ligação nunca se aproveita a 100%
_lock = threading.Lock()
_test = {'running': False, 'since': 0.0, 'error': None}


def disabled():
    return os.environ.get('XDC_NO_PUBLIC_LOOKUP') == '1'      # a mesma opção que impede as perguntas à internet


# ---------------------------------------------------------------- estado guardado
def state():
    return store.setting(KEY) or {}


def save(**changes):
    with _lock:
        current = state()
        current.update(changes)
        store.set_setting(KEY, current)
        return current


# ---------------------------------------------------------------- latência
def tcp_ping(host, port, timeout=2.5):
    started = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return (time.perf_counter() - started) * 1000
    except OSError:
        return None


def probe(rounds=8, pause=0.12):
    """Liga-se a servidores públicos (Cloudflare, Google, Quad9) e mede o tempo de cada ligação."""
    times = []
    for i in range(rounds):
        host, port = PROBES[i % len(PROBES)]
        times.append(tcp_ping(host, port))
        time.sleep(pause)
    ok = [t for t in times if t is not None]
    jitter = statistics.mean(abs(a - b) for a, b in zip(ok, ok[1:])) if len(ok) > 1 else 0.0
    return {'sent': len(times), 'ok': len(ok), 'loss': round(100 * (len(times) - len(ok)) / len(times), 1) if times else 100.0,
            'avg': round(statistics.mean(ok), 1) if ok else None, 'min': round(min(ok), 1) if ok else None, 'max': round(max(ok), 1) if ok else None,
            'jitter': round(jitter, 1)}


def record_latency():
    found = probe()
    history = (state().get('lat') or [])[-(LATENCY_POINTS - 1):]
    history.append({'t': int(time.time()), 'ms': found['avg'], 'loss': found['loss']})
    return save(latency={**found, 'at': int(time.time())}, lat=history)


# ---------------------------------------------------------------- velocidade
def measure_download(streams=4, per_stream=8_000_000, cap=12.0):
    """Descarrega em paralelo (uma só ligação TCP não enche uma linha rápida) e conta os bytes desde o primeiro byte."""
    total, first, last, errors = [0], [None], [0.0], []
    lock = threading.Lock()
    deadline = time.perf_counter() + cap

    def worker():
        try:
            with httpx.Client(timeout=15, follow_redirects=True) as client, client.stream('GET', DOWNLOAD.format(per_stream)) as response:
                response.raise_for_status()
                for chunk in response.iter_bytes(65536):
                    now = time.perf_counter()
                    with lock:
                        if first[0] is None:
                            first[0] = now
                        total[0] += len(chunk)
                        last[0] = now
                    if now > deadline:
                        break
        except Exception as exc:
            errors.append(exc.__class__.__name__)
    threads = [threading.Thread(target=worker, daemon=True) for _ in range(streams)]
    began = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join(cap + 5)
    if not total[0] or first[0] is None or last[0] <= first[0]:
        raise RuntimeError('Sem resposta do servidor de testes' + (f' ({errors[0]})' if errors else ''))
    return {'mbps': total[0] * 8 / (last[0] - first[0]) / 1e6, 'ttfb': (first[0] - began) * 1000}


def measure_upload(streams=2, per_stream=5_000_000, cap=12.0):
    done, errors = [], []
    payload = bytes(per_stream)
    deadline = time.perf_counter() + cap

    def worker():
        try:
            with httpx.Client(timeout=cap + 5) as client:
                client.get('https://speed.cloudflare.com/__down?bytes=0')      # abre a ligação (TCP e TLS) antes de medir
                started = time.perf_counter()
                response = client.post(UPLOAD, content=payload)
                response.raise_for_status()
                done.append((per_stream, time.perf_counter() - started))
        except Exception as exc:
            errors.append(exc.__class__.__name__)
    threads = [threading.Thread(target=worker, daemon=True) for _ in range(streams)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(max(1.0, deadline - time.perf_counter()) + 5)
    if not done:
        raise RuntimeError('O envio de teste falhou' + (f' ({errors[0]})' if errors else ''))
    seconds = max(d[1] for d in done)
    return {'mbps': sum(d[0] for d in done) * 8 / seconds / 1e6}


def run_speed_test():
    """Mede descarga e envio e guarda o resultado. Só um teste de cada vez."""
    with _lock:
        if _test['running']:
            return None
        _test.update(running=True, since=time.time(), error=None)
    try:
        down = measure_download()
        up = measure_upload()
        result = {'down': round(down['mbps'], 1), 'up': round(up['mbps'], 1), 'ttfb': round(down['ttfb']), 'at': int(time.time()), 'server': 'Cloudflare'}
        history = (state().get('speeds') or [])[-(SPEED_POINTS - 1):]
        history.append({'t': result['at'], 'down': result['down'], 'up': result['up']})
        return save(speed=result, speeds=history)
    except Exception as exc:
        _test['error'] = str(exc)[:200]
        return None
    finally:
        _test['running'] = False


def start_speed_test():
    if _test['running']:
        return False
    threading.Thread(target=run_speed_test, daemon=True, name='xdc-speedtest').start()
    return True


def settings():
    s = state().get('auto') or {}
    return {'enabled': s.get('enabled', True), 'hours': min(48, max(1, int(s.get('hours', 6) or 6)))}


def tick():
    """De minuto a minuto: mede a latência e, se já passou o intervalo, a velocidade."""
    if disabled():
        return
    record_latency()
    cfg = settings()
    last = (state().get('speed') or {}).get('at', 0)
    if cfg['enabled'] and time.time() - last > cfg['hours'] * 3600 and not _test['running']:
        start_speed_test()


# ---------------------------------------------------------------- ligação física
def default_interface():
    try:
        best = None
        for line in Path('/proc/net/route').read_text().splitlines()[1:]:
            fields = line.split()
            if len(fields) > 6 and fields[1] == '00000000' and (best is None or int(fields[6]) < best[1]):
                best = (fields[0], int(fields[6]))
        return best[0] if best else None
    except (OSError, ValueError):
        return None


def wifi_info(iface):
    """Sinal e velocidade da ligação Wi-Fi (iw, ou /proc/net/wireless se não houver)."""
    out = {}
    if shutil.which('iw'):
        try:
            raw = subprocess.run(['iw', 'dev', iface, 'link'], capture_output=True, text=True, timeout=4).stdout
        except (OSError, subprocess.SubprocessError):
            raw = ''
        for line in raw.splitlines():
            line = line.strip()
            key, _, value = line.partition(':')
            if key == 'signal':
                out['signal'] = int(float(value.split()[0]))
            elif key == 'tx bitrate':
                out['tx_rate'] = float(value.split()[0])
            elif key == 'rx bitrate':
                out['rx_rate'] = float(value.split()[0])
    if 'signal' not in out:
        try:
            for line in Path('/proc/net/wireless').read_text().splitlines()[2:]:
                if line.split(':')[0].strip() == iface:
                    out['signal'] = int(float(line.split()[3].rstrip('.')))
        except (OSError, ValueError, IndexError):
            pass
    return out


def link_info():
    iface = default_interface()
    if not iface:
        return {'iface': None}
    out = {'iface': iface, 'kind': 'wifi' if os.path.isdir(f'/sys/class/net/{iface}/wireless') else 'ethernet', 'speed': None}
    try:
        import psutil
        stats = psutil.net_if_stats().get(iface)
        if stats and stats.speed and stats.speed > 0:
            out['speed'] = stats.speed
    except Exception:
        pass
    if out['kind'] == 'wifi':
        wifi = wifi_info(iface)
        out.update(wifi)
        out['speed'] = out['speed'] or wifi.get('tx_rate')
        signal = wifi.get('signal')
        out['quality'] = None if signal is None else 'excellent' if signal >= -55 else 'good' if signal >= -67 else 'fair' if signal >= -75 else 'poor'
    return out


# ---------------------------------------------------------------- nota e capacidade
def grade(latency, speed, link=None):
    """Nota de 0 a 100 e o que a baixa. Pesa a latência, a variação, a perda e a velocidade de envio (o que os visitantes recebem)."""
    if not latency or latency.get('ok') == 0:
        return {'level': 'offline', 'score': 0, 'reasons': ['Sem ligação à internet.']}
    score, why = 100, []
    avg, jitter, loss = latency.get('avg') or 0, latency.get('jitter') or 0, latency.get('loss') or 0
    if avg > 150:
        score -= 35; why.append(f'Latência alta ({avg:.0f} ms).')
    elif avg > 80:
        score -= 20; why.append(f'Latência elevada ({avg:.0f} ms).')
    elif avg > 40:
        score -= 8
    if jitter > 30:
        score -= 20; why.append(f'Ligação instável (variação de {jitter:.0f} ms).')
    elif jitter > 10:
        score -= 8
    if loss > 5:
        score -= 40; why.append(f'Perde {loss:.0f}% dos pacotes.')
    elif loss > 1:
        score -= 15; why.append(f'Perde {loss:.0f}% dos pacotes.')
    elif loss > 0:
        score -= 5
    if speed:
        up, down = speed.get('up') or 0, speed.get('down') or 0
        if up < 5:
            score -= 30; why.append(f'Envio muito lento ({up:.1f} Mb/s): os visitantes recebem os sites devagar.')
        elif up < 20:
            score -= 15; why.append(f'Envio modesto ({up:.0f} Mb/s).')
        elif up < 50:
            score -= 5
        if down < 10:
            score -= 20; why.append(f'Descarga lenta ({down:.1f} Mb/s).')
        elif down < 50:
            score -= 8
    if link and link.get('kind') == 'wifi' and link.get('quality') in ('fair', 'poor'):
        score -= 10; why.append('Sinal Wi-Fi fraco: um servidor deve ir por cabo.')
    score = max(0, score)
    return {'level': 'excellent' if score >= 85 else 'good' if score >= 70 else 'fair' if score >= 50 else 'poor', 'score': score, 'reasons': why}


def capacity(speed, page_kb=PAGE_KB):
    """Quantos visitantes por minuto a linha de envio consegue servir, se cada um descarregar uma página de `page_kb` KB."""
    up = (speed or {}).get('up')
    if not up:
        return None
    per_second = up * 1e6 / 8 * USABLE / (page_kb * 1024)
    return {'page_kb': page_kb, 'pages_per_s': round(per_second, 1), 'visitors_per_min': int(per_second * 60), 'up': up}


def sites_overview(limit=8):
    """Tempo de resposta dos sites que o painel já vigia (uptime), do mais lento para o mais rápido."""
    try:
        from . import ops
        state_now = ops._state()
        rows = []
        for monitor in ops.monitors():
            if monitor['enabled']:
                s = state_now.get(monitor['id'], {})
                rows.append({'name': monitor['name'], 'up': s.get('up'), 'latency': s.get('latency')})
        rows.sort(key=lambda r: -(r['latency'] or 0))
        return rows[:limit]
    except Exception:
        return []


def summary(with_link=True):
    s = state()
    latency, speed = s.get('latency'), s.get('speed')
    link = link_info() if with_link else None
    return {'latency': latency, 'lat_history': [h['ms'] for h in (s.get('lat') or []) if h.get('ms') is not None][-60:],
            'speed': speed, 'speed_history': s.get('speeds') or [], 'link': link, 'grade': grade(latency, speed, link), 'capacity': capacity(speed),
            'running': _test['running'], 'error': _test['error'], 'auto': settings(), 'disabled': disabled(), 'now': int(time.time())}


# ---------------------------------------------------------------- API
@router.get('')
def netquality_get():
    return {**summary(), 'sites': sites_overview()}


@router.post('/test')
def netquality_test():
    if disabled():
        raise HTTPException(409, 'As medições à internet estão desligadas (XDC_NO_PUBLIC_LOOKUP=1).')
    if not start_speed_test():
        raise HTTPException(409, 'Já há um teste em curso.')
    return {'running': True}


class AutoIn(BaseModel):
    enabled: bool = True
    hours: int = Field(default=6, ge=1, le=48)


@router.post('/auto')
def netquality_auto(data: AutoIn):
    save(auto={'enabled': data.enabled, 'hours': data.hours})
    store.audit('netquality.auto', f"{'ligado' if data.enabled else 'desligado'} · {data.hours} h")
    return settings()
