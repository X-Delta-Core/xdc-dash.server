# XDC Keel - (c) 2026 X Delta Core - XDC-SIG:f35cad09a09db44f - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server
"""Sites desligados: um projeto publicado pode ser desligado sem o apagar.

Enquanto está desligado, o Nginx responde a todos os endereços do domínio com 503 e uma página própria (efeitos 3D, a marca
do painel: logótipo secundário, ou o principal, ou a marca pronta escolhida) e os processos do projeto (Node, .NET, Python,
Docker) param para não gastar memória. Ao ligar, os processos arrancam primeiro e só depois o Nginx volta a encaminhar.

O Nginx recebe uma linha `include /etc/nginx/xdc-offline/<id>.conf;` no início de cada bloco `server` do virtual host
(também nos ficheiros com TLS do Certbot): o ficheiro incluído devolve 503 a tudo menos a `/.well-known/` (renovação de
certificados) e serve a página com `X-XDC-Offline: 1`, que a monitorização de uptime reconhece como «desligado de propósito».

Em tempo real: ao lado de cada página fica `__xdc_brand.json` (nome, cores, logótipo e uma versão). A página aberta no
navegador lê-o de 15 em 15 segundos e, quando a marca muda no painel (logótipo, cor, marca pronta), troca tudo no sítio,
sem recarregar. Os ficheiros são escritos de forma atómica (ficheiro temporário + rename): quem pede a página enquanto o
painel a reescreve recebe a versão anterior inteira, nunca meia página (que ficava preta, só com «Em breve»)."""
import base64
import hashlib
import html
import json
import os
import re
import shutil
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import store, system

router = APIRouter(prefix='/api')
WEB = Path(__file__).resolve().parents[1] / 'web'
TEMPLATE = WEB / 'offline' / 'offline.html'
SIGNATURE_JS = WEB / 'brand' / 'xdc-signature.js'
BRAND_DIR = WEB / 'brand'
PAGES = Path('/var/lib/xdc-offline')         # fora de /srv: legível pelo Nginx (www-data) e sem nada do projeto
SNIPPETS = Path('/etc/nginx/xdc-offline')
PAGE = '__xdc_offline.html'
BRAND_JSON = '__xdc_brand.json'
MIME = {'.png': 'image/png', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}
INCLUDE = re.compile(r'^[ \t]*include /etc/nginx/xdc-offline/[a-z0-9-]+\.conf;[^\n]*\n', re.M)
SERVER = re.compile(r'^([ \t]*server\s*\{[ \t]*\n)', re.M)
DEFAULT_ACCENT = ('#6c47ff', '#b14fe0')
# Três maneiras de tirar um site do ar, à escolha em Sites e aplicações:
#   offline - página «Offline» com a mensagem do utilizador (HTTP 503);
#   soon    - página «Em preparação · Projeto em desenvolvimento» (HTTP 503), a mesma dos domínios sem projeto;
#   off     - desligado por completo: o domínio não responde nada (o Nginx fecha a ligação, 444), sem página nenhuma.
MODES = ('offline', 'soon', 'off')
PREVIEW_CSP = ("default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; "
               "form-action 'none'; frame-ancestors 'self'")


def _core():
    from . import app
    return app


# ---------------------------------------------------------------- a página
def _data_uri(path):
    try:
        if path and Path(path).is_file():
            return f"data:{MIME.get(Path(path).suffix.lower(), 'application/octet-stream')};base64,{base64.b64encode(Path(path).read_bytes()).decode()}"
    except OSError:
        pass
    return None


def brand():
    """A marca que a página mostra: nome, logótipo, símbolo do centro e cores. O logótipo secundário ganha ao principal."""
    from . import panel
    b = panel.branding()
    preset = panel.PRESETS.get(b.get('preset') or '') or {}
    second, first = _data_uri(panel._logo_path('logo2')), _data_uri(panel._logo_path('logo'))
    dark_wordmark = preset.get('wordmark', {}).get('dark')
    wordmark = _data_uri(BRAND_DIR / dark_wordmark) if dark_wordmark else None
    icon = _data_uri(BRAND_DIR / preset['icon']) if preset else None
    accent = (preset.get('accent') or {}).get('dark') if preset else None
    accent = b.get('page_color') or accent           # a cor escolhida em Definições → Aparência ganha à da marca
    return {'name': b.get('name') or 'XDC', 'logo': second or first, 'secondary': bool(second), 'wordmark': None if (second or first) else wordmark, 'joined': bool(preset.get('joined')),
            'icon': icon, 'favicon': _data_uri(BRAND_DIR / preset['favicon']) if preset else None,
            'accent': accent or DEFAULT_ACCENT[0], 'accent2': _shift(accent) if accent else DEFAULT_ACCENT[1]}


def _shift(color):
    """Segunda cor dos efeitos: a da marca, mais clara (anel interior, estrelas coloridas)."""
    m = re.fullmatch(r'#([0-9a-fA-F]{6})', color or '')
    if not m:
        return DEFAULT_ACCENT[1]
    r, g, b = (int(m[1][i:i + 2], 16) for i in (0, 2, 4))
    return '#%02x%02x%02x' % tuple(min(255, int(c + (255 - c) * .35)) for c in (r, g, b))


def page(site=None, message=None, preview=False, b=None, mode='offline'):
    """`mode`: 'offline' (site desligado no painel) ou 'soon' (domínio que ainda não tem nada publicado).
    O logótipo passa a pontos no navegador a partir do canal alfa da imagem: o secundário, senão o símbolo da marca pronta,
    senão o principal; sem nenhum, a inicial do nome."""
    b = b or brand()
    name = html.escape(b['name'])
    shape = b['logo'] if b.get('secondary') else (b['icon'] or b['logo'])
    mode = mode if mode in ('soon', 'denied') else 'offline'
    # a mensagem do utilizador aparece no «Offline» e no «Em desenvolvimento» de um site (não na página dos domínios sem projeto)
    text = '' if mode == 'denied' or (mode == 'soon' and not site) else (message if message is not None else (site or {}).get('offline_message') or '')
    title = {'soon': 'Em preparação', 'denied': 'Acesso negado', 'offline': 'Offline'}[mode]
    values = {'__TITLE__': f'{title} · {name}', '__FAVICON__': b['favicon'] or shape or 'data:,',
              '__ACCENT__': b['accent'], '__ACCENT2__': b['accent2'], '__MODE__': mode,
              '__LOGO_SRC__': shape or '', '__MESSAGE__': html.escape(text[:280]), '__NAME__': name,
              '__NAME_JS__': name.replace('\\', '').replace("'", '’'), '__PREVIEW__': 'true' if preview else 'false',
              '__BRAND_V__': payload(b)['v'],
              # por último: o componente partilhado da assinatura X Delta Core, embutido (a página é um ficheiro único)
              '__XDC_SIGNATURE_JS__': SIGNATURE_JS.read_text(encoding='utf-8').replace('</', '<\\/') if SIGNATURE_JS.is_file() else ''}
    out = TEMPLATE.read_text(encoding='utf-8')
    for key, value in values.items():
        out = out.replace(key, value)
    return out


def payload(b=None, site=None):
    """O que a página aberta precisa para se atualizar sozinha (`__xdc_brand.json`). `v` muda sempre que a marca muda.
    Com `site`: também o estado («offline» ou «soon») e a mensagem, para uma página já aberta trocar de texto sem recarregar
    quando o utilizador muda o site de «Offline» para «Em desenvolvimento» (ou muda a mensagem)."""
    b = b or brand()
    shape = b['logo'] if b.get('secondary') else (b['icon'] or b['logo'])
    data = {'name': b['name'], 'accent': b['accent'], 'accent2': b['accent2'], 'logo': shape or '', 'favicon': b['favicon'] or shape or ''}
    data['v'] = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:16]
    if site is not None:
        data['mode'] = 'soon' if mode_of(site) == 'soon' else 'offline'
        data['message'] = (site.get('offline_message') or '')[:280]
    return data


def _write(path, text):
    """Escrita atómica: o Nginx serve sempre o ficheiro antigo inteiro ou o novo inteiro, nunca meio ficheiro."""
    temporary = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
    temporary.write_text(text, encoding='utf-8')
    temporary.chmod(0o644)
    os.replace(temporary, path)


def _write_folder(folder, name, text, b, site=None):
    folder.mkdir(parents=True, exist_ok=True)
    PAGES.chmod(0o755)
    folder.chmod(0o755)
    _write(folder / BRAND_JSON, json.dumps(payload(b, site)))
    _write(folder / name, text)


def mode_of(site):
    """Como o site está fora do ar: 'offline' (por omissão, também nos sites desligados antes da 0.9), 'soon' ou 'off'."""
    mode = (site or {}).get('offline_mode')
    return mode if mode in MODES else 'offline'


LABELS = {'offline': 'Offline', 'soon': 'Em desenvolvimento', 'off': 'Desligado'}
# o que a monitorização escreve quando o site está fora do ar de propósito (cada estado com a sua frase)
DETAILS = {'offline': 'Offline no painel', 'soon': 'Em desenvolvimento no painel', 'off': 'Desligado no painel'}
DONE = {'offline': '✓ Site offline: o domínio mostra a página «Offline».',
        'soon': '✓ Site em desenvolvimento: o domínio mostra a página «Em preparação».',
        'off': '✓ Site desligado por completo: o domínio deixa de responder.'}


def offline_site_for(url):
    """O site fora do ar no painel que serve este endereço (pelo domínio), ou None."""
    from urllib.parse import urlsplit
    host = (urlsplit(url).hostname or '').lower().removeprefix('www.')
    if not host:
        return None
    for site in store.sites():
        if site.get('offline') and str(site.get('domain') or '').lower().removeprefix('www.') == host:
            return site
    return None


def switched_off(url):
    """True quando o endereço é de um site desligado por completo no painel: não responde de propósito, não está em baixo."""
    site = offline_site_for(url)
    return bool(site) and mode_of(site) == 'off'


def detail_for(url):
    """A frase da monitorização para um site fora do ar de propósito («Offline / Em desenvolvimento / Desligado no painel»)."""
    site = offline_site_for(url)
    return DETAILS[mode_of(site)] if site else DETAILS['offline']


# ---------------------------------------------------------------- Nginx
def snippet(site):
    folder = (PAGES / site['id']).as_posix()
    mode = mode_of(site)
    if mode == 'off':
        return f'''# Managed by XDC Control: site «{site['id']}» desligado por completo no painel: o domínio não responde. Volta a ligá-lo em Sites e aplicações.
set $xdc_offline 1;
if ($uri ~ "^/\\.well-known/") {{ set $xdc_offline 0; }}
if ($xdc_offline) {{ return 444; }}
'''
    soon = '\n    add_header X-XDC-Soon 1 always;' if mode == 'soon' else ''
    return f'''# Managed by XDC Control: site «{site['id']}» {'em desenvolvimento' if mode == 'soon' else 'desligado'} no painel. Volta a ligá-lo em Sites e aplicações.
error_page 503 /{PAGE};
location = /{PAGE} {{
    internal;
    root {folder};
    default_type text/html;
    add_header Cache-Control "no-store" always;
    add_header Retry-After 120 always;
    add_header X-XDC-Offline 1 always;{soon}
    add_header X-Robots-Tag "noindex" always;
    add_header X-Content-Type-Options nosniff always;
}}
location = /{BRAND_JSON} {{
    root {folder};
    default_type application/json;
    add_header Cache-Control "no-store" always;
    add_header X-XDC-Offline 1 always;{soon}
    add_header X-Robots-Tag "noindex" always;
    add_header X-Content-Type-Options nosniff always;
}}
set $xdc_offline 1;
if ($uri ~ "^/\\.well-known/") {{ set $xdc_offline 0; }}
if ($uri = /{PAGE}) {{ set $xdc_offline 0; }}
if ($uri = /{BRAND_JSON}) {{ set $xdc_offline 0; }}
if ($xdc_offline) {{ return 503; }}
'''


def apply(text, site):
    """Põe (ou tira) a linha do site desligado no início de cada bloco `server` do virtual host. Idempotente."""
    text = INCLUDE.sub('', text or '')
    if not site.get('offline'):
        return text
    line = f"    include {(SNIPPETS / (site['id'] + '.conf')).as_posix()};   # site desligado (XDC)\n"
    return SERVER.sub(lambda m: m[1] + line, text)


def prepare(site, b=None):
    """Escreve a página, o `__xdc_brand.json` e o ficheiro incluído pelo Nginx (antes de o virtual host os referir).
    Devolve True quando o ficheiro do Nginx mudou (é preciso recarregar o Nginx)."""
    if not site.get('offline') or not system.LINUX:
        return False
    b = b or brand()
    mode = mode_of(site)
    if mode == 'off':
        shutil.rmtree(PAGES / site['id'], ignore_errors=True)        # desligado por completo: não há página para servir
    else:
        _write_folder(PAGES / site['id'], PAGE, page(site, b=b, mode=mode), b, site)
    SNIPPETS.mkdir(parents=True, exist_ok=True)
    conf = SNIPPETS / f"{site['id']}.conf"
    text = snippet(site)
    if conf.is_file() and conf.read_text() == text:
        return False
    _write(conf, text)
    return True


def cleanup(site_id):
    if not system.LINUX:
        return
    shutil.rmtree(PAGES / site_id, ignore_errors=True)
    (SNIPPETS / f'{site_id}.conf').unlink(missing_ok=True)


def write_soon(b=None):
    """Página «Em preparação» dos domínios que apontam para o servidor sem nenhum projeto (virtual host por omissão)."""
    if not system.LINUX:
        return
    b = b or brand()
    _write_folder(PAGES / '_soon', 'index.html', page(mode='soon', b=b), b)


def write_denied(b=None):
    """Página «Acesso negado» dos projetos com acesso privado (o Nginx serve-a com 403 a quem está fora do túnel)."""
    if not system.LINUX:
        return
    from . import privateaccess
    b = b or brand()
    folder = PAGES / '_denied'
    _write_folder(folder, privateaccess.DENIED_PAGE, page(mode='denied', b=b), b)
    _write(folder / privateaccess.DENIED_JSON, json.dumps(payload(b)))


def refresh_pages(reload=True):
    """A marca mudou (ou o painel arrancou numa versão nova): refaz a página «Em preparação» e a de cada site desligado, com
    o `__xdc_brand.json` de onde as páginas abertas se atualizam sozinhas. O Nginx lê os ficheiros a cada pedido; só é
    recarregado se o ficheiro incluído de algum site mudou (versão nova do painel)."""
    if not system.LINUX:
        return
    b = brand()
    for write in (write_soon, write_denied):
        try:
            write(b)
        except OSError:
            pass
    changed = False
    for site in [s for s in store.sites() if s.get('offline')]:
        try:
            changed = prepare(site, b=b) or changed
        except OSError:
            pass
    if changed and reload:
        try:
            system.run(['nginx', '-t'])
            system.run(['systemctl', 'reload', 'nginx'])
        except Exception:
            pass


# ---------------------------------------------------------------- processos
def stop_processes(site, log=print):
    from . import deploy
    for unit in deploy.units(site):
        system.run(['systemctl', 'stop', unit], check=False)
    if site.get('runtime') == 'docker':
        system.run(['docker', 'compose', '-p', 'xdc-' + site['id'], 'stop'], check=False)
    if deploy.units(site) or site.get('runtime') == 'docker':
        log('Processos do projeto parados (não gastam memória enquanto o site está desligado).')


SAID = {'offline': ('Página «Offline» criada com a marca do painel.', 'Nginx: o domínio responde agora com a página «Offline» (HTTP 503).'),
        'soon': ('Página «Em preparação» criada com a marca do painel.', 'Nginx: o domínio responde agora com a página «Em preparação» (HTTP 503).'),
        'off': ('Desligado por completo: sem página.', 'Nginx: o domínio deixa de responder (a ligação fecha sem resposta).')}


def switch(site_id, on, message, log=print, mode='offline'):
    system.require_linux()
    from . import deploy
    site = store.site(site_id)
    if not site:
        raise RuntimeError('Site não encontrado.')
    if not site.get('deployed_at'):
        raise RuntimeError('O projeto ainda não foi publicado.')
    before = {k: site.get(k) for k in ('offline', 'offline_message', 'offline_since', 'offline_mode')}
    if on:
        was_off = bool(site.get('offline'))
        mode = mode if mode in MODES else 'offline'
        site.update(offline=True, offline_mode=mode, offline_message=(message or '').strip()[:280], offline_since=site.get('offline_since') if was_off else time.time())
        store.save_site(site)
        try:
            # publish_nginx escreve a página e o ficheiro incluído e recarrega o Nginx quando este muda (também quando só muda o
            # estado de um site que já estava fora do ar: antes da 0.9.1 o Nginx ficava com o estado anterior)
            deploy.publish_nginx(site)
            log(SAID[mode][0])
            log(SAID[mode][1])
            if was_off:                    # só mudou a maneira de estar fora do ar: os processos já estão parados
                store.audit('site.offline.mode', f'{site_id} · {mode}')
                log(DONE[mode])
                return
        except Exception:
            site.update(before)
            store.save_site(site)
            cleanup(site_id)
            raise
        stop_processes(site, log)
        deploy.refresh_routes_to(site_id, log)
        store.audit('site.offline', f'{site_id} · {mode}')
        log(DONE[mode])
    else:
        if site.get('runtime') in ('node', 'python', 'app', 'docker'):
            log('A arrancar os processos do projeto…')
            deploy.restart(site, log)
        site.update(offline=False, offline_since=None, offline_mode=None)
        store.save_site(site)
        try:
            deploy.publish_nginx(site)
        except Exception:
            site.update(before)
            store.save_site(site)
            raise
        cleanup(site_id)
        deploy.refresh_routes_to(site_id, log)
        store.audit('site.online', site_id)
        log('✓ Site ligado: o domínio volta a servir o projeto.')


# ---------------------------------------------------------------- API
class OfflineIn(BaseModel):
    offline: bool
    message: str = Field('', max_length=280)
    mode: str = Field('offline', pattern='^(offline|soon|off)$')


@router.post('/sites/{site_id}/offline')
def site_offline(site_id: str, data: OfflineIn, request: Request):
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Site não encontrado.')
    if site.get('access') == 'internal':
        raise HTTPException(400, 'Projetos só internos não têm endereço público para mostrar a página de site desligado.')
    if not site.get('deployed_at'):
        raise HTTPException(409, 'Publica o projeto antes de o desligar.')
    if not data.offline and not site.get('offline'):
        raise HTTPException(409, 'O site já está ligado.')
    same_mode = mode_of(site) == data.mode
    if data.offline and site.get('offline') and same_mode and (site.get('offline_message') or '') == data.message.strip():
        raise HTTPException(409, 'O site já está assim.')
    if data.offline and site.get('offline') and same_mode:
        # só muda a mensagem: não mexe em processos nem no Nginx
        site['offline_message'] = data.message.strip()[:280]
        store.save_site(site)
        if system.LINUX:
            prepare(site)
        store.audit('site.offline.message', site_id)
        return {'ok': True, 'site': site}
    from . import deployhistory
    core = _core()
    return deployhistory.queue(core.enqueue, f'site.{site_id}.offline', site_id, data.mode if data.offline else 'online',
                               lambda log: switch(site_id, data.offline, data.message, log, mode=data.mode), core._actor(request), unique=True)


@router.get('/sites/{site_id}/offline/preview')
def site_offline_preview(site_id: str, message: str | None = None, mode: str = 'offline'):
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Site não encontrado.')
    body = page(site, message=None if message is None else message[:280], preview=True, mode='soon' if mode == 'soon' else 'offline')
    return HTMLResponse(body, headers={'Content-Security-Policy': PREVIEW_CSP, 'Cache-Control': 'no-store'})
