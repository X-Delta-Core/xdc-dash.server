# XDC Control - (c) 2026 X Delta Core - XDC-SIG:5dbc1a810016a8e8 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Favicon de cada projeto, para o cabeçalho da página do projeto e para a lista: lido do próprio site publicado.

O endereço vem sempre do projeto (nunca de um pedido). A página inicial é lida e o ícone escolhido pelo `<link rel="icon">`
(o maior, preferindo SVG/PNG), com `/favicon.ico` como alternativa. Só se segue um ícone do mesmo nome que a página (ou um
`data:`), com tamanho e tempo limitados: o painel nunca vai buscar endereços arbitrários indicados pelo HTML de um site.
Fica em cache na pasta de dados e volta a ser lido depois de cada publicação (ou ao fim de um dia). Um SVG é servido com uma
CSP `sandbox`, para nunca correr scripts na origem do painel mesmo que alguém abra o endereço diretamente."""
import base64
import json
import re
import threading
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from . import store

router = APIRouter(prefix='/api')

FOLDER = store.DATA / 'favicons'
SAFE_ID = re.compile(r'[a-z0-9][a-z0-9-]{0,62}')
MAX_PAGE = 512 * 1024
MAX_ICON = 256 * 1024
TIMEOUT = 6
FRESH = 86400                 # um ícone encontrado é relido ao fim de um dia (ou na publicação seguinte)
RETRY = 6 * 3600              # sem ícone: volta a tentar ao fim de 6 horas
TYPES = {'image/svg+xml': 'svg', 'image/png': 'png', 'image/x-icon': 'ico', 'image/vnd.microsoft.icon': 'ico', 'image/gif': 'gif',
         'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/avif': 'avif'}
USER_AGENT = 'Mozilla/5.0 (compatible; xdc-favicon)'
_locks = {}
_guard = threading.Lock()


class IconLinks(HTMLParser):
    """Recolhe os `<link rel="icon">` (e apple-touch-icon) do `<head>`."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.icons = []

    def handle_starttag(self, tag, attrs):
        if tag != 'link':
            return
        a = {k.lower(): (v or '') for k, v in attrs}
        rel = set(a.get('rel', '').lower().split())
        if a.get('href') and rel & {'icon', 'apple-touch-icon', 'apple-touch-icon-precomposed', 'mask-icon'} and 'mask-icon' not in rel:
            self.icons.append({'href': a['href'].strip(), 'type': a.get('type', '').lower(), 'sizes': a.get('sizes', '').lower(), 'apple': 'icon' not in rel})


def _size(sizes):
    if 'any' in sizes:
        return 10_000
    found = [int(w) for w, _ in re.findall(r'(\d+)x(\d+)', sizes)]
    return max(found) if found else 0


def rank(icon):
    """Ordem de preferência: SVG, depois o maior PNG; os ícones da Apple (com fundo) só no fim."""
    href = icon['href'].lower().split('?')[0]
    svg = icon['type'] == 'image/svg+xml' or href.endswith('.svg')
    return (icon['apple'], not svg, -_size(icon['sizes']))


def candidates(html, base):
    parser = IconLinks()
    try:
        parser.feed(html)
    except Exception:
        pass
    out = []
    host = urlsplit(base).hostname
    for icon in sorted(parser.icons, key=rank):
        href = icon['href']
        if href.startswith('data:image/'):
            out.append(href)
            continue
        url = urljoin(base, href)
        parts = urlsplit(url)
        # só o próprio site (e o www do mesmo nome): nunca outro servidor indicado pelo HTML
        if parts.scheme in ('http', 'https') and parts.hostname and parts.hostname.removeprefix('www.') == (host or '').removeprefix('www.'):
            out.append(url)
    out.append(urljoin(base, '/favicon.ico'))
    return list(dict.fromkeys(out))


def sniff(data, declared=''):
    """Tipo real da imagem pelos primeiros bytes (o Content-Type de um site pode estar errado), ou None."""
    head = data[:512].lstrip()
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return 'image/png'
    if data[:4] == b'\x00\x00\x01\x00':
        return 'image/x-icon'
    if data[:3] == b'GIF':
        return 'image/gif'
    if data[:3] == b'\xff\xd8\xff':
        return 'image/jpeg'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'image/webp'
    if data[4:12] in (b'ftypavif', b'ftypavis'):
        return 'image/avif'
    if re.match(rb'(<\?xml[^>]*>\s*)?(<!--.*?-->\s*)*(<!doctype svg[^>]*>\s*)?<svg[\s>]', head, re.I | re.S):
        return 'image/svg+xml'
    return None


def _data_uri(uri):
    m = re.match(r'data:(image/[a-z0-9.+-]+)(;base64)?,(.*)', uri, re.I | re.S)
    if not m:
        return None
    from urllib.parse import unquote_to_bytes
    data = base64.b64decode(m[3]) if m[2] else unquote_to_bytes(m[3])
    return data if len(data) <= MAX_ICON else None


def _get(client, url, limit):
    with client.stream('GET', url) as r:
        if r.status_code != 200:
            return None, ''
        chunks, total = [], 0
        for chunk in r.iter_bytes():
            total += len(chunk)
            if total > limit:
                return None, ''
            chunks.append(chunk)
        return b''.join(chunks), r.headers.get('content-type', '').split(';')[0].strip().lower()


def site_base(site):
    """Endereço da página inicial do projeto (o mesmo que a monitorização usa; projetos internos pela porta local)."""
    from . import healthmonitor, previews
    url = healthmonitor.site_url(site)
    if url:
        return url + '/'
    found = previews.target(site)
    return found[0] if found else None


def fetch(site, client=None):
    """(bytes, tipo) do favicon do projeto, ou None."""
    base = site_base(site)
    if not base:
        return None
    own = client is None
    client = client or httpx.Client(timeout=TIMEOUT, follow_redirects=True, headers={'User-Agent': USER_AGENT}, max_redirects=3)
    try:
        page = ''
        try:
            data, kind = _get(client, base, MAX_PAGE)
            if data and 'html' in kind:
                page = data.decode('utf-8', errors='replace')
        except httpx.HTTPError:
            pass
        for url in candidates(page, base):
            try:
                if url.startswith('data:'):
                    data = _data_uri(url)
                else:
                    data, _ = _get(client, url, MAX_ICON)
            except (httpx.HTTPError, ValueError):
                continue
            kind = sniff(data or b'')
            if data and kind:
                return data, kind
        return None
    finally:
        if own:
            client.close()


def _paths(site_id):
    if not SAFE_ID.fullmatch(site_id or ''):
        raise ValueError('Identificador inválido.')
    return FOLDER / f'{site_id}.bin', FOLDER / f'{site_id}.json'


def meta(site_id):
    try:
        return json.loads(_paths(site_id)[1].read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def stale(site, info, now=None):
    now = now or time.time()
    if not info:
        return True
    if (info.get('deployed_at') or 0) != (site.get('deployed_at') or 0):
        return True
    return now - info.get('at', 0) > (FRESH if info.get('type') else RETRY)


def refresh(site, force=False):
    """Lê de novo o favicon quando a cache está velha. Devolve os metadados atuais."""
    site_id = site['id']
    with _guard:
        lock = _locks.setdefault(site_id, threading.Lock())
    with lock:
        info = meta(site_id)
        if not force and not stale(site, info):
            return info
        blob, info_path = _paths(site_id)
        FOLDER.mkdir(parents=True, exist_ok=True)
        found = fetch(site) if site.get('deployed_at') else None
        info = {'at': time.time(), 'deployed_at': site.get('deployed_at') or 0, 'type': found[1] if found else None}
        if found:
            tmp = blob.with_suffix('.tmp')
            tmp.write_bytes(found[0])
            tmp.replace(blob)
        else:
            blob.unlink(missing_ok=True)
        info_path.write_text(json.dumps(info), encoding='utf-8')
        return info


def forget(site_id):
    try:
        for p in _paths(site_id):
            p.unlink(missing_ok=True)
    except ValueError:
        pass


@router.get('/sites/{site_id}/favicon')
def favicon(site_id: str, v: str = ''):
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Projeto não encontrado.')
    try:
        info = refresh(site)
        blob = _paths(site_id)[0]
    except ValueError:
        raise HTTPException(404, 'Projeto não encontrado.')
    if not info.get('type') or not blob.is_file():
        # sem ícone: o painel mostra o ícone do tipo de projeto; a resposta fica em cache pouco tempo
        return Response(status_code=204, headers={'Cache-Control': 'private, max-age=600'})
    headers = {'Cache-Control': 'private, max-age=3600', 'X-Content-Type-Options': 'nosniff',
               'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; sandbox", 'Content-Disposition': 'inline; filename="favicon"'}
    return Response(blob.read_bytes(), media_type=info['type'], headers=headers)
