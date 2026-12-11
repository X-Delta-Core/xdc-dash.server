"""Grava os fluxos do XDC Keel para a documentação, a partir do painel a correr localmente, só com dados de demonstração.

- O painel arranca com uma pasta de dados temporária (nunca a de um servidor real) e uma conta de teste criada aqui.
- Tudo o que identifica a máquina onde corre (nome, utilizador, IPs, MACs, emails) é trocado por valores de demonstração
  duas vezes: nas respostas JSON da API (intercetadas pelo Playwright) e no DOM (scrub.js, que cobre também o fluxo SSE).
- Cada fluxo dá um .webm; o ffmpeg (imageio-ffmpeg) converte-o num GIF otimizado.

Uso:
    python docs/brand/tools/record_flows.py [fluxo ...]      sem argumentos grava todos
Requisitos (fora do requirements.txt do painel): playwright, imageio-ffmpeg, e o Microsoft Edge ou o Chrome instalados.
"""
import getpass, json, os, re, shutil, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
# Código do painel a gravar: por omissão este repositório; KEEL_PANEL aponta para outra cópia (por exemplo um `git archive HEAD`).
PANEL = Path(os.environ.get("KEEL_PANEL") or REPO)
OUT = Path(os.environ.get("KEEL_OUT") or REPO / "docs" / "assets" / "v1" / "flows")
WORK = Path(os.environ.get("KEEL_WORK") or Path(tempfile.gettempdir()) / "keel-rec")
DATA = WORK / "data"
PORT = int(os.environ.get("KEEL_PORT") or 18095)     # nunca a porta de um painel real (8095)
BASE = f"http://127.0.0.1:{PORT}"
PW = "Demo-Keel-2026!x"          # conta de teste de uma instância descartável
W, H = 1280, 800
GIF_W, GIF_FPS = 960, 10
MAX_MB = 5.8                     # limite de peso de cada GIF

# ------------------------------------------------------------------ anonimização
HOST = socket.gethostname()
USER = getpass.getuser()
WORDS = [(HOST, "demo-server"), (HOST.split("-")[-1], "demo-server"), (USER, "demo")]
KEEP = {"0.0.0.0", "127.0.0.1", "1.1.1.1"}
_ipmap = {}


def _fake4(m):
    ip = m.group(0)
    if ip in KEEP or ip.startswith(("255.", "0.", "10.0.0.", "203.0.113.")) or any(int(x) > 255 for x in ip.split(".")):
        return ip
    if ip not in _ipmap:
        k = 10 + len(_ipmap)
        private = re.match(r"^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|100\.)", ip)
        _ipmap[ip] = f"10.0.0.{k}" if private else f"203.0.113.{k}"
        KEEP.add(_ipmap[ip])
    return _ipmap[ip]


def clean(s: str) -> str:
    for a, b in WORDS:
        s = re.sub(re.escape(a), b, s, flags=re.I)
    s = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", lambda m: m.group(0) if m.group(0).endswith(("example.com", "example.org")) else "admin@example.com", s)
    s = re.sub(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b", "02:00:00:00:00:01", s)
    s = re.sub(r"\b(?:[0-9a-fA-F]{1,4}:){2,7}[0-9a-fA-F]{1,4}\b", lambda m: "2001:db8::1" if ("::" in m.group(0) or m.group(0).count(":") > 2) else m.group(0), s)
    return re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", _fake4, s)


def scrub_route(route):
    if "/api/stream" in route.request.url:
        return route.continue_()            # SSE: limpo no DOM pelo scrub.js
    try:
        resp = route.fetch()
    except Exception:
        return route.abort()
    ctype = resp.headers.get("content-type", "")
    if "json" in ctype or "text" in ctype:
        return route.fulfill(response=resp, body=clean(resp.text()))
    return route.fulfill(response=resp)


# ------------------------------------------------------------------ painel de demonstração
def python_exe():
    py = REPO / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return str(py if py.exists() else sys.executable)


def env():
    return dict(os.environ, XDC_DATA=str(DATA), XDC_DISABLE_WATCHER="1", XDC_NO_PUBLIC_LOOKUP="1", PYTHONPATH=str(PANEL))


def start_server(fresh=False):
    if fresh and DATA.exists():
        shutil.rmtree(DATA)
    DATA.mkdir(parents=True, exist_ok=True)
    srv = subprocess.Popen([python_exe(), "-m", "uvicorn", "server.app:app", "--host", "127.0.0.1", "--port", str(PORT), "--log-level", "warning"], cwd=PANEL, env=env())
    for _ in range(80):
        try:
            urllib.request.urlopen(BASE + "/api/health", timeout=1)
            break
        except Exception:
            time.sleep(0.5)
    else:
        srv.terminate()
        raise SystemExit("o painel não arrancou")
    # A marca da instância (Definições → Aparência e marca): a marca padrão, Keel (preset «keel»), com o nome XDC Keel.
    # Quatro projetos de demonstração (domínios .demo.example, repositórios fictícios) para que as páginas não apareçam vazias.
    seed = SEED_SITES + "store.set_setting('branding', {'name': 'XDC Keel', 'subtitle': '', 'preset': 'keel'})"
    subprocess.run([python_exe(), "-c", "from server import store; store.init()\n" + seed], cwd=PANEL, env=env(), check=True)
    return srv


SEED_SITES = """import time
demo = [('loja-demo', 'Loja Demo', 'loja.demo.example', 'node', 3101), ('blog-demo', 'Blog Demo', 'blog.demo.example', 'static', 0),
        ('api-demo', 'API Demo', 'api.demo.example', 'node', 3102), ('docs-demo', 'Docs Demo', 'docs.demo.example', 'static', 0)]
for i, (id, name, dom, rt, port) in enumerate(demo):
    store.save_site(dict(id=id, name=name, domain=dom, repository='https://github.com/demo/' + id, source='git', access='domain', ip_port=None,
        branch='main', runtime=rt, port=port or 3000, public_dir='.', build='none', php_socket='', credential=None, auto_deploy=True,
        start_command='', compose_file='docker-compose.yml', components=[], status='deployed', created_at=time.time() - 86400 * (i + 3)))
"""


def prep_vigil():
    """Antes de gravar o emparelhamento: dois passos ligados na conta de demonstração (a Vigil exige-os) e uma rede privada de
    demonstração (endereço 100.64.0.10, da gama CGNAT reservada). O segredo TOTP é de demonstração e fica só nesta instância."""
    code = ("from server import store, vault, accounts\nstore.init()\n"
            "store.execute('UPDATE users SET totp_secret=?, totp_enabled=1 WHERE username=?', (vault.seal(%r), 'demo'))\n"
            "store.set_setting('privatenet', {'provider': 'tailscale', 'address': 'http://100.64.0.10:8095'})\n" % TOTP_SECRET)
    subprocess.run([python_exe(), "-c", code], cwd=PANEL, env=env(), check=True)


TOTP_SECRET = "JBSWY3DPEHPK3PXP"          # segredo de demonstração, só desta instância descartável


def totp_now():
    import hashlib, hmac, base64, struct
    key = base64.b32decode(TOTP_SECRET)
    n = struct.pack(">Q", int(time.time()) // 30)
    h = hmac.new(key, n, hashlib.sha1).digest()
    o = h[-1] & 15
    return f"{(struct.unpack('>I', h[o:o + 4])[0] & 0x7fffffff) % 10**6:06d}"


INIT = ("try{localStorage.setItem('xdc-tour-off','1');localStorage.setItem('xdc-mode','dark');"
        "localStorage.setItem('xdc-lang','LANG');localStorage.setItem('xdc-lang-default','LANG');}catch(e){}")
# Idioma de cada fluxo: inglês, exceto onde a página ainda não está traduzida (a página da Vigil está em português).
LANGS = {"vigil-pairing": "pt"}

# Cursor visível na gravação (o vídeo headless não mostra o rato): um ponto dourado que segue o rato e pulsa ao clicar.
CURSOR = """
addEventListener('DOMContentLoaded', () => {
  const c = document.createElement('div');
  c.style.cssText = 'position:fixed;left:0;top:0;width:18px;height:18px;margin:-9px 0 0 -9px;border-radius:50%;background:rgba(223,189,114,.85);box-shadow:0 0 0 2px rgba(7,9,10,.6),0 0 14px rgba(223,189,114,.6);z-index:2147483647;pointer-events:none;transition:transform .12s ease;transform:translate(-50px,-50px)';
  document.body.appendChild(c);
  let x = -50, y = -50, s = 1;
  const put = () => c.style.transform = `translate(${x}px,${y}px) scale(${s})`;
  addEventListener('mousemove', e => { x = e.clientX; y = e.clientY; put(); }, true);
  addEventListener('mousedown', () => { s = .7; put(); }, true);
  addEventListener('mouseup', () => { s = 1; put(); }, true);
});
"""


def new_context(browser, video_dir=None, state=None, lang="en"):
    opts = dict(viewport={"width": W, "height": H}, locale="pt-PT" if lang == "pt" else "en-US", color_scheme="dark", device_scale_factor=1)
    if video_dir:
        opts.update(record_video_dir=str(video_dir), record_video_size={"width": W, "height": H})
    if state and Path(state).exists():
        opts["storage_state"] = str(state)
    ctx = browser.new_context(**opts)
    ctx.add_init_script(INIT.replace("LANG", lang))
    ctx.add_init_script("window.__SCRUB_CFG__ = " + json.dumps({"words": WORDS}) + ";")
    ctx.add_init_script(path=str(HERE / "scrub.js"))
    ctx.add_init_script(CURSOR)
    ctx.route(re.compile(r".*/api/.*"), scrub_route)
    return ctx


# ------------------------------------------------------------------ gestos
def wait(page, s):
    page.wait_for_timeout(int(s * 1000))


def move_to(page, locator, steps=18):
    box = locator.bounding_box()
    if not box:
        return
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=steps)


def click(page, locator, pause=0.5):
    locator.scroll_into_view_if_needed()
    move_to(page, locator)
    wait(page, 0.25)
    locator.click()
    wait(page, pause)


def type_in(page, locator, text, delay=45):
    click(page, locator, 0.2)
    locator.type(text, delay=delay)


def scroll(page, dy, steps=12):
    for _ in range(steps):
        page.mouse.wheel(0, dy / steps)
        wait(page, 0.06)


def nav(page, name):
    click(page, page.locator(f"#main-nav a[data-page={name}]").first, 2.5)


def tab(page, text):
    click(page, page.locator("#content .tabs a, #content .tabs button, #content [role=tab]").filter(has_text=re.compile("^\\s*" + re.escape(text))).first, 2)


def sign_in(page):
    page.goto(BASE + "/")
    wait(page, 2)
    if page.locator("#auth").is_visible():
        page.fill("#auth-form [name=username]", "demo")
        page.fill("#auth-form [name=password]", PW)
        page.click("#auth-submit")
        wait(page, 3)


# ------------------------------------------------------------------ fluxos
READY = {}


def ready(page):
    """Marca o momento em que a primeira página já está desenhada: o GIF começa aqui (sem o ecrã vazio do arranque)."""
    READY["t"] = time.time()


def flow_first_login(page):
    page.goto(BASE + "/")
    wait(page, 2.5)
    ready(page)
    page.mouse.move(640, 300)
    type_in(page, page.locator("#auth-form [name=username]"), "admin")
    type_in(page, page.locator("#auth-form [name=password]"), PW, 30)
    type_in(page, page.locator("#auth-form [name=confirm]"), PW, 30)
    field = page.locator("#auth-form [name=setup_token]")
    click(page, field, 0.2)
    field.fill((DATA / "setup-token").read_text().strip())      # colar a chave que o instalador mostrou
    wait(page, 1)
    click(page, page.locator("#auth-submit"), 4)
    page.mouse.move(700, 450, steps=20)
    wait(page, 3)


def flow_overview(page):
    page.goto(BASE + "/#overview")
    wait(page, 4)
    ready(page)
    click(page, page.get_by_role("button", name="1 h").first, 3)
    scroll(page, 480)
    wait(page, 3)
    scroll(page, 380)
    wait(page, 2.5)
    scroll(page, -860)
    wait(page, 1.5)


def flow_deploy(page):
    page.goto(BASE + "/#sites")
    wait(page, 3)
    ready(page)
    click(page, page.get_by_role("button", name=re.compile("New project")).first, 2)
    dlg = page.locator("dialog.ui-dialog[open]").last
    nxt = lambda: dlg.get_by_role("button", name=re.compile("^\\s*Continue"))
    type_in(page, dlg.locator("[data-s=repository]"), "https://github.com/mdn/beginner-html-site", 35)
    wait(page, 0.6)
    click(page, dlg.locator("[data-git-verify]"), 0.5)
    dlg.locator(".git-ok").wait_for(timeout=30000)
    wait(page, 2.5)
    click(page, nxt(), 3)                       # tipo de projeto detetado
    click(page, nxt(), 2.5)                     # nome e acesso
    click(page, dlg.locator("[data-pick=access][data-value=ip]"), 2.5)
    click(page, nxt(), 2.5)                     # execução
    click(page, nxt(), 3.5)                     # revisão (a gravação para antes de criar o projeto)


def flow_domains(page):
    page.goto(BASE + "/#domains")
    wait(page, 3.5)
    ready(page)
    tab(page, "On this server")
    tab(page, "Certificates")
    tab(page, "Main domains")
    click(page, page.get_by_role("button", name=re.compile("Connect main domain")).last, 3)
    page.mouse.move(640, 420, steps=15)
    wait(page, 3)
    page.keyboard.press("Escape")
    wait(page, 1)
    click(page, page.get_by_role("button", name=re.compile("Create token")).first, 3.5)
    page.keyboard.press("Escape")
    wait(page, 1.5)


def flow_firewall_docker(page):
    page.goto(BASE + "/#network")
    page.locator("#content .tabs").first.wait_for(timeout=30000)
    wait(page, 1.5)
    ready(page)
    wait(page, 1.5)
    scroll(page, 420)                           # ações recomendadas e superfície exposta
    wait(page, 3)
    scroll(page, 400)
    wait(page, 3)
    nav(page, "containers")
    wait(page, 2.5)


def flow_backups(page):
    page.goto(BASE + "/#backups")
    wait(page, 3.5)
    ready(page)
    scroll(page, 500)
    wait(page, 2)
    scroll(page, 400)
    wait(page, 2)
    btn = page.get_by_role("button", name=re.compile("destination", re.I)).first
    if btn.count():
        click(page, btn, 3.5)
        page.mouse.move(640, 400, steps=15)
        wait(page, 2.5)
        page.keyboard.press("Escape")
        wait(page, 1)


def flow_vigil(page):
    page.goto(BASE + "/#settings/vigil")
    wait(page, 3.5)
    ready(page)
    page.mouse.move(640, 300, steps=10)
    wait(page, 1.5)
    click(page, page.get_by_role("button", name=re.compile("Descarregar a aplicação")).first, 3)     # instalar a Vigil (versão no GitHub)
    dlg = page.locator("dialog.ui-dialog[open]").last
    if dlg.locator("[data-where=android]").count():
        click(page, dlg.locator("[data-where=android]"), 3)
    page.keyboard.press("Escape")
    wait(page, 1)
    click(page, page.get_by_role("button", name=re.compile("^\\s*Emparelhar")).first, 2.5)
    dlg = page.locator("dialog.ui-dialog[open]").last
    click(page, dlg.get_by_role("button", name=re.compile("Sim, continuar")), 2)
    dlg = page.locator("dialog.ui-dialog[open]").last
    type_in(page, dlg.locator("[name=password]"), PW, 30)
    wait(page, 0.8)
    click(page, dlg.locator(".otp-cell").first, 0.3)
    page.keyboard.type(totp_now(), delay=140)                          # o sexto dígito envia o formulário
    page.mouse.move(700, 500, steps=15)
    wait(page, 6)


FLOWS = {
    "first-login": (flow_first_login, True, None),          # True: instância nova (ecrã de instalação)
    "overview-monitoring": (flow_overview, False, None),
    "deploy-github": (flow_deploy, False, None),
    "domains-https": (flow_domains, False, None),
    "firewall-docker": (flow_firewall_docker, False, None),
    "backups": (flow_backups, False, None),
    "vigil-pairing": (flow_vigil, False, prep_vigil),       # terceiro valor: preparação feita antes de gravar
}


# ------------------------------------------------------------------ vídeo → GIF
def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def convert(webm: Path, name: str, trim: float) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    gif = OUT / f"{name}.gif"
    # Cada GIF tem de ficar abaixo de MAX_MB: tenta primeiro a melhor qualidade e desce só o necessário (cores, fotogramas/s, largura).
    for fps, width, colors, dither in [(GIF_FPS, GIF_W, 128, "bayer:bayer_scale=4"), (GIF_FPS, GIF_W, 96, "bayer:bayer_scale=5"), (8, GIF_W, 96, "bayer:bayer_scale=5"),
                                       (8, GIF_W, 64, "none"), (6, 880, 64, "none")]:
        vf = f"fps={fps},scale={width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors={colors}:stats_mode=diff[p];[b][p]paletteuse=dither={dither}:diff_mode=rectangle"
        subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-ss", f"{trim:.2f}", "-i", str(webm), "-vf", vf, "-loop", "0", str(gif)], check=True)
        if gif.stat().st_size <= MAX_MB * 1e6:
            break
    return gif


def record(names):
    vids = WORK / "video"
    shutil.rmtree(vids, ignore_errors=True)
    state = WORK / "state.json"
    srv = None
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge", headless=True)
        except Exception:
            browser = p.chromium.launch(channel="chrome", headless=True)
        try:
            for name in names:
                fn, fresh, prep = FLOWS[name]
                if srv is None or fresh:
                    if srv:
                        srv.terminate(); srv.wait()
                    srv = start_server(fresh=True)
                    state.unlink(missing_ok=True)
                if not fresh:
                    # sessão de teste fora da gravação
                    ctx = new_context(browser, state=state)
                    pg = ctx.new_page()
                    sign_in(pg)
                    if pg.locator("#setup-label").is_visible():
                        pg.fill("#auth-form [name=username]", "demo"); pg.fill("#auth-form [name=password]", PW); pg.fill("#auth-form [name=confirm]", PW)
                        pg.fill("#auth-form [name=setup_token]", (DATA / "setup-token").read_text().strip()); pg.click("#auth-submit"); wait(pg, 3)
                    ctx.storage_state(path=str(state)); ctx.close()
                if prep:
                    prep()
                ctx = new_context(browser, video_dir=vids / name, state=None if fresh else state, lang=LANGS.get(name, "en"))
                page = ctx.new_page()
                t0 = time.time()
                READY.clear()
                try:
                    fn(page)
                except Exception as e:              # não converte uma gravação incompleta
                    page.screenshot(path=str(WORK / f"failed-{name}.png"))
                    print(f"{name}: FALHOU ({type(e).__name__}: {str(e).splitlines()[0]})")
                    ctx.close()
                    continue
                video = page.video
                ctx.close()
                gif = convert(Path(video.path()), name, max(0.0, READY.get("t", t0) - t0 - 0.3))
                if fresh:                           # a conta criada no fluxo passa a ser a de teste dos seguintes
                    state.unlink(missing_ok=True)
                    srv.terminate(); srv.wait(); srv = None
                    shutil.rmtree(DATA, ignore_errors=True)
                print(f"{name}: {gif.stat().st_size / 1e6:.1f} MB gif")
        finally:
            browser.close()
            if srv:
                srv.terminate()


if __name__ == "__main__":
    record([a for a in sys.argv[1:] if a in FLOWS] or list(FLOWS))

