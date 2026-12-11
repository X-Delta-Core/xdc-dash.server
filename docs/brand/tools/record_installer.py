"""Gera docs/assets/v1/flows/installer.gif: uma reprodução, em terminal, de uma primeira instalação do XDC Keel.

Não é uma gravação de um servidor: é a sequência de mensagens que o próprio scripts/install.sh escreve numa primeira
instalação a partir de `curl … | sudo bash` (idioma por omissão, inglês), mostrada num terminal desenhado aqui e gravada
com o Playwright. A saída dos gestores de pacotes e das ferramentas do sistema entre etapas fica de fora.

Cada linha estática é procurada no install.sh (e no xdc-screen) antes de gravar: se o script mudar de texto, esta
ferramenta para com um erro em vez de mostrar mensagens que ele já não escreve. Os valores variáveis são de demonstração
(utilizador demo, IP 203.0.113.10 da gama de documentação, chave de instalação gerada aqui e nunca usada).

    python docs/brand/tools/record_installer.py
"""
import html, json, re, secrets, subprocess, sys, tempfile, time
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
from record_flows import convert, W, H  # noqa: E402

SCRIPT = (REPO / "scripts" / "install.sh").read_text(encoding="utf-8")
SCREEN = (REPO / "scripts" / "xdc-screen").read_text(encoding="utf-8")
APP = (REPO / "server" / "app.py").read_text(encoding="utf-8")


def must(text, where=SCRIPT):
    if text not in where:
        raise SystemExit(f"install.sh já não escreve: {text!r} — atualiza record_installer.py")
    return text


# ── valores tirados do código ──
REPO_URL = re.search(r"REPO=\$\{XDC_REPO:-([^}]+)\}", SCRIPT).group(1)
FETCH = REPO_URL.replace("https://github.com/", "")
VERSION = re.search(r"^VERSION = '([^']+)'", APP, re.M).group(1)
PRODUCT = re.search(r'line "(\S+(?: \S+)?)\$\{PANEL_VERSION:\+ v\$PANEL_VERSION\}', SCRIPT).group(1)
try:
    git = next(Path(r"C:\Users").glob("*/AppData/Local/GitHubDesktop/app-*/resources/app/git/cmd/git.exe"), "git")
    COMMIT = subprocess.run([str(git), "-C", str(REPO), "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True).stdout.strip() or "0000000"
except Exception:
    COMMIT = "0000000"
INSTALL_URL = "https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh"
USER, IP, PORT = "demo", "203.0.113.10", "8095"
KEY = secrets.token_urlsafe(32)          # só para a imagem: nenhuma instalação usa esta chave

# ── guião: (pausa antes em s, classe, texto) ──
B, G, Wh, D = "b", "g", "w", "d"
say = lambda s: [("b", "▸ "), ("", must(s))]
seq = [
    (0.6, "", None),
    (0.0, "", "\n  " + must("Choose the panel language:") + "\n"),
    (0.0, "", "    " + must("1) English (default)")),
    (0.0, "", "    " + must("2) Português (Portugal)")),
    (0.0, "", "    " + must("3) Português (Brasil)")),
    (0.0, "", "    " + must("4) Español")),
    (0.0, "", "    " + must("5) Français")),
    (0.0, "", "    " + must("6) Deutsch") + "\n"),
    ("prompt", "", "  " + must("Language [1]: ")),
    (1.4, say("Preparing the system…"), None),
    (5.0, [("b", "▸ "), ("", must("Fetching") + f" {FETCH} (main)…")], None),
    (2.2, say("Installing Python dependencies (about 30 MB)…"), None),
    (4.5, [("b", "▸ "), ("", must("Creating the console account") + " (xdcadmin)…")], None),
    (1.2, say("Applying the safe server optimisations…"), None),
    (2.4, say("Starting the service…"), None),
    (2.4, say("Setting up the status screen for the server monitor…"), None),
    (1.2, "", must("Installing the kiosk browser (cage + Chromium)…", SCREEN)),
    (5.5, "", must("Status screen enabled (graphical, full-screen browser).", SCREEN)),
    (1.0, "", ""),
    (0.2, "gb", must("  ╔══════════════════════════════════════════════════════════════════╗")),
    (0.0, [("gb", "  ║"), ("g", must("   ✓  ALL SET — DASHBOARD RUNNING                                 ")), ("gb", "║")], None),
    (0.0, "gb", must("  ╚══════════════════════════════════════════════════════════════════╝")),
    (0.3, "", f"  {PRODUCT} v{VERSION} ({COMMIT}) " + must("is running on this server.")),
    (0.0, "", ""),
    (0.3, [("", "  "), ("w", must("How to open the dashboard")), ("", " "), ("d", must("(port forwarding — the panel only opens through an SSH tunnel)"))], None),
    (0.0, "", ""),
    (0.3, [("", "  "), ("b", "1."), ("", " On "), ("w", "your computer"), ("", " " + must("(not on this server) open a terminal and run:"))], None),
    (0.0, "w", f"       ssh -L {PORT}:127.0.0.1:{PORT} {USER}@{IP}"),
    (0.0, "d", "     " + must("Keep that window open while you use the panel.")),
    (0.0, "", ""),
    (0.3, [("", "  "), ("b", "2."), ("", " " + must("Open in your computer's browser:"))], None),
    (0.0, "w", f"       http://127.0.0.1:{PORT}"),
    (0.0, "", ""),
    (0.3, [("", "  "), ("b", "3."), ("", " " + must("On the setup screen paste this installation key and create the administrator:"))], None),
    (0.0, "w", f"       {KEY}"),
    (0.0, "d", "     " + must("The key disappears after you create the administrator.")),
    (0.0, "", ""),
    (0.2, "d", "  " + must("Termius / PuTTY: create a local port forward, port") + f" {PORT}, destination 127.0.0.1:{PORT}."),
    (0.0, "d", "  " + must("Direct access without tunnel: Settings → Security → Panel access (asks for your password).")),
    (0.0, "d", "  " + must("Status: systemctl status xdc-panel") + "   ·   Remove everything: sudo bash /opt/xdc-panel/scripts/install.sh --uninstall --purge"),
    (6.0, "", None),
]

# normaliza o guião para JSON: [{wait, parts:[[cls,text]], prompt?}]
steps = []
for wait, a, b in seq:
    if wait == "prompt":
        steps.append({"wait": 0.0, "parts": [["", b]], "prompt": True})
        continue
    parts = a if isinstance(a, list) else ([[a, b]] if b is not None else [])
    steps.append({"wait": wait, "parts": [list(p) for p in parts]})

CMD = f"curl -fsSL {INSTALL_URL} | sudo bash"
PAGE = f"""<!doctype html><meta charset=utf-8><style>
html,body{{margin:0;height:100%;background:#07090A}}
body{{display:flex;align-items:center;justify-content:center;font:14.5px/1.5 'Cascadia Mono','Cascadia Code',Consolas,monospace;color:#ECEFEC}}
.win{{width:1200px;height:740px;border:1px solid #2B3338;border-radius:14px;background:#0B0E10;box-shadow:0 30px 80px rgba(0,0,0,.6),0 0 0 1px rgba(223,189,114,.06);overflow:hidden;display:flex;flex-direction:column}}
.bar{{height:40px;display:flex;align-items:center;gap:8px;padding:0 16px;border-bottom:1px solid #1E2529;background:#0D1113;position:relative}}
.bar i{{width:12px;height:12px;border-radius:50%;background:#2B3338}}
.bar span{{position:absolute;left:0;right:0;text-align:center;color:#8C9699;font:600 13px 'Segoe UI',sans-serif;letter-spacing:.2px}}
.bar b{{position:absolute;right:16px;color:#DFBD72;font:700 11px 'Segoe UI',sans-serif;letter-spacing:2px}}
pre{{margin:0;padding:18px 22px;flex:1;white-space:pre-wrap;word-break:break-all;overflow:hidden}}
.p{{color:#9DC9B2}}.h{{color:#DFBD72}}.b{{color:#7FA7F5;font-weight:700}}.g{{color:#7FD3A0;font-weight:700}}.w{{font-weight:700;color:#FFFFFF}}.d{{color:#7C8689}}.gb{{color:#7FD3A0;font-weight:700;display:inline-block;transform:scaleY(1.5);transform-origin:50% 55%}}
.cur{{display:inline-block;width:.6em;height:1.15em;vertical-align:-.2em;background:#DFBD72;animation:bl 1s steps(1) infinite}}
@keyframes bl{{50%{{opacity:0}}}}
</style>
<div class=win><div class=bar><i></i><i></i><i></i><span>{USER}@demo-server: ~</span><b>REPLAY</b></div><pre id=t></pre></div>
<script>
const T=document.getElementById('t'), steps={json.dumps(steps, ensure_ascii=False)}, cmd={json.dumps(CMD)};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const cur=document.createElement('span'); cur.className='cur';
function add(cls,text){{const s=document.createElement('span'); if(cls) s.className=cls; s.textContent=text; T.insertBefore(s,cur); T.scrollTop=T.scrollHeight;}}
(async()=>{{
  T.appendChild(cur);
  const ps=()=>{{add('p','{USER}@demo-server'); add('','\u003a'); add('h','~'); add('','$ ');}};
  ps(); await sleep(900);
  for(const ch of cmd){{add('',ch); await sleep(ch===' '?55:22);}}
  await sleep(700); add('','\\n');
  for(const s of steps){{
    await sleep(s.wait*1000);
    for(const [c,x] of s.parts) add(c,x);
    if(s.prompt){{await sleep(1500); add('','\\n'); continue;}}
    if(s.parts.length) add('','\\n');
  }}
  ps(); window.__done=true;
}})();
</script>"""


def main():
    work = Path(tempfile.mkdtemp(prefix="keel-installer-"))
    page_file = work / "installer.html"
    page_file.write_text(PAGE, encoding="utf-8")
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge", headless=True)
        except Exception:
            browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": W, "height": H}, record_video_dir=str(work / "video"),
                                  record_video_size={"width": W, "height": H}, device_scale_factor=1)
        page = ctx.new_page()
        t0 = time.time()
        page.goto(page_file.as_uri())
        page.wait_for_function("window.__done === true", timeout=120000)
        page.wait_for_timeout(5000)
        video = page.video
        ctx.close()
        webm = Path(video.path())
        browser.close()
    gif = convert(webm, "installer", 0.4)
    print(f"installer: {gif.stat().st_size / 1e6:.1f} MB gif · {PRODUCT} v{VERSION} ({COMMIT}) · clone {FETCH}")


if __name__ == "__main__":
    main()
