# XDC Keel - (c) 2026 X Delta Core - XDC-SIG:d8be6286e2feb8ec - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server
"""Que tipo de máquina é este servidor (Mac mini, portátil, VPS, nuvem…), para o Vigil mostrar a fotografia certa.

Só lê o que o sistema já expõe (DMI, device tree, systemd-detect-virt, hostnamectl); nada sai da máquina.
O administrador pode corrigir em Definições → Aplicação Vigil quando a deteção não acerta."""
import platform
import re
import shutil
import time
from pathlib import Path

from . import store, system

KINDS = ('mac-mini', 'mac-studio', 'mac-pro', 'imac', 'macbook', 'laptop', 'desktop', 'mini-pc', 'raspberry-pi', 'nas',
         'vps', 'cloud', 'container', 'phone', 'unknown')
LABELS = {'mac-mini': 'Mac mini', 'mac-studio': 'Mac Studio', 'mac-pro': 'Mac Pro', 'imac': 'iMac', 'macbook': 'MacBook',
          'laptop': 'Portátil', 'desktop': 'Computador de secretária', 'mini-pc': 'Mini PC', 'raspberry-pi': 'Raspberry Pi',
          'nas': 'NAS', 'vps': 'VPS', 'cloud': 'Nuvem', 'container': 'Contentor', 'phone': 'Telemóvel', 'unknown': 'Servidor'}

CONTAINERS = {'docker', 'lxc', 'lxc-libvirt', 'podman', 'openvz', 'systemd-nspawn', 'rkt', 'wsl', 'proot', 'pouch'}
# Fornecedores reconhecidos pelo fabricante/produto DMI ou pela BIOS. Os grandes («cloud») contam como nuvem; os outros como VPS.
PROVIDERS = (
    ('aws', r'amazon ec2|amazon\.com|^ec2'), ('google', r'google compute engine|^google'), ('azure', r'microsoft corporation.*virtual|azure'),
    ('oracle', r'oraclecloud|oracle cloud'), ('hetzner', r'hetzner'), ('digitalocean', r'digitalocean'), ('linode', r'linode|akamai'),
    ('vultr', r'vultr'), ('ovh', r'\bovh'), ('scaleway', r'scaleway'), ('contabo', r'contabo'), ('hostinger', r'hostinger'),
    ('ionos', r'ionos|1&1'), ('upcloud', r'upcloud'), ('alibaba', r'alibaba'), ('tencent', r'tencent'),
)
HYPERSCALERS = {'aws', 'google', 'azure', 'oracle', 'alibaba', 'tencent'}
LAPTOP_CHASSIS = {8, 9, 10, 14, 31, 32}
DESKTOP_CHASSIS = {3, 4, 5, 6, 7, 13, 15, 16, 24}
MINI_CHASSIS = {35, 36}
MINI_PC = r'\bnuc\d*|beelink|minisforum|gmktec|zotac zbox|chuwi larkbox|asus pn\d|\bmele\b|trigkey|acemagic|geekom'
NAS = r'synology|qnap|truenas|asustor|terramaster|ugreen nas'


def provider_of(*texts):
    joined = ' '.join(t for t in texts if t).lower()
    return next((name for name, pattern in PROVIDERS if re.search(pattern, joined)), None)


def mac_kind(product):
    """Identificadores da Apple: Macmini8,1 · iMac19,1 · MacBookPro15,2 · MacPro7,1 · Mac13,1 (Mac Studio) · «Apple Mac mini (M1, 2020)»."""
    p = (product or '').lower().replace(' ', '')
    if p.startswith('macmini') or 'macmini' in p:
        return 'mac-mini'
    if p.startswith('imac') or 'imac' in p:
        return 'imac'
    if 'macbook' in p:
        return 'macbook'
    if p.startswith('macpro') or 'macpro' in p:
        return 'mac-pro'
    if 'macstudio' in p or p in ('mac13,1', 'mac13,2', 'mac14,13', 'mac14,14', 'mac15,14', 'mac16,9'):
        return 'mac-studio'
    return None


def classify(vendor=None, product=None, chassis_type=None, chassis_label=None, virt=None, devtree=None, bios_vendor=None, system_name=None):
    """Função pura (testada): devolve {kind, vendor, model, provider}."""
    vendor, product, devtree = (vendor or '').strip() or None, (product or '').strip() or None, (devtree or '').strip() or None
    virt = (virt or '').strip().lower()
    label = (chassis_label or '').strip().lower()
    model = devtree or product
    out = {'kind': 'unknown', 'vendor': vendor, 'model': model, 'provider': None}
    if virt in CONTAINERS:
        out.update(kind='container', provider=provider_of(vendor, product, bios_vendor))
        return out
    if label in ('handset', 'phone'):
        out['kind'] = 'phone'
        return out
    if devtree and 'raspberry pi' in devtree.lower():
        out.update(kind='raspberry-pi', vendor=vendor or 'Raspberry Pi')
        return out
    apple = (vendor or '').lower().startswith('apple') or (devtree or '').lower().startswith('apple') or system_name == 'Darwin'
    if apple and (kind := mac_kind(devtree or product)):
        out.update(kind=kind, vendor='Apple')
        return out
    if virt and virt != 'none' or label == 'vm':
        provider = provider_of(vendor, product, bios_vendor)
        out.update(kind='cloud' if provider in HYPERSCALERS else 'vps', provider=provider)
        return out
    text = ' '.join(t for t in (vendor, product) if t).lower()
    if re.search(NAS, text):
        out['kind'] = 'nas'
    elif re.search(MINI_PC, text) or chassis_type in MINI_CHASSIS:
        out['kind'] = 'mini-pc'
    elif chassis_type in LAPTOP_CHASSIS or label in ('laptop', 'convertible', 'tablet'):
        out['kind'] = 'macbook' if apple else 'laptop'
    elif chassis_type in DESKTOP_CHASSIS or label == 'desktop':
        out['kind'] = 'desktop'
    elif apple:
        out['kind'] = 'mac-mini' if 'mini' in text else 'desktop'
    return out


_cache = {'at': 0.0, 'value': None}


def detect():
    """Lê a máquina (uma vez por hora). Fora do Linux só se sabe se é um Mac."""
    if _cache['value'] and time.time() - _cache['at'] < 3600:
        return _cache['value']
    read = lambda f: system._read(f'/sys/class/dmi/id/{f}') or None
    chassis_type, label, virt, devtree, product = None, None, None, None, None
    vendor = bios = None
    if system.LINUX:
        vendor, product, bios = read('sys_vendor'), read('product_name'), read('bios_vendor')
        try:
            chassis_type = int(read('chassis_type') or 0) or None
        except ValueError:
            chassis_type = None
        try:
            devtree = Path('/proc/device-tree/model').read_bytes().rstrip(b'\x00').decode(errors='replace') or None
        except OSError:
            devtree = None
        if shutil.which('systemd-detect-virt'):
            virt = system.run(['systemd-detect-virt'], check=False, timeout=5).strip()
        if shutil.which('hostnamectl'):
            label = _chassis_from_hostnamectl()
    elif platform.system() == 'Darwin':
        vendor = 'Apple'
        product = system.run(['sysctl', '-n', 'hw.model'], check=False, timeout=5).strip() or None
    value = classify(vendor, product, chassis_type, label, virt, devtree, bios, platform.system())
    _cache.update(at=time.time(), value=value)
    return value


def _chassis_from_hostnamectl():
    """«Chassis: vm 🖴» → «vm» (o hostnamectl junta um símbolo ao tipo)."""
    for line in system.run(['hostnamectl'], check=False, timeout=5).splitlines():
        key, _, value = line.strip().partition(':')
        if key.lower() == 'chassis':
            words = re.sub(r'[^\w-]', ' ', value).split()
            return words[0].lower() if words else None
    return None


def chosen_kind():
    kind = (store.setting('vigil:hardware', {}) or {}).get('kind')
    return kind if kind in KINDS else None


def hardware():
    """O que o Vigil recebe (`server.hardware`): a deteção, com a escolha do administrador por cima."""
    found = dict(detect())
    if chosen := chosen_kind():
        found['kind'] = chosen
    return found
