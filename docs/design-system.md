<p align="center"><img src="assets/v1/lang-en-on.svg" height="34" alt="English (current)"/>&nbsp;<a href="pt-PT/design-system.md"><img src="assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="pt-BR/design-system.md"><img src="assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="es/design-system.md"><img src="assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="fr/design-system.md"><img src="assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="de/design-system.md"><img src="assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="assets/v1/page-design-en.svg" width="100%" alt="XDC Keel · Design system — the panel's design system. Colour, type, shape, components and states, taken from the code."/>

The XDC Keel interface is plain HTML, CSS and JavaScript in `web/`, with no build step and no UI library. This page describes the design as it is in the code today: every value below is read from `web/style.css`, `web/xdc.css`, `web/glass.css`, `web/apple.css`, `web/theme.js` and `web/core.js`, with the file and line where it lives, so it can be checked and kept in step.

## Keel and Vigil

The two products share graphite, warm gold and the geometry of the rack units. The Vigil aperture identifies monitoring and the open Keel hull identifies the management panel. The default brand preset is `keel` (name «Keel», subtitle «X DELTA CORE», mark `web/brand/keel-mark.svg`, `server/panel.py:21`). While it is active, with no accent theme and no custom logo chosen, `theme.js` sets a gold accent: `#ddba72` in dark mode and a deeper `#80622a` in light mode, for readable controls (`theme.js:28-30`).

`web/index.html` loads the style sheets in this order, and the later ones win: `style.css` → `xdc.css` → `glass.css` → `apple.css` → `metrics.css` → `sitesec.css`. `apple.css` comes last and holds the final type, radii and control sizes.

<a name="principles"></a>
<img src="assets/v1/design-en-01.svg" width="100%" alt="01 — Principles"/>

| Principle | What it means on screen |
|---|---|
| **The system's own look** | System fonts, capsule buttons, concentric corners and materials that follow Apple's Human Interface Guidelines. Liquid glass only on navigation (sidebar, top bar, dialogs, menus, notices); content sits on solid materials. |
| **Calm by default** | Dark graphite surfaces, one accent colour, status colours only where there is a status. Numbers use tabular figures so they do not jump as they update. |
| **Dangerous things are quiet and confirmed** | Destructive actions live in a «More» menu or a danger button; confirmations put focus on «Cancel», so a stray Enter does nothing. |
| **Respect the person's settings** | Reduced motion, reduced transparency, increased contrast and forced colours are all honoured; a «Light» effects mode removes blur on small machines. |
| **Brand without breaking contrast** | Any accent the person picks is adjusted in `theme.js` until text on it and links in it reach a 4.5:1 contrast. |

<a name="colour"></a>
<img src="assets/v1/design-en-02.svg" width="100%" alt="02 — Colour"/>

<img src="assets/v1/ds-palette-en.svg" width="100%" alt="Base colour tokens in dark and light mode, from web/style.css lines 6 to 44."/>

| Token | Dark | Light | Use |
|---|---|---|---|
| `--bg` · `--bg-2` | `#0b0c0f` · `#0f1115` | `#f2f4f7` · `#eaedf2` | Page background |
| `--surface` · `-2` · `-3` | `#121419` · `#16181e` · `#1c1f27` | `#ffffff` · `#f7f8fb` · `#eef1f5` | Cards, raised layers, hover (`--hover` = `--surface-3`) |
| `--border` · `--border-strong` | `#23262e` · `#2f333d` | `#e1e5ec` · `#cbd1dc` | Hairlines and field outlines |
| `--text` · `--text-2` · `--muted` | `#f2f4f0` · `#c3c7cf` · `#8a8f99` | `#141a22` · `#3d4756` · `#5d6878` | Text by emphasis |
| `--faint` | `#868c97` (`xdc.css:788`) | `#5d6678` (`xdc.css:869`) | Placeholders and the least important hints |
| `--acc` · `--acc-ink` | `#2f6bff` · `#fff` | `#3b55d9` | Accent and the text drawn on it |
| `--acc-solid` | accent mixed toward black (`xdc.css:806-810`) | plain accent | Filled buttons and checkboxes with safe contrast |
| `--success` | `#4ade80` | `#087a52` (`xdc.css:876`, over `#0a8a5c` in `style.css:40`) | Online, passed, saved |
| `--warning` | `#ffb547` | `#9a5f05` | Needs a look soon |
| `--danger` | `#ff5a5f` | `#c4304a` | Failed, destructive |
| `--info` | `var(--acc2)` | `var(--acc2)` | Neutral information |

Each status colour has a `-soft` companion (12% alpha in dark mode, a pale tint in light mode) for backgrounds of badges and notices.

<img src="assets/v1/ds-accents-en.svg" width="100%" alt="Accent presets t-azul, t-indigo, t-esmeralda, t-ambar, t-rubi and custom, the X Delta Core gold brand in dark and light, and the four chart series colours."/>

**Accent presets.** The theme is a class on `<html>`: `t-azul` `#3d7bff`, `t-indigo` `#7c6cff`, `t-esmeralda` `#10b981`, `t-ambar` `#f5a524` (dark ink `#17120a`), `t-rubi` `#f43f5e`, plus `custom` (starts at `#ff4fa3`) and `claro` (`style.css:31-35`, `theme.js:20`).

**Brands.** *Settings → Appearance & brand* offers four ready-made brands (`BRAND_CARDS` in `web/pages-system.js:209-214`; presets in `server/panel.py:25`): **Keel** (the default, `data-brand="keel"`, gold accent set by `theme.js` as above), **XDC Control** (the original blue brand with the X, still listed under its former name; empty `data-brand`), **X Delta Core** (`data-brand="xdeltacore"`) and **TechLab**. With the X Delta Core preset and no custom accent, the accent turns gold in CSS: `#c9a45c` with ink `#141008` and `--acc2` `#e2c385` in dark mode, `#80622a` with `--acc2` `#6f5420` in light mode (`xdc.css:1017-1021`). The TechLab preset only swaps logos; it does not change colour tokens.

**Charts.** `--c1` is the accent, then `#2dd4bf`, `#fbbf24` and `#a78bfa` (light: `#0d9488`, `#d08a2a`, `#7c3aed`).

**Materials.** Glass tokens in `glass.css:7-21` (`--glass`, `--glass-line`, `--glass-blur: blur(22px) saturate(1.7)`) and the HIG materials in `apple.css:8-27` (`--material`, `--hairline`, `--liquid`, `--liquid-blur: blur(30px) saturate(1.9)`), each with a light value.

<a name="typography"></a>
<img src="assets/v1/design-en-03.svg" width="100%" alt="03 — Typography"/>

<img src="assets/v1/ds-type-en.svg" width="100%" alt="Type scale: page title 28 px weight 750, heading 1 1.75 rem weight 700, metric 2 rem weight 680, heading 2 0.95 rem weight 650, heading 3 0.875 rem weight 600, body 13.5 px, label 11.5 px weight 600, and the monospace stack."/>

- **Text:** `--font` is the system's own font: `-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", Inter, system-ui, Roboto, sans-serif` (`apple.css:9`).
- **Code and numbers in code:** `--mono` is `ui-monospace, "SF Mono", SFMono-Regular, "Cascadia Code", "JetBrains Mono", Consolas, monospace` (`apple.css:10`).
- **Base:** 16 px root; body text 13.5 px with `-0.006em` letter-spacing (`apple.css:29`). Long text uses a line height between 1.55 and 1.7.
- **Numbers:** tabular figures in tables, counters, KPIs and metric values (`apple.css:794`, `style.css:261`).

| Role | Size and weight | Where |
|---|---|---|
| Page title | 28 px · 750 | `.page-head h1` (`xdc.css:7`) |
| Heading 1 | 1.75 rem · 700 · `-0.022em` (1.5 rem on phones) | `apple.css:33` |
| Heading 2 | .95 rem · 650 | `style.css:53`, `apple.css:34` |
| Heading 3 | .875 rem · 600 | `style.css` |
| Metric value | 2 rem · 680 · line height 1.15 | `style.css:261` |
| Label | 11.5 px · 600 | `apple.css:36-37` |

There are no type-scale tokens yet: sizes are literal values in each rule. A single scale is item 12.1 of the [0.9 roadmap](roadmap-0.9.md).

<a name="shape-and-spacing"></a>
<img src="assets/v1/design-en-04.svg" width="100%" alt="04 — Shape and spacing"/>

<img src="assets/v1/ds-shape-en.svg" width="100%" alt="Corner radii 24, 18, 13, 11 and 999 pixels, concentric corners, and control heights of 28, 36 and 44 pixels, raised to 44 on touch screens."/>

| Token | Value | Use |
|---|---|---|
| `--r-window` | 24 px | Dialogs and windows |
| `--r-card` | 18 px | Cards and panels |
| nested | 13 px | A panel inside a panel, so corners stay concentric (`apple.css:45`) |
| `--r-field` | 11 px | Text fields |
| `--r-ctl` | 999 px | Buttons, tabs and pills are capsules |
| `--side-w` · `--rail-w` | 264 px · 68 px | Open sidebar · icon rail |
| `--top-h` · `--inset` | 60 px · 10 px | Top bar height · window inset |

**Control heights** (`apple.css:785-790`), with a fine pointer: `.button` 36 px, `.sm` and `.tiny` 28 px, `.lg` 44 px, `.icon-button` 32 px. On touch screens (`pointer: coarse`) every control grows to at least 44 px (small ones to 40 px, `apple.css:778-783`); the smallest target anywhere is 24 px (`xdc.css:814-818`).

**Spacing** is not tokenised: the common gaps are 18 px between grid items (`style.css:171`) and 16, 12 and 10 px inside cards.

**Breakpoints.** The sidebar becomes a drawer at 860 px; dialogs become bottom sheets below 640 px. Other breakpoints in use: 1280, 1200, 1100, 760, 720, 560, 520, 480, 420 and 350 px.

**Layers** (z-index): top bar 20, scrim 25, sidebar 30 (40 on desktop), popovers 40, colour picker 60, «More» menu 90, power overlay 100, select menus 400, toasts 1000, guided tour on top of everything.

<a name="components"></a>
<img src="assets/v1/design-en-05.svg" width="100%" alt="05 — Components"/>

<img src="assets/v1/ds-components-en.svg" width="100%" alt="Components drawn with the X Delta Core preset in dark mode: primary, default, danger and ghost buttons, status badges, capsule tabs, a focused field and an invalid field with its message, switches, checkboxes, the six-cell two-factor code, a toast with progress, and a metric card with a chart."/>

| Component | Classes | Notes |
|---|---|---|
| Button | `.button` + `.primary` `.danger` `.danger.solid` `.ghost` `.sm` `.tiny` `.lg` `.full` `.icon-only` | Capsule radius; the primary fill is `--acc-solid`; `.is-busy` shows a spinner (`style.css:200-216`, `apple.css:50-58`) |
| Icon button | `.icon-button`, `.button-group` | Round, 32 px (`apple.css:59`) |
| Card | `.panel` with `.panel-head` `.panel-body` `.panel-foot`; `.card`, `.metric-card`, `.kpi`, `.status-card` | Solid material, 18 px radius (`apple.css:40-45`) |
| Badge and pill | `.badge` ok · warn · bad · info · mute; `.pill`, `.status-pill`, `.chip`, `.count` | Status colour on its `-soft` background (`xdc.css:24-25`) |
| Tabs | `.tabs` (capsule segmented control), `.seg`, `.mode-switch`, `.vtab` | Wrap on desktop, scroll sideways on touch (`glass.css:126-128`, `apple.css:313`, `apple.css:772`) |
| Dialog | `dialog.ui-dialog` with `.sm` 440 px, `.lg` 760 px, `.xl` 1040 px, `.drawer`, `.palette` | Glass, 24 px radius; a bottom sheet with a grabber below 640 px (`apple.css:68-74`, `apple.css:291-299`) |
| Menus | `.popover`, `.more-menu` / `.more-item`, `.sel-menu` / `.sel-row` | `.sel-menu` is the custom select from `select.js`, with groups, search and keyboard support |
| Notices | `.toast` in `#toasts` (success, error, warning, with a progress bar), `.notice`, `.empty`, `.error-state` | `style.css:406-414`, `style.css:521-535` |
| Form field | `.field` with label, inputs at least 40 px high, `.field.invalid`, `.field-error` | Native selects get a chevron; checkboxes and radios are 18 px with a 6 px radius (`apple.css:205`, `apple.css:239-253`) |
| Switch | `.switch`, `.switch-btn` 44 × 24 px | `xdc.css:817` |
| Two-factor code | `.otp` with six `input.otp-cell` | 50 × 60 px cells, 15 px radius, 26 px monospace, a gap after the third; typing moves on, pasting fills all (`glass.css:223-244`) |
| Charts | `.chart-area`, `.chart-tooltip`, `svg.donut`, `.bar` | Drawn in SVG by the panel itself, no chart library |
| Loading | `.skeleton` (`.sk-title`, `.sk-card`, `.sk-chart`), `.spinner`, `.progress-line` | Shimmer of 1.4 s (`style.css:594-599`) |
| Shell | `.sidebar` (rail, `.side-open`, `.side-pinned`), `.nav-a`, `.topbar`, `.command-trigger` | Floating glass top bar (`apple.css:78-160`) |

<a name="icons"></a>
<img src="assets/v1/design-en-06.svg" width="100%" alt="06 — Icons"/>

Icons are an inline map of SVG paths, `ICONS`, in `web/core.js:11-62`. `icon(name)` returns `<svg viewBox="0 0 24 24" aria-hidden="true">` with the path (falling back to `server`), and markup written as `<i data-icon="name">` is filled in on render (`core.js:136`). There is no sprite file and no icon font.

All icons share one style (`style.css:65`): 24-unit grid, no fill, `stroke: currentColor`, stroke width 1.8, round caps and joins, drawn at 18 × 18 px by default (13 px in tiny buttons, 15 px in buttons, 20 px in large tiles). Because they use `currentColor`, an icon always takes the colour of the text next to it. The logo is a separate inline `svg.x-mark` in `index.html`.

<a name="states-and-accessibility"></a>
<img src="assets/v1/design-en-07.svg" width="100%" alt="07 — States and accessibility"/>

<img src="assets/v1/ds-states-en.svg" width="100%" alt="Button states: rest, hover, pressed at scale 0.97 with brightness 0.94, focus with a 3 px ring at offset 2, busy with a spinner, and disabled at opacity 0.5."/>

| State | How it looks | Where |
|---|---|---|
| Focus | 3 px solid ring in the accent at 70%, offset 2 px, the same on buttons and text fields | `apple.css:64`, `apple.css:802` |
| Pressed | Scale .97 and brightness .94 (icon buttons scale .94) | `apple.css:54` |
| Disabled | Opacity .5 (.45 on checkboxes and menu rows) | `style.css:62` |
| Busy | `.is-busy` spinner on the button, skeletons on pages | `style.css:214-215`, `style.css:594-599` |
| Invalid | `.field.invalid` with a message under the field; `core.js:609-652` also sets `aria-invalid="true"` and links the message with `aria-describedby` | `glass.css:119`, `style.css:434` |

| Person's setting | What the panel does | Where |
|---|---|---|
| `prefers-reduced-motion` | Animations and transitions drop to near zero | `style.css:660`, `glass.css:218`, `apple.css:179` |
| `prefers-reduced-transparency` or `forced-colors` | Blur removed, solid surfaces | `glass.css:211`, `apple.css:174`, `apple.css:405` |
| `prefers-contrast: more` | Stronger hairlines, opaque bars | `apple.css:169-173` |
| `forced-colors` | Native checkboxes come back | `apple.css:256` |
| No `backdrop-filter` support | Solid fallback | `glass.css:215` |
| «Light» effects (`html.lite`) | No blur, opaque floating layers, no decorative animation. On by choice, or automatically on machines with 2 cores or fewer, or 2 GB of memory or less | `theme.js:48-49`, `apple.css:481-484` |

<a name="contrast"></a>**Contrast.** Measured with the WCAG formula on the four background layers (`--bg`, `--surface`, `--surface-2`, `--surface-3`); the lowest value is shown. Body text needs 4.5:1.

| Pair | Dark | Light |
|---|---|---|
| `--text` | 14.9:1 | 15.4:1 |
| `--text-2` | 9.7:1 | 8.3:1 |
| `--muted` | 5.1:1 | 5.0:1 |
| `--faint` | 4.9:1 | 5.1:1 |
| `--success` · `--warning` · `--danger` as text | 9.4 · 9.4 · 5.4:1 | 4.7 · 4.6 · 4.8:1 |
| Links in `--acc2` (default blue · X Delta Core gold) | 6.7 · 9.7:1 | 5.3 · 6.3:1 |
| X Delta Core `--acc` `#80622a` as text | n/a | 5.0:1 |
| `--acc-ink` on `--acc-solid` (filled buttons, every preset) | 4.8:1 or more | 5.7:1 or more |
| `--acc-ink` on raw `--acc` for `t-azul` · `t-indigo` · `t-esmeralda` · `t-rubi` | **3.8 · 3.9 · 2.5 · 3.7:1** | n/a |

The last row matters wherever white text sits on the plain accent instead of `--acc-solid`.

<a name="motion"></a>
<img src="assets/v1/design-en-08.svg" width="100%" alt="08 — Motion"/>

| Token | Value | Use |
|---|---|---|
| `--ease` | `cubic-bezier(.2, .8, .2, 1)` | General transitions (`style.css:28`) |
| `--spring` | `cubic-bezier(.32, .72, 0, 1)` | Dialogs, drawers, the sidebar (`glass.css:14`) |
| `--side-t` | .26 s | Sidebar open and close (`apple.css:122`) |

Durations are literal, usually .15 s to .42 s: dialogs enter in .38 s and drawers in .42 s with `--spring` (`glass.css:144-145`). Pages rise in with a stagger of .04 s per block (`glass-rise`). Keyframes cover modal, drawer and toast entry and exit, skeleton shimmer, spinners, the two-factor cell pulse and the sign-in background drift.

<a name="light-dark-and-automatic"></a>
<img src="assets/v1/design-en-09.svg" width="100%" alt="09 — Light, dark and automatic"/>

`web/theme.js` decides the look before the page draws:

1. It reads `xdc-theme` (accent preset, default `azul`), `xdc-mode` (`dark`, `light` or `auto`), `xdc-accent`, `xdc-fx` and `xdc-side` from `localStorage`. A new installation with nothing stored starts in `auto` (`theme.js:19`).
2. Light mode is on when the theme is `claro`, the mode is `light`, or the mode is `auto` and the system prefers light (`matchMedia('(prefers-color-scheme: light)')`). In `auto` it follows the system live (`theme.js:5`, `theme.js:22`, `theme.js:52`).
3. It sets `t-<theme>` (and `t-claro` in light mode) on `<html>`, and for the Keel default gold, a custom accent or a preset on a light background it computes the ink colour by luminance and nudges `--acc2` until it reaches 4.5:1 against the surface (`theme.js:11-15`, `theme.js:27-38`).
4. It sets `<meta name="theme-color">` to `#0b0c0f` or `#f2f4f7`, so the browser chrome matches.

<br/>

<img src="assets/v1/footer-en.svg" width="100%" alt="XDC Keel by X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
