#!/usr/bin/env python3
"""Gera os SVG da documentação do XDC Keel (docs/assets/v1/*.svg) com a identidade X Delta Core.

Reaproveita o gerador do perfil (xdc_style.py e build_assets.py, copiados para esta pasta) e escreve
numa pasta versionada: quando o visual mudar, sobe-se VERSION e atualizam-se os caminhos nos .md,
para que nenhum browser ou a cache de imagens do GitHub mostre uma versão antiga.

Cada SVG existe em inglês (-en) e em português de Portugal (-pt). Todos são validados com
xml.dom.minidom antes de serem escritos.

    python docs/brand/tools/build_docs_assets.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from xml.dom import minidom

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_assets import (FADE, TAU, bob, fade, icosahedron, iso_slab, octahedron,  # noqa: E402
                          orbit_lines, wireframe, emblem_radar)
from docs_i18n import available, pick  # noqa: E402
from xdc_style import (BG, CARD, CARD2, EDGE, EDGE2, GOLD, GOLD_D, GOLD_L, GREEN, MUTED,  # noqa: E402
                       SANS, SERIF, MONO, SOFT, TXT, anim, card, doc, esc, gold_defs, n, n2, pill, text_w)

VERSION = "v1"
OUT = HERE.parents[1] / "assets" / VERSION
PANEL_VERSION = "0.9.1"
_count = {"n": 0, "kb": 0.0}


def write(name: str, svg: str) -> None:
    minidom.parseString(svg.encode("utf-8"))          # falha aqui se o XML estiver partido (ex.: & sem esc)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(svg, encoding="utf-8")
    _count["n"] += 1
    _count["kb"] += len(svg.encode()) / 1024


def t(x, y, s, size, weight=400, fill=TXT, family=SANS, extra=""):
    return (f'<text x="{n(x)}" y="{n(y)}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}"{extra}>{esc(s)}</text>')


# ───────────────────────── ícones (traço 1.6, centrados em 0,0, ~16 px) ─────────────────────────
IC = {
    "pulse": '<path d="M-8 0h4l2.5-6 3.5 12 2.5-6H8"/>',
    "server": '<rect x="-7.5" y="-7" width="15" height="6" rx="1.5"/><rect x="-7.5" y="1" width="15" height="6" rx="1.5"/><path d="M-4.5-4h.01M-4.5 4h.01"/>',
    "globe": '<circle r="7.5"/><path d="M-7.5 0h15M0-7.5c3 3 3 12 0 15M0-7.5c-3 3-3 12 0 15"/>',
    "plug": '<path d="M-3-8v4M3-8v4M-5.5-4h11v3a5.5 5.5 0 0 1-11 0zM0 4.5V8"/>',
    "db": '<ellipse cy="-5" rx="7" ry="2.8"/><path d="M-7-5v10c0 1.5 3 2.8 7 2.8s7-1.3 7-2.8V-5M-7 0c0 1.5 3 2.8 7 2.8S7 1.5 7 0"/>',
    "box": '<path d="M0-8 7-4v8L0 8l-7-4v-8z"/><path d="M-7-4 0 0l7-4M0 0v8"/>',
    "lock": '<rect x="-6.5" y="-1.5" width="13" height="9.5" rx="2"/><path d="M-4-1.5V-4a4 4 0 0 1 8 0v2.5"/>',
    "shield": '<path d="M0-8 6.5-5.5V0c0 4-2.8 6.6-6.5 8C-3.7 6.6-6.5 4-6.5 0v-5.5z"/><path d="m-2.8 0 2 2 3.6-3.8"/>',
    "terminal": '<rect x="-8" y="-6.5" width="16" height="13" rx="2"/><path d="m-4.5-2 3 2.5-3 2.5M1 3.5h4"/>',
    "archive": '<rect x="-8" y="-7" width="16" height="4.5" rx="1"/><path d="M-6.5-2.5V7h13v-9.5M-2.5 1h5"/>',
    "download": '<path d="M0-7v10M-4.5-1.5 0 3l4.5-4.5M-7 7h14"/>',
    "grid": ('<rect x="-7" y="-7" width="6" height="6" rx="1.5"/><rect x="1" y="-7" width="6" height="6" rx="1.5"/>'
             '<rect x="-7" y="1" width="6" height="6" rx="1.5"/><rect x="1" y="1" width="6" height="6" rx="1.5"/>'),
    "doc": '<path d="M-5.5-8h7l4 4v12h-11z"/><path d="M-2.5-1h5M-2.5 3h5"/>',
    "github": ('<path d="M0-8a8 8 0 0 0-2.5 15.6c.4.1.5-.2.5-.4V5.8c-2.2.5-2.7-1-2.7-1-.4-.9-.9-1.2-.9-1.2-.7-.5.1-.5.1-.5'
               '.8.1 1.2.8 1.2.8.7 1.2 1.9.9 2.4.7.1-.5.3-.9.5-1.1-1.8-.2-3.6-.9-3.6-3.9 0-.9.3-1.6.8-2.1-.1-.2-.4-1 .1-2.1'
               ' 0 0 .7-.2 2.2.8a7.6 7.6 0 0 1 4 0c1.5-1 2.2-.8 2.2-.8.4 1.1.2 1.9.1 2.1.5.6.8 1.3.8 2.1 0 3.1-1.9 3.7-3.6 3.9'
               '.3.3.5.8.5 1.5v2.2c0 .2.1.5.6.4A8 8 0 0 0 0-8z"/>'),
}


def icon(key, x, y, scale=1.0, color=GOLD, width=1.6):
    return (f'<g transform="translate({n(x)} {n(y)}) scale({scale})" stroke="{color}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round" fill="none">{IC[key]}</g>')


# ───────────────────────── textos ─────────────────────────
L = {
    "en": {
        "pill": f"SELF-HOSTED · LINUX · v{PANEL_VERSION}",
        "kicker": "MANAGEMENT PANEL FOR LINUX SERVERS",
        "line1": "Your whole server on one screen. Installed on the",
        "line2a": "machine itself, it never changes anything ",
        "line2b": "without you.",
        "facts": ["Python · FastAPI", "systemd", "Source-available"],
        "head_alt": "XDC Keel — management panel for Linux servers, installed on the machine itself. It never changes anything without your confirmation.",
        "btn": {"install": "Install", "features": "Features", "security": "Security"},
        "foot_kicker": "MANAGEMENT PANEL FOR LINUX SERVERS",
        "foot_row": ["Monitoring", "Deploys", "Domains", "Backups"],
        "foot_by": "X Delta Core  ·  Faro, Portugal  ·  XDC Source-Available License 1.0",
        "foot_alt": "XDC Keel by X Delta Core. Faro, Portugal. XDC Source-Available License 1.0.",
    },
    "pt": {
        "pill": f"AUTOALOJADO · LINUX · v{PANEL_VERSION}",
        "kicker": "PAINEL DE GESTÃO PARA SERVIDORES LINUX",
        "line1": "O teu servidor num só ecrã. Instalado na própria",
        "line2a": "máquina, nunca altera nada ",
        "line2b": "sem ti.",
        "facts": ["Python · FastAPI", "systemd", "Source-available"],
        "head_alt": "XDC Keel — painel de gestão para servidores Linux, instalado na própria máquina. Nunca altera nada sem a tua confirmação.",
        "btn": {"install": "Instalar", "features": "Funcionalidades", "security": "Segurança"},
        "foot_kicker": "PAINEL DE GESTÃO PARA SERVIDORES LINUX",
        "foot_row": ["Monitorização", "Deploys", "Domínios", "Backups"],
        "foot_by": "X Delta Core  ·  Faro, Portugal  ·  XDC Source-Available License 1.0",
        "foot_alt": "XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0.",
    },
}

SECTIONS = {
    "en": [("What it is", "FOR WHOM AND WHY"), ("Features in motion", "RECORDED FROM THE PANEL"),
           ("Everything it manages", "ONE PANEL, TEN AREAS"), ("Requirements", "BEFORE YOU START"),
           ("Install", "ONE COMMAND"), ("First steps", "FROM THE TUNNEL TO THE FIRST PROJECT"),
           ("Security model", "ON THE SERVER, WITH YOUR CONFIRMATION"), ("Update and uninstall", "KEEPING IT CURRENT, OR REMOVING IT"),
           ("FAQ", "SHORT ANSWERS"), ("Vigil", "IN DEVELOPMENT"), ("Licence", "SOURCE-AVAILABLE")],
    "pt": [("O que é", "PARA QUEM E PORQUÊ"), ("Funcionalidades em movimento", "GRAVADO NO PRÓPRIO PAINEL"),
           ("Tudo o que gere", "UM PAINEL, DEZ ÁREAS"), ("Requisitos", "ANTES DE COMEÇAR"),
           ("Instalar", "UM COMANDO"), ("Primeiros passos", "DO TÚNEL AO PRIMEIRO PROJETO"),
           ("Modelo de segurança", "NO SERVIDOR, COM A TUA CONFIRMAÇÃO"), ("Atualizar e desinstalar", "MANTER EM DIA, OU REMOVER"),
           ("Perguntas frequentes", "RESPOSTAS CURTAS"), ("Vigil", "EM DESENVOLVIMENTO"), ("Licença", "SOURCE-AVAILABLE")],
}

FEATURES = {  # (chave, ícone, título, 2 linhas) — tudo tirado do README e do CHANGELOG
    "en": [("overview", "pulse", "Overview and monitoring", ["CPU, memory, disk, network and load in", "live charts, alerts and site visits."]),
           ("server", "server", "Server", ["Processes, hardware, tuning profiles,", "maintenance, scheduled tasks, SSH, uptime."]),
           ("sites", "globe", "Sites and apps", ["Static, Node.js, PHP, Python, Docker and", "ASP.NET from GitHub, with rollback."]),
           ("apis", "plug", "Protected APIs", ["Gateway with keys, scopes, rate limits", "and per-user isolation."]),
           ("db", "db", "Databases", ["PostgreSQL and MariaDB: tables, SQL", "console, users and scheduled backups."]),
           ("containers", "box", "Containers and services", ["Docker, Compose stacks, a catalog of", "ready containers, systemd services."]),
           ("domains", "lock", "Domains and SSL", ["Cloudflare or wildcard, Cloudflare Tunnel,", "subdomains in one step, Let's Encrypt."]),
           ("network", "shield", "Network and firewall", ["UFW and firewalld, exposed ports,", "Fail2ban and a recommended setup."]),
           ("console", "terminal", "Console", ["A real terminal and an SFTP-style", "file browser, audited, admin only."]),
           ("backups", "archive", "Backups", ["Encrypted, incremental copies (restic) to", "the cloud, another disk or server."])],
    "pt": [("overview", "pulse", "Visão geral e monitorização", ["CPU, memória, disco, rede e carga em", "gráficos ao vivo, alertas e visitas."]),
           ("server", "server", "Servidor", ["Processos, hardware, perfis de ajuste,", "manutenção, tarefas, SSH, disponibilidade."]),
           ("sites", "globe", "Sites e aplicações", ["Estáticos, Node.js, PHP, Python, Docker e", "ASP.NET a partir do GitHub, com rollback."]),
           ("apis", "plug", "APIs protegidas", ["Gateway com chaves, âmbitos, limites", "de pedidos e isolamento por utilizador."]),
           ("db", "db", "Bases de dados", ["PostgreSQL e MariaDB: tabelas, consola", "SQL, utilizadores e backups agendados."]),
           ("containers", "box", "Containers e serviços", ["Docker, stacks Compose, um catálogo de", "containers prontos, serviços systemd."]),
           ("domains", "lock", "Domínios e SSL", ["Cloudflare ou wildcard, Cloudflare Tunnel,", "subdomínios num passo, Let's Encrypt."]),
           ("network", "shield", "Rede e firewall", ["UFW e firewalld, portas expostas,", "Fail2ban e uma configuração recomendada."]),
           ("console", "terminal", "Consola", ["Um terminal real e um navegador de", "ficheiros tipo SFTP, auditado, só admin."]),
           ("backups", "archive", "Backups", ["Cópias cifradas e incrementais (restic) para", "a nuvem, outro disco ou outro servidor."])],
}

FLOWS = {  # (chave, título, descrição, gravado?)
    "en": [("install", "Install and first login", "The installer runs on the server; the first visit creates the administrator with the setup key.", "replay"),
           ("overview", "Overview and monitoring", "Live CPU, memory, disk and network charts that slide as each new sample arrives.", "yes"),
           ("deploy", "Deploy from GitHub", "Paste a repository, check access, let the panel detect the stack and choose how it is reached.", "yes"),
           ("domains", "Domains and HTTPS", "Main domains, certificates, the domains already served on the server and the Cloudflare token guide.", "yes"),
           ("firewall", "Firewall and Docker", "Protection score, exposed surface and recommended actions; Docker is installed from the panel.", "yes"),
           ("console", "Web terminal and files", "A real terminal and a file browser in the browser, for administrators, recorded in the audit log.", "stills"),
           ("backups", "Backups", "Backup engine, automatic tasks and destinations: a local disk, another server or the cloud.", "yes")],
    "pt": [("install", "Instalação e primeiro acesso", "O instalador corre no servidor; a primeira visita cria o administrador com a chave de instalação.", "replay"),
           ("overview", "Visão geral e monitorização", "Gráficos de CPU, memória, disco e rede ao vivo, que deslizam a cada nova amostra.", "yes"),
           ("deploy", "Deploy a partir do GitHub", "Cola um repositório, confirma o acesso, o painel deteta a stack e escolhes como se acede.", "yes"),
           ("domains", "Domínios e HTTPS", "Domínios principais, certificados, os domínios já servidos no servidor e o guia do token Cloudflare.", "yes"),
           ("firewall", "Firewall e Docker", "Nota de proteção, superfície exposta e ações recomendadas; o Docker instala-se pelo painel.", "yes"),
           ("console", "Terminal web e ficheiros", "Um terminal real e um navegador de ficheiros no browser, só para administradores, auditados.", "stills"),
           ("backups", "Backups", "Motor de cópias, tarefas automáticas e destinos: um disco local, outro servidor ou a nuvem.", "yes")],
}

PAGES = {  # cabeçalhos dos outros documentos: (kicker, título, palavra em itálico dourado, subtítulo)
    "en": {"changelog": ("XDC KEEL · CHANGELOG", "What changed,", "version by version.", "Latest first. SemVer 0.MINOR.PATCH during the 0.x phase."),
           "contributing": ("XDC KEEL · CONTRIBUTING", "Propose an", "improvement.", "Pull requests, the CLA, automatic tests and the author's review."),
           "cla": ("XDC KEEL · CLA", "Contributor", "agreement.", "Sign it once, in the pull request itself."),
           "roadmap": ("XDC KEEL · ROADMAP 0.9", "What comes", "next.", "Planned work for the 0.9 series."),
           "guide": ("XDC KEEL · GUIDE", "The complete", "guide.", "Every area of the panel, its configuration and its commands."),
           "translation": ("XDC KEEL · DOCUMENTATION", "Management panel", "for Linux.", "Installed on the server itself. Never changes anything without you."),
           "security": ("XDC KEEL · SECURITY", "Report it", "privately.", "How to disclose a vulnerability, and what happens next.")},
    "pt": {"changelog": ("XDC KEEL · CHANGELOG", "O que mudou,", "versão a versão.", "A mais recente primeiro. SemVer 0.MINOR.PATCH na fase 0.x."),
           "contributing": ("XDC KEEL · CONTRIBUIR", "Propor uma", "melhoria.", "Pull requests, o CLA, testes automáticos e a revisão do autor."),
           "cla": ("XDC KEEL · CLA", "Acordo de", "contribuição.", "Assina-se uma vez, no próprio pull request."),
           "roadmap": ("XDC KEEL · ROADMAP 0.9", "O que vem", "a seguir.", "Trabalho planeado para a série 0.9."),
           "guide": ("XDC KEEL · GUIA", "O guia", "completo.", "Cada área do painel, a configuração e os comandos."),
           "translation": ("XDC KEEL · DOCUMENTAÇÃO", "Painel de gestão", "para Linux.", "Instalado no próprio servidor. Nunca altera nada sem ti."),
           "security": ("XDC KEEL · SEGURANÇA", "Reporta em", "privado.", "Como comunicar uma vulnerabilidade, e o que acontece a seguir.")},
}


# ───────────────────────── marca: o X dourado ─────────────────────────
def mark(x, y, s=1.0):
    """O X de web/brand/xdc-mark.svg (mesmos traços e gradiente), centrado em x,y; s=1 dá ~32 px de altura."""
    k = 0.042 * s
    return ('<defs><linearGradient id="markg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f3dfa9"/>'
            '<stop offset=".5" stop-color="#cfa95f"/><stop offset="1" stop-color="#9a7532"/></linearGradient></defs>'
            f'<g transform="translate({n(x)} {n(y)}) scale({k:.4f}) translate(-500 -502)" fill="url(#markg)">'
            '<path d="M153 160H372L498 343L615 493L868 845H645L507 640L393 500Z"/>'
            '<path d="M642 160H850L627 471L522 338Z"/><path d="M377 520L490 653L363 845H142Z"/></g>')


def keel_title(x, y, size, anchor="start"):
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    return (f'<text x="{n(x)}" y="{n(y)}"{a} font-family="{SANS}" font-size="{size}" font-weight="800" '
            f'letter-spacing="{n(-size * 0.032)}" fill="{TXT}">XDC <tspan font-family="{SERIF}" font-style="italic" '
            f'font-weight="500" fill="url(#shine)">Keel</tspan></text>')


SHINE = (f'<linearGradient id="shine" x1="0" x2="1" gradientUnits="objectBoundingBox">'
         f'<stop offset="0" stop-color="{GOLD_D}"/><stop offset=".45" stop-color="{GOLD}"/>'
         f'<stop offset=".55" stop-color="#FFF1CF"/><stop offset=".65" stop-color="{GOLD}"/><stop offset="1" stop-color="{GOLD_D}"/>'
         f'<animateTransform attributeName="gradientTransform" type="translate" values="-1 0;1 0" dur="5s" repeatCount="indefinite"/>'
         f'</linearGradient>')


# ───────────────────────── header ─────────────────────────
def header(lang):
    s = pick(L, lang, "L")
    W, H = 1200, 460
    cx, cy = 930, 226
    iv, ie = icosahedron()
    ov, oe = octahedron(0.5)
    solid = wireframe(iv, ie, cx, cy, 138, 72, 26,
                      lambda q: (0.38 + 0.18 * math.sin(TAU * q), TAU * q, 0.1 * math.sin(2 * TAU * q)),
                      GOLD, 1.5, op=(0.08, 0.95), dot_r=2.8)
    core = wireframe(ov, oe, cx, cy, 138, 72, 26, lambda q: (0.5, -2 * TAU * q, 0.3), "#FFFFFF", 1, op=(0.04, 0.4))
    p, _ = pill(72, 64, s["pill"], GREEN, pulse=True)
    fx, fparts = 72, []
    for i, f in enumerate(s["facts"]):
        if i:
            fparts.append(f'<rect x="{n(fx + 2)}" y="383" width="6" height="6" fill="{GOLD}" transform="rotate(45 {n(fx + 5)} 386)"/>')
            fx += 22
        fparts.append(t(fx, 391, f, 15, 500, MUTED))
        fx += text_w(f, 15, factor=0.55) + 16
    text = (fade(0, p)
            + fade(1, keel_title(68, 188, 92))
            + fade(2, t(73, 228, s["kicker"], 13.5, 700, GOLD, extra=' letter-spacing="3.6"'))
            + fade(3, t(72, 288, s["line1"], 29, 600, extra=' letter-spacing="-.4"')
                   + f'<text x="72" y="328" font-family="{SANS}" font-size="29" font-weight="600" letter-spacing="-.4" fill="{TXT}">'
                     f'{esc(s["line2a"])}<tspan font-family="{SERIF}" font-style="italic" font-weight="500" font-size="33" fill="url(#shine)">'
                     f'{esc(s["line2b"])}</tspan></text>')
            + fade(4, "".join(fparts)))
    defs = ("<defs>" + f'<radialGradient id="glow"><stop offset="0" stop-color="{GOLD}" stop-opacity=".16"/>'
            f'<stop offset=".55" stop-color="{GOLD}" stop-opacity=".035"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
            + SHINE + gold_defs() + f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="22"/></clipPath></defs>')
    body = (defs + card(W, H, 22, BG) + '<g clip-path="url(#frame)">'
            + f'<circle cx="{cx}" cy="{cy}" r="340" fill="url(#glow)"/>'
            + orbit_lines(780, 236, [(640, 150, -7, 30), (520, 118, 5, 22), (300, 64, -16, 14)])
            + core + solid + text
            + f'<rect x="0" y="{H - 1.5}" width="{W}" height="1.5" fill="url(#goldH)" opacity=".7"/></g>')
    write(f"header-{lang}.svg", doc(W, H, s["head_alt"], body, FADE, serif=True))


# ───────────────────────── botões ─────────────────────────
def button(lang, key, ic, primary=False):
    label = pick(L, lang, "L")["btn"][key]
    size, H = 15, 52
    w = int(text_w(label, size, 0.3) + 86)
    fill, col, stroke = (GOLD, "#14110A", GOLD) if primary else (CARD, TXT, EDGE2)
    body = (f'<rect x=".75" y=".75" width="{w - 1.5}" height="{H - 1.5}" rx="{H / 2 - 1}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
            + icon(ic, 26, H / 2, 1, col if primary else GOLD)
            + t(46, H / 2 + 5.5, label, size, 700, col)
            + f'<g transform="translate({w - 28} {H / 2})" stroke="{col}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
              f'<path d="M-5 0h9M0-4.5l4.5 4.5-4.5 4.5"><animateTransform attributeName="transform" type="translate" '
              f'values="0 0;3 0;0 0" dur="2.2s" repeatCount="indefinite"/></path></g>')
    write(f"btn-{key}-{lang}.svg", doc(w, H, label, body))


# ───────────────────────── títulos de secção ─────────────────────────
def section(lang, idx, title, kicker):
    W, H = 1200, 104
    tw = text_w(title, 34, -0.5, 0.56)
    lx = 4 + tw + 28
    body = ("<defs>" + gold_defs()
            + f'<linearGradient id="fade" x1="0" x2="1"><stop offset="0" stop-color="{EDGE2}"/>'
              f'<stop offset="1" stop-color="{EDGE2}" stop-opacity="0"/></linearGradient></defs>'
            + f'<text x="4" y="30" font-family="{SANS}" font-size="13" font-weight="700" letter-spacing="3.2" fill="{GOLD}">'
              f'{idx:02d}<tspan fill="{EDGE2}">  ——  </tspan><tspan fill="{MUTED}">{esc(kicker)}</tspan></text>'
            + t(2, 78, title, 34, 700, extra=' letter-spacing="-.5"')
            + f'<rect x="{n(lx)}" y="67" width="{n(W - lx - 4)}" height="1" fill="url(#fade)"/>'
            + f'<rect x="{n(lx)}" y="66.5" width="140" height="2" fill="url(#goldH)">{anim("x", 6, [n(lx - 140), W])}</rect>')
    write(f"sec-{idx:02d}-{lang}.svg", doc(W, H, f"{idx:02d} — {title}", body))


# ───────────────────────── cartões de funcionalidade (2 por linha) ─────────────────────────
def feature(lang, i, key, ic, title, lines):
    W, H = 590, 150
    body = ("<defs>" + gold_defs() + f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="18"/></clipPath></defs>'
            + card(W, H, 18, CARD, EDGE) + '<g clip-path="url(#frame)">'
            + f'<rect x="26" y="30" width="60" height="60" rx="14" fill="{GOLD}" fill-opacity=".07" stroke="{GOLD}" stroke-opacity=".35"/>'
            + f'<rect x="26" y="30" width="60" height="60" rx="14" fill="{GOLD}" fill-opacity="0">{anim("fill-opacity", 4, [0, 0.12, 0], begin=-i * 0.4)}</rect>'
            + icon(ic, 56, 60, 1.55)
            + t(108, 50, f"{i + 1:02d}", 11, 700, GOLD, extra=' letter-spacing="2.6"')
            + t(107, 80, title, 21, 800, extra=' letter-spacing="-.3"')
            + "".join(t(108, 106 + k * 21, ln, 14, 400, MUTED) for k, ln in enumerate(lines))
            + f'<rect x="0" y="0" width="{W}" height="1.5" fill="url(#goldH)" opacity=".45">{anim("x", 9, [-W, W], begin=-i * 0.9)}</rect></g>')
    write(f"feat-{key}-{lang}.svg", doc(W, H, f"{title}: {' '.join(lines)}", body))


# ───────────────────────── legenda de cada GIF ─────────────────────────
def flow_caption(lang, i, key, title, desc, state):
    W, H = 1200, 96
    tag = pick({"en":{"yes": "RECORDED", "replay": "INSTALLER REPLAY · LOGIN RECORDED", "stills": "SCREENSHOTS FROM 0.9"},
           "pt": {"yes": "GRAVADO", "replay": "INSTALADOR REPRODUZIDO · ACESSO GRAVADO", "stills": "CAPTURAS DA 0.9"}}, lang, "flow_tag")[state]
    col = GREEN if state == "yes" else GOLD
    sp, sw = pill(0, 0, tag, col, 11, h=26)
    body = ("<defs>" + gold_defs() + "</defs>"
            + f'<text x="4" y="40" font-family="{SERIF}" font-style="italic" font-size="30" fill="{GOLD}">{i:02d}</text>'
            + t(56, 40, title, 23, 800, extra=' letter-spacing="-.3"')
            + t(57, 70, desc, 14.5, 400, MUTED)
            + f'<g transform="translate({n(W - 4 - sw)} 18)">{sp}</g>'
            + f'<rect x="4" y="{H - 2}" width="{W - 8}" height="1" fill="{EDGE}"/>'
            + f'<rect x="4" y="{H - 2.5}" width="120" height="2" fill="url(#goldH)">{anim("x", 7, [-120, W], begin=-i)}</rect>')
    write(f"flow-{key}-{lang}.svg", doc(W, H, f"{i:02d} — {title}. {desc}", body))


# ───────────────────────── cartão de gravação em falta ─────────────────────────
def placeholder(lang, key, title):
    W, H = 1200, 300
    s = {"en": ("RECORDING PENDING", "This flow has not been recorded yet.",
                "It needs a Linux test server with demo data; the panel's development machine runs Windows,",
                "where the terminal and file browser are disabled. A still from an earlier version follows."),
         "pt": ("GRAVAÇÃO POR FAZER", "Este fluxo ainda não foi gravado.",
                "Precisa de um servidor Linux de teste com dados de demonstração; a máquina de desenvolvimento",
                "corre Windows, onde o terminal e os ficheiros estão desligados. Segue uma captura de uma versão anterior.")}[lang]
    if key == "install":
        s = {"en": ("INSTALLER NOT RECORDED", "The installer itself has not been recorded yet.",
                    "It runs in a terminal on a Linux server. The GIF below starts at the next step: the first visit",
                    "to the panel, where the setup key creates the administrator."),
             "pt": ("INSTALADOR POR GRAVAR", "O instalador em si ainda não foi gravado.",
                    "Corre num terminal de um servidor Linux. O GIF abaixo começa no passo seguinte: a primeira",
                    "visita ao painel, onde a chave de instalação cria o administrador.")}[lang]
    sp, sw = pill(0, 0, s[0], GOLD, 11.5, pulse=True)
    term = (f'<g transform="translate(860 70)"><rect width="290" height="170" rx="12" fill="{BG}" stroke="{EDGE2}"/>'
            + "".join(f'<circle cx="{18 + k * 14}" cy="18" r="4" fill="{EDGE2}"/>' for k in range(3))
            + f'<text x="18" y="62" font-family="{MONO}" font-size="13" fill="{GREEN}">$</text>'
            + f'<rect x="34" y="51" width="9" height="15" fill="{GOLD}">{anim("opacity", 1.1, [1, 1, 0, 0])}</rect>'
            + "".join(f'<rect x="18" y="{86 + k * 20}" width="{w}" height="7" rx="3.5" fill="{SOFT}" fill-opacity=".12"/>'
                      for k, w in enumerate((210, 160, 236, 120)))
            + '</g>')
    body = ("<defs>" + gold_defs() + f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="20"/></clipPath></defs>'
            + f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="20" fill="{CARD}" stroke="{GOLD}" stroke-opacity=".55" '
              f'stroke-width="1.5" stroke-dasharray="8 7">{anim("stroke-dashoffset", 3, [0, -30])}</rect>'
            + '<g clip-path="url(#frame)">'
            + f'<g transform="translate(56 52)">{sp}</g>'
            + t(56, 132, s[1], 26, 800, extra=' letter-spacing="-.4"')
            + t(57, 172, s[2], 15, 400, SOFT) + t(57, 196, s[3], 15, 400, SOFT)
            + t(57, 246, title.upper(), 11.5, 700, MUTED, extra=' letter-spacing="2.4"')
            + term + "</g>")
    write(f"pending-{key}-{lang}.svg", doc(W, H, f"{s[0]}: {title}. {s[1]} {s[2]} {s[3]}", body))


# ───────────────────────── Vigil ─────────────────────────
def vigil(lang):
    W, H = 1200, 270
    s = pick({"en": ("DESKTOP AND MOBILE APP · IN DEVELOPMENT", "Vigil",
                ["The companion app for XDC Keel: your servers always in view on",
                 "macOS, Windows and Android (iOS later), over an encrypted channel."],
                ["macOS · Windows", "Android", "QR pairing"], "IN DEVELOPMENT"),
         "pt": ("APP DESKTOP E MOBILE · EM DESENVOLVIMENTO", "Vigil",
                ["A app companheira do XDC Keel: os teus servidores sempre à vista no",
                 "macOS, Windows e Android (iOS mais tarde), por um canal cifrado."],
                ["macOS · Windows", "Android", "Emparelhamento por QR"], "EM DESENVOLVIMENTO")}, lang, "vigil")
    tg, tx = "", 268
    for tag in s[3]:
        p, w = pill(tx, 196, tag, SOFT, 11.5, dot=False, fill_op=0.03, h=26)
        tg += p
        tx += w + 8
    sp, sw = pill(0, 0, s[4], GOLD, pulse=True)
    em = emblem_radar(150, 142)
    text = (t(268, 66, s[0], 11.5, 700, GOLD, extra=' letter-spacing="3"')
            + t(266, 112, s[1], 36, 800, extra=' letter-spacing="-1"')
            + "".join(t(268, 146 + i * 25, ln, 16, 400, SOFT) for i, ln in enumerate(s[2])))
    defs = ("<defs>" + gold_defs()
            + f'<radialGradient id="eg"><stop offset="0" stop-color="{GOLD}" stop-opacity=".14"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
            + f'<linearGradient id="sweep" x1="0" x2="1"><stop offset="0" stop-color="{GOLD}" stop-opacity=".45"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></linearGradient>'
            + f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="20"/></clipPath>'
            + '<clipPath id="em"><rect x="24" y="24" width="222" height="222" rx="16"/></clipPath></defs>')
    body = (defs + card(W, H) + '<g clip-path="url(#frame)">'
            + f'<rect x="24" y="24" width="222" height="222" rx="16" fill="{CARD2}" stroke="{EDGE}"/>'
            + f'<g clip-path="url(#em)"><circle cx="135" cy="135" r="120" fill="url(#eg)"/><g transform="translate(-15 -7)">{em}</g></g>'
            + fade(0, text) + fade(1, tg) + fade(2, f'<g transform="translate({n(W - 40 - sw)} 36)">{sp}</g>')
            + f'<rect x="0" y="0" width="{W}" height="1.5" fill="url(#goldH)" opacity=".5">{anim("x", 8, [-W, W])}</rect></g>')
    write(f"vigil-{lang}.svg", doc(W, H, f"{s[1]} — {s[0]}. {' '.join(s[2])}", body, FADE))


# ───────────────────────── cabeçalho de página (CHANGELOG, CONTRIBUTING, …) ─────────────────────────
def page_header(lang, key):
    kicker, a, b, sub = pick(PAGES, lang, "PAGES")[key]
    W, H = 1200, 250
    cx, cy = 1030, 125
    ov, oe = octahedron(0.62)
    solid = wireframe(ov, oe, cx, cy, 120, 48, 20, lambda q: (0.55, TAU * q, 0.2), GOLD, 1.4, op=(0.1, 0.95), dot_r=2.4)
    body = ("<defs>" + SHINE + gold_defs()
            + f'<radialGradient id="glow"><stop offset="0" stop-color="{GOLD}" stop-opacity=".15"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
            + f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="20"/></clipPath></defs>'
            + card(W, H, 20, BG) + '<g clip-path="url(#frame)">'
            + f'<circle cx="{cx}" cy="{cy}" r="200" fill="url(#glow)"/>'
            + orbit_lines(900, 130, [(420, 90, -6, 26), (300, 60, 8, 18)], seed=7) + solid
            + fade(0, mark(74, 70, 0.75) + t(100, 76, kicker, 12.5, 700, GOLD, extra=' letter-spacing="3.4"'))
            + fade(1, f'<text x="56" y="150" font-family="{SANS}" font-size="46" font-weight="800" letter-spacing="-1.4" fill="{TXT}">'
                      f'{esc(a)} <tspan font-family="{SERIF}" font-style="italic" font-weight="500" fill="url(#shine)">{esc(b)}</tspan></text>')
            + fade(2, t(58, 192, sub, 16, 400, MUTED))
            + f'<rect x="0" y="{H - 1.5}" width="{W}" height="1.5" fill="url(#goldH)" opacity=".7"/></g>')
    write(f"page-{key}-{lang}.svg", doc(W, H, f"{kicker} — {a} {b} {sub}", body, FADE, serif=True))


# ───────────────────────── rodapé ─────────────────────────
def footer(lang):
    s = pick(L, lang, "L")
    W, H = 1200, 260
    sep = f'  <tspan fill="{GOLD}">·</tspan>  '
    body = ("<defs>" + SHINE + gold_defs()
            + f'<radialGradient id="glow"><stop offset="0" stop-color="{GOLD}" stop-opacity=".12"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
            + f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="20"/></clipPath></defs>'
            + card(W, H, 20, BG) + '<g clip-path="url(#frame)">'
            + '<ellipse cx="600" cy="112" rx="460" ry="120" fill="url(#glow)"/>'
            + orbit_lines(600, 130, [(585, 116, 0, 40)], seed=4)
            + mark(600, 46, 0.7)
            + keel_title(600, 118, 56, "middle")
            + f'<text x="600" y="150" text-anchor="middle" font-family="{SANS}" font-size="13" font-weight="700" letter-spacing="3.6" fill="{SOFT}">{esc(s["foot_kicker"])}</text>'
            + f'<text x="600" y="178" text-anchor="middle" font-family="{SANS}" font-size="14" fill="{MUTED}">{sep.join(esc(x) for x in s["foot_row"])}</text>'
            + f'<line x1="380" y1="200" x2="820" y2="200" stroke="{EDGE2}"/>'
            + f'<text x="600" y="228" text-anchor="middle" font-family="{SANS}" font-size="13" font-weight="600" fill="{SOFT}">{esc(s["foot_by"])}</text>'
            + f'<rect x="0" y="0" width="{W}" height="1.5" fill="url(#goldH)" opacity=".7"/></g>')
    write(f"footer-{lang}.svg", doc(W, H, s["foot_alt"], body, serif=True))


if __name__ == "__main__":
    print(f"A gerar docs/assets/{VERSION} …")
    for lang in available():
        header(lang)
        button(lang, "install", "download", primary=True)
        button(lang, "features", "grid")
        button(lang, "security", "shield")
        for i, (title, kicker) in enumerate(pick(SECTIONS, lang, "SECTIONS"), start=1):
            section(lang, i, title, kicker)
        for i, f in enumerate(pick(FEATURES, lang, "FEATURES")):
            feature(lang, i, *f)
        for i, (key, title, desc, state) in enumerate(pick(FLOWS, lang, "FLOWS"), start=1):
            flow_caption(lang, i, key, title, desc, state)
        vigil(lang)
        for key in pick(PAGES, lang, "PAGES"):
            page_header(lang, key)
        footer(lang)
    print(f"OK: {_count['n']} SVG válidos, {_count['kb']:.0f} KB")
