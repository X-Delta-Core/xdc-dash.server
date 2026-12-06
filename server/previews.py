# XDC Control - (c) 2026 X Delta Core - XDC-SIG:d2145cd00e5c43ca - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Pré-visualização de cada site: uma captura de ecrã real da página inicial, para os cartões da lista de sites.

A captura é feita pelo Chromium em modo headless que o servidor já usa no ecrã do monitor, como o utilizador `nobody`
(perfil temporário, sem acesso a nada do painel), com tempo limite, numa janela de 1280×800 desenhada a metade da escala
(miniatura de 640×400). O endereço vem sempre do próprio projeto e é pedido ao Nginx desta máquina (o nome do projeto é
resolvido para 127.0.0.1): nunca se captura um URL vindo de um pedido. Projetos «Só interno» são capturados pela porta
interna (127.0.0.1:<porta>), sem passar por nenhum endereço público.

Corre numa thread própria, fora da fila de operações: uma página lenta não atrasa publicações nem cópias."""
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from . import store, system

router = APIRouter(prefix='/api')

PREVIEWS = Path(os.environ.get('XDC_PREVIEWS', str(store.DATA / 'previews')))
BROWSERS = ('chromium', 'chromium-browser', 'google-chrome-stable', 'google-chrome')
SAFE_ID = re.compile(r'[a-z0-9][a-z0-9-]{0,62}')
HOST = re.compile(r'[A-Za-z0-9.-]{1,253}')
TIMEOUT = 45
MAX_IMAGE = 6 * 1048576
# uma captura de 640×400 quase toda de uma cor (página ainda a arrancar, ecrã de carregamento) comprime-se em poucos KB;
# uma página a sério nunca fica tão pequena. Essas capturas repetem-se mais tarde e não substituem uma imagem boa.
BLANK_BYTES = 6000
RETRIES = (20, 60)          # segundos de espera antes de cada nova tentativa


class BlankCapture(RuntimeError):
    pass
USER_AGENT = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome xdc-preview'

_state = {}                 # id -> {'busy': bool, 'error': str, 'tried': time}
_lock = threading.Lock()
_one_at_a_time = threading.Semaphore(1)


def path_for(site_id):
    if not SAFE_ID.fullmatch(site_id or ''):
        raise ValueError('Identificador inválido.')
    return PREVIEWS / f'{site_id}.png'


def target(site):
    """(url, nome a resolver para 127.0.0.1) do próprio projeto, ou None quando não há página pública para capturar."""
    if not site or not site.get('deployed_at'):
        return None
    if site.get('access') == 'internal':
        # sem endereço público: a captura vai à porta interna do próprio projeto, dentro do servidor
        from . import deploy
        port = deploy.route_port(site)
        return (f'http://127.0.0.1:{int(port)}/', None) if port and 0 < int(port) < 65536 else None
    if site.get('access') == 'ip':
        from . import zones
        linked = [h for h in zones.linked_hosts(site['id']) if HOST.fullmatch(h or '')]
        if linked:
            return f'http://{linked[0]}/', linked[0]
        port = int(site.get('ip_port') or 0)
        return (f'http://127.0.0.1:{port}/', None) if 0 < port < 65536 else None
    domain = site.get('domain') or ''
    return (f'http://{domain}/', domain) if HOST.fullmatch(domain) else None


def browser():
    return next((shutil.which(b) for b in BROWSERS if shutil.which(b)), None)


def command(exe, url, host, work, sandbox=True):
    args = [exe, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--mute-audio', '--no-first-run', '--no-default-browser-check',
            '--disable-extensions', '--disable-sync', '--disable-background-networking', '--disable-component-update', '--disable-dev-shm-usage',
            f'--user-data-dir={work}/profile', '--window-size=1280,800', '--force-device-scale-factor=0.5', '--virtual-time-budget=8000',
            f'--user-agent={USER_AGENT}', f'--screenshot={work}/shot.png',
            # páginas que respeitam «movimento reduzido» mostram-se já no estado final (sem ecrãs de entrada nem fades a meio)
            '--force-prefers-reduced-motion',
            # o chrome_crashpad_handler sem base de dados gravável aborta o Chromium (código 133 / SIGTRAP): sem relatórios de falha
            '--disable-crash-reporter', '--disable-breakpad', f'--crash-dumps-dir={work}/crash', '--no-crashpad']
    if host:
        # só o nome do projeto (e o www) vão para esta máquina; o resto da página carrega como num navegador normal
        args.append(f'--host-resolver-rules=MAP {host} 127.0.0.1, MAP www.{host} 127.0.0.1')
    if not sandbox:
        args.append('--no-sandbox')
    return args + [url]


def _run_as_nobody(args, work):
    prefix = ['runuser', '-u', 'nobody', '--'] if os.geteuid() == 0 and shutil.which('runuser') else []
    Path(work, 'crash').mkdir(exist_ok=True)
    if os.geteuid() == 0:
        import pwd
        nobody = pwd.getpwnam('nobody')
        os.chown(Path(work, 'crash'), nobody.pw_uid, nobody.pw_gid)
    # tudo o que o Chromium escreve (configuração, cache, crashpad) fica na pasta temporária do `nobody`
    environment = {'HOME': work, 'XDG_CONFIG_HOME': f'{work}/.config', 'XDG_CACHE_HOME': f'{work}/.cache', 'TMPDIR': work,
                   'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'LANG': 'C.UTF-8'}
    process = subprocess.Popen(prefix + args, cwd=work, env=environment,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True)
    try:
        _, err = process.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, 9)
        process.communicate()
        raise RuntimeError(f'A página não acabou de carregar em {TIMEOUT} s.')
    return process.returncode, (err or b'').decode(errors='replace')[-400:]


def chromium_reason(err):
    """Uma frase útil a partir do stderr do Chromium (sem a ajuda do crashpad nem caminhos cortados a meio)."""
    lines = [line.strip() for line in (err or '').splitlines() if line.strip()]
    useful = [line for line in lines if re.search(r'ERROR|FATAL|cannot|failed|denied', line, re.I) and 'crashpad' not in line.lower()]
    picked = (useful or [''])[-1]
    picked = re.sub(r'^\[[^\]]*\]\s*', '', picked)        # [1204/171500.123:ERROR:file.cc(12)]
    return picked[:160]


def capture(site, accept_blank=True):
    """Tira a captura e guarda-a em PREVIEWS/<id>.png. Devolve o caminho. Sem `accept_blank`, uma captura em branco
    (BLANK_BYTES) levanta BlankCapture e a imagem anterior fica."""
    system.require_linux()
    found = target(site)
    if not found:
        raise ValueError('Este projeto não tem uma página pública para capturar.')
    exe = browser()
    if not exe:
        raise RuntimeError('O Chromium não está instalado neste servidor (o ecrã do monitor instala-o).')
    url, host = found
    destination = path_for(site['id'])
    work = tempfile.mkdtemp(prefix='xdc-preview-')
    try:
        if os.geteuid() == 0:
            import pwd
            nobody = pwd.getpwnam('nobody')
            os.chown(work, nobody.pw_uid, nobody.pw_gid)
        shot = Path(work) / 'shot.png'
        code, err = _run_as_nobody(command(exe, url, host, work), work)
        if not shot.is_file():
            # sem namespaces de utilizador o sandbox do Chromium não arranca: tenta sem ele (continua a ser `nobody`, com tempo limite)
            code, err = _run_as_nobody(command(exe, url, host, work, sandbox=False), work)
        if not shot.is_file():
            raise RuntimeError(f'O Chromium não gerou a captura (código {code}). {chromium_reason(err)}'.strip())
        data = shot.read_bytes()
        if not data.startswith(b'\x89PNG\r\n\x1a\n') or len(data) > MAX_IMAGE:
            raise RuntimeError('A captura não é uma imagem válida.')
        if len(data) < BLANK_BYTES:
            if not accept_blank:
                raise BlankCapture('A página ainda estava em branco (a arrancar ou num ecrã de carregamento).')
            if destination.is_file():
                return destination                          # última tentativa em branco: fica a imagem anterior
        PREVIEWS.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix('.tmp')
        temporary.write_bytes(data)
        temporary.chmod(0o644)
        temporary.replace(destination)
        return destination
    finally:
        shutil.rmtree(work, ignore_errors=True)


def status(site_id):
    try:
        info = path_for(site_id).stat()
        at = info.st_mtime
    except (OSError, ValueError):
        at = None
    with _lock:
        state = dict(_state.get(site_id) or {})
    return {'at': at, 'busy': bool(state.get('busy')), 'error': state.get('error') or ''}


def schedule(site_id, delay=0):
    """Pede uma captura nova em segundo plano (depois de um deploy ou a pedido). Uma de cada vez, sem repetir a mesma."""
    with _lock:
        if (_state.get(site_id) or {}).get('busy'):
            return False
        _state[site_id] = {'busy': True, 'error': '', 'tried': time.time()}

    def work():
        error = ''
        try:
            if delay:
                time.sleep(delay)
            for attempt, wait in enumerate((0, *RETRIES)):
                if wait:
                    time.sleep(wait)                        # a aplicação ainda estava a arrancar: dá-lhe tempo
                with _one_at_a_time:
                    site = store.site(site_id)
                    if not target(site):
                        path_for(site_id).unlink(missing_ok=True)      # passou a «Só interno» ou deixou de estar publicado
                        break
                    try:
                        capture(site, accept_blank=attempt == len(RETRIES))
                        break
                    except BlankCapture:
                        continue
        except Exception as exc:
            error = str(exc)[:300]
        with _lock:
            _state[site_id] = {'busy': False, 'error': error, 'tried': time.time()}

    threading.Thread(target=work, name=f'preview-{site_id}', daemon=True).start()
    return True


def forget(site_id):
    try:
        path_for(site_id).unlink(missing_ok=True)
    except ValueError:
        pass


# ---------------------------------------------------------------- API
@router.get('/previews')
def previews():
    """Estado da captura de cada projeto (para a lista de sites mostrar imagem, espera ou ícone)."""
    out = {}
    for site in store.sites():
        out[site['id']] = {**status(site['id']), 'capturable': bool(target(site))}
    return {'previews': out, 'browser': bool(browser()) if system.LINUX else False}


@router.get('/sites/{site_id}/preview')
def preview_image(site_id: str, v: str = ''):
    try:
        path = path_for(site_id)
    except ValueError:
        raise HTTPException(404, 'Sem pré-visualização.')
    if not store.site(site_id) or not path.is_file():
        raise HTTPException(404, 'Sem pré-visualização.')
    # o painel pede sempre ?v=<data da captura>: esse endereço nunca muda de conteúdo, por isso fica em cache um ano e a lista
    # de projetos mostra as imagens de imediato; sem versão, 5 minutos como antes
    cache = 'private, max-age=31536000, immutable' if v.isdigit() else 'private, max-age=300'
    return FileResponse(path, media_type='image/png', headers={'Cache-Control': cache, 'X-Content-Type-Options': 'nosniff'})


@router.post('/sites/{site_id}/preview')
def preview_refresh(site_id: str):
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Site não encontrado.')
    if not target(site):
        raise HTTPException(400, 'Este projeto não tem uma página pública para capturar (por publicar ou «Só interno»).')
    if not system.LINUX:
        raise HTTPException(400, 'As capturas só funcionam no servidor Linux.')
    if not browser():
        raise HTTPException(409, 'O Chromium não está instalado neste servidor. Instala-o em Servidor → Ecrã do monitor.')
    started = schedule(site_id)
    store.audit('site.preview.refresh', site_id)
    return {'ok': True, 'started': started, **status(site_id)}
