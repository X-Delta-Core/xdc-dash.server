# XDC Control - (c) 2026 X Delta Core - XDC-SIG:ec35df6609811107 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Adaptação ao servidor: o que este computador tem, o que falta e o que fazer em cada caso.

`report(facts)` só decide (e por isso testa-se sem Linux); `collect()` lê o sistema. Cada linha tem um tom
(ok, info, warn, bad), uma explicação em texto simples e, quando há uma página que resolve, a ligação para lá."""
import platform
import shutil
from pathlib import Path

from . import system

UNIT = Path('/etc/systemd/system/xdc-screen.service')
APPLE_MODELS = {'Macmini8,1': 'Mac mini (2018)', 'Macmini7,1': 'Mac mini (2014)', 'Macmini9,1': 'Mac mini (M1)'}


def row(rid, tone, title, detail, link=None, action=None, command=None):
    return {'id': rid, 'tone': tone, 'title': title, 'detail': detail, 'link': link, 'action': action, 'command': command}


def apple(facts):
    if not str(facts.get('vendor') or '').startswith('Apple'):
        return []
    product = str(facts.get('product') or '')
    name = APPLE_MODELS.get(product, product or 'Mac')
    if str(facts.get('arch') or '') not in ('x86_64', 'AMD64'):
        return [row('apple', 'info', name, 'Mac com processador Apple: o painel funciona num Linux para ARM, mas nem todas as imagens Docker têm versão ARM.')]
    t2 = 't2' in str(facts.get('kernel') or '').lower()
    rows = [row('apple', 'ok' if t2 else 'info', name, 'Kernel do projeto t2linux detetado: o hardware da Apple tem o melhor suporte disponível.' if t2 else
                'Os Mac Intel de 2018 em diante têm o chip T2. Com um kernel normal, o Wi-Fi, o Bluetooth, o som e o controlo das ventoinhas podem não funcionar; o projeto t2linux acrescenta esse suporte. Liga o servidor por cabo de rede.',
                command=None if t2 else 'https://t2linux.org'),
            row('apple-boot', 'info', 'Arranque depois de falhas de energia', 'Confirma no próprio Mac que volta a ligar sozinho depois de um corte de energia (desliga a ficha e volta a ligar). Uma UPS evita que o servidor seja desligado a meio de uma escrita.')]
    if not facts.get('fans'):
        rows.append(row('apple-fans', 'warn', 'Ventoinhas sem leitura', 'O sistema não mostra as ventoinhas deste Mac. Vigia a temperatura do processador, sobretudo com cargas longas.', link='#server/temperatura', action='Ver temperatura'))
    return rows


def report(facts):
    if not facts.get('linux'):
        return [row('platform', 'info', 'Ambiente de desenvolvimento', 'Neste sistema o painel só mostra dados. A gestão completa do servidor funciona em Linux.')]
    rows = []
    manager = facts.get('package_manager')
    rows.append(row('distro', 'ok' if manager else 'warn', facts.get('os') or 'Linux', f'Instalação de programas pelo painel através de {manager}.' if manager else
                    'Gestor de pacotes não reconhecido: instala os programas manualmente.'))
    if not facts.get('systemd'):
        rows.append(row('systemd', 'bad', 'Sem systemd', 'A gestão de serviços, as tarefas de arranque e o ecrã do monitor precisam do systemd.'))
    virtual = facts.get('virtualization')
    if virtual:
        rows.append(row('virtual', 'info', f'Máquina virtual ({virtual})', 'Sensores, ventoinhas e discos físicos são geridos pelo anfitrião.'))
    rows += apple(facts)
    if facts.get('docker'):
        rows.append(row('docker', 'ok', 'Docker disponível', 'Containers, aplicações e bases de dados em Docker são detetados automaticamente.', link='#containers', action='Ver containers'))
    else:
        rows.append(row('docker', 'info', 'Sem Docker', 'Instala o Docker para gerir containers e publicar aplicações a partir do GitHub.', link='#services/catalogo', action='Instalar'))
    proxies = facts.get('proxies') or []
    rows.append(row('proxy', 'ok' if proxies else 'info', 'Proxy e domínios', f'Detetado: {", ".join(proxies)}.' if proxies else
                    'Nenhum proxy encontrado. O Nginx instala-se no catálogo; um Nginx Proxy Manager, Apache, Caddy ou túnel Cloudflare já instalado é reconhecido sozinho.', link='#domains', action='Abrir domínios'))
    engine = facts.get('firewall')
    if not engine:
        rows.append(row('firewall', 'warn', 'Sem firewall gerida', 'Instala o UFW (ou usa o firewalld) para controlar quem chega a cada porta.', link='#network/fw', action='Configurar'))
    elif not facts.get('firewall_active'):
        rows.append(row('firewall', 'warn', 'Firewall desligada', f'O {engine} está instalado mas não está a filtrar ligações.', link='#network/fw', action='Configurar'))
    else:
        rows.append(row('firewall', 'ok', 'Firewall ativa', f'O {engine} está a filtrar as ligações.', link='#network/fw', action='Ver regras'))
    missing = [t for t in ('restic', 'rclone') if not facts.get(t)]
    rows.append(row('backup-tools', 'warn' if missing else 'ok', 'Motor das cópias de segurança', f'Falta instalar: {", ".join(missing)}.' if missing else 'restic e rclone prontos.', link='#settings/backups', action='Abrir cópias'))
    if facts.get('sensors'):
        rows.append(row('sensors', 'ok', 'Sensores de temperatura', f'{facts["sensors"]} sensor(es) a ser lidos.', link='#server/temperatura', action='Ver temperatura'))
    elif not virtual:
        rows.append(row('sensors', 'warn', 'Sem sensores de temperatura', 'Instala o lm-sensors e confirma que o kernel reconhece este hardware.', command='sudo sensors-detect'))
    width = facts.get('monitor') or 0
    if facts.get('screen'):
        rows.append(row('screen', 'ok', 'Ecrã de estado no monitor', f'Ativo, com um monitor ligado ({width} píxeis de largura).' if width else 'Ativo. Quando ligares um monitor, o ecrã de estado aparece em ecrã inteiro.'))
    elif facts.get('systemd'):
        rows.append(row('screen', 'warn' if width else 'info', 'Ecrã de estado no monitor desligado', 'Ativa-o para ver o estado do servidor em ecrã inteiro num monitor ligado.', command='sudo xdc-screen enable'))
    if facts.get('systemd'):
        if facts.get('sleep_masked'):
            rows.append(row('sleep', 'ok', 'O servidor não suspende', 'A suspensão e a hibernação estão bloqueadas.'))
        else:
            rows.append(row('sleep', 'warn', 'O sistema pode suspender', 'Um computador de secretária ou portátil pode adormecer sozinho e o servidor deixa de responder.', link='#server/ajustes', action='Bloquear suspensão'))
    if facts.get('battery'):
        rows.append(row('battery', 'info', 'Portátil usado como servidor', 'A bateria serve de UPS. Mantém-no ligado à corrente e bem ventilado.'))
    return rows


def collect(hardware=None, temperatures=None):
    from . import discovery, features, screen
    capabilities, extra = system.capabilities(), system.host_extra()
    info = (hardware or {}).get('system') or {}
    virtual = extra.get('virtualization')
    facts = {'linux': system.LINUX, 'os': ((hardware or {}).get('os') or {}).get('name'), 'arch': platform.machine(), 'kernel': platform.release(),
             'vendor': info.get('vendor') or extra.get('vendor'), 'product': info.get('product') or extra.get('product'),
             'virtualization': virtual if virtual and not virtual.startswith('Físico') else None,
             'package_manager': capabilities['package_manager'], 'systemd': capabilities['systemd'], 'docker': capabilities['docker']}
    if not system.LINUX:
        return facts

    def attempt(key, read):
        try:
            facts[key] = read()
        except Exception:   # uma verificação que falha não esconde as outras
            facts[key] = None

    attempt('proxies', lambda: list(dict.fromkeys(p['label'] for p in discovery.snapshot()['proxies'] if p.get('running'))))
    try:
        fw = features.firewall_view()
        facts.update(firewall=fw['engine'], firewall_active=fw['active'])
    except Exception:
        facts.update(firewall=None, firewall_active=False)
    facts.update(restic=bool(shutil.which('restic')), rclone=bool(shutil.which('rclone')))
    readings = temperatures or {}
    facts.update(sensors=len(readings.get('sensors') or []), fans=len(readings.get('fans') or []), battery=bool(readings.get('battery')))
    attempt('monitor', screen.monitor_width)
    facts['screen'] = UNIT.exists()
    attempt('sleep_masked', sleep_masked)
    return facts


SLEEP_TARGETS = ('sleep.target', 'suspend.target', 'hibernate.target', 'hybrid-sleep.target')


def sleep_masked():
    states = system.run(['systemctl', 'is-enabled', *SLEEP_TARGETS], check=False, timeout=8).split()
    return len(states) == len(SLEEP_TARGETS) and all(s.startswith('masked') for s in states)
