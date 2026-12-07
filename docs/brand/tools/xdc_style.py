"""Identidade visual partilhada pelos geradores de SVG (marca X Delta Core).

Paleta e tipografia alinhadas com xdeltacore.com: fundo grafite quase preto,
texto marfim e dourado como cor de destaque. As fontes (Manrope e Fraunces,
licença OFL) são embutidas em base64 para que o SVG tenha o mesmo aspeto em
qualquer sistema, mesmo dentro de <img> no GitHub.
"""
from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = Path(__file__).resolve().parent / "fonts"

# ── paleta ──
BG = "#07090A"
CARD = "#0D1113"
CARD2 = "#12171A"
EDGE = "#1E2529"
EDGE2 = "#2B3338"
TXT = "#ECEFEC"
SOFT = "#C6CCC8"
MUTED = "#8C9699"
GOLD = "#DFBD72"
GOLD_L = "#F0D69F"
GOLD_D = "#A58D62"
GREEN = "#9DC9B2"

SANS = "Manrope, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
SERIF = "Fraunces, Georgia, 'Times New Roman', serif"
MONO = "'JetBrains Mono', 'Cascadia Code', Consolas, 'Courier New', monospace"


@lru_cache(maxsize=None)
def _b64(name: str) -> str:
    return base64.b64encode((FONTS / name).read_bytes()).decode()


def font_css(serif: bool = False) -> str:
    css = ("@font-face{font-family:Manrope;font-weight:200 800;font-style:normal;"
           f"src:url(data:font/woff2;base64,{_b64('manrope.woff2')}) format('woff2')}}")
    if serif:
        css += ("@font-face{font-family:Fraunces;font-weight:100 900;font-style:italic;"
                f"src:url(data:font/woff2;base64,{_b64('fraunces-italic.woff2')}) format('woff2')}}")
    return css


def n(v: float) -> str:
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def n2(v: float) -> str:
    return f"{v:.2f}"


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def text_w(s: str, size: float, spacing: float = 0.0, factor: float = 0.58) -> float:
    """Largura aproximada de texto em Manrope."""
    wide = sum(1 for c in s if c.isupper() or c.isdigit() or c in "mwMW@")
    return (len(s) + wide * 0.18) * size * factor + spacing * len(s)


def doc(w: int, h: int, title: str, body: str, style: str = "", serif: bool = False) -> str:
    css = font_css(serif) + style
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'fill="none" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>'
            f"<style>{css}</style>{body}</svg>\n")


# Os SVG estáticos vivem numa pasta versionada (assets/v4/…): ao mudar de versão o
# caminho muda e nenhum browser ou CDN mostra a versão antiga em cache.
# Os SVG de atividade (atualizados a cada 6 h) ficam em assets/ com nome fixo.
VERSION = "v5"


def write(name: str, content: str, static: bool = True) -> None:
    folder = ASSETS / VERSION if static else ASSETS
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(content, encoding="utf-8")
    print(f"  {(VERSION + '/' if static else '') + name:<30} {len(content.encode()) / 1024:7.1f} KB")


def anim(attr: str, dur: float, values, begin: float = 0, extra: str = "") -> str:
    b = f' begin="{n2(begin)}s"' if begin else ""
    return (f'<animate attributeName="{attr}" dur="{dur}s"{b} repeatCount="indefinite" '
            f'values="{";".join(str(v) for v in values)}"{extra}/>')


def card(w: int, h: int, rx: int = 20, fill: str = CARD, stroke: str = EDGE) -> str:
    return (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}"/>')


def pill(x: float, y: float, label: str, color: str = GOLD, size: float = 12, dot: bool = True,
         pulse: bool = False, fill_op: float = 0.08, h: float = 28) -> tuple[str, float]:
    w = text_w(label, size, 1.2) + (40 if dot else 26)
    tx = x + (28 if dot else 13)
    out = [f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{h}" rx="{h / 2}" fill="{color}" '
           f'fill-opacity="{fill_op}" stroke="{color}" stroke-opacity=".38"/>']
    if dot:
        cy = y + h / 2
        out.append(f'<circle cx="{n(x + 15)}" cy="{n(cy)}" r="3.6" fill="{color}"/>')
        if pulse:
            out.append(f'<circle cx="{n(x + 15)}" cy="{n(cy)}" r="3.6" stroke="{color}">'
                       f'{anim("r", 2, [3.6, 10])}{anim("stroke-opacity", 2, [0.9, 0])}</circle>')
    out.append(f'<text x="{n(tx)}" y="{n(y + h / 2 + size * 0.36)}" font-family="{SANS}" font-size="{size}" '
               f'font-weight="700" letter-spacing="1.2" fill="{color}">{esc(label)}</text>')
    return "".join(out), w


def gold_defs() -> str:
    return (f'<linearGradient id="goldH" x1="0" x2="1"><stop offset="0" stop-color="{GOLD}" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="{GOLD}"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></linearGradient>')
