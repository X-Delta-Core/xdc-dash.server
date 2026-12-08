#!/usr/bin/env python3
"""SVG das páginas de documentação do XDC Keel além do README: seletor de idioma, CHANGELOG, CONTRIBUTING,
design system, PRD e arquitetura. Complementa build_docs_assets.py (mesma identidade, mesma pasta docs/assets/v1).

Os factos desenhados aqui vêm do código: cores e medidas de web/style.css, web/xdc.css, web/glass.css, web/apple.css
e web/theme.js; arquitetura de server/; roadmap de docs/roadmap-0.9.md; emparelhamento de docs/vigil-pairing.md.
Cada SVG é validado com xml.dom.minidom antes de ser escrito (write() de build_docs_assets).

    python docs/brand/tools/build_docs_pages.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_docs_assets import (IC, PAGES, SHINE, _count, icon, keel_title, mark, page_header,  # noqa: E402
                               t, write, OUT)
from build_assets import FADE, fade  # noqa: E402
from docs_i18n import available, extra, pick  # noqa: E402
from xdc_style import (BG, CARD, CARD2, EDGE, EDGE2, GOLD, GOLD_D, GREEN, MONO, MUTED, SANS, SERIF, SOFT,  # noqa: E402
                       TXT, anim, card, doc, esc, gold_defs, n, pill, text_w)

REPO = HERE.parents[2]
UI = "-apple-system, 'Segoe UI Variable Text', 'Segoe UI', Inter, system-ui, Roboto, sans-serif"   # a pilha do painel
UIMONO = "ui-monospace, 'SF Mono', 'Cascadia Code', 'JetBrains Mono', Consolas, monospace"
RED, AMBER, BLUE = "#E58A8A", "#E6B866", "#8FB0F0"

IC.update({
    "pen": '<path d="M-6 6l1-4 8-8 3 3-8 8z"/><path d="M1-3l3 3"/>',
    "key": '<circle cx="-3" cy="2" r="4"/><path d="M0-1l6-6M3-4l2 2M5-6l1.5 1.5"/>',
    "check": '<path d="m-6 0 4 4 8-8"/>',
    "branch": '<circle cx="-4" cy="-6" r="2"/><circle cx="-4" cy="6" r="2"/><circle cx="5" cy="-2" r="2"/><path d="M-4-4v8M5 0c0 3-3 3-9 4"/>',
    "users": '<circle cx="-3" cy="-3" r="3.2"/><path d="M-9 7c0-3.5 2.7-5.5 6-5.5s6 2 6 5.5"/><path d="M3.5-5.5a3 3 0 0 1 0 5.5M6 1.5c2 .6 3 2.6 3 5.5"/>',
    "target": '<circle r="7.5"/><circle r="4"/><circle r="1" fill="currentColor"/>',
    "chart": '<path d="M-8 7h16M-5 4V0M-1 4v-7M3 4v-4M7 4v-9"/>',
    "map": '<path d="M-8-5l5-2 6 2 5-2v12l-5 2-6-2-5 2z"/><path d="M-3-7v12M3-5v12"/>',
    "phone": '<rect x="-5" y="-8" width="10" height="16" rx="2.2"/><path d="M-1.5 5h3"/>',
})


def wrap(s: str, size: float, width: float, factor=0.56) -> list[str]:
    words, lines, cur = s.split(), [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if cur and text_w(nxt, size, factor=factor) > width:
            lines.append(cur)
            cur = w
        else:
            cur = nxt
    if cur:
        lines.append(cur)
    return lines


def defs(extra=""):
    return "<defs>" + gold_defs() + extra + "</defs>"


def frame(W, H, rx=20):
    return f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="{rx}"/></clipPath>'


# ═════════════════════════ idiomas ═════════════════════════
LANGS = [("en", "EN", "English"), ("pt", "PT", "Português"), ("br", "PT-BR", "Português (Brasil)"),
         ("es", "ES", "Español"), ("fr", "FR", "Français"), ("de", "DE", "Deutsch")]


def lang_button(key, code, label, on):
    size, H = 14, 40
    cw = text_w(code, 10.5, 1.2) + 16
    w = int(16 + cw + 10 + text_w(label, size, 0.1, 0.56) + 20)
    if on:
        bg = (f'<rect x=".75" y=".75" width="{w - 1.5}" height="{H - 1.5}" rx="{H / 2 - 1}" fill="url(#lg)" stroke="{GOLD}" stroke-width="1.5"/>'
              f'<rect x="16" y="11" width="{n(cw)}" height="18" rx="9" fill="#14110A" fill-opacity=".16"/>')
        col, ccol = "#14110A", "#14110A"
        extra = (f'<linearGradient id="lg" x1="0" x2="1"><stop offset="0" stop-color="{GOLD}"/><stop offset=".5" stop-color="#F3DDA6"/>'
                 f'<stop offset="1" stop-color="{GOLD}"/><animateTransform attributeName="gradientTransform" type="translate" '
                 f'values="-1 0;1 0" dur="4s" repeatCount="indefinite"/></linearGradient>')
    else:
        bg = (f'<rect x=".75" y=".75" width="{w - 1.5}" height="{H - 1.5}" rx="{H / 2 - 1}" fill="{CARD}" stroke="{EDGE2}" stroke-width="1.5"/>'
              f'<rect x="16" y="11" width="{n(cw)}" height="18" rx="9" fill="{GOLD}" fill-opacity=".1" stroke="{GOLD}" stroke-opacity=".35"/>')
        col, ccol, extra = SOFT, GOLD, ""
    body = ("<defs>" + extra + "</defs>" + bg
            + f'<text x="{n(16 + cw / 2)}" y="24.2" text-anchor="middle" font-family="{SANS}" font-size="10.5" font-weight="800" letter-spacing="1.2" fill="{ccol}">{esc(code)}</text>'
            + t(16 + cw + 10, 25, label, size, 700, col))
    write(f"lang-{key}-{'on' if on else 'off'}.svg", doc(w, H, label + (" (current)" if on else ""), body))


# ═════════════════════════ títulos de secção com nome próprio ═════════════════════════
def sec(name, idx, title, kicker):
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
    write(f"{name}-{idx:02d}.svg", doc(W, H, f"{idx:02d} — {title}", body))


def sections(prefix, lang, items):
    for i, (title, kicker) in enumerate(items, start=1):
        sec(f"{prefix}-{lang}", i, title, kicker)


# ═════════════════════════ cartões genéricos ═════════════════════════
def step(name, i, title, lines, last=False):
    """Passo numerado (CONTRIBUTING): numeral em itálico dourado numa pastilha, título e texto."""
    W = 1200
    H = 86 + 22 * len(lines)
    body = (defs(frame(W, H, 18)) + card(W, H, 18, CARD, EDGE) + '<g clip-path="url(#frame)">'
            + f'<rect x="28" y="26" width="64" height="64" rx="32" fill="{GOLD}" fill-opacity=".08" stroke="{GOLD}" stroke-opacity=".45"/>'
            + f'<circle cx="60" cy="58" r="32" stroke="{GOLD}" stroke-opacity=".5">{anim("r", 3, [32, 40], begin=-i * 0.5)}{anim("stroke-opacity", 3, [0.45, 0], begin=-i * 0.5)}</circle>'
            + f'<text x="60" y="70" text-anchor="middle" font-family="{SERIF}" font-style="italic" font-size="34" fill="{GOLD}">{i}</text>'
            + t(120, 54, title, 21, 800, extra=' letter-spacing="-.3"')
            + "".join(t(121, 82 + k * 22, ln, 15, 400, SOFT) for k, ln in enumerate(lines))
            + f'<rect x="0" y="0" width="{W}" height="1.5" fill="url(#goldH)" opacity=".4">{anim("x", 9, [-W, W], begin=-i)}</rect></g>')
    write(f"{name}.svg", doc(W, H, f"{i}. {title}. {' '.join(lines)}", body, serif=True))


def tile(name, i, ic, title, lines):
    """Cartão de duas colunas com ícone (regras, áreas)."""
    W, H = 590, 150
    body = (defs(frame(W, H, 18)) + card(W, H, 18, CARD, EDGE) + '<g clip-path="url(#frame)">'
            + f'<rect x="26" y="30" width="60" height="60" rx="14" fill="{GOLD}" fill-opacity=".07" stroke="{GOLD}" stroke-opacity=".35"/>'
            + icon(ic, 56, 60, 1.55)
            + t(108, 50, f"{i + 1:02d}", 11, 700, GOLD, extra=' letter-spacing="2.6"')
            + t(107, 80, title, 21, 800, extra=' letter-spacing="-.3"')
            + "".join(t(108, 106 + k * 21, ln, 14, 400, MUTED) for k, ln in enumerate(lines))
            + f'<rect x="0" y="0" width="{W}" height="1.5" fill="url(#goldH)" opacity=".45">{anim("x", 9, [-W, W], begin=-i * 0.9)}</rect></g>')
    write(f"{name}.svg", doc(W, H, f"{title}: {' '.join(lines)}", body))


# ═════════════════════════ CONTRIBUTING (6 idiomas) ═════════════════════════
CONTRIB = {
    "en": {"page": ("XDC KEEL · CONTRIBUTING", "Propose an", "improvement.", "Pull requests, the CLA, automatic tests and the author's review."),
           "secs": [("How it works", "FIVE STEPS"), ("Terms", "BEFORE YOU OPEN A PULL REQUEST"), ("Development", "RUN IT ON YOUR COMPUTER"), ("Documentation visuals", "GENERATED, NOT DRAWN BY HAND")],
           "steps": [("Fork and branch", ["Fork the repository on GitHub and create a branch for your change."]),
                     ("Open a pull request to main", ["Describe what changes and why; one topic per pull request."]),
                     ("Sign the CLA once", ["A bot comments on the pull request; reply with the sentence it shows."]),
                     ("Let the tests pass", ["They run automatically on GitHub. Locally: python -m unittest discover -s tests"]),
                     ("Wait for the review", ["The author reviews, may ask for changes, and is the only one who merges.", "Nobody pushes directly to main."])],
           "terms": [("doc", "CLA and licence", ["You accept the CLA and section 4 of the licence;", "you keep authorship of your work."]),
                     ("shield", "XDC-SIG lines", ["Never remove or change them. New files get", "the line with python scripts/sign.py."]),
                     ("lock", "Security issues", ["No public issues for vulnerabilities: send", "a private message to the author."]),
                     ("box", "No new dependencies", ["Not without discussing it first: the panel", "is lightweight on purpose."]),
                     ("globe", "Languages", ["Add a column to web/i18n.js; missing strings", "fall back to Portuguese."]),
                     ("pen", "Documentation", ["English in the repository root is the", "reference; translations go in docs/<lang>/."])]},
    "pt": {"page": ("XDC KEEL · CONTRIBUIR", "Propor uma", "melhoria.", "Pull requests, o CLA, testes automáticos e a revisão do autor."),
           "secs": [("Como funciona", "CINCO PASSOS"), ("Condições", "ANTES DE ABRIRES UM PULL REQUEST"), ("Desenvolvimento", "CORRER NO TEU COMPUTADOR"), ("Visuais da documentação", "GERADOS, NÃO DESENHADOS À MÃO")],
           "steps": [("Fork e branch", ["Faz fork do repositório no GitHub e cria uma branch para a tua alteração."]),
                     ("Abre um pull request para a main", ["Descreve o que muda e porquê; um assunto por pull request."]),
                     ("Assina o CLA uma vez", ["Um bot comenta no pull request; respondes com a frase que ele mostra."]),
                     ("Deixa os testes passar", ["Correm sozinhos no GitHub. Localmente: python -m unittest discover -s tests"]),
                     ("Espera pela revisão", ["O autor revê, pode pedir alterações e é o único que aceita.", "Ninguém faz push direto para a main."])],
           "terms": [("doc", "CLA e licença", ["Aceitas o CLA e a secção 4 da licença;", "a autoria do teu trabalho continua tua."]),
                     ("shield", "Linhas XDC-SIG", ["Nunca as removas nem alteres. Ficheiros novos", "recebem a linha com python scripts/sign.py."]),
                     ("lock", "Falhas de segurança", ["Nada de issues públicas para vulnerabilidades:", "envia uma mensagem privada ao autor."]),
                     ("box", "Sem dependências novas", ["Não sem falar primeiro: o painel é leve", "de propósito."]),
                     ("globe", "Idiomas", ["Acrescenta uma coluna em web/i18n.js; o que", "faltar fica em português."]),
                     ("pen", "Documentação", ["O inglês na raiz do repositório é a", "referência; as traduções vão em docs/<idioma>/."])]},
    "br": {"page": ("XDC KEEL · CONTRIBUIR", "Proponha uma", "melhoria.", "Pull requests, o CLA, testes automáticos e a revisão do autor."),
           "secs": [("Como funciona", "CINCO PASSOS"), ("Condições", "ANTES DE ABRIR UM PULL REQUEST"), ("Desenvolvimento", "RODANDO NO SEU COMPUTADOR"), ("Visuais da documentação", "GERADOS, NÃO DESENHADOS À MÃO")],
           "steps": [("Fork e branch", ["Faça um fork do repositório no GitHub e crie uma branch para a sua mudança."]),
                     ("Abra um pull request para a main", ["Descreva o que muda e por quê; um assunto por pull request."]),
                     ("Assine o CLA uma vez", ["Um bot comenta no pull request; responda com a frase que ele mostra."]),
                     ("Deixe os testes passarem", ["Eles rodam sozinhos no GitHub. Localmente: python -m unittest discover -s tests"]),
                     ("Aguarde a revisão", ["O autor revisa, pode pedir mudanças e é o único que aceita.", "Ninguém faz push direto para a main."])],
           "terms": [("doc", "CLA e licença", ["Você aceita o CLA e a seção 4 da licença;", "a autoria do seu trabalho continua sua."]),
                     ("shield", "Linhas XDC-SIG", ["Nunca as remova nem altere. Arquivos novos", "recebem a linha com python scripts/sign.py."]),
                     ("lock", "Falhas de segurança", ["Nada de issues públicas para vulnerabilidades:", "envie uma mensagem privada ao autor."]),
                     ("box", "Sem dependências novas", ["Não sem conversar antes: o painel é leve", "de propósito."]),
                     ("globe", "Idiomas", ["Adicione uma coluna em web/i18n.js; o que", "faltar aparece em português."]),
                     ("pen", "Documentação", ["O inglês na raiz do repositório é a", "referência; as traduções ficam em docs/<idioma>/."])]},
    "es": {"page": ("XDC KEEL · CONTRIBUIR", "Propón una", "mejora.", "Pull requests, el CLA, pruebas automáticas y la revisión del autor."),
           "secs": [("Cómo funciona", "CINCO PASOS"), ("Condiciones", "ANTES DE ABRIR UN PULL REQUEST"), ("Desarrollo", "EJECÚTALO EN TU EQUIPO"), ("Visuales de la documentación", "GENERADOS, NO DIBUJADOS A MANO")],
           "steps": [("Fork y rama", ["Haz un fork del repositorio en GitHub y crea una rama para tu cambio."]),
                     ("Abre un pull request a main", ["Describe qué cambia y por qué; un tema por pull request."]),
                     ("Firma el CLA una vez", ["Un bot comenta en el pull request; responde con la frase que muestra."]),
                     ("Deja que pasen las pruebas", ["Se ejecutan solas en GitHub. En local: python -m unittest discover -s tests"]),
                     ("Espera la revisión", ["El autor revisa, puede pedir cambios y es el único que acepta.", "Nadie hace push directo a main."])],
           "terms": [("doc", "CLA y licencia", ["Aceptas el CLA y la sección 4 de la licencia;", "la autoría de tu trabajo sigue siendo tuya."]),
                     ("shield", "Líneas XDC-SIG", ["Nunca las quites ni cambies. Los archivos nuevos", "reciben la línea con python scripts/sign.py."]),
                     ("lock", "Fallos de seguridad", ["Nada de issues públicas para vulnerabilidades:", "envía un mensaje privado al autor."]),
                     ("box", "Sin dependencias nuevas", ["No sin hablarlo antes: el panel es ligero", "a propósito."]),
                     ("globe", "Idiomas", ["Añade una columna en web/i18n.js; lo que", "falte se muestra en portugués."]),
                     ("pen", "Documentación", ["El inglés en la raíz del repositorio es la", "referencia; las traducciones van en docs/<idioma>/."])]},
    "fr": {"page": ("XDC KEEL · CONTRIBUER", "Proposer une", "amélioration.", "Pull requests, le CLA, les tests automatiques et la revue de l'auteur."),
           "secs": [("Comment ça marche", "CINQ ÉTAPES"), ("Conditions", "AVANT D'OUVRIR UNE PULL REQUEST"), ("Développement", "LE LANCER SUR VOTRE ORDINATEUR"), ("Visuels de la documentation", "GÉNÉRÉS, PAS DESSINÉS À LA MAIN")],
           "steps": [("Fork et branche", ["Faites un fork du dépôt sur GitHub et créez une branche pour votre changement."]),
                     ("Ouvrez une pull request vers main", ["Décrivez ce qui change et pourquoi ; un sujet par pull request."]),
                     ("Signez le CLA une fois", ["Un bot commente la pull request ; répondez avec la phrase qu'il affiche."]),
                     ("Laissez passer les tests", ["Ils tournent seuls sur GitHub. En local : python -m unittest discover -s tests"]),
                     ("Attendez la revue", ["L'auteur relit, peut demander des changements et est le seul à accepter.", "Personne ne pousse directement sur main."])],
           "terms": [("doc", "CLA et licence", ["Vous acceptez le CLA et la section 4 de la licence ;", "vous restez l'auteur de votre travail."]),
                     ("shield", "Lignes XDC-SIG", ["Ne les retirez ni ne les modifiez. Les nouveaux", "fichiers la reçoivent avec python scripts/sign.py."]),
                     ("lock", "Failles de sécurité", ["Pas d'issue publique pour une vulnérabilité :", "envoyez un message privé à l'auteur."]),
                     ("box", "Pas de nouvelle dépendance", ["Pas sans en parler d'abord : le panneau est", "léger exprès."]),
                     ("globe", "Langues", ["Ajoutez une colonne dans web/i18n.js ; ce qui", "manque s'affiche en portugais."]),
                     ("pen", "Documentation", ["L'anglais à la racine du dépôt fait référence ;", "les traductions vont dans docs/<langue>/."])]},
    "de": {"page": ("XDC KEEL · MITWIRKEN", "Eine Verbesserung", "vorschlagen.", "Pull Requests, die CLA, automatische Tests und die Prüfung durch den Autor."),
           "secs": [("So funktioniert es", "FÜNF SCHRITTE"), ("Bedingungen", "BEVOR DU EINEN PULL REQUEST ÖFFNEST"), ("Entwicklung", "AUF DEM EIGENEN RECHNER STARTEN"), ("Bilder der Dokumentation", "GENERIERT, NICHT VON HAND GEZEICHNET")],
           "steps": [("Fork und Branch", ["Forke das Repository auf GitHub und lege einen Branch für deine Änderung an."]),
                     ("Pull Request auf main öffnen", ["Beschreibe, was sich ändert und warum; ein Thema pro Pull Request."]),
                     ("CLA einmal unterschreiben", ["Ein Bot kommentiert den Pull Request; antworte mit dem angezeigten Satz."]),
                     ("Tests bestehen lassen", ["Sie laufen automatisch auf GitHub. Lokal: python -m unittest discover -s tests"]),
                     ("Auf die Prüfung warten", ["Der Autor prüft, kann Änderungen verlangen und nimmt als Einziger an.", "Niemand pusht direkt auf main."])],
           "terms": [("doc", "CLA und Lizenz", ["Du akzeptierst die CLA und Abschnitt 4 der Lizenz;", "die Urheberschaft bleibt bei dir."]),
                     ("shield", "XDC-SIG-Zeilen", ["Nie entfernen oder ändern. Neue Dateien", "erhalten sie mit python scripts/sign.py."]),
                     ("lock", "Sicherheitslücken", ["Keine öffentlichen Issues für Schwachstellen:", "schreib dem Autor eine private Nachricht."]),
                     ("box", "Keine neuen Abhängigkeiten", ["Nicht ohne vorherige Absprache: das Panel", "ist absichtlich schlank."]),
                     ("globe", "Sprachen", ["Füge in web/i18n.js eine Spalte hinzu; was", "fehlt, erscheint auf Portugiesisch."]),
                     ("pen", "Dokumentation", ["Englisch im Stammverzeichnis ist die Referenz;", "Übersetzungen liegen in docs/<sprache>/."])]},
}


def build_contributing():
    for lang, c in CONTRIB.items():
        if lang not in PAGES:
            PAGES[lang] = dict(extra(lang).get("PAGES", {}))
        PAGES[lang]["contributing2"] = c["page"]
        page_header(lang, "contributing2")
        sections("contrib", lang, c["secs"])
        for i, (title, lines) in enumerate(c["steps"], start=1):
            step(f"contrib-step{i}-{lang}", i, title, lines)
        for i, (ic, title, lines) in enumerate(c["terms"]):
            tile(f"contrib-term{i + 1}-{lang}", i, ic, title, lines)


# ═════════════════════════ CHANGELOG ═════════════════════════
HEADLINES = {  # versões cujo primeiro parágrafo não é uma frase-resumo
    "0.8.6": ("Cloudflare managed from the panel, a .env and a database for every project, and projects that talk to each other",
              "Cloudflare gerida a partir do painel, um .env e uma base de dados para cada projeto, e projetos que falam entre si"),
    "0.8.5": ("Access from anywhere: Cloudflare Tunnel, temporary public links and «How to access» on each project",
              "Acesso de qualquer lado: Cloudflare Tunnel, links públicos temporários e «Como aceder» em cada projeto"),
    "0.8.4": ("Firewall ports that really open, smarter stack detection and sturdier deploys",
              "Portas da firewall que abrem mesmo, deteção de stack mais esperta e publicações mais robustas"),
    "0.8.1": ("A graphical, complete monitor screen, rebuilt backups and a faster panel",
              "Ecrã do monitor gráfico e completo, backups refeitos e um painel mais rápido"),
    "0.8.0": ("Sites and apps redesigned, encrypted backups to the cloud, a status screen on the server's monitor and English by default",
              "Sites e aplicações redesenhados, backups cifrados para a nuvem, ecrã de estado no monitor do servidor e inglês por omissão"),
    "0.5.0": ("Five languages, a guided tour through every sub-page, and an audit of all 38 pages",
              "Cinco idiomas, uma visita guiada por todas as subpáginas e uma auditoria às 38 páginas"),
    "0.4.0": ("Own licence and signatures, contributions with a CLA, a glass design and a one-command installer",
              "Licença própria e assinaturas, contribuições com CLA, desenho em vidro e instalador num só comando"),
    "0.3.0": ("A real terminal and file browser in the browser, maintenance, scheduled tasks, SSH access and uptime",
              "Um terminal real e um navegador de ficheiros no browser, manutenção, tarefas agendadas, acesso SSH e disponibilidade"),
    "0.2.0": ("Users, roles and 2FA, encrypted secrets, GitHub sign-in, databases, containers and the firewall",
              "Utilizadores, funções e 2FA, segredos cifrados, ligação ao GitHub, bases de dados, containers e firewall"),
    "0.1.0": ("First version: live overview, sites and APIs from GitHub, domains and SSL, and self-updates",
              "Primeira versão: visão geral ao vivo, sites e APIs a partir do GitHub, domínios e SSL, e atualizações do próprio painel"),
}


def parse_changelog(path: Path):
    """[(versão, data, frase-resumo ou None, corpo)] a partir de um CHANGELOG em markdown."""
    md = path.read_text(encoding="utf-8")
    out = []
    for block in re.split(r"(?m)^## ", md)[1:]:
        head, _, body = block.partition("\n")
        m = re.match(r"(\d+\.\d+\.\d+) · (\S+)", head.strip())
        if not m:
            continue
        body = re.sub(r"\n<img [^\n]*footer[^\n]*\n?", "\n", body)
        lines = body.strip().splitlines()
        first = next((ln for ln in lines if ln.strip()), "")
        card_alt = re.search(r'cl-[\d.]+-\w+\.svg"[^>]*alt="[\d.]+ · \S+ — ([^"]+)"', body)   # formato atual: a frase vive no alt do cartão
        if card_alt:
            out.append((m.group(1), m.group(2), card_alt.group(1).replace("&quot;", '"'), body))
            continue
        hl = re.fullmatch(r"\*\*(.+)\*\*", first.strip())
        out.append((m.group(1), m.group(2), hl.group(1) if hl and m.group(1) not in HEADLINES else None, body))
    return out


def cl_card(lang, ver, date, headline, count, latest, kind):
    W, H = 1200, 150
    lines = wrap(headline, 20, 780)[:3]
    H = max(150, 74 + 28 * len(lines) + 40)
    words = {"en": ("CHANGES", "LATEST", {"minor": "MINOR", "patch": "PATCH", "first": "FIRST RELEASE"}),
             "pt": ("ALTERAÇÕES", "MAIS RECENTE", {"minor": "MINOR", "patch": "PATCH", "first": "PRIMEIRA VERSÃO"})}[lang]
    tags, tx = "", 330
    for label, col in ([(words[1], GREEN)] if latest else []) + [(words[2][kind], GOLD), (f"{count} {words[0]}", SOFT)]:
        p, w = pill(tx, H - 50, label, col, 11, dot=(col == GREEN), pulse=latest and col == GREEN, h=26, fill_op=0.06)
        tags += p
        tx += w + 8
    major, minor, patch = ver.split(".")
    body = (defs(frame(W, H, 18) + f'<linearGradient id="rail" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GOLD}" stop-opacity="0"/>'
                 f'<stop offset=".5" stop-color="{GOLD}"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></linearGradient>')
            + card(W, H, 18, CARD, GOLD if latest else EDGE)
            + '<g clip-path="url(#frame)">'
            + f'<rect x="44" y="0" width="2" height="{H}" fill="url(#rail)" opacity=".7"/>'
            + f'<circle cx="45" cy="{H / 2}" r="9" fill="{BG}" stroke="{GOLD}" stroke-width="2"/>'
            + f'<circle cx="45" cy="{H / 2}" r="3.5" fill="{GOLD}"/>'
            + (f'<circle cx="45" cy="{H / 2}" r="9" stroke="{GOLD}">{anim("r", 2.4, [9, 22])}{anim("stroke-opacity", 2.4, [0.8, 0])}</circle>' if latest else "")
            + f'<text x="80" y="{n(H / 2 + 2)}" font-family="{SANS}" font-size="40" font-weight="800" letter-spacing="-1.4" fill="{TXT}">'
              f'{major}.{minor}<tspan fill="{GOLD}">.{patch}</tspan></text>'
            + t(82, H / 2 + 30, date, 13, 600, MUTED, family=MONO)
            + f'<rect x="300" y="26" width="1" height="{H - 52}" fill="{EDGE2}"/>'
            + "".join(t(330, 50 + k * 28, ln, 20, 700, extra=' letter-spacing="-.2"') for k, ln in enumerate(lines))
            + tags
            + f'<rect x="0" y="0" width="{W}" height="1.5" fill="url(#goldH)" opacity=".35">{anim("x", 10, [-W, W])}</rect></g>')
    write(f"cl-{ver}-{lang}.svg", doc(W, H, f"{ver} · {date} — {headline}", body))


UNRELEASED = {
    "en": ("Unreleased", "on main, not in a release yet", "New name in the repository and code headers, and pairing with the Vigil app",
           ["NEXT RELEASE", "RENAME", "VIGIL"]),
    "pt": ("Por lançar", "na main, ainda sem versão", "Nome novo no repositório e nos cabeçalhos do código, e emparelhamento com a app Vigil",
           ["PRÓXIMA VERSÃO", "NOME NOVO", "VIGIL"]),
}


def cl_unreleased(lang):
    """Cartão da entrada «Unreleased» (no CHANGELOG fica sem título ##: a primeira secção ## tem de ser a versão atual)."""
    title, sub, headline, tags_txt = UNRELEASED[lang]
    W = 1200
    lines = wrap(headline, 20, 780)[:3]
    H = max(150, 74 + 28 * len(lines) + 40)
    tags, tx = "", 330
    for k, label in enumerate(tags_txt):
        p, w = pill(tx, H - 50, label, GOLD if k == 0 else SOFT, 11, dot=(k == 0), pulse=(k == 0), h=26, fill_op=0.06)
        tags += p
        tx += w + 8
    body = (defs(frame(W, H, 18)) + f'<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="18" fill="{CARD}" stroke="{GOLD}" '
            f'stroke-opacity=".6" stroke-width="1.5" stroke-dasharray="8 7">{anim("stroke-dashoffset", 3, [0, -30])}</rect>'
            + '<g clip-path="url(#frame)">'
            + f'<circle cx="45" cy="{H / 2}" r="9" fill="{BG}" stroke="{GOLD}" stroke-width="2" stroke-dasharray="3 3"/>'
            + t(80, H / 2 + 2, title, 30, 800, GOLD, extra=' letter-spacing="-.8"')
            + t(82, H / 2 + 28, sub, 12, 600, MUTED)
            + f'<rect x="300" y="26" width="1" height="{H - 52}" fill="{EDGE2}"/>'
            + "".join(t(330, 50 + k * 28, ln, 20, 700, extra=' letter-spacing="-.2"') for k, ln in enumerate(lines))
            + tags + "</g>")
    write(f"cl-unreleased-{lang}.svg", doc(W, H, f"{title} — {headline}", body))


def cl_timeline(lang, versions):
    """As séries 0.1 → 0.9 numa linha, com o número de versões de cada uma, e a 1.0 por chegar."""
    W, H = 1200, 230
    series = {}
    for v, d, *_ in versions:
        k = ".".join(v.split(".")[:2])
        series.setdefault(k, []).append(d)
    keys = sorted(series, key=lambda s: int(s.split(".")[1]))
    x0, x1 = 80, 1000
    step_x = (x1 - x0) / (len(keys) - 1)
    s = pick({"en": ("RELEASE LINE", "release", "releases", "1.0", "after validation on", "several distributions"),
         "pt": ("LINHA DE VERSÕES", "versão", "versões", "1.0", "depois de validada em", "várias distribuições")}, lang, "cl_timeline")
    parts = [f'<text x="40" y="44" font-family="{SANS}" font-size="12" font-weight="700" letter-spacing="3" fill="{GOLD}">{esc(s[0])}</text>',
             f'<line x1="{x0}" y1="120" x2="{x1}" y2="120" stroke="{EDGE2}" stroke-width="2"/>',
             f'<line x1="{x0}" y1="120" x2="{x1}" y2="120" stroke="url(#goldH)" stroke-width="2">'
             f'<animate attributeName="x2" values="{x0};{x1}" dur="3s" fill="freeze"/></line>',
             f'<line x1="{x1}" y1="120" x2="1110" y2="120" stroke="{GOLD}" stroke-opacity=".5" stroke-width="2" stroke-dasharray="4 6">{anim("stroke-dashoffset", 1.5, [0, -20])}</line>']
    for i, k in enumerate(keys):
        x = x0 + i * step_x
        cnt = len(series[k])
        last = i == len(keys) - 1
        r = 7 + min(cnt, 15) * 0.6
        parts.append(f'<circle cx="{n(x)}" cy="120" r="{n(r)}" fill="{GOLD if last else BG}" stroke="{GOLD}" stroke-width="2">'
                     f'<animate attributeName="opacity" values="0;1" dur=".4s" begin="{i * 0.3:.1f}s" fill="freeze"/></circle>')
        parts.append(t(x, 84, k, 22, 800, TXT, extra=' text-anchor="middle" letter-spacing="-.5"'))
        parts.append(t(x, 160, f"{cnt} {s[1] if cnt == 1 else s[2]}", 12.5, 600, SOFT, extra=' text-anchor="middle"'))
        parts.append(t(x, 180, min(series[k])[5:], 11.5, 500, MUTED, family=MONO, extra=' text-anchor="middle"'))
    parts.append(f'<circle cx="1110" cy="120" r="10" fill="none" stroke="{GOLD}" stroke-width="2" stroke-dasharray="3 4"/>')
    parts.append(t(1110, 84, s[3], 22, 800, GOLD, extra=' text-anchor="middle"'))
    parts.append(t(1110, 160, s[4], 11.5, 500, MUTED, extra=' text-anchor="middle"'))
    parts.append(t(1110, 176, s[5], 11.5, 500, MUTED, extra=' text-anchor="middle"'))
    body = defs(frame(W, H)) + card(W, H, 20, BG) + '<g clip-path="url(#frame)">' + "".join(parts) + "</g>"
    write(f"cl-timeline-{lang}.svg", doc(W, H, f"{s[0]}: " + ", ".join(f"{k} ({len(series[k])})" for k in keys) + f", {s[3]} {s[4]} {s[5]}", body))


def build_changelog():
    PAGES["en"]["changelog2"] = ("XDC KEEL · CHANGELOG", "What changed,", "version by version.", "Twenty-six releases in the 0.x phase, latest first.")
    PAGES["pt"]["changelog2"] = ("XDC KEEL · CHANGELOG", "O que mudou,", "versão a versão.", "Vinte e seis versões na fase 0.x, a mais recente primeiro.")
    for lang, path in (("en", REPO / "CHANGELOG.md"), ("pt", REPO / "docs/pt-PT/CHANGELOG.md")):
        page_header(lang, "changelog2")
        cl_unreleased(lang)
        vs = parse_changelog(path)
        cl_timeline(lang, vs)
        for i, (v, d, hl, body) in enumerate(vs):
            if hl is None:
                hl = HEADLINES[v][0 if lang == "en" else 1]
            kind = "first" if v == "0.1.0" else ("patch" if not v.endswith(".0") else "minor")
            cl_card(lang, v, d, hl, len(re.findall(r"(?m)^- ", body)), i == 0, kind)


# ═════════════════════════ páginas novas: cabeçalhos e secções ═════════════════════════
NEW_PAGES = {
    "en": {"design": ("XDC KEEL · DESIGN SYSTEM", "The panel's", "design system.", "Colour, type, shape, components and states, taken from the code."),
           "prd": ("XDC KEEL · PRODUCT REQUIREMENTS", "What it is for,", "and what it must do.", "Problem, users, goals, requirements, metrics and roadmap."),
           "arch": ("XDC KEEL · ARCHITECTURE", "How it is", "built.", "Components, request flow, data, security, updates and pairing.")},
    "pt": {"design": ("XDC KEEL · DESIGN SYSTEM", "O design system", "do painel.", "Cor, tipografia, forma, componentes e estados, tirados do código."),
           "prd": ("XDC KEEL · REQUISITOS DE PRODUTO", "Para que serve,", "e o que tem de fazer.", "Problema, utilizadores, objetivos, requisitos, métricas e roadmap."),
           "arch": ("XDC KEEL · ARQUITETURA", "Como está", "construído.", "Componentes, fluxo de pedidos, dados, segurança, atualizações e emparelhamento.")},
}
NEW_SECTIONS = {
    "design": {"en": [("Principles", "WHAT GUIDES EVERY SCREEN"), ("Colour", "TOKENS, PRESETS AND BRANDS"), ("Typography", "SYSTEM FONTS, ONE SCALE"),
                      ("Shape and spacing", "RADII, HEIGHTS, LAYOUT"), ("Components", "THE BUILDING BLOCKS"), ("Icons", "ONE STROKE, ONE GRID"),
                      ("States and accessibility", "FOCUS, PRESS, ERRORS, PREFERENCES"), ("Motion", "EASING AND DURATIONS"), ("Light, dark and automatic", "HOW THE MODE IS CHOSEN")],
               "pt": [("Princípios", "O QUE ORIENTA CADA ECRÃ"), ("Cor", "TOKENS, PREDEFINIÇÕES E MARCAS"), ("Tipografia", "FONTES DO SISTEMA, UMA ESCALA"),
                      ("Forma e espaçamento", "RAIOS, ALTURAS, LAYOUT"), ("Componentes", "AS PEÇAS DE BASE"), ("Ícones", "UM TRAÇO, UMA GRELHA"),
                      ("Estados e acessibilidade", "FOCO, TOQUE, ERROS, PREFERÊNCIAS"), ("Movimento", "CURVAS E DURAÇÕES"), ("Claro, escuro e automático", "COMO SE ESCOLHE O MODO")]},
    "prd": {"en": [("Problem", "WHY IT EXISTS"), ("Users", "WHO IT IS FOR"), ("Goals and non-goals", "WHAT SUCCESS LOOKS LIKE"),
                   ("Current features", "WHAT IT DOES TODAY, BY AREA"), ("Non-functional requirements", "HOW IT MUST BEHAVE"), ("Metrics", "HOW WE KNOW IT WORKS"),
                   ("Roadmap", "0.9 SERIES AND THE ROAD TO 1.0"), ("Pairing with Vigil", "THE COMPANION APP")],
            "pt": [("Problema", "PORQUE EXISTE"), ("Utilizadores", "PARA QUEM É"), ("Objetivos e não-objetivos", "COMO É O SUCESSO"),
                   ("Funcionalidades atuais", "O QUE FAZ HOJE, POR ÁREA"), ("Requisitos não funcionais", "COMO SE TEM DE COMPORTAR"), ("Métricas", "COMO SABEMOS QUE FUNCIONA"),
                   ("Roadmap", "SÉRIE 0.9 E O CAMINHO PARA A 1.0"), ("Emparelhamento com o Vigil", "A APP COMPANHEIRA")]},
    "arch": {"en": [("Overview", "ONE SERVICE ON THE SERVER IT MANAGES"), ("Components", "SERVER/ AND WEB/"), ("Request flow", "FROM THE BROWSER TO THE SYSTEM"),
                    ("Data", "WHAT IS STORED, AND WHERE"), ("Security", "LAYERS AND SIGNATURES"), ("Panel updates", "EXACT COMMIT, CHECKED, REVERSIBLE"),
                    ("Remote access and tunnels", "SSH, CLOUDFLARE, TEMPORARY LINKS"), ("Pairing with Vigil", "PROTOCOL V1, QR AND SIGNED REQUESTS")],
             "pt": [("Visão geral", "UM SERVIÇO NO SERVIDOR QUE GERE"), ("Componentes", "SERVER/ E WEB/"), ("Fluxo de pedidos", "DO BROWSER AO SISTEMA"),
                    ("Dados", "O QUE SE GUARDA, E ONDE"), ("Segurança", "CAMADAS E ASSINATURAS"), ("Atualizações do painel", "COMMIT EXATO, VERIFICADO, REVERSÍVEL"),
                    ("Acesso remoto e túneis", "SSH, CLOUDFLARE, LINKS TEMPORÁRIOS"), ("Emparelhamento com o Vigil", "PROTOCOLO V1, QR E PEDIDOS ASSINADOS")]},
}


def build_new_headers():
    for lang in available():
        pages = PAGES.setdefault(lang, dict(extra(lang).get("PAGES", {})))
        for key, val in pick(NEW_PAGES, lang, "NEW_PAGES").items():
            pages[key] = val
            page_header(lang, key)
            sections(key, lang, pick(NEW_SECTIONS[key], lang, f"NEW_SECTIONS.{key}"))
        page_header(lang, "security")


# ═════════════════════════ design system ═════════════════════════
TOKENS = [("--bg", "#0b0c0f", "#f2f4f7"), ("--surface", "#121419", "#ffffff"), ("--surface-2", "#16181e", "#f7f8fb"),
          ("--surface-3", "#1c1f27", "#eef1f5"), ("--border", "#23262e", "#e1e5ec"), ("--border-strong", "#2f333d", "#cbd1dc"),
          ("--text", "#f2f4f0", "#141a22"), ("--text-2", "#c3c7cf", "#3d4756"), ("--muted", "#8a8f99", "#5d6878"),
          ("--acc", "#2f6bff", "#3b55d9"), ("--success", "#4ade80", "#087a52"), ("--warning", "#ffb547", "#9a5f05"), ("--danger", "#ff5a5f", "#c4304a")]


def ds_palette(lang):
    W, H = 1200, 600
    s = pick({"en": ("BASE TOKENS", "Dark (:root)", "Light (:root.t-claro)", "web/style.css · lines 6–44"),
         "pt": ("TOKENS DE BASE", "Escuro (:root)", "Claro (:root.t-claro)", "web/style.css · linhas 6–44")}, lang, "ds_palette")
    parts = [t(40, 46, s[0], 12, 700, GOLD, extra=' letter-spacing="3"'), t(W - 40, 46, s[3], 12, 500, MUTED, family=MONO, extra=' text-anchor="end"')]
    for col, (title, idx, bg, fg, line) in enumerate([(s[1], 1, "#0b0c0f", "#f2f4f0", "#23262e"), (s[2], 2, "#f2f4f7", "#141a22", "#e1e5ec")]):
        x0 = 40 + col * 570
        parts.append(f'<rect x="{x0}" y="70" width="550" height="500" rx="16" fill="{bg}" stroke="{line}"/>')
        parts.append(t(x0 + 24, 104, title, 17, 800, fg))
        for i, (name, dark, light) in enumerate(TOKENS):
            c = dark if col == 0 else light
            cx = x0 + 24 + (i % 2) * 262
            cy = 128 + (i // 2) * 62
            parts.append(f'<rect x="{cx}" y="{cy}" width="44" height="44" rx="11" fill="{c}" stroke="{fg}" stroke-opacity=".18"/>')
            parts.append(t(cx + 58, cy + 19, name, 13.5, 700, fg, family=UIMONO))
            parts.append(t(cx + 58, cy + 37, c, 12.5, 500, fg, family=UIMONO, extra=' opacity=".62"'))
    body = defs(frame(W, H)) + card(W, H, 20, BG) + '<g clip-path="url(#frame)">' + "".join(parts) + "</g>"
    write(f"ds-palette-{lang}.svg", doc(W, H, f"{s[0]}: " + "; ".join(f"{a} {b} / {c}" for a, b, c in TOKENS), body))


ACCENTS = [("t-azul", "#3d7bff"), ("t-indigo", "#7c6cff"), ("t-esmeralda", "#10b981"), ("t-ambar", "#f5a524"), ("t-rubi", "#f43f5e"),
           ("custom", "#ff4fa3")]


def ds_accents(lang):
    W, H = 1200, 330
    s = pick({"en": ("ACCENT PRESETS", "web/theme.js:20 · style.css:31–35", "X DELTA CORE BRAND", "html[data-brand=xdeltacore] · xdc.css:1017–1021",
                "dark", "light", "CHART SERIES", "--c1 … --c4 (dark)", "custom: default when you pick your own colour"),
         "pt": ("CORES DE DESTAQUE", "web/theme.js:20 · style.css:31–35", "MARCA X DELTA CORE", "html[data-brand=xdeltacore] · xdc.css:1017–1021",
                "escuro", "claro", "SÉRIES DOS GRÁFICOS", "--c1 … --c4 (escuro)", "custom: valor inicial quando escolhes a tua cor")}, lang, "ds_accents")
    p = [t(40, 46, s[0], 12, 700, GOLD, extra=' letter-spacing="3"'), t(40, 66, s[1], 11.5, 500, MUTED, family=MONO)]
    for i, (name, c) in enumerate(ACCENTS):
        x = 40 + i * 104
        p.append(f'<circle cx="{x + 34}" cy="122" r="30" fill="{c}"/>')
        p.append(f'<circle cx="{x + 34}" cy="122" r="30" stroke="{c}" stroke-opacity=".5">{anim("r", 3, [30, 38], begin=-i * 0.5)}{anim("stroke-opacity", 3, [0.5, 0], begin=-i * 0.5)}</circle>')
        p.append(t(x + 34, 176, name, 12.5, 700, TXT, family=UIMONO, extra=' text-anchor="middle"'))
        p.append(t(x + 34, 194, c, 11.5, 500, MUTED, family=UIMONO, extra=' text-anchor="middle"'))
    p.append(t(40, 226, s[8], 11.5, 500, MUTED))
    # marca dourada
    p.append(f'<rect x="690" y="30" width="470" height="196" rx="16" fill="{CARD2}" stroke="{GOLD}" stroke-opacity=".4"/>')
    p.append(t(714, 60, s[2], 12, 700, GOLD, extra=' letter-spacing="3"'))
    p.append(t(714, 80, s[3], 11, 500, MUTED, family=MONO))
    for i, (lab, items) in enumerate([(s[4], [("--acc", "#c9a45c"), ("--acc-2", "#e2c385"), ("--acc-solid", "#b38d45")]),
                                      (s[5], [("--acc", "#80622a"), ("--acc-2", "#6f5420")])]):
        y = 108 + i * 58
        p.append(t(714, y + 22, lab, 13, 700, SOFT))
        for k, (nm, c) in enumerate(items):
            x = 780 + k * 112
            p.append(f'<rect x="{x}" y="{y}" width="34" height="34" rx="9" fill="{c}"/>')
            p.append(t(x + 42, y + 15, nm, 11.5, 700, TXT, family=UIMONO))
            p.append(t(x + 42, y + 30, c, 11, 500, MUTED, family=UIMONO))
    # gráficos
    p.append(t(40, 268, s[6], 12, 700, GOLD, extra=' letter-spacing="3"'))
    p.append(t(40, 288, s[7], 11.5, 500, MUTED, family=MONO))
    pts = [(0, 30), (60, 22), (120, 26), (180, 12), (240, 18), (300, 8)]
    for k, c in enumerate(["#2f6bff", "#2dd4bf", "#fbbf24", "#a78bfa"]):
        path = "M" + " L".join(f"{n(330 + x * 2.6)} {n(252 + y + k * 14)}" for x, y in pts)
        p.append(f'<path d="{path}" stroke="{c}" stroke-width="2.4" stroke-linecap="round" stroke-dasharray="900" stroke-dashoffset="900">'
                 f'<animate attributeName="stroke-dashoffset" values="900;0" dur="2.4s" begin="{k * 0.3:.1f}s" fill="freeze"/></path>')
    body = defs(frame(W, H)) + card(W, H, 20, BG) + '<g clip-path="url(#frame)">' + "".join(p) + "</g>"
    write(f"ds-accents-{lang}.svg", doc(W, H, f"{s[0]}: " + ", ".join(f"{a} {b}" for a, b in ACCENTS) + f". {s[2]}: #c9a45c / #80622a.", body))


def ds_type(lang):
    W, H = 1200, 500
    s = pick({"en": ("TYPE SCALE", "--font: the system's own font (apple.css:9) · body 13.5 px on a 16 px root",
                [("Page title", 28, 750, ".page-head h1 · 28 px / 750", "Sites and apps"),
                 ("Heading 1", 28, 700, "h1 · 1.75rem / 700 / -0.022em", "Server ready"),
                 ("Metric", 32, 680, ".metric value · 2rem / 680", "42.7 %"),
                 ("Heading 2", 15.2, 650, "h2 · .95rem / 650", "Recent activity"),
                 ("Heading 3", 14, 600, "h3 · .875rem / 600", "Certificates"),
                 ("Body", 13.5, 400, "body · 13.5 px / -0.006em", "The panel never changes anything without your confirmation."),
                 ("Label", 11.5, 600, "label · 11.5 px / 600", "DOMAIN"),
                 ("Mono", 13, 500, "--mono · ui-monospace, SF Mono, Cascadia Code", "ssh -L 8095:127.0.0.1:8095 demo@203.0.113.10")]),
         "pt": ("ESCALA TIPOGRÁFICA", "--font: a fonte do próprio sistema (apple.css:9) · corpo 13,5 px numa raiz de 16 px",
                [("Título da página", 28, 750, ".page-head h1 · 28 px / 750", "Sites e aplicações"),
                 ("Título 1", 28, 700, "h1 · 1.75rem / 700 / -0.022em", "Servidor pronto"),
                 ("Métrica", 32, 680, ".metric value · 2rem / 680", "42,7 %"),
                 ("Título 2", 15.2, 650, "h2 · .95rem / 650", "Atividade recente"),
                 ("Título 3", 14, 600, "h3 · .875rem / 600", "Certificados"),
                 ("Corpo", 13.5, 400, "body · 13.5 px / -0.006em", "O painel nunca altera nada sem a tua confirmação."),
                 ("Etiqueta", 11.5, 600, "label · 11.5 px / 600", "DOMÍNIO"),
                 ("Mono", 13, 500, "--mono · ui-monospace, SF Mono, Cascadia Code", "ssh -L 8095:127.0.0.1:8095 demo@203.0.113.10")])}, lang, "ds_type")
    p = [t(40, 46, s[0], 12, 700, GOLD, extra=' letter-spacing="3"'), t(40, 68, s[1], 12, 500, MUTED)]
    y = 92
    for name, size, weight, spec, sample in s[2]:
        rowh = max(44, size + 22)
        p.append(f'<line x1="40" y1="{y}" x2="{W - 40}" y2="{y}" stroke="{EDGE}"/>')
        p.append(t(40, y + rowh / 2 + 4, name, 12.5, 700, SOFT))
        p.append(t(40, y + rowh / 2 + 20, spec, 10.5, 500, MUTED, family=MONO))
        fam = UIMONO if name == "Mono" else UI
        p.append(f'<text x="330" y="{n(y + rowh / 2 + size * 0.36)}" font-family="{fam}" font-size="{size}" font-weight="{weight}" fill="{TXT}">{esc(sample)}</text>')
        y += rowh
    body = defs(frame(W, H)) + card(W, H, 20, BG) + '<g clip-path="url(#frame)">' + "".join(p) + "</g>"
    write(f"ds-type-{lang}.svg", doc(W, H, s[0] + ": " + "; ".join(f"{a} {c}" for a, _, _, c, _ in s[2]), body))


def ds_shape(lang):
    W, H = 1200, 360
    s = pick({"en": ("CORNER RADII", "apple.css:13 · nested panels 13 px keep corners concentric", "CONTROL HEIGHTS", "pointer: fine · apple.css:767–773",
                "Touch screens (pointer: coarse) raise every control to 44 px (small ones to 40).",
                [("window / dialog", 24), ("card", 18), ("nested", 13), ("field", 11), ("control", 999)],
                [("small", 28), ("default", 36), ("large", 44)]),
         "pt": ("RAIOS DE CANTO", "apple.css:13 · painéis dentro de painéis com 13 px mantêm os cantos concêntricos", "ALTURAS DOS CONTROLOS", "pointer: fine · apple.css:767–773",
                "Em ecrãs táteis (pointer: coarse) todos os controlos sobem para 44 px (os pequenos para 40).",
                [("janela / diálogo", 24), ("cartão", 18), ("encaixado", 13), ("campo", 11), ("controlo", 999)],
                [("pequeno", 28), ("normal", 36), ("grande", 44)])}, lang, "ds_shape")
    p = [t(40, 46, s[0], 12, 700, GOLD, extra=' letter-spacing="3"'), t(40, 66, s[1], 11.5, 500, MUTED)]
    for i, (nm, r) in enumerate(s[5]):
        x = 40 + i * 132
        rr = min(r, 40)
        p.append(f'<rect x="{x}" y="92" width="110" height="80" rx="{rr}" fill="{CARD2}" stroke="{GOLD}" stroke-opacity=".55" stroke-width="1.5"/>')
        p.append(t(x + 55, 138, f"{r} px" if r < 999 else "999 px", 15, 800, TXT, extra=' text-anchor="middle"'))
        p.append(t(x + 55, 196, nm, 12, 600, SOFT, extra=' text-anchor="middle"'))
    # concêntricos
    p.append(f'<rect x="40" y="226" width="240" height="104" rx="24" fill="{CARD}" stroke="{EDGE2}"/>')
    p.append(f'<rect x="51" y="237" width="218" height="82" rx="13" fill="{CARD2}" stroke="{GOLD}" stroke-opacity=".5"/>')
    p.append(t(160, 284, "24 → 13 (inset 10–11)", 12.5, 700, SOFT, family=MONO, extra=' text-anchor="middle"'))
    # alturas
    p.append(t(720, 46, s[2], 12, 700, GOLD, extra=' letter-spacing="3"'))
    p.append(t(720, 66, s[3], 11.5, 500, MUTED, family=MONO))
    x = 720
    for nm, h in s[6]:
        w = 110 + h
        p.append(f'<rect x="{x}" y="{170 - h}" width="{w}" height="{h}" rx="{h / 2}" fill="#c9a45c"/>')
        p.append(t(x + w / 2, 170 - h / 2 + 5, f"{h} px", 13, 800, "#141008", extra=' text-anchor="middle"'))
        p.append(t(x + w / 2, 196, nm, 12, 600, SOFT, extra=' text-anchor="middle"'))
        x += w + 18
    for k, ln in enumerate(wrap(s[4], 13, 420)):
        p.append(t(720, 250 + k * 20, ln, 13, 500, SOFT))
    p.append(f'<rect x="720" y="296" width="44" height="44" rx="22" fill="none" stroke="{GOLD}" stroke-dasharray="4 4"/>')
    p.append(f'<circle cx="742" cy="318" r="6" fill="{GOLD}"/>')
    p.append(t(778, 323, "44 × 44", 13, 700, TXT, family=MONO))
    body = defs(frame(W, H)) + card(W, H, 20, BG) + '<g clip-path="url(#frame)">' + "".join(p) + "</g>"
    write(f"ds-shape-{lang}.svg", doc(W, H, f"{s[0]}: " + ", ".join(f"{a} {b}px" for a, b in s[5]) + f". {s[2]}: 28, 36, 44 px. {s[4]}", body))


def ds_components(lang):
    W, H = 1200, 560
    A, AI, A2 = "#c9a45c", "#141008", "#e2c385"
    s = pick({"en": ("COMPONENTS", "Drawn with the X Delta Core preset, dark mode", "Deploy", "Cancel", "Delete", "More",
                [("ok", "Online"), ("warn", "Expiring"), ("bad", "Failed"), ("info", "Preview"), ("mute", "Off")],
                ["Summary", "Metrics", "Domains", "Tasks"], "Domain", "app.example.com", "Use a valid domain name.", "Two-factor code",
                "Backup finished", "3 destinations · 41 s", ".button · .badge · .tabs · .field · .switch-btn · .otp · .toast"),
         "pt": ("COMPONENTES", "Desenhados com a predefinição X Delta Core, modo escuro", "Publicar", "Cancelar", "Apagar", "Mais",
                [("ok", "Online"), ("warn", "A expirar"), ("bad", "Falhou"), ("info", "Pré-visualização"), ("mute", "Desligado")],
                ["Resumo", "Métricas", "Domínios", "Tarefas"], "Domínio", "app.exemplo.pt", "Usa um nome de domínio válido.", "Código de dois passos",
                "Backup concluído", "3 destinos · 41 s", ".button · .badge · .tabs · .field · .switch-btn · .otp · .toast")}, lang, "ds_components")
    st = {"ok": "#4ade80", "warn": "#ffb547", "bad": "#ff5a5f", "info": A2, "mute": "#8a8f99"}
    p = [t(40, 46, s[0], 12, 700, GOLD, extra=' letter-spacing="3"'), t(40, 66, s[1], 12, 500, MUTED),
         t(W - 40, 46, s[14], 11.5, 500, MUTED, family=MONO, extra=' text-anchor="end"')]
    # botões
    x = 40
    for lab, kind in ((s[2], "primary"), (s[3], "default"), (s[4], "danger"), (s[5], "ghost")):
        w = text_w(lab, 13.5, factor=0.56) + 40
        if kind == "primary":
            p.append(f'<rect x="{x}" y="92" width="{n(w)}" height="36" rx="18" fill="{A}"/>')
            col = AI
        elif kind == "danger":
            p.append(f'<rect x="{x}" y="92" width="{n(w)}" height="36" rx="18" fill="#ff5a5f" fill-opacity=".12" stroke="#ff5a5f" stroke-opacity=".45"/>')
            col = "#ff5a5f"
        elif kind == "ghost":
            p.append(f'<rect x="{x}" y="92" width="{n(w)}" height="36" rx="18" fill="none"/>')
            col = SOFT
        else:
            p.append(f'<rect x="{x}" y="92" width="{n(w)}" height="36" rx="18" fill="#1c1f27" stroke="#2f333d"/>')
            col = TXT
        p.append(f'<text x="{n(x + w / 2)}" y="115" text-anchor="middle" font-family="{UI}" font-size="13.5" font-weight="600" fill="{col}">{esc(lab)}</text>')
        x += w + 12
    # badges
    x = 40
    for k, lab in s[6]:
        w = text_w(lab, 11.5, factor=0.56) + 30
        p.append(f'<rect x="{x}" y="152" width="{n(w)}" height="24" rx="12" fill="{st[k]}" fill-opacity=".12"/>')
        p.append(f'<circle cx="{x + 11}" cy="164" r="3.5" fill="{st[k]}"/>')
        p.append(t(x + 20, 168, lab, 11.5, 650, st[k], family=UI))
        x += w + 8
    # tabs
    p.append(f'<rect x="40" y="200" width="440" height="40" rx="20" fill="#16181e" stroke="#23262e"/>')
    for i, lab in enumerate(s[7]):
        tx = 44 + i * 108
        if i == 0:
            p.append(f'<rect x="{tx}" y="204" width="104" height="32" rx="16" fill="#2f333d"/>')
        p.append(t(tx + 52, 225, lab, 13, 600, TXT if i == 0 else "#8a8f99", family=UI, extra=' text-anchor="middle"'))
    # campos
    for i, (bad, val) in enumerate(((False, s[9]), (True, "app..example"))):
        y = 270 + i * 96
        col = "#ff5a5f" if bad else "#2f333d"
        p.append(t(40, y, s[8], 11.5, 600, "#c3c7cf", family=UI))
        p.append(f'<rect x="40" y="{y + 10}" width="440" height="40" rx="11" fill="#121419" stroke="{col}"/>')
        if not bad:
            p.append(f'<rect x="37" y="{y + 7}" width="446" height="46" rx="14" fill="none" stroke="{A}" stroke-opacity=".7" stroke-width="3"/>')
        p.append(t(56, y + 35, val, 13.5, 400, TXT, family=UI))
        if bad:
            p.append(t(40, y + 70, s[10], 12, 500, "#ff5a5f", family=UI))
    # lado direito: switch, checkbox, otp, toast
    p.append(f'<rect x="560" y="96" width="44" height="24" rx="12" fill="{A}"/><circle cx="592" cy="108" r="9" fill="#fff"/>')
    p.append(f'<rect x="620" y="96" width="44" height="24" rx="12" fill="#2f333d"/><circle cx="632" cy="108" r="9" fill="#c3c7cf"/>')
    p.append(f'<rect x="690" y="99" width="18" height="18" rx="6" fill="{A}"/><path d="M694 108l3 3 6-6" stroke="{AI}" stroke-width="2" fill="none" stroke-linecap="round"/>')
    p.append(f'<rect x="720" y="99" width="18" height="18" rx="6" fill="none" stroke="#2f333d" stroke-width="1.5"/>')
    p.append(t(560, 170, s[11], 11.5, 600, "#c3c7cf", family=UI))
    digits = "482913"
    for i, d in enumerate(digits):
        x = 560 + i * 58 + (14 if i >= 3 else 0)
        p.append(f'<rect x="{x}" y="182" width="50" height="60" rx="15" fill="#16181e" stroke="{A if i < 5 else "#2f333d"}" stroke-opacity="{1 if i < 5 else 1}"/>')
        if i < 5:
            p.append(f'<text x="{x + 25}" y="222" text-anchor="middle" font-family="{UIMONO}" font-size="26" font-weight="650" fill="{TXT}">{d}</text>')
        else:
            p.append(f'<rect x="{x + 24}" y="198" width="2" height="28" fill="{A}">{anim("opacity", 1, [1, 1, 0, 0])}</rect>')
    # toast
    p.append(f'<rect x="560" y="282" width="420" height="78" rx="18" fill="#16181e" stroke="#2f333d"/>')
    p.append(f'<circle cx="596" cy="321" r="14" fill="#4ade80" fill-opacity=".14"/><path d="M590 321l4 4 8-8" stroke="#4ade80" stroke-width="2" fill="none" stroke-linecap="round"/>')
    p.append(t(622, 316, s[12], 14, 650, TXT, family=UI))
    p.append(t(622, 336, s[13], 12, 400, "#8a8f99", family=UI))
    p.append(f'<rect x="578" y="354" width="384" height="3" rx="1.5" fill="#4ade80" fill-opacity=".6">{anim("width", 4, [384, 0])}</rect>')
    # cartão com painel
    p.append(f'<rect x="560" y="386" width="600" height="140" rx="18" fill="#121419" stroke="#23262e"/>')
    p.append(t(584, 418, "CPU", 11.5, 600, "#8a8f99", family=UI))
    p.append(f'<text x="584" y="456" font-family="{UI}" font-size="32" font-weight="680" fill="{TXT}">42.7<tspan font-size="16" fill="#8a8f99"> %</tspan></text>')
    pts = [12, 18, 14, 22, 30, 26, 34, 28, 40, 36, 44, 38, 50]
    path = "M" + " L".join(f"{n(760 + i * 30)} {n(500 - v)}" for i, v in enumerate(pts))
    p.append(f'<path d="{path}" stroke="{A}" stroke-width="2.2" fill="none" stroke-linejoin="round"/>')
    body = defs(frame(W, H)) + card(W, H, 20, BG) + '<g clip-path="url(#frame)">' + "".join(p) + "</g>"
    write(f"ds-components-{lang}.svg", doc(W, H, f"{s[0]}: {s[14]}. {s[1]}.", body))


def ds_states(lang):
    W, H = 1200, 220
    A, AI = "#c9a45c", "#141008"
    s = pick({"en": ("STATES", ["Rest", "Hover", "Pressed", "Focus", "Busy", "Disabled"],
                ["", "", "scale .97 · brightness .94", "3 px ring · offset 2", ".is-busy", "opacity .5"], "Deploy"),
         "pt": ("ESTADOS", ["Repouso", "Cursor por cima", "Premido", "Foco", "Ocupado", "Desativado"],
                ["", "", "scale .97 · brightness .94", "anel 3 px · offset 2", ".is-busy", "opacity .5"], "Publicar")}, lang, "ds_states")
    p = [t(40, 46, s[0], 12, 700, GOLD, extra=' letter-spacing="3"')]
    for i, (name, note) in enumerate(zip(s[1], s[2])):
        cx = 40 + i * 190
        w, y = 130, 90
        g = ""
        if i == 1:
            g = f'<rect x="{cx}" y="{y}" width="{w}" height="36" rx="18" fill="{A}" opacity=".9"/><rect x="{cx}" y="{y}" width="{w}" height="36" rx="18" fill="#fff" fill-opacity=".08"/>'
        elif i == 2:
            g = f'<g transform="translate({cx + w / 2} {y + 18}) scale(.97) translate({-(cx + w / 2)} {-(y + 18)})"><rect x="{cx}" y="{y}" width="{w}" height="36" rx="18" fill="#b5934f"/></g>'
        elif i == 3:
            g = (f'<rect x="{cx - 5}" y="{y - 5}" width="{w + 10}" height="46" rx="23" fill="none" stroke="{A}" stroke-opacity=".7" stroke-width="3"/>'
                 f'<rect x="{cx}" y="{y}" width="{w}" height="36" rx="18" fill="{A}"/>')
        elif i == 5:
            g = f'<rect x="{cx}" y="{y}" width="{w}" height="36" rx="18" fill="{A}" opacity=".5"/>'
        else:
            g = f'<rect x="{cx}" y="{y}" width="{w}" height="36" rx="18" fill="{A}"/>'
        p.append(g)
        if i == 4:
            p.append(f'<g transform="translate({cx + w / 2} {y + 18})"><circle r="8" stroke="{AI}" stroke-opacity=".25" stroke-width="2.2" fill="none"/>'
                     f'<path d="M0-8a8 8 0 0 1 8 8" stroke="{AI}" stroke-width="2.2" fill="none" stroke-linecap="round">'
                     f'<animateTransform attributeName="transform" type="rotate" values="0;360" dur=".9s" repeatCount="indefinite"/></path></g>')
        else:
            p.append(f'<text x="{cx + w / 2}" y="{y + 23}" text-anchor="middle" font-family="{UI}" font-size="13.5" font-weight="600" fill="{AI}" opacity="{0.6 if i == 5 else 1}">{esc(s[3])}</text>')
        p.append(t(cx + w / 2, 156, name, 13, 700, TXT, extra=' text-anchor="middle"'))
        if note:
            p.append(t(cx + w / 2, 176, note, 11, 500, MUTED, family=MONO, extra=' text-anchor="middle"'))
    body = defs(frame(W, H)) + card(W, H, 20, BG) + '<g clip-path="url(#frame)">' + "".join(p) + "</g>"
    write(f"ds-states-{lang}.svg", doc(W, H, s[0] + ": " + ", ".join(f"{a} {b}".strip() for a, b in zip(s[1], s[2])), body))


# ═════════════════════════ arquitetura: diagramas ═════════════════════════
def box(x, y, w, h, title, sub="", ic=None, hi=False, fill=CARD2, title_size=14.5):
    out = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{GOLD if hi else EDGE2}" stroke-opacity="{0.7 if hi else 1}"/>'
    tx = x + 16
    if ic:
        out += icon(ic, x + 24, y + h / 2 if not sub else y + 24, 0.9)
        tx = x + 42
    ty = y + (h / 2 + 5 if not sub else 29)
    out += t(tx, ty, title, title_size, 700, TXT)
    if sub:
        for k, ln in enumerate(sub if isinstance(sub, list) else [sub]):
            out += t(x + 16, y + 52 + k * 18, ln, 12, 500, MUTED, family=MONO if ln.startswith(("/", "server", "XDC", "python", "uvicorn")) else SANS)
    return out


def arrow(x1, y1, x2, y2, label="", col=GOLD, dashed=True, lx=None, ly=None):
    d = f'stroke-dasharray="5 5"' if dashed else ""
    a = (f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}" stroke="{col}" stroke-width="1.6" {d} marker-end="url(#ah)">'
         + (anim("stroke-dashoffset", 1.2, [10, 0]) if dashed else "") + "</line>")
    if label:
        a += t(lx if lx is not None else (x1 + x2) / 2, ly if ly is not None else (y1 + y2) / 2 - 8, label, 11.5, 600, SOFT, extra=' text-anchor="middle"')
    return a


AH = f'<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="{GOLD}"/></marker>'


def diagram(name, lang, W, H, title, parts, alt):
    body = (defs(frame(W, H) + AH) + card(W, H, 20, BG) + '<g clip-path="url(#frame)">'
            + t(36, 44, title, 12, 700, GOLD, extra=' letter-spacing="3"') + "".join(parts)
            + f'<rect x="0" y="0" width="{W}" height="1.5" fill="url(#goldH)" opacity=".5">{anim("x", 9, [-W, W])}</rect></g>')
    write(f"{name}-{lang}.svg", doc(W, H, alt, body))


def arch_overview(lang):
    s = pick({"en": dict(title="SYSTEM OVERVIEW", you="Your computer", browser="Browser", ssh="SSH tunnel (default)", direct="Direct access (opt-in)",
                    cfa="Cloudflare Access (optional)", server="Linux server", svc="xdc-panel · systemd · uvicorn + FastAPI",
                    mw="Middleware", mw2="proxy · gzip · security", routes="Routers", routes2="server/*.py, one per area", queue="Job queue",
                    queue2="audited, serialised", run="system.run", run2="argument lists, no shell", web="Interface", web2="web/: HTML, CSS, JS, no build",
                    os="Managed on the system", data="Data and settings", gh="GitHub", gh2="code, deploys, panel updates", screen="Monitor screen",
                    screen2="xdc-screen · kiosk on 127.0.0.1:8096", sse="SSE /api/stream every 5 s",
                    alt="System overview: the browser on your computer reaches the xdc-panel service on the Linux server through an SSH tunnel by default, direct access when enabled, or Cloudflare Access. Inside, middleware, routers, an audited job queue and system.run drive Nginx, Docker, systemd, the firewall, databases, backups and cloudflared. Data lives in /var/lib/xdc-panel and /etc/xdc-panel; GitHub provides code, deploys and updates; xdc-screen shows status on the server's monitor."),
         "pt": dict(title="VISÃO GERAL DO SISTEMA", you="O teu computador", browser="Browser", ssh="Túnel SSH (por omissão)", direct="Acesso direto (opcional)",
                    cfa="Cloudflare Access (opcional)", server="Servidor Linux", svc="xdc-panel · systemd · uvicorn + FastAPI",
                    mw="Middleware", mw2="proxy · gzip · segurança", routes="Routers", routes2="server/*.py, um por área", queue="Fila de operações",
                    queue2="auditada, em série", run="system.run", run2="listas de argumentos, sem shell", web="Interface", web2="web/: HTML, CSS, JS, sem build",
                    os="Gerido no sistema", data="Dados e definições", gh="GitHub", gh2="código, deploys, atualizações do painel", screen="Ecrã do monitor",
                    screen2="xdc-screen · quiosque em 127.0.0.1:8096", sse="SSE /api/stream a cada 5 s",
                    alt="Visão geral: o browser do teu computador chega ao serviço xdc-panel no servidor Linux por túnel SSH (por omissão), por acesso direto quando ligado, ou pelo Cloudflare Access. Lá dentro, middleware, routers, uma fila de operações auditada e o system.run comandam Nginx, Docker, systemd, firewall, bases de dados, backups e cloudflared. Os dados ficam em /var/lib/xdc-panel e /etc/xdc-panel; o GitHub fornece código, deploys e atualizações; o xdc-screen mostra o estado no monitor do servidor.")}, lang, "arch_overview")
    W, H = 1200, 640
    p = []
    p.append(f'<rect x="36" y="80" width="290" height="290" rx="16" fill="{CARD}" stroke="{EDGE2}"/>')
    p.append(t(56, 110, s["you"], 13, 700, MUTED, extra=' letter-spacing="1"'))
    p.append(box(56, 128, 250, 56, s["browser"], ic="globe", hi=True))
    for i, lab in enumerate((s["ssh"], s["direct"], s["cfa"])):
        y = 214 + i * 26
        dash = ' stroke-dasharray="5 4"' if i == 0 else ""
        p.append(f'<line x1="58" y1="{y - 4}" x2="84" y2="{y - 4}" stroke="{GOLD}" stroke-width="1.8"{dash} opacity="{1 if i == 0 else .55}"/>')
        p.append(t(94, y, lab, 12, 600, GOLD if i == 0 else SOFT))
    p.append(t(56, 314, s["sse"], 11.5, 500, SOFT))
    p.append(t(56, 334, "cookie · CSRF · 2FA", 11.5, 500, MUTED, family=MONO))
    p.append(arrow(308, 156, 374, 156, "", dashed=True))
    p.append(f'<rect x="370" y="70" width="794" height="540" rx="18" fill="{CARD}" stroke="{GOLD}" stroke-opacity=".35"/>')
    p.append(t(384, 102, s["server"], 13, 700, GOLD, extra=' letter-spacing="1"'))
    p.append(f'<rect x="380" y="116" width="430" height="330" rx="14" fill="{BG}" stroke="{EDGE2}"/>')
    p.append(t(398, 144, s["svc"], 12.5, 700, SOFT, family=MONO))
    p.append(box(398, 162, 190, 62, s["mw"], s["mw2"], ic="shield"))
    p.append(box(602, 162, 190, 62, s["web"], s["web2"], ic="grid"))
    p.append(box(398, 244, 394, 62, s["routes"], s["routes2"], ic="branch", hi=True))
    p.append(box(398, 326, 190, 62, s["queue"], s["queue2"], ic="archive"))
    p.append(box(602, 326, 190, 62, s["run"], s["run2"], ic="terminal"))
    p.append(arrow(493, 226, 493, 242, dashed=False))
    p.append(arrow(493, 308, 493, 324, dashed=False))
    p.append(arrow(590, 357, 600, 357, dashed=False))
    p.append(t(398, 420, "uvicorn --no-proxy-headers --limit-concurrency 128", 11, 500, MUTED, family=MONO))
    # sistema
    p.append(t(836, 144, s["os"], 12.5, 700, SOFT))
    for i, (lab, ic) in enumerate((("Nginx", "globe"), ("Docker · Compose", "box"), ("systemd units", "server"), ("UFW · firewalld · Fail2ban", "shield"),
                                   ("PostgreSQL · MariaDB", "db"), ("restic · rclone", "archive"), ("cloudflared", "lock"))):
        p.append(box(836, 158 + i * 40, 308, 34, lab, ic=ic, title_size=13))
    p.append(arrow(794, 357, 832, 300, dashed=True))
    # dados
    p.append(box(380, 466, 430, 126, s["data"], ["/var/lib/xdc-panel  (0700)", "panel.sqlite · visits.sqlite · secret.key", "/etc/xdc-panel/panel.env · /opt/xdc-panel"], ic="db"))
    p.append(box(836, 466, 308, 58, s["gh"], s["gh2"], ic="github"))
    p.append(box(836, 534, 308, 58, s["screen"], s["screen2"], ic="pulse"))
    diagram("arch-overview", lang, W, H, s["title"], p, s["alt"])


def arch_request(lang):
    s = pick({"en": ("REQUEST FLOW", ["TrustedProxy", "Compress", "Local proxy?", "Tunnel only", "Public path?", "Session", "Role", "2FA required", "CSRF", "Origin", "Router", "Job queue"],
                ["Cloudflare client IP", "gzip ≥ 800 B", "forwarding headers", "403 off loopback", "auth, health, hooks", "xdc_session · SHA-256", "forbidden_for", "set up 2FA first",
                 "x-csrf-token", "XDC_ORIGIN", "server/*.py", "≤ 8 queued · audited"],
                "Every response: nosniff · X-Frame-Options DENY · CSP · no-store on /api",
                "Request flow: TrustedProxy, Compress, local-proxy detection, tunnel-only check, public paths, session cookie, role check, required 2FA, CSRF token, Origin check, then the router; long operations go to the audited job queue."),
         "pt": ("FLUXO DE UM PEDIDO", ["TrustedProxy", "Compress", "Proxy local?", "Só por túnel", "Caminho público?", "Sessão", "Função", "2FA obrigatório", "CSRF", "Origem", "Router", "Fila"],
                ["IP real da Cloudflare", "gzip ≥ 800 B", "cabeçalhos de reencaminhamento", "403 fora do loopback", "auth, health, hooks", "xdc_session · SHA-256", "forbidden_for", "configurar 2FA primeiro",
                 "x-csrf-token", "XDC_ORIGIN", "server/*.py", "≤ 8 em fila · auditada"],
                "Todas as respostas: nosniff · X-Frame-Options DENY · CSP · no-store em /api",
                "Fluxo de um pedido: TrustedProxy, Compress, deteção de proxy local, verificação só por túnel, caminhos públicos, cookie de sessão, função, 2FA obrigatório, token CSRF, verificação da origem e depois o router; as operações longas vão para a fila auditada.")}, lang, "arch_request")
    W, H = 1200, 360
    p = []
    for i, (lab, sub) in enumerate(zip(s[1], s[2])):
        row, col = divmod(i, 6)
        x = 36 + col * 190 if row == 0 else 36 + (5 - col) * 190
        y = 74 + row * 130
        hi = i in (3, 10, 11)          # só por túnel, router, fila
        p.append(f'<rect x="{x}" y="{y}" width="170" height="78" rx="14" fill="{CARD2}" stroke="{GOLD if hi else EDGE2}" stroke-opacity="{0.75 if hi else 1}"/>')
        p.append(t(x + 14, y + 24, f"{i + 1:02d}", 10.5, 700, GOLD, extra=' letter-spacing="2"'))
        p.append(t(x + 14, y + 46, lab, 14.5, 800, TXT))
        p.append(t(x + 14, y + 66, sub, 11, 500, MUTED))
        if i < len(s[1]) - 1:
            if row == 0 and col < 5:
                p.append(arrow(x + 172, y + 39, x + 188, y + 39, dashed=False))
            elif row == 0 and col == 5:
                p.append(arrow(x + 85, y + 80, x + 85, y + 128, dashed=True))
            else:
                p.append(arrow(x - 2, y + 39, x - 18, y + 39, dashed=False))
    p.append(f'<rect x="36" y="310" width="1128" height="1" fill="{EDGE}"/>')
    p.append(t(36, 336, s[3], 12, 600, SOFT, family=MONO))
    diagram("arch-request", lang, W, H, s[0], p, s[4])


def arch_update(lang):
    s = pick({"en": ("PANEL UPDATE", ["Check", "Confirm", "Re-read head", "Download", "Extract", "Signatures", "Snapshot", "Back up code", "Replace", "Dependencies", "Start test", "Restart"],
                ["GitHub · ETag · 30 s / 5 min", "you accept the commit", "must equal the sha", "exact commit · ≤ 80 MB", "safe paths only", "XDC-SIG · verified commit (opt.)",
                 "panel data", "panel-backups/ (3)", "server/ web/ scripts/ docs", "pip if needed", "import server.app", "systemd-run · 1 s"],
                "fails → restore the backup, the running version stays", "Data, sites, domains, databases and settings are never touched.",
                "Panel update: check GitHub, confirm, re-read the head, download the exact commit, extract safely, check signatures, snapshot data, back up code, replace files, install dependencies if needed, start test (restore on failure), restart."),
         "pt": ("ATUALIZAÇÃO DO PAINEL", ["Verificar", "Confirmar", "Reler a ponta", "Descarregar", "Extrair", "Assinaturas", "Snapshot", "Cópia do código", "Substituir", "Dependências", "Teste de arranque", "Reiniciar"],
                ["GitHub · ETag · 30 s / 5 min", "aceitas o commit", "tem de ser o mesmo sha", "commit exato · ≤ 80 MB", "só caminhos seguros", "XDC-SIG · commit verif. (opc.)",
                 "dados do painel", "panel-backups/ (3)", "server/ web/ scripts/ docs", "pip se preciso", "import server.app", "systemd-run · 1 s"],
                "falha → repõe a cópia, a versão em uso mantém-se", "Dados, sites, domínios, bases de dados e definições nunca são tocados.",
                "Atualização do painel: verificar no GitHub, confirmar, reler a ponta, descarregar o commit exato, extrair com segurança, verificar assinaturas, snapshot dos dados, cópia do código, substituir ficheiros, dependências se preciso, teste de arranque (repõe em caso de falha), reiniciar.")}, lang, "arch_update")
    W, H = 1200, 400
    p = []
    for i, (lab, sub) in enumerate(zip(s[1], s[2])):
        row, col = divmod(i, 6)
        x = 36 + col * 190
        y = 76 + row * 150
        hi = i in (5, 10)
        p.append(f'<rect x="{x}" y="{y}" width="170" height="84" rx="14" fill="{CARD2}" stroke="{GOLD if hi else EDGE2}"/>')
        p.append(f'<circle cx="{x + 24}" cy="{y + 24}" r="12" fill="{GOLD}" fill-opacity=".12" stroke="{GOLD}" stroke-opacity=".5"/>')
        p.append(t(x + 24, y + 28.5, str(i + 1), 12, 800, GOLD, extra=' text-anchor="middle"'))
        p.append(t(x + 44, y + 29, lab, 14, 800, TXT))
        p.append(t(x + 14, y + 58, sub, 11, 500, MUTED))
        if col < 5:
            p.append(arrow(x + 172, y + 42, x + 188, y + 42, dashed=False))
    p.append(f'<path d="M1121 160 C 1121 200, 70 190, 70 224" stroke="{GOLD}" stroke-width="1.6" stroke-dasharray="5 5" fill="none" marker-end="url(#ah)">{anim("stroke-dashoffset", 1.2, [10, 0])}</path>')
    # falha do teste de arranque → restauro
    p.append(f'<path d="M881 312 C 881 352, 311 352, 311 312" stroke="{RED}" stroke-width="1.6" stroke-dasharray="4 4" fill="none"/>')
    p.append(t(596, 360, s[3], 12, 700, RED, extra=' text-anchor="middle"'))
    p.append(t(36, 384, s[4], 12.5, 600, SOFT))
    diagram("arch-update", lang, W, H, s[0], p, s[5])


def arch_pairing(lang):
    s = pick({"en": dict(title="VIGIL PAIRING · PROTOCOL V1", pill="KEEL SIDE IN server/vigil.py · APP IN DEVELOPMENT", admin="Administrator (Keel UI)", keel="XDC Keel server", phone="Vigil (phone)",
                    m=["password + 2FA → POST /api/vigil/pair/offer", "QR: vigil://pair?v=1&u&t&k  (t: 16 bytes, 120 s, single use)", "scan QR",
                       "POST /pair/claim {token, device_key, nonce}", "{request, sas, keel_sig}  · Ed25519 over the transcript",
                       "verify keel_sig with k · show 6-digit SAS", "pending request with the same SAS", "approve", "signed POST /pair/status every 2 s → approved",
                       "signed requests: device key · time ± 60 s · nonce · SHA-256 of body"],
                    alt="Vigil pairing, protocol v1 (Keel side in server/vigil.py, app in development): the administrator re-enters the password and 2FA to create an offer; Keel shows a QR with its address, a 120-second single-use token and its public key; the phone scans it and claims with its device key and a nonce; Keel answers with a request id, a 6-digit SAS and an Ed25519 signature over the transcript; the phone verifies it and shows the SAS; the administrator approves the pending request with the same SAS; the phone polls a signed status until approved; afterwards every request is signed with the device key, time-bound and single-use."),
         "pt": dict(title="EMPARELHAMENTO VIGIL · PROTOCOLO V1", pill="LADO DO KEEL EM server/vigil.py · APP EM DESENVOLVIMENTO", admin="Administrador (interface do Keel)", keel="Servidor XDC Keel", phone="Vigil (telemóvel)",
                    m=["palavra-passe + 2FA → POST /api/vigil/pair/offer", "QR: vigil://pair?v=1&u&t&k  (t: 16 bytes, 120 s, uso único)", "ler o QR",
                       "POST /pair/claim {token, device_key, nonce}", "{request, sas, keel_sig}  · Ed25519 sobre a transcrição",
                       "verifica keel_sig com k · mostra o SAS de 6 dígitos", "pedido pendente com o mesmo SAS", "aprovar", "POST /pair/status assinado a cada 2 s → aprovado",
                       "pedidos assinados: chave do dispositivo · hora ± 60 s · nonce · SHA-256 do corpo"],
                    alt="Emparelhamento Vigil, protocolo v1 (lado do Keel em server/vigil.py, app em desenvolvimento): o administrador volta a introduzir a palavra-passe e o 2FA para criar uma oferta; o Keel mostra um QR com o endereço, um token de uso único válido 120 segundos e a sua chave pública; o telemóvel lê-o e reclama com a chave do dispositivo e um nonce; o Keel responde com o id do pedido, um SAS de 6 dígitos e uma assinatura Ed25519 sobre a transcrição; o telemóvel verifica-a e mostra o SAS; o administrador aprova o pedido pendente com o mesmo SAS; o telemóvel consulta um estado assinado até ser aprovado; depois, cada pedido é assinado com a chave do dispositivo, limitado no tempo e de uso único.")}, lang, "arch_pairing")
    W, H = 1200, 640
    lanes = [(200, s["admin"], "users"), (600, s["keel"], "server"), (1000, s["phone"], "phone")]
    p = []
    sp, sw = pill(0, 0, s["pill"], GOLD, 11, pulse=True, h=26)
    p.append(f'<g transform="translate({n(W - 36 - sw)} 26)">{sp}</g>')
    for x, lab, ic in lanes:
        p.append(f'<rect x="{x - 140}" y="68" width="280" height="44" rx="12" fill="{CARD2}" stroke="{EDGE2}"/>')
        p.append(icon(ic, x - 116, 90, 0.9))
        p.append(t(x - 96, 95, lab, 13.5, 700, TXT))
        p.append(f'<line x1="{x}" y1="112" x2="{x}" y2="{H - 30}" stroke="{EDGE2}" stroke-dasharray="3 5"/>')
    msgs = [(200, 600, 0), (600, 200, 1), (200, 1000, 2), (1000, 600, 3), (600, 1000, 4), (1000, 1000, 5), (600, 200, 6), (200, 600, 7), (1000, 600, 8), (1000, 600, 9)]
    for k, (a, b, mi) in enumerate(msgs):
        y = 150 + k * 46
        lab = s["m"][mi]
        if a == b:
            p.append(f'<rect x="{a - 150}" y="{y - 16}" width="300" height="30" rx="8" fill="{GOLD}" fill-opacity=".08" stroke="{GOLD}" stroke-opacity=".4"/>')
            p.append(t(a, y + 3, lab, 11, 600, SOFT, extra=' text-anchor="middle"'))
            continue
        p.append(arrow(a + (6 if b > a else -6), y, b + (-8 if b > a else 8), y, dashed=(k in (2, 8, 9))))
        lx = (a + b) / 2
        p.append(f'<rect x="{n(lx - text_w(lab, 11, factor=0.56) / 2 - 8)}" y="{y - 24}" width="{n(text_w(lab, 11, factor=0.56) + 16)}" height="17" rx="5" fill="{BG}"/>')
        p.append(t(lx, y - 11, lab, 11, 600, SOFT, extra=' text-anchor="middle"'))
        p.append(f'<circle cx="{a}" cy="{y}" r="3.5" fill="{GOLD}"/>')
    diagram("arch-pairing", lang, W, H, s["title"], p, s["alt"])


# ═════════════════════════ PRD: roadmap a partir de docs/roadmap-0.9.md ═════════════════════════
AREA_EN = ["Navigation and sidebar", "Overview", "Sites and apps", "Databases", "Backups", "Monitoring and alerts", "Network, firewall and domains",
           "Accounts and security", "Server and system", "Panel updates and install", "Interface and quality", "Interface audit (Apple HIG)"]


def prd_roadmap(lang):
    md = (REPO / "docs/roadmap-0.9.md").read_text(encoding="utf-8")
    areas = []
    for blk in re.split(r"(?m)^## ", md)[1:]:
        head, _, body = blk.partition("\n")
        m = re.match(r"(\d+)\. (.+)", head.strip())
        if not m:
            continue
        items = re.findall(r"(?m)^### .*·\s*([SML])\s*·\s*(P\d)\s*$", body)
        areas.append((int(m.group(1)), m.group(2).strip(), len(items), sum(1 for _, pr in items if pr == "P1")))
    s = pick({"en": ("ROADMAP 0.9 · FROM docs/roadmap-0.9.md", "items", "P1", "1.0: installer and updates validated on several distributions"),
         "pt": ("ROADMAP 0.9 · DE docs/roadmap-0.9.md", "itens", "P1", "1.0: instalador e atualizações validados em várias distribuições")}, lang, "prd_roadmap")
    W, H = 1200, 420
    p = []
    for i, (num, name, cnt, p1) in enumerate(areas):
        col, row = i % 4, i // 4
        x, y = 36 + col * 284, 70 + row * 100
        label = name if lang == "pt" else (AREA_EN[num - 1] if lang == "en" else extra(lang)["prd_areas"][num - 1])
        p.append(f'<rect x="{x}" y="{y}" width="268" height="86" rx="14" fill="{CARD2}" stroke="{EDGE2}"/>')
        p.append(t(x + 16, y + 26, f"{num:02d}", 11, 700, GOLD, extra=' letter-spacing="2"'))
        for k, ln in enumerate(wrap(label, 14, 236)[:2]):
            p.append(t(x + 16, y + 48 + k * 18, ln, 14, 750, TXT))
        p.append(t(x + 252, y + 26, f"{cnt} {s[1]} · {p1} {s[2]}", 11, 600, MUTED, extra=' text-anchor="end"'))
        p.append(f'<rect x="{x + 16}" y="{y + 76}" width="236" height="3" rx="1.5" fill="{EDGE2}"/>')
        p.append(f'<rect x="{x + 16}" y="{y + 76}" width="{n(236 * p1 / max(cnt, 1))}" height="3" rx="1.5" fill="{GOLD}"/>')
    p.append(t(36, 396, s[3], 12.5, 600, SOFT))
    alt = s[0] + ": " + "; ".join(f"{(b if lang == 'pt' else (AREA_EN[a - 1] if lang == 'en' else extra(lang)['prd_areas'][a - 1]))} {c} {s[1]}, {d} P1" for a, b, c, d in areas)
    diagram("prd-roadmap", lang, W, H, s[0], p, alt)


if __name__ == "__main__":
    print(f"A gerar páginas em {OUT} …")
    for key, code, label in LANGS:
        lang_button(key, code, label, True)
        lang_button(key, code, label, False)
    build_contributing()
    build_changelog()
    build_new_headers()
    for lang in available():
        ds_palette(lang); ds_accents(lang); ds_type(lang); ds_shape(lang); ds_components(lang); ds_states(lang)
        arch_overview(lang); arch_request(lang); arch_update(lang); arch_pairing(lang)
        prd_roadmap(lang)
    print(f"OK: {_count['n']} SVG válidos, {_count['kb']:.0f} KB")
