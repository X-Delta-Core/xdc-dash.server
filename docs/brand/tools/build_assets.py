#!/usr/bin/env python3
"""Gera os SVGs estáticos do perfil (assets/*.svg) com a identidade X Delta Core.

Tudo é SVG puro com animações SMIL/CSS e perspetiva 3D calculada aqui.
As estatísticas (assets/activity*.svg) são geradas por tools/build_stats.py.

    python tools/build_assets.py
"""
from __future__ import annotations

import math
import random
import re
from pathlib import Path

from xdc_style import (BG, CARD, CARD2, EDGE, EDGE2, GOLD, GOLD_D, GOLD_L, GREEN, MUTED,
                       SANS, SERIF, SOFT, TXT, anim, card, doc, esc, gold_defs, n, n2, pill,
                       text_w, write)

TAU = math.tau


# ───────────────────────── 3D ─────────────────────────
def rotate(p, ax, ay, az=0.0):
    x, y, z = p
    c, s = math.cos(ax), math.sin(ax)
    y, z = y * c - z * s, y * s + z * c
    c, s = math.cos(ay), math.sin(ay)
    x, z = x * c + z * s, -x * s + z * c
    c, s = math.cos(az), math.sin(az)
    x, y = x * c - y * s, x * s + y * c
    return x, y, z


def project(p, cx, cy, scale, dist=4.0):
    x, y, z = p
    k = dist / (dist - z)
    return cx + x * scale * k, cy + y * scale * k, z


def icosahedron():
    phi = (1 + 5 ** 0.5) / 2
    v = []
    for a in (-1, 1):
        for b in (-phi, phi):
            v += [(0, a, b), (a, b, 0), (b, 0, a)]
    ln = math.sqrt(1 + phi * phi)
    v = [(x / ln, y / ln, z / ln) for x, y, z in v]
    e = [(i, j) for i in range(12) for j in range(i + 1, 12)
         if abs(math.dist(v[i], v[j]) - 2 / ln) < 1e-6]
    return v, e


def octahedron(s=0.55):
    v = [(s, 0, 0), (-s, 0, 0), (0, s, 0), (0, -s, 0), (0, 0, s), (0, 0, -s)]
    e = [(i, j) for i in range(6) for j in range(i + 1, 6) if abs(math.dist(v[i], v[j]) - s * 2 ** 0.5) < 1e-6]
    return v, e


def wireframe(verts, edges, cx, cy, scale, frames, dur, angles, color, width, op=(0.1, 1.0), dot_r=0.0,
              dot_color=GOLD_L):
    P = []
    for i in range(frames + 1):
        ax, ay, az = angles(i / frames)
        P.append([project(rotate(v, ax, ay, az), cx, cy, scale) for v in verts])

    def depth(z):
        return n2(op[0] + (op[1] - op[0]) * (z + 1) / 2)

    out = []
    for a, b in edges:
        ds = [f"M{n(P[f][a][0])} {n(P[f][a][1])}L{n(P[f][b][0])} {n(P[f][b][1])}" for f in range(frames + 1)]
        os_ = [depth((P[f][a][2] + P[f][b][2]) / 2) for f in range(frames + 1)]
        out.append(f'<path d="{ds[0]}" stroke="{color}" stroke-width="{width}" stroke-linecap="round">'
                   f'{anim("d", dur, ds)}{anim("stroke-opacity", dur, os_)}</path>')
    if dot_r:
        for k in range(len(verts)):
            xs = [n(P[f][k][0]) for f in range(frames + 1)]
            ys = [n(P[f][k][1]) for f in range(frames + 1)]
            os_ = [depth(P[f][k][2]) for f in range(frames + 1)]
            out.append(f'<circle cx="{xs[0]}" cy="{ys[0]}" r="{dot_r}" fill="{dot_color}">'
                       f'{anim("cx", dur, xs)}{anim("cy", dur, ys)}{anim("opacity", dur, os_)}</circle>')
    return "".join(out)


def iso_slab(ox, oy, size, thick, top, left, right, stroke=GOLD, stroke_op=".5", inner="", rx=8):
    """Placa isométrica (topo + 2 faces laterais). `inner` é desenhado no plano do topo."""
    hw, hh = size * 0.866, size * 0.5
    L, B, R = (ox - hw, oy + hh), (ox, oy + 2 * hh), (ox + hw, oy + hh)

    def pts(*p):
        return " ".join(f"{n(a)},{n(b)}" for a, b in p)

    return (f'<polygon points="{pts(L, B, (B[0], B[1] + thick), (L[0], L[1] + thick))}" fill="{left}"/>'
            f'<polygon points="{pts(B, R, (R[0], R[1] + thick), (B[0], B[1] + thick))}" fill="{right}"/>'
            f'<g transform="matrix(.866 .5 -.866 .5 {n(ox)} {n(oy)})"><rect width="{size}" height="{size}" '
            f'rx="{rx}" fill="{top}" stroke="{stroke}" stroke-opacity="{stroke_op}" stroke-width="1.2"/>{inner}</g>')


def bob(content, amp, dur, begin=0.0):
    return (f'<g><animateTransform attributeName="transform" type="translate" dur="{dur}s" begin="{begin}s" '
            f'repeatCount="indefinite" values="0 0;0 {-amp};0 0" keyTimes="0;.5;1" calcMode="spline" '
            f'keySplines=".45 0 .55 1;.45 0 .55 1"/>{content}</g>')


def orbit_lines(cx, cy, rings, seed=1):
    """Elipses finas com um ponto dourado a percorrer — eco do hero de xdeltacore.com."""
    rnd = random.Random(seed)
    out = []
    for rx, ry, rot, dur in rings:
        path = f"M{n(cx - rx)} {cy}a{rx} {ry} 0 1 0 {2 * rx} 0a{rx} {ry} 0 1 0 {-2 * rx} 0"
        b = rnd.uniform(0, dur)
        out.append(f'<g transform="rotate({rot} {cx} {cy})"><ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" '
                   f'stroke="#FFFFFF" stroke-opacity=".07"/>'
                   f'<circle r="9" fill="{GOLD}" opacity=".14"><animateMotion dur="{dur}s" begin="-{b:.1f}s" '
                   f'repeatCount="indefinite" path="{path}"/></circle>'
                   f'<circle r="2.6" fill="{GOLD_L}"><animateMotion dur="{dur}s" begin="-{b:.1f}s" '
                   f'repeatCount="indefinite" path="{path}"/></circle></g>')
    return "".join(out)


FADE = (".f{opacity:0;animation:in .9s cubic-bezier(.2,.7,.2,1) forwards}"
        "@keyframes in{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}")


def fade(i: int, inner: str) -> str:
    return f'<g class="f" style="animation-delay:{0.12 * i:.2f}s">{inner}</g>'


# ───────────────────────── header ─────────────────────────
def header():
    W, H = 1200, 460
    cx, cy = 925, 222
    iv, ie = icosahedron()
    ov, oe = octahedron(0.5)
    solid = wireframe(iv, ie, cx, cy, 142, 72, 26,
                      lambda t: (0.38 + 0.18 * math.sin(TAU * t), TAU * t, 0.1 * math.sin(2 * TAU * t)),
                      GOLD, 1.5, op=(0.08, 0.95), dot_r=2.8)
    core = wireframe(ov, oe, cx, cy, 142, 72, 26, lambda t: (0.5, -2 * TAU * t, 0.3),
                     "#FFFFFF", 1, op=(0.04, 0.4))

    p, _ = pill(72, 70, "Disponível para novas oportunidades", pulse=True)
    facts = ["Faro, Portugal", "Full-stack · APIs · Infraestrutura", "Sistemas em produção"]
    fx, fparts = 72, []
    for i, f in enumerate(facts):
        if i:
            fparts.append(f'<rect x="{n(fx + 2)}" y="383" width="6" height="6" fill="{GOLD}" '
                          f'transform="rotate(45 {n(fx + 5)} 386)"/>')
            fx += 22
        fparts.append(f'<text x="{n(fx)}" y="391" font-family="{SANS}" font-size="15" font-weight="500" '
                      f'fill="{MUTED}">{esc(f)}</text>')
        fx += text_w(f, 15, factor=0.55) + 16

    text = (
        fade(0, p)
        + fade(1, f'<text x="68" y="188" font-family="{SANS}" font-size="92" font-weight="800" '
                  f'letter-spacing="-3" fill="{TXT}">Leonwardo</text>')
        + fade(2, f'<text x="73" y="228" font-family="{SANS}" font-size="13.5" font-weight="700" '
                  f'letter-spacing="3.6" fill="{GOLD}">SOFTWARE ENGINEER  ·  FULL-STACK &amp; INFRAESTRUTURA</text>')
        + fade(3, f'<text x="72" y="290" font-family="{SANS}" font-size="33" font-weight="600" '
                  f'letter-spacing="-.5" fill="{TXT}">Construo os sistemas que fazem</text>'
                  f'<text x="72" y="334" font-family="{SANS}" font-size="33" font-weight="600" '
                  f'letter-spacing="-.5" fill="{TXT}">as empresas <tspan font-family="{SERIF}" font-style="italic" '
                  f'font-weight="500" font-size="38" fill="url(#shine)">avançar.</tspan></text>')
        + fade(4, "".join(fparts))
    )
    defs = (
        "<defs>"
        f'<radialGradient id="glow"><stop offset="0" stop-color="{GOLD}" stop-opacity=".16"/>'
        f'<stop offset=".55" stop-color="{GOLD}" stop-opacity=".035"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
        f'<linearGradient id="shine" x1="0" x2="1" gradientUnits="objectBoundingBox">'
        f'<stop offset="0" stop-color="{GOLD_D}"/><stop offset=".45" stop-color="{GOLD}"/>'
        f'<stop offset=".55" stop-color="#FFF1CF"/><stop offset=".65" stop-color="{GOLD}"/><stop offset="1" stop-color="{GOLD_D}"/>'
        f'<animateTransform attributeName="gradientTransform" type="translate" values="-1 0;1 0" dur="5s" repeatCount="indefinite"/>'
        f'</linearGradient>'
        + gold_defs()
        + f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="22"/></clipPath>'
        "</defs>"
    )
    body = (
        defs + card(W, H, 22, BG)
        + '<g clip-path="url(#frame)">'
        + f'<circle cx="{cx}" cy="{cy}" r="340" fill="url(#glow)"/>'
        + orbit_lines(760, 236, [(640, 150, -7, 30), (520, 118, 5, 22), (300, 64, -16, 14)])
        + core + solid
        + text
        + f'<rect x="0" y="{H - 1.5}" width="{W}" height="1.5" fill="url(#goldH)" opacity=".7"/>'
        + "</g>"
    )
    write("header.svg", doc(W, H, "Leonwardo — Software Engineer, full-stack e infraestrutura. Construo os sistemas que fazem as empresas avançar.",
                            body, FADE, serif=True))


# ───────────────────────── botões de navegação ─────────────────────────
ICON_GLOBE = '<circle r="7.5"/><path d="M-7.5 0h15M0-7.5c3 3 3 12 0 15M0-7.5c-3 3-3 12 0 15"/>'
ICON_GRID = ('<rect x="-7" y="-7" width="6" height="6" rx="1.5"/><rect x="1" y="-7" width="6" height="6" rx="1.5"/>'
             '<rect x="-7" y="1" width="6" height="6" rx="1.5"/><rect x="1" y="1" width="6" height="6" rx="1.5"/>')
ICON_DOC = '<path d="M-5.5-8h7l4 4v12h-11z"/><path d="M-2.5-1h5M-2.5 3h5"/>'
ICON_MAIL = '<rect x="-8" y="-6" width="16" height="12" rx="2"/><path d="M-7.5-5 0 1l7.5-6"/>'
ICON_CODE = '<path d="M-3-7 3 7M-5.5-4-9 0l3.5 4M5.5-4 9 0l-3.5 4"/>'
ICON_LAYERS = '<path d="M0-8 8-4 0 0-8-4z"/><path d="M-8 0 0 4 8 0M-8 4 0 8 8 4"/>'
ICON_CHAT = ('<path d="M-8-5.5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H-1l-4 3.5V4.5h-1a2 2 0 0 1-2-2z"/>'
             '<path d="M-3.5-1.5h7M-3.5 1.5h4"/>')


def button(name, label, primary=False, icon=""):
    size = 15
    H = 52
    w = int(text_w(label, size, 0.3) + (86 if icon else 60))
    fill = GOLD if primary else CARD
    col = "#14110A" if primary else TXT
    stroke = GOLD if primary else EDGE2
    ic = ""
    if icon:
        ic = (f'<g transform="translate(26 {H / 2})" stroke="{GOLD if not primary else col}" stroke-width="1.6" '
              f'stroke-linecap="round" stroke-linejoin="round">{icon}</g>')
    tx = 46 if icon else 26
    body = (f'<rect x=".75" y=".75" width="{w - 1.5}" height="{H - 1.5}" rx="{H / 2 - 1}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
            + ic
            + f'<text x="{tx}" y="{H / 2 + 5.5}" font-family="{SANS}" font-size="{size}" font-weight="700" fill="{col}">{esc(label)}</text>'
            + f'<g transform="translate({w - 28} {H / 2})" stroke="{col}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
              f'<path d="M-5 0h9M0-4.5l4.5 4.5-4.5 4.5"><animateTransform attributeName="transform" type="translate" '
              f'values="0 0;3 0;0 0" dur="2.2s" repeatCount="indefinite"/></path></g>')
    write(f"btn-{name}.svg", doc(w, H, label, body))


# ───────────────────────── títulos de secção ─────────────────────────
def section(idx: int, title: str, kicker: str):
    W, H = 1200, 104
    tw = text_w(title, 34, -0.5, 0.56)
    lx = 4 + tw + 28
    body = (
        "<defs>" + gold_defs()
        + f'<linearGradient id="fade" x1="0" x2="1"><stop offset="0" stop-color="{EDGE2}"/>'
          f'<stop offset="1" stop-color="{EDGE2}" stop-opacity="0"/></linearGradient></defs>'
        + f'<text x="4" y="30" font-family="{SANS}" font-size="13" font-weight="700" letter-spacing="3.2" fill="{GOLD}">'
          f'{idx:02d}<tspan fill="{EDGE2}">  ——  </tspan><tspan fill="{MUTED}">{esc(kicker)}</tspan></text>'
        + f'<text x="2" y="78" font-family="{SANS}" font-size="34" font-weight="700" letter-spacing="-.5" fill="{TXT}">{esc(title)}</text>'
        + f'<rect x="{n(lx)}" y="67" width="{n(W - lx - 4)}" height="1" fill="url(#fade)"/>'
        + f'<rect x="{n(lx)}" y="66.5" width="140" height="2" fill="url(#goldH)">{anim("x", 6, [n(lx - 140), W])}</rect>'
    )
    write(f"sec-{idx:02d}.svg", doc(W, H, f"{idx:02d} — {title}", body))


# ───────────────────────── perfil + globo ─────────────────────────
def about():
    W, H = 1200, 500
    head = (
        f'<text x="56" y="72" font-family="{SANS}" font-size="12" font-weight="700" letter-spacing="3.2" fill="{GOLD}">PERFIL</text>'
        f'<text x="56" y="116" font-family="{SANS}" font-size="27" font-weight="700" letter-spacing="-.4" fill="{TXT}">Software completo, do primeiro</text>'
        f'<text x="56" y="152" font-family="{SANS}" font-size="27" font-weight="700" letter-spacing="-.4" fill="{TXT}">esboço até à '
        f'<tspan font-family="{SERIF}" font-style="italic" font-weight="500" font-size="30" fill="{GOLD}">produção.</tspan></text>'
    )
    para = ["Engenheiro de software em Faro. Desenho e construo sistemas",
            "completos — interfaces, APIs, dados e servidores — e mantenho-os",
            "estáveis em produção. Fundei a X Delta Core, onde desenvolvo",
            "produtos como o XDC Control e o XDC Portal."]
    body_txt = "".join(f'<text x="56" y="{202 + i * 27}" font-family="{SANS}" font-size="16.5" fill="{SOFT}">{esc(l)}</text>'
                       for i, l in enumerate(para))
    pillars = [("01", "Produto & UI", ["Interfaces rápidas,", "claras e acessíveis."]),
               ("02", "Back-end & APIs", ["Serviços seguros e", "APIs documentadas."]),
               ("03", "Infraestrutura", ["Linux, deploy e", "monitorização 24/7."])]
    cols = []
    for i, (num, t, lines) in enumerate(pillars):
        x = 56 + i * 222
        cols.append(fade(2 + i,
            f'<rect x="{x}" y="340" width="204" height="1" fill="{EDGE2}"/>'
            f'<rect x="{x}" y="339.5" width="36" height="2" fill="{GOLD}"/>'
            f'<text x="{x}" y="380" font-family="{SERIF}" font-style="italic" font-size="22" fill="{GOLD}">{num}</text>'
            f'<text x="{x + 36}" y="380" font-family="{SANS}" font-size="18" font-weight="700" fill="{TXT}">{esc(t)}</text>'
            + "".join(f'<text x="{x}" y="{412 + k * 22}" font-family="{SANS}" font-size="14" fill="{MUTED}">{esc(l)}</text>'
                      for k, l in enumerate(lines))))

    gx, gy, R = 965, 226, 158
    frames, gdur = 48, 32
    th = [TAU * f / frames for f in range(frames + 1)]
    g = [f'<circle cx="{gx}" cy="{gy}" r="270" fill="url(#gglow)"/>',
         f'<circle cx="{gx}" cy="{gy}" r="{R}" fill="url(#sphere)" stroke="{GOLD}" stroke-opacity=".45"/>']
    for lat in (-60, -30, 0, 30, 60):
        yy = gy - R * math.sin(math.radians(lat))
        hw = R * math.cos(math.radians(lat))
        g.append(f'<line x1="{n(gx - hw)}" y1="{n(yy)}" x2="{n(gx + hw)}" y2="{n(yy)}" stroke="{GOLD}" '
                 f'stroke-opacity="{".3" if lat == 0 else ".12"}"/>')
    for k in range(6):
        lam = math.radians(k * 30)
        rxs = [n(R * abs(math.sin(lam + t))) for t in th]
        g.append(f'<ellipse cx="{gx}" cy="{gy}" rx="{rxs[0]}" ry="{R}" stroke="{GOLD}" stroke-opacity=".16">'
                 f'{anim("rx", gdur, rxs)}</ellipse>')
    N, ga = 130, math.pi * (3 - 5 ** 0.5)
    for i in range(N):
        yv = 1 - 2 * (i + 0.5) / N
        lat, lon = math.asin(yv), i * ga
        xs = [n(gx + R * math.cos(lat) * math.sin(lon + t)) for t in th]
        os_ = [n2(max(0.0, math.cos(lat) * math.cos(lon + t)) ** 0.8 * 0.9) for t in th]
        g.append(f'<circle cx="{xs[0]}" cy="{n(gy - R * yv)}" r="1.7" fill="{GOLD_L}">'
                 f'{anim("cx", gdur, xs)}{anim("opacity", gdur, os_)}</circle>')
    flat, flon = math.radians(37.02), math.radians(-35)
    mx = [f"{n(R * math.cos(flat) * math.sin(flon + t))} 0" for t in th]
    mo = [n2(min(1.0, max(0.0, math.cos(flat) * math.cos(flon + t) * 3))) for t in th]
    my = gy - R * math.sin(flat)
    g.append(f'<g><animateTransform attributeName="transform" type="translate" dur="{gdur}s" repeatCount="indefinite" '
             f'values="{";".join(mx)}"/>{anim("opacity", gdur, mo)}'
             f'<circle cx="{gx}" cy="{n(my)}" r="4.5" fill="{GOLD}"/>'
             f'<circle cx="{gx}" cy="{n(my)}" r="4.5" stroke="{GOLD}" stroke-width="1.5">{anim("r", 2, [4.5, 18])}{anim("stroke-opacity", 2, [1, 0])}</circle>'
             f'<path d="M{gx} {n(my)}l22-26h40" stroke="#FFFFFF" stroke-opacity=".5"/>'
             f'<text x="{gx + 66}" y="{n(my - 22)}" font-family="{SANS}" font-size="13" font-weight="700" fill="{TXT}">Faro</text></g>')
    g.append(f'<text x="{gx}" y="432" text-anchor="middle" font-family="{SANS}" font-size="15" font-weight="700" fill="{TXT}">Faro, Portugal</text>'
             f'<text x="{gx}" y="456" text-anchor="middle" font-family="{SANS}" font-size="12.5" letter-spacing="1" fill="{MUTED}">'
             f'37.0194° N  ·  7.9322° W  ·  Projetos em toda a Europa</text>')

    defs = ("<defs>"
            f'<radialGradient id="sphere" cx=".36" cy=".3" r=".8"><stop offset="0" stop-color="#2A2416"/>'
            f'<stop offset=".6" stop-color="#0F0F0C"/><stop offset="1" stop-color="#060707"/></radialGradient>'
            f'<radialGradient id="gglow"><stop offset="0" stop-color="{GOLD}" stop-opacity=".13"/>'
            f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="20"/></clipPath>'
            "</defs>")
    body = (defs + card(W, H) + '<g clip-path="url(#frame)">' + fade(0, head) + fade(1, body_txt)
            + "".join(cols) + "".join(g) + "</g>")
    write("about.svg", doc(W, H, "Perfil: engenheiro de software em Faro, Portugal. Produto e interface, back-end e APIs, infraestrutura.",
                           body, FADE, serif=True))


# ───────────────────────── sistemas ─────────────────────────
def sys_control():
    W, H = 1200, 540
    S, OX = 240, 900
    hw, hh = S * 0.866, S * 0.5

    def slab(thick, top, l, r, op, inner):
        return iso_slab(OX, 0, S, thick, top, l, r, GOLD, op, inner, 14)

    grid = "".join(f'<line x1="{i * S / 8:.0f}" y1="8" x2="{i * S / 8:.0f}" y2="{S - 8}" stroke="{GOLD}" stroke-opacity=".1"/>'
                   f'<line x1="8" y1="{i * S / 8:.0f}" x2="{S - 8}" y2="{i * S / 8:.0f}" stroke="{GOLD}" stroke-opacity=".1"/>'
                   for i in range(1, 8))
    nodes = "".join(f'<rect x="{x}" y="{y}" width="32" height="32" rx="6" fill="{GOLD}" fill-opacity=".15" stroke="{GOLD}" stroke-opacity=".6">'
                    f'{anim("fill-opacity", 2.6, [0.08, 0.5, 0.08], begin=-k * 0.5)}</rect>'
                    for k, (x, y) in enumerate(((36, 36), (164, 46), (54, 164), (172, 170), (104, 104))))
    base = slab(14, "#0C0D0B", "#15130E", "#211D13", ".3", grid + nodes)
    pts = [(16, 184), (40, 146), (64, 160), (88, 108), (112, 124), (136, 80), (160, 96), (184, 58), (208, 72), (226, 40)]
    ld = "M" + "L".join(f"{x} {y}" for x, y in pts)
    mid = slab(10, "#0E0E0C", "#17140E", "#241F14", ".45",
               f'<path d="{ld}L226 {S - 16}L16 {S - 16}Z" fill="url(#area)"/>'
               f'<path d="{ld}" stroke="{GOLD}" stroke-width="2.6" stroke-linejoin="round" stroke-dasharray="400" stroke-dashoffset="400">'
               '<animate attributeName="stroke-dashoffset" dur="6s" repeatCount="indefinite" values="400;0;0;400" keyTimes="0;.45;.85;1"/></path>'
               f'<text x="16" y="28" font-family="{SANS}" font-size="13" font-weight="800" fill="{TXT}">Monitorização</text>'
               f'<text x="16" y="44" font-family="{SANS}" font-size="10" fill="{MUTED}">CPU · RAM · rede · disco</text>')
    bars = ""
    for i in range(7):
        hs = [30 + (i * 37) % 60, 70 + (i * 53) % 70, 25 + (i * 29) % 50, 30 + (i * 37) % 60]
        ys = [n(S - 24 - h) for h in hs]
        bars += (f'<rect x="{22 + i * 20}" y="{ys[0]}" width="12" height="{hs[0]}" rx="3" fill="{GOLD}" fill-opacity="{n2(0.35 + i * 0.09)}">'
                 f'{anim("height", 3.8, hs, begin=-i * 0.3)}{anim("y", 3.8, ys, begin=-i * 0.3)}</rect>')
    top = slab(8, "#100F0C", "#1A170F", "#2A2416", ".75",
               bars + f'<circle cx="186" cy="70" r="36" stroke="#2A2416" stroke-width="9"/>'
               f'<circle cx="186" cy="70" r="36" stroke="{GOLD}" stroke-width="9" stroke-linecap="round" stroke-dasharray="226" transform="rotate(-90 186 70)">'
               f'{anim("stroke-dashoffset", 7, [226, 60, 110, 226])}</circle>'
               f'<text x="186" y="76" text-anchor="middle" font-family="{SANS}" font-size="16" font-weight="800" fill="{TXT}">XDC</text>'
               f'<text x="22" y="32" font-family="{SANS}" font-size="13" font-weight="800" fill="{TXT}">Deploy</text>'
               f'<text x="22" y="48" font-family="{SANS}" font-size="10" fill="{GREEN}">● publicado</text>')
    yb, ym, yt = 236, 156, 76
    beams = "".join(f'<line x1="{n(OX + dx)}" y1="{n(yt + dy)}" x2="{n(OX + dx)}" y2="{n(yb + dy)}" stroke="{GOLD}" '
                    f'stroke-opacity=".3" stroke-dasharray="3 5">{anim("stroke-dashoffset", 1.6, [0, -16])}</line>'
                    for dx, dy in ((-hw, hh), (hw, hh), (0, 2 * hh)))
    scene = (f'<ellipse cx="{OX}" cy="{yb + 2 * hh + 36}" rx="250" ry="34" fill="url(#shadow)"/>' + beams
             + f'<g transform="translate(0 {yb})">{bob(base, 4, 7)}</g>'
             + f'<g transform="translate(0 {ym})">{bob(mid, 7, 6, -2)}</g>'
             + f'<g transform="translate(0 {yt})">{bob(top, 10, 5, -1)}</g>')

    feats = ["Monitorização em tempo real", "Deploy direto do GitHub", "Domínios e HTTPS",
             "Bases de dados", "Docker e firewall", "Terminal e ficheiros web"]
    ft = ""
    for i, f in enumerate(feats):
        x, y = 58 + (i % 2) * 270, 304 + (i // 2) * 36
        ft += (f'<rect x="{x}" y="{y - 10}" width="7" height="7" fill="{GOLD}" transform="rotate(45 {x + 3.5} {y - 6.5})"/>'
               f'<text x="{x + 20}" y="{y}" font-family="{SANS}" font-size="16" font-weight="500" fill="{SOFT}">{esc(f)}</text>')
    st, _ = pill(58, 52, "EM PRODUÇÃO · v0.9.1 · PROJETO PRINCIPAL", GREEN)
    meta, mx = "", 58
    for lab, val in (("PAPEL", "Produto & engenharia"), ("STACK", "Python · FastAPI"), ("LICENÇA", "Source-available")):
        meta += (f'<text x="{mx}" y="438" font-family="{SANS}" font-size="10.5" font-weight="700" letter-spacing="2" fill="{MUTED}">{lab}</text>'
                 f'<text x="{mx}" y="460" font-family="{SANS}" font-size="14.5" font-weight="600" fill="{TXT}">{esc(val)}</text>')
        mx += 172
    cta = (f'<g transform="translate(58 484)"><rect width="196" height="40" rx="20" fill="{GOLD}"/>'
           f'<text x="22" y="25.5" font-family="{SANS}" font-size="14" font-weight="800" fill="#14110A">Ver repositório</text>'
           f'<path d="M160 20h12M167 14.5l5.5 5.5-5.5 5.5" stroke="#14110A" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
           f'<animateTransform attributeName="transform" type="translate" values="0 0;3 0;0 0" dur="2.2s" repeatCount="indefinite"/></path></g>')
    left = (fade(0, st)
            + fade(1, f'<text x="54" y="148" font-family="{SANS}" font-size="60" font-weight="800" letter-spacing="-2" fill="{TXT}">XDC '
                      f'<tspan font-family="{SERIF}" font-style="italic" font-weight="500" fill="{GOLD}">Control</tspan></text>')
            + fade(2, f'<text x="58" y="194" font-family="{SANS}" font-size="18.5" fill="{SOFT}">O seu servidor num só ecrã. Painel de gestão para</text>'
                      f'<text x="58" y="222" font-family="{SANS}" font-size="18.5" fill="{SOFT}">servidores Linux, instalado na própria máquina,</text>'
                      f'<text x="58" y="250" font-family="{SANS}" font-size="18.5" fill="{SOFT}">que nunca altera nada sem confirmação.</text>')
            + fade(3, ft) + fade(4, f'<rect x="58" y="408" width="500" height="1" fill="{EDGE2}"/>' + meta) + fade(5, cta))
    defs = ("<defs>"
            f'<linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GOLD}" stop-opacity=".35"/>'
            f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></linearGradient>'
            f'<radialGradient id="shadow"><stop offset="0" stop-color="{GOLD}" stop-opacity=".2"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="bgl" cx=".76" cy=".5" r=".6"><stop offset="0" stop-color="#17140D"/><stop offset="1" stop-color="{CARD}"/></radialGradient>'
            f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="20"/></clipPath>' + gold_defs() + "</defs>")
    body = (defs + card(W, H, 20, "url(#bgl)") + '<g clip-path="url(#frame)">' + scene + left
            + f'<rect x="0" y="0" width="{W}" height="1.5" fill="url(#goldH)" opacity=".8"/></g>')
    write("sys-control.svg", doc(W, H, "XDC Control — painel de gestão para servidores Linux. Em produção, v0.9.1. Abrir repositório.",
                                 body, FADE, serif=True))


def emblem_portal(cx, cy):
    out = ""
    for k, (dy, op) in enumerate(((44, ".25"), (14, ".45"), (-16, ".8"))):
        inner = ""
        if k == 2:
            inner = (f'<rect x="12" y="12" width="40" height="7" rx="3.5" fill="{GOLD}"/>'
                     f'<rect x="12" y="28" width="66" height="5" rx="2.5" fill="{SOFT}" fill-opacity=".5"/>'
                     f'<rect x="12" y="40" width="52" height="5" rx="2.5" fill="{SOFT}" fill-opacity=".35"/>'
                     f'<rect x="12" y="62" width="66" height="18" rx="5" fill="{GOLD}" fill-opacity=".18" stroke="{GOLD}" stroke-opacity=".5">'
                     f'{anim("fill-opacity", 3, [0.1, 0.4, 0.1])}</rect>')
        slab = iso_slab(cx, cy - 60, 92, 7, "#111210", "#1A170F", "#2A2416", GOLD, op, inner, 10)
        out += f'<g transform="translate(0 {dy})">{bob(slab, 3 + k * 2, 5 + k, -k)}</g>'
    return out


def emblem_money(cx, cy):
    out = ""
    for i, h in enumerate((30, 52, 78, 104)):
        x = cx - 66 + i * 36
        y = cy + 52 - i * 14
        hs = [h, h * 0.75, h]

        def faces(v):
            return (f"{n(x)},{n(y)} {n(x + 14)},{n(y + 8)} {n(x + 14)},{n(y + 8 - v)} {n(x)},{n(y - v)}",
                    f"{n(x + 14)},{n(y + 8)} {n(x + 28)},{n(y)} {n(x + 28)},{n(y - v)} {n(x + 14)},{n(y + 8 - v)}",
                    f"{n(x)},{n(y - v)} {n(x + 14)},{n(y - v - 8)} {n(x + 28)},{n(y - v)} {n(x + 14)},{n(y + 8 - v)}")
        f0 = faces(h)
        seq = [faces(v) for v in hs]
        b = -i * 0.4
        out += (f'<polygon points="{f0[0]}" fill="#1E1A11">{anim("points", 4, [s[0] for s in seq], begin=b)}</polygon>'
                f'<polygon points="{f0[1]}" fill="#2D2717">{anim("points", 4, [s[1] for s in seq], begin=b)}</polygon>'
                f'<polygon points="{f0[2]}" fill="{GOLD}" fill-opacity="{n2(0.45 + i * 0.18)}">{anim("points", 4, [s[2] for s in seq], begin=b)}</polygon>')
    out += (f'<path d="M{cx - 70} {cy + 6}C{cx - 30} {cy - 6} {cx} {cy - 30} {cx + 60} {cy - 74}" stroke="{GOLD_L}" stroke-width="2" '
            f'stroke-dasharray="4 5">{anim("stroke-dashoffset", 1.4, [0, -18])}</path>'
            f'<circle cx="{cx + 60}" cy="{cy - 74}" r="4" fill="{GOLD_L}"/>')
    return out


def emblem_radar(cx, cy):
    out = ""
    for r in (26, 50, 74):
        out += f'<ellipse cx="{cx}" cy="{cy}" rx="{r}" ry="{n(r * 0.58)}" stroke="{GOLD}" stroke-opacity=".3"/>'
    a = -0.7
    out += (f'<line x1="{cx - 80}" y1="{cy}" x2="{cx + 80}" y2="{cy}" stroke="{GOLD}" stroke-opacity=".15"/>'
            f'<g transform="matrix(1 0 0 .58 0 {n(cy * 0.42)})"><path d="M{cx} {cy}L{cx + 74} {cy}A74 74 0 0 0 '
            f'{n(cx + 74 * math.cos(a))} {n(cy + 74 * math.sin(a))}Z" fill="url(#sweep)">'
            f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="4s" repeatCount="indefinite"/></path></g>')
    for i, (dx, dy) in enumerate(((30, -12), (-44, 18), (52, 24), (-20, -30))):
        out += f'<circle cx="{cx + dx}" cy="{cy + dy}" r="3.5" fill="{GOLD_L}">{anim("opacity", 4, [0.2, 1, 0.2], begin=-i)}</circle>'
    out += (f'<line x1="{cx}" y1="{cy}" x2="{cx}" y2="{cy - 86}" stroke="{GOLD}" stroke-opacity=".5"/>'
            f'<circle cx="{cx}" cy="{cy - 90}" r="5" fill="{GOLD}"/>'
            f'<circle cx="{cx}" cy="{cy - 90}" r="5" stroke="{GOLD}">{anim("r", 2, [5, 16])}{anim("stroke-opacity", 2, [1, 0])}</circle>')
    return out


def sys_row(name, kicker, title, desc, tags, status, status_col, meta, cta, emblem):
    W, H = 1200, 270
    em = emblem(150, 142)
    tg, tx = "", 268
    for t in tags:
        p, w = pill(tx, 196, t, SOFT, 11.5, dot=False, fill_op=0.03, h=26)
        tg += p
        tx += w + 8
    sp, sw = pill(0, 0, status, status_col)
    status_svg = f'<g transform="translate({n(W - 40 - sw)} 36)">{sp}</g>'
    meta_svg = ""
    for i, (lab, val) in enumerate(meta):
        y = 104 + i * 46
        meta_svg += (f'<text x="900" y="{y}" font-family="{SANS}" font-size="10.5" font-weight="700" letter-spacing="2" fill="{MUTED}">{lab}</text>'
                     f'<text x="900" y="{y + 20}" font-family="{SANS}" font-size="14.5" font-weight="600" fill="{TXT}">{esc(val)}</text>')
    cw = text_w(cta, 14, 0, 0.6) + 66
    cta_svg = (f'<g transform="translate({n(W - 40 - cw)} 204)"><rect x=".75" y=".75" width="{n(cw - 1.5)}" height="38.5" rx="19.25" '
               f'fill="{GOLD}" fill-opacity=".08" stroke="{GOLD}" stroke-opacity=".6" stroke-width="1.5"/>'
               f'<text x="20" y="25" font-family="{SANS}" font-size="14" font-weight="800" fill="{GOLD}">{esc(cta)}</text>'
               f'<path d="M{n(cw - 34)} 20h12M{n(cw - 27)} 14.5l5.5 5.5-5.5 5.5" stroke="{GOLD}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
               f'<animateTransform attributeName="transform" type="translate" values="0 0;3 0;0 0" dur="2.2s" repeatCount="indefinite"/></path></g>')
    text = (f'<text x="268" y="66" font-family="{SANS}" font-size="11.5" font-weight="700" letter-spacing="3" fill="{GOLD}">{esc(kicker)}</text>'
            f'<text x="266" y="112" font-family="{SANS}" font-size="36" font-weight="800" letter-spacing="-1" fill="{TXT}">{esc(title)}</text>'
            + "".join(f'<text x="268" y="{146 + i * 25}" font-family="{SANS}" font-size="16" fill="{SOFT}">{esc(l)}</text>'
                      for i, l in enumerate(desc)))
    defs = ("<defs>" + gold_defs()
            + f'<radialGradient id="eg"><stop offset="0" stop-color="{GOLD}" stop-opacity=".14"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
            + f'<linearGradient id="sweep" x1="0" x2="1"><stop offset="0" stop-color="{GOLD}" stop-opacity=".45"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></linearGradient>'
            + f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="20"/></clipPath>'
            + '<clipPath id="em"><rect x="24" y="24" width="222" height="222" rx="16"/></clipPath></defs>')
    body = (defs + card(W, H) + '<g clip-path="url(#frame)">'
            + f'<rect x="24" y="24" width="222" height="222" rx="16" fill="{CARD2}" stroke="{EDGE}"/>'
            + f'<g clip-path="url(#em)"><circle cx="135" cy="135" r="120" fill="url(#eg)"/>'
            + f'<g transform="translate(-15 -7)">{em}</g></g>'
            + f'<line x1="872" y1="40" x2="872" y2="230" stroke="{EDGE}"/>'
            + fade(0, text) + fade(1, tg) + fade(2, status_svg + meta_svg) + fade(3, cta_svg)
            + f'<rect x="0" y="0" width="{W}" height="1.5" fill="url(#goldH)" opacity=".5">{anim("x", 8, [-W, W])}</rect>'
            + "</g>")
    write(f"sys-{name}.svg", doc(W, H, f"{title} — {kicker}. {status}.", body, FADE))


def systems():
    sys_control()
    sys_row("portal", "SITE INSTITUCIONAL · PORTAL DE CLIENTES", "X Delta Core",
            ["Site da empresa com serviços, casos e pedidos de orçamento, e portal",
             "onde cada cliente acompanha projetos, tickets, reuniões e faturas."],
            ["6 idiomas", "Portal de clientes", "Verificação em 2 passos"],
            "EM PRODUÇÃO", GREEN, [("ENDEREÇO", "xdeltacore.com"), ("INCLUI", "Site · Portal · Orçamentos")],
            "Abrir site", emblem_portal)
    sys_row("trackitmoney", "APLICAÇÃO WEB · FINANÇAS PESSOAIS E NEGÓCIO", "TrackItMoney",
            ["Finanças pessoais e de negócio: transações, subscrições, cofres,",
             "empréstimos, investimentos e ROI, com exportação Excel real."],
            ["React 18", "TypeScript", "XDC API", "15 conectores"],
            "EM PRODUÇÃO · v1.4", GREEN, [("ENDEREÇO", "track.xdeltacore.com"), ("RELAÇÃO", "Projeto parceiro")],
            "Abrir aplicação", emblem_money)
    sys_row("vigil", "APP DESKTOP E MOBILE · EM DESENHO", "Vigil",
            ["Os servidores sempre à vista: widget no topo do ecrã no macOS e",
             "Windows e app Android e iOS, com túneis cifrados e ações rápidas."],
            ["macOS · Windows", "Android · iOS", "Emparelhamento por QR", "Ponta a ponta"],
            "EM ESPECIFICAÇÃO", GOLD, [("FASE", "Especificação técnica"), ("INTEGRA", "XDC Control")],
            "Ler especificação", emblem_radar)


# ───────────────────────── arquitetura / stack ─────────────────────────
ICONS = Path(__file__).resolve().parent / "icons"


def logo(icon_id, x, y, size, uid, mono="", color=GOLD):
    """Logótipo real (skillicons, guardado em tools/icons) embutido no SVG, ou monograma."""
    path = ICONS / f"{icon_id}.svg" if icon_id else None
    if not path or not path.exists():
        return (f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{n(size * 0.234)}" fill="#242938"/>'
                f'<text x="{n(x + size / 2)}" y="{n(y + size * 0.64)}" text-anchor="middle" font-family="{SANS}" '
                f'font-size="{n(size * 0.36)}" font-weight="800" fill="{color}">{esc(mono)}</text>')
    raw = path.read_text(encoding="utf-8")
    inner = re.search(r'<g transform="translate\(0, 0\)">\s*(<svg.*</svg>)\s*</g>', raw, re.S).group(1)
    inner = re.sub(r"^<svg[^>]*>", f'<svg x="{n(x)}" y="{n(y)}" width="{size}" height="{size}" viewBox="0 0 256 256" fill="none">',
                   inner, count=1)
    for i in set(re.findall(r'\bid="([^"]+)"', inner)):
        inner = (inner.replace(f'id="{i}"', f'id="{uid}{i}"').replace(f"url(#{i})", f"url(#{uid}{i})")
                 .replace(f'href="#{i}"', f'href="#{uid}{i}"'))
    return inner


def stack():
    W, H = 1200, 540
    layers = [
        ("Interface", ["Web apps, portais e sites", "rápidos e acessíveis."],
         [("React", "react"), ("TypeScript", "ts"), ("Vite", "vite"), ("Tailwind CSS", "tailwind"),
          ("JavaScript", "js"), ("HTML5 & CSS", "html")], "TrackItMoney · XDC Portal"),
        ("Serviços & APIs", ["APIs documentadas e", "serviços seguros."],
         [("Node.js", "nodejs"), ("Express", "express"), ("Python", "py"), ("FastAPI", "fastapi"),
          ("ASP.NET Core", "dotnet"), ("PHP", "php")], "XDC Control · XDC API"),
        ("Dados", ["Modelos claros, relatórios", "e exportação."],
         [("MySQL", "mysql"), ("PostgreSQL", "postgres"), ("SQLite", "sqlite"),
          ("ExcelJS", None, "XLS", "#3FB27F"), ("Chart.js", None, "CH", "#FF6384"), ("Recharts", None, "RC", "#22B5BF")],
         "Dashboards BI · TrackItMoney"),
        ("Infraestrutura", ["Servidores geridos, deploy", "e monitorização."],
         [("Linux", "linux"), ("Nginx", "nginx"), ("Docker", "docker"), ("Cloudflare", "cloudflare"),
          ("GitHub Actions", "githubactions"), ("Git", "git")], "XDC Control"),
    ]
    cw, gap, x0, y0, ch = 264, 28, 30, 30, 480
    out = []
    for i, (name, desc, tools, used) in enumerate(layers):
        x = x0 + i * (cw + gap)
        stack3d = ""
        for k in range(4):
            active = k == i
            oy = y0 + 62 - (3 - k) * 16
            stack3d += iso_slab(x + cw - 64, oy, 50, 6,
                                "#3A311C" if active else "#111412", "#4A3E22" if active else "#181B19",
                                "#5A4B28" if active else "#1E2220", GOLD if active else "#FFFFFF",
                                ".95" if active else ".14", "", 6)
        tl = ""
        for j, tool in enumerate(tools):
            t, icon_id = tool[0], tool[1]
            ty = y0 + 206 + j * 36
            tl += (logo(icon_id, x + 24, ty, 28, f"i{i}{j}", *(tool[2:4]))
                   + f'<text x="{x + 64}" y="{ty + 19.5}" font-family="{SANS}" font-size="15.5" font-weight="600" fill="{TXT}">{esc(t)}</text>')
        out.append(fade(i,
            f'<rect x="{x}" y="{y0}" width="{cw}" height="{ch}" rx="16" fill="{CARD2}" stroke="{EDGE}"/>'
            f'<rect x="{x + 24}" y="{y0}" width="44" height="2" fill="{GOLD}"/>'
            + bob(stack3d, 3, 6, -i * 1.2)
            + f'<text x="{x + 24}" y="{y0 + 56}" font-family="{SERIF}" font-style="italic" font-size="28" fill="{GOLD}">0{i + 1}</text>'
            f'<text x="{x + 24}" y="{y0 + 146}" font-family="{SANS}" font-size="22" font-weight="800" letter-spacing="-.4" fill="{TXT}">{esc(name)}</text>'
            + "".join(f'<text x="{x + 24}" y="{y0 + 172 + k * 20}" font-family="{SANS}" font-size="13.5" fill="{MUTED}">{esc(l)}</text>'
                      for k, l in enumerate(desc))
            + tl
            + f'<line x1="{x + 24}" y1="{y0 + 432}" x2="{x + cw - 24}" y2="{y0 + 432}" stroke="{EDGE}"/>'
            f'<text x="{x + 24}" y="{y0 + 452}" font-family="{SANS}" font-size="10" font-weight="700" letter-spacing="2" fill="{MUTED}">EM PRODUÇÃO EM</text>'
            f'<text x="{x + 24}" y="{y0 + 469}" font-family="{SANS}" font-size="13" font-weight="700" fill="{GOLD}">{esc(used)}</text>'))
        if i < 3:
            ax = x + cw
            out.append(f'<line x1="{ax}" y1="{y0 + 140}" x2="{ax + gap}" y2="{y0 + 140}" stroke="{GOLD}" stroke-opacity=".35"/>'
                       f'<circle cy="{y0 + 140}" r="3" fill="{GOLD_L}"><animate attributeName="cx" values="{ax};{ax + gap}" dur="1.4s" '
                       f'begin="{-i * 0.45:.2f}s" repeatCount="indefinite"/>{anim("opacity", 1.4, [0, 1, 0], begin=-i * 0.45)}</circle>')
    write("stack.svg", doc(W, H, "Arquitetura e stack: Interface, Serviços & APIs, Dados e Infraestrutura",
                           card(W, H) + "".join(out), FADE, serif=True))


# ───────────────────────── contactos ─────────────────────────
def contact(name, kicker, value, sub, icon, primary=False):
    W, H = 590, 150
    bg = "#17140D" if primary else CARD
    stroke = GOLD if primary else EDGE
    body = (card(W, H, 18, bg, stroke)
            + f'<rect x="28" y="39" width="72" height="72" rx="16" fill="{GOLD}" fill-opacity="{".16" if primary else ".07"}" stroke="{GOLD}" stroke-opacity=".35"/>'
            + f'<g transform="translate(64 75) scale(1.7)" stroke="{GOLD}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">{icon}</g>'
            + f'<text x="124" y="56" font-family="{SANS}" font-size="11" font-weight="700" letter-spacing="2.6" fill="{GOLD}">{esc(kicker)}</text>'
            + f'<text x="123" y="88" font-family="{SANS}" font-size="23" font-weight="800" letter-spacing="-.4" fill="{TXT}">{esc(value)}</text>'
            + f'<text x="124" y="113" font-family="{SANS}" font-size="13.5" fill="{MUTED}">{esc(sub)}</text>'
            + f'<g transform="translate({W - 50} 75)" stroke="{GOLD}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
              f'<circle r="17" stroke-opacity=".35"/><path d="M-5 0h10M0-5l5 5-5 5">'
              f'<animateTransform attributeName="transform" type="translate" values="0 0;2.5 0;0 0" dur="2.2s" repeatCount="indefinite"/></path></g>')
    write(f"contact-{name}.svg", doc(W, H, f"{kicker}: {value}", body))


def contacts():
    contact("hire", "OPORTUNIDADES · EMAIL", "fleonwardo@gmail.com", "Funções, freelance e colaborações", ICON_MAIL, True)
    contact("github", "CÓDIGO", "github.com/Leonwardo", "Repositórios e contribuições", ICON_CODE)
    contact("company", "PROJETOS PARA EMPRESAS", "Via X Delta Core", "Proposta técnica em 2 h úteis", ICON_DOC)
    contact("discord", "COMUNIDADE", "Discord", "Conversa direta e partilha técnica", ICON_CHAT)


# ───────────────────────── rodapé ─────────────────────────
def footer():
    W, H = 1200, 280
    sep = f'  <tspan fill="{GOLD}">·</tspan>  '
    body = (
        "<defs>" + gold_defs()
        + f'<radialGradient id="glow"><stop offset="0" stop-color="{GOLD}" stop-opacity=".12"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
        + f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="20"/></clipPath></defs>'
        + card(W, H, 20, BG)
        + '<g clip-path="url(#frame)">'
        + '<ellipse cx="600" cy="120" rx="460" ry="130" fill="url(#glow)"/>'
        # órbita larga que contorna o conteúdo (não passa por cima do texto)
        + orbit_lines(600, 140, [(585, 126, 0, 40)], seed=4)
        + f'<g transform="translate(600 44)"><rect x="-7" y="-7" width="14" height="14" fill="none" stroke="{GOLD}" '
          f'stroke-width="1.4" transform="rotate(45)"/><rect x="-2.5" y="-2.5" width="5" height="5" fill="{GOLD}" transform="rotate(45)"/></g>'
        # mesma tipografia do header: uma só família e um só tamanho
        + f'<text x="600" y="118" text-anchor="middle" font-family="{SANS}" font-size="60" font-weight="800" letter-spacing="-2.4" fill="{TXT}">'
          f'Leon<tspan fill="{GOLD}">wardo</tspan></text>'
        + f'<text x="600" y="152" text-anchor="middle" font-family="{SANS}" font-size="13" font-weight="700" letter-spacing="3.6" fill="{SOFT}">'
          f'SOFTWARE ENGINEER  ·  FULL-STACK &amp; INFRAESTRUTURA</text>'
        + f'<text x="600" y="182" text-anchor="middle" font-family="{SANS}" font-size="14" fill="{MUTED}">'
          f'Produto{sep}APIs{sep}Dados{sep}Infraestrutura</text>'
        + f'<line x1="380" y1="210" x2="820" y2="210" stroke="{EDGE2}"/>'
        + f'<text x="600" y="240" text-anchor="middle" font-family="{SANS}" font-size="13.5" font-weight="600" fill="{SOFT}">'
          f'fleonwardo@gmail.com{sep}github.com/Leonwardo{sep}Faro, Portugal</text>'
        + f'<rect x="0" y="0" width="{W}" height="1.5" fill="url(#goldH)" opacity=".7"/></g>'
    )
    write("footer.svg", doc(W, H, "Leonwardo — Software Engineer, full-stack e infraestrutura. fleonwardo@gmail.com. Faro, Portugal.", body))


if __name__ == "__main__":
    print("A gerar assets/ …")
    header()
    button("work", "Ver trabalho", icon=ICON_GRID)
    button("stack", "Stack técnica", icon=ICON_LAYERS)
    button("contact", "Contactar", primary=True, icon=ICON_MAIL)
    for i, (t, k) in enumerate([
        ("Perfil", "QUEM SOU"),
        ("Trabalho selecionado", "SISTEMAS QUE CONSTRUÍ"),
        ("Stack técnica", "CAMADAS E FERRAMENTAS"),
        ("Atividade", "GITHUB + ORGANIZAÇÕES · ATUALIZAÇÃO AUTOMÁTICA"),
        ("Contacto", "OPORTUNIDADES E COLABORAÇÕES"),
    ], start=1):
        section(i, t, k)
    about()
    systems()
    stack()
    contacts()
    footer()
    print("OK")
