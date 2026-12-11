<p align="center"><a href="../design-system.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/design-system.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/design-system.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/design-system.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/design-system.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<img src="../assets/v1/lang-de-on.svg" height="34" alt="Deutsch (current)"/></p>

<img src="../assets/v1/page-design-de.svg" width="100%" alt="XDC Keel · Design System — das Design System des Panels. Farbe, Schrift, Form, Komponenten und Zustände, aus dem Code."/>

Die Oberfläche von XDC Keel besteht aus schlichtem HTML, CSS und JavaScript in `web/`, ohne Build-Schritt und ohne UI-Bibliothek. Diese Seite beschreibt das Design, wie es heute im Code steht: Jeder Wert unten ist aus `web/style.css`, `web/xdc.css`, `web/glass.css`, `web/apple.css`, `web/theme.js` und `web/core.js` gelesen, mit Datei und Zeile, in der er steht, damit er sich prüfen und aktuell halten lässt.

## Keel und Vigil

Die beiden Produkte teilen Graphit, warmes Gold und die Geometrie der Rack-Einheiten. Die Vigil-Blende kennzeichnet das Monitoring, der offene Keel-Rumpf das Verwaltungspanel. Die Standardmarke ist `keel` (Name „Keel“, Untertitel „X DELTA CORE“, Zeichen `web/brand/keel-mark.svg`, `server/panel.py:21`). Solange sie aktiv ist und weder ein Farbthema noch ein eigenes Logo gewählt wurde, setzt `theme.js` einen goldenen Akzent: `#ddba72` im dunklen Modus und ein tieferes `#80622a` im hellen Modus, für lesbare Steuerelemente (`theme.js:28-30`).

`web/index.html` lädt die Stylesheets in dieser Reihenfolge, und die späteren gewinnen: `style.css` → `xdc.css` → `glass.css` → `apple.css` → `metrics.css` → `sitesec.css`. `apple.css` kommt zuletzt und enthält die endgültige Schrift, die Radien und die Größen der Bedienelemente.

<a name="prinzipien"></a>
<img src="../assets/v1/design-de-01.svg" width="100%" alt="01 — Prinzipien"/>

| Prinzip | Was es auf dem Bildschirm bedeutet |
|---|---|
| **Der eigene Look des Systems** | Systemschriften, Kapsel-Schaltflächen, konzentrische Ecken und Materialien nach den Human Interface Guidelines von Apple. Liquid Glass nur in der Navigation (Seitenleiste, obere Leiste, Dialoge, Menüs, Hinweise); Inhalte liegen auf festen Materialien. |
| **Standardmäßig ruhig** | Dunkle Graphitflächen, eine Akzentfarbe, Statusfarben nur dort, wo es einen Status gibt. Zahlen verwenden tabellarische Ziffern, damit sie beim Aktualisieren nicht springen. |
| **Gefährliches ist leise und wird bestätigt** | Destruktive Aktionen liegen in einem Menü „Mehr“ oder hinter einer Gefahren-Schaltfläche; Bestätigungen setzen den Fokus auf „Abbrechen“, sodass ein versehentliches Enter nichts bewirkt. |
| **Die Einstellungen der Person respektieren** | Reduzierte Bewegung, reduzierte Transparenz, erhöhter Kontrast und erzwungene Farben werden alle berücksichtigt; ein Effektmodus „Leicht“ entfernt die Unschärfe auf kleinen Maschinen. |
| **Marke, ohne den Kontrast zu brechen** | Jeder Akzent, den die Person wählt, wird in `theme.js` angepasst, bis Text darauf und Links darin einen Kontrast von 4.5:1 erreichen. |

<a name="farbe"></a>
<img src="../assets/v1/design-de-02.svg" width="100%" alt="02 — Farbe"/>

<img src="../assets/v1/ds-palette-de.svg" width="100%" alt="Basis-Farbtokens im dunklen und hellen Modus, aus web/style.css, Zeilen 6 bis 44."/>

| Token | Dunkel | Hell | Verwendung |
|---|---|---|---|
| `--bg` · `--bg-2` | `#0b0c0f` · `#0f1115` | `#f2f4f7` · `#eaedf2` | Seitenhintergrund |
| `--surface` · `-2` · `-3` | `#121419` · `#16181e` · `#1c1f27` | `#ffffff` · `#f7f8fb` · `#eef1f5` | Karten, erhöhte Ebenen, Hover (`--hover` = `--surface-3`) |
| `--border` · `--border-strong` | `#23262e` · `#2f333d` | `#e1e5ec` · `#cbd1dc` | Haarlinien und Feldumrandungen |
| `--text` · `--text-2` · `--muted` | `#f2f4f0` · `#c3c7cf` · `#8a8f99` | `#141a22` · `#3d4756` · `#5d6878` | Text nach Gewichtung |
| `--faint` | `#868c97` (`xdc.css:788`) | `#5d6678` (`xdc.css:869`) | Platzhalter und die unwichtigsten Hinweise |
| `--acc` · `--acc-ink` | `#2f6bff` · `#fff` | `#3b55d9` | Akzent und der darauf gezeichnete Text |
| `--acc-solid` | Akzent zu Schwarz gemischt (`xdc.css:806-810`) | reiner Akzent | Gefüllte Schaltflächen und Checkboxen mit sicherem Kontrast |
| `--success` | `#4ade80` | `#087a52` (`xdc.css:876`, über `#0a8a5c` in `style.css:40`) | Online, bestanden, gespeichert |
| `--warning` | `#ffb547` | `#9a5f05` | Bald ansehen |
| `--danger` | `#ff5a5f` | `#c4304a` | Fehlgeschlagen, destruktiv |
| `--info` | `var(--acc2)` | `var(--acc2)` | Neutrale Information |

Jede Statusfarbe hat ein `-soft`-Gegenstück (12 % Alpha im dunklen Modus, ein blasser Ton im hellen Modus) für die Hintergründe von Badges und Hinweisen.

<img src="../assets/v1/ds-accents-de.svg" width="100%" alt="Akzent-Presets t-azul, t-indigo, t-esmeralda, t-ambar, t-rubi und custom, die goldene Marke X Delta Core in dunkel und hell und die vier Farben der Diagrammreihen."/>

**Akzent-Presets.** Das Theme ist eine Klasse auf `<html>`: `t-azul` `#3d7bff`, `t-indigo` `#7c6cff`, `t-esmeralda` `#10b981`, `t-ambar` `#f5a524` (dunkle Tinte `#17120a`), `t-rubi` `#f43f5e`, dazu `custom` (beginnt bei `#ff4fa3`) und `claro` (`style.css:31-35`, `theme.js:20`).

**Marken.** *Einstellungen → Darstellung & Marke* bietet vier fertige Marken (`BRAND_CARDS` in `web/pages-system.js:209-214`; Presets in `server/panel.py:25`): **Keel** (die Standardmarke, `data-brand="keel"`, mit dem Gold, das `theme.js` wie oben setzt), **XDC Control** (die ursprüngliche blaue Marke mit dem X, weiterhin unter ihrem früheren Namen gelistet; leeres `data-brand`), **X Delta Core** (`data-brand="xdeltacore"`) und **TechLab**. Mit dem Preset X Delta Core und ohne eigenen Akzent wird der Akzent in CSS golden: `#c9a45c` mit Tinte `#141008` und `--acc2` `#e2c385` im dunklen Modus, `#80622a` mit `--acc2` `#6f5420` im hellen Modus (`xdc.css:1017-1021`). Das Preset TechLab tauscht nur die Logos; es ändert keine Farbtokens.

**Diagramme.** `--c1` ist der Akzent, dann `#2dd4bf`, `#fbbf24` und `#a78bfa` (hell: `#0d9488`, `#d08a2a`, `#7c3aed`).

**Materialien.** Glas-Tokens in `glass.css:7-21` (`--glass`, `--glass-line`, `--glass-blur: blur(22px) saturate(1.7)`) und die HIG-Materialien in `apple.css:8-27` (`--material`, `--hairline`, `--liquid`, `--liquid-blur: blur(30px) saturate(1.9)`), jeweils mit einem Wert für den hellen Modus.

<a name="typografie"></a>
<img src="../assets/v1/design-de-03.svg" width="100%" alt="03 — Typografie"/>

<img src="../assets/v1/ds-type-de.svg" width="100%" alt="Schriftskala: Seitentitel 28 px Stärke 750, Überschrift 1 1.75 rem Stärke 700, Metrik 2 rem Stärke 680, Überschrift 2 0.95 rem Stärke 650, Überschrift 3 0.875 rem Stärke 600, Fließtext 13.5 px, Label 11.5 px Stärke 600 und der Monospace-Stack."/>

- **Text:** `--font` ist die eigene Schrift des Systems: `-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", Inter, system-ui, Roboto, sans-serif` (`apple.css:9`).
- **Code und Zahlen in Code:** `--mono` ist `ui-monospace, "SF Mono", SFMono-Regular, "Cascadia Code", "JetBrains Mono", Consolas, monospace` (`apple.css:10`).
- **Basis:** 16 px Root; Fließtext 13.5 px mit `-0.006em` Laufweite (`apple.css:29`). Längerer Text verwendet eine Zeilenhöhe zwischen 1.55 und 1.7.
- **Zahlen:** tabellarische Ziffern in Tabellen, Zählern, KPIs und Metrikwerten (`apple.css:794`, `style.css:261`).

| Rolle | Größe und Stärke | Wo |
|---|---|---|
| Seitentitel | 28 px · 750 | `.page-head h1` (`xdc.css:7`) |
| Überschrift 1 | 1.75 rem · 700 · `-0.022em` (1.5 rem auf Handys) | `apple.css:33` |
| Überschrift 2 | .95 rem · 650 | `style.css:53`, `apple.css:34` |
| Überschrift 3 | .875 rem · 600 | `style.css` |
| Metrikwert | 2 rem · 680 · Zeilenhöhe 1.15 | `style.css:261` |
| Label | 11.5 px · 600 | `apple.css:36-37` |

Es gibt noch keine Tokens für die Schriftskala: Die Größen sind feste Werte in jeder Regel. Eine einheitliche Skala ist Punkt 12.1 der [Roadmap 0.9](../roadmap-0.9.md).

<a name="form-und-abstaende"></a>
<img src="../assets/v1/design-de-04.svg" width="100%" alt="04 — Form und Abstände"/>

<img src="../assets/v1/ds-shape-de.svg" width="100%" alt="Eckenradien von 24, 18, 13, 11 und 999 Pixeln, konzentrische Ecken und Höhen der Bedienelemente von 28, 36 und 44 Pixeln, auf Touchscreens auf 44 angehoben."/>

| Token | Wert | Verwendung |
|---|---|---|
| `--r-window` | 24 px | Dialoge und Fenster |
| `--r-card` | 18 px | Karten und Panels |
| verschachtelt | 13 px | Ein Panel in einem Panel, damit die Ecken konzentrisch bleiben (`apple.css:45`) |
| `--r-field` | 11 px | Textfelder |
| `--r-ctl` | 999 px | Schaltflächen, Tabs und Pills sind Kapseln |
| `--side-w` · `--rail-w` | 264 px · 68 px | Offene Seitenleiste · Icon-Leiste |
| `--top-h` · `--inset` | 60 px · 10 px | Höhe der oberen Leiste · Fenstereinzug |

**Höhen der Bedienelemente** (`apple.css:785-790`), mit feinem Zeiger: `.button` 36 px, `.sm` und `.tiny` 28 px, `.lg` 44 px, `.icon-button` 32 px. Auf Touchscreens (`pointer: coarse`) wächst jedes Bedienelement auf mindestens 44 px (kleine auf 40 px, `apple.css:778-783`); das kleinste Ziel überhaupt misst 24 px (`xdc.css:814-818`).

**Abstände** sind nicht als Tokens erfasst: Die üblichen Abstände sind 18 px zwischen Rasterelementen (`style.css:171`) und 16, 12 und 10 px innerhalb von Karten.

**Breakpoints.** Die Seitenleiste wird bei 860 px zur Schublade; Dialoge werden unter 640 px zu Bottom Sheets. Weitere verwendete Breakpoints: 1280, 1200, 1100, 760, 720, 560, 520, 480, 420 und 350 px.

**Ebenen** (z-index): obere Leiste 20, Abdunklung 25, Seitenleiste 30 (40 auf dem Desktop), Popover 40, Farbwähler 60, Menü „Mehr“ 90, Power-Overlay 100, Auswahlmenüs 400, Toasts 1000, die geführte Tour über allem.

<a name="komponenten"></a>
<img src="../assets/v1/design-de-05.svg" width="100%" alt="05 — Komponenten"/>

<img src="../assets/v1/ds-components-de.svg" width="100%" alt="Komponenten, gezeichnet mit dem Preset X Delta Core im dunklen Modus: primäre, Standard-, Gefahren- und Ghost-Schaltflächen, Status-Badges, Kapsel-Tabs, ein fokussiertes Feld und ein ungültiges Feld mit seiner Meldung, Schalter, Checkboxen, der sechsstellige Zwei-Faktor-Code, ein Toast mit Fortschritt und eine Metrikkarte mit Diagramm."/>

| Komponente | Klassen | Hinweise |
|---|---|---|
| Schaltfläche | `.button` + `.primary` `.danger` `.danger.solid` `.ghost` `.sm` `.tiny` `.lg` `.full` `.icon-only` | Kapselradius; die primäre Füllung ist `--acc-solid`; `.is-busy` zeigt einen Spinner (`style.css:200-216`, `apple.css:50-58`) |
| Icon-Schaltfläche | `.icon-button`, `.button-group` | Rund, 32 px (`apple.css:59`) |
| Karte | `.panel` mit `.panel-head` `.panel-body` `.panel-foot`; `.card`, `.metric-card`, `.kpi`, `.status-card` | Festes Material, 18 px Radius (`apple.css:40-45`) |
| Badge und Pill | `.badge` ok · warn · bad · info · mute; `.pill`, `.status-pill`, `.chip`, `.count` | Statusfarbe auf ihrem `-soft`-Hintergrund (`xdc.css:24-25`) |
| Tabs | `.tabs` (Kapsel-Segmentsteuerung), `.seg`, `.mode-switch`, `.vtab` | Umbruch auf dem Desktop, seitliches Scrollen bei Touch (`glass.css:126-128`, `apple.css:313`, `apple.css:772`) |
| Dialog | `dialog.ui-dialog` mit `.sm` 440 px, `.lg` 760 px, `.xl` 1040 px, `.drawer`, `.palette` | Glas, 24 px Radius; unter 640 px ein Bottom Sheet mit Griff (`apple.css:68-74`, `apple.css:291-299`) |
| Menüs | `.popover`, `.more-menu` / `.more-item`, `.sel-menu` / `.sel-row` | `.sel-menu` ist die eigene Auswahl aus `select.js`, mit Gruppen, Suche und Tastatursteuerung |
| Hinweise | `.toast` in `#toasts` (Erfolg, Fehler, Warnung, mit Fortschrittsbalken), `.notice`, `.empty`, `.error-state` | `style.css:406-414`, `style.css:521-535` |
| Formularfeld | `.field` mit Label, Eingaben mindestens 40 px hoch, `.field.invalid`, `.field-error` | Native Auswahlfelder erhalten einen Chevron; Checkboxen und Radiobuttons sind 18 px mit 6 px Radius (`apple.css:205`, `apple.css:239-253`) |
| Schalter | `.switch`, `.switch-btn` 44 × 24 px | `xdc.css:817` |
| Zwei-Faktor-Code | `.otp` mit sechs `input.otp-cell` | Zellen 50 × 60 px, 15 px Radius, 26 px Monospace, eine Lücke nach der dritten; Tippen springt weiter, Einfügen füllt alle (`glass.css:223-244`) |
| Diagramme | `.chart-area`, `.chart-tooltip`, `svg.donut`, `.bar` | Vom Panel selbst in SVG gezeichnet, ohne Diagrammbibliothek |
| Laden | `.skeleton` (`.sk-title`, `.sk-card`, `.sk-chart`), `.spinner`, `.progress-line` | Schimmer von 1.4 s (`style.css:594-599`) |
| Rahmen | `.sidebar` (Leiste, `.side-open`, `.side-pinned`), `.nav-a`, `.topbar`, `.command-trigger` | Schwebende obere Leiste aus Glas (`apple.css:78-160`) |

<a name="icons"></a>
<img src="../assets/v1/design-de-06.svg" width="100%" alt="06 — Icons"/>

Icons sind eine Inline-Zuordnung von SVG-Pfaden, `ICONS`, in `web/core.js:11-62`. `icon(name)` gibt `<svg viewBox="0 0 24 24" aria-hidden="true">` mit dem Pfad zurück (mit `server` als Rückfall), und Markup in der Form `<i data-icon="name">` wird beim Rendern gefüllt (`core.js:136`). Es gibt keine Sprite-Datei und keine Icon-Schrift.

Alle Icons teilen einen Stil (`style.css:65`): 24er-Raster, keine Füllung, `stroke: currentColor`, Strichstärke 1.8, runde Enden und Ecken, standardmäßig mit 18 × 18 px gezeichnet (13 px in winzigen Schaltflächen, 15 px in Schaltflächen, 20 px in großen Kacheln). Weil sie `currentColor` verwenden, nimmt ein Icon immer die Farbe des Textes daneben an. Das Logo ist ein separates Inline-`svg.x-mark` in `index.html`.

<a name="zustaende-und-barrierefreiheit"></a>
<img src="../assets/v1/design-de-07.svg" width="100%" alt="07 — Zustände und Barrierefreiheit"/>

<img src="../assets/v1/ds-states-de.svg" width="100%" alt="Zustände einer Schaltfläche: Ruhe, Hover, gedrückt mit scale 0.97 und brightness 0.94, Fokus mit einem 3-px-Ring im Abstand 2, beschäftigt mit Spinner und deaktiviert mit opacity 0.5."/>

| Zustand | Wie er aussieht | Wo |
|---|---|---|
| Fokus | 3 px fester Ring in der Akzentfarbe zu 70 %, Abstand 2 px, gleich auf Schaltflächen und Textfeldern | `apple.css:64`, `apple.css:802` |
| Gedrückt | Skalierung .97 und Helligkeit .94 (Icon-Schaltflächen skalieren auf .94) | `apple.css:54` |
| Deaktiviert | Deckkraft .5 (.45 bei Checkboxen und Menüzeilen) | `style.css:62` |
| Beschäftigt | `.is-busy`-Spinner auf der Schaltfläche, Skeletons auf Seiten | `style.css:214-215`, `style.css:594-599` |
| Ungültig | `.field.invalid` mit einer Meldung unter dem Feld; `core.js:609-652` setzt außerdem `aria-invalid="true"` und verknüpft die Meldung über `aria-describedby` | `glass.css:119`, `style.css:434` |

| Einstellung der Person | Was das Panel tut | Wo |
|---|---|---|
| `prefers-reduced-motion` | Animationen und Übergänge fallen auf nahezu null | `style.css:660`, `glass.css:218`, `apple.css:179` |
| `prefers-reduced-transparency` oder `forced-colors` | Unschärfe entfernt, feste Flächen | `glass.css:211`, `apple.css:174`, `apple.css:405` |
| `prefers-contrast: more` | Kräftigere Haarlinien, deckende Leisten | `apple.css:169-173` |
| `forced-colors` | Native Checkboxen kehren zurück | `apple.css:256` |
| Keine Unterstützung für `backdrop-filter` | Feste Ersatzfläche | `glass.css:215` |
| Effekte „Leicht“ (`html.lite`) | Keine Unschärfe, deckende schwebende Ebenen, keine dekorative Animation. Auf Wunsch eingeschaltet oder automatisch auf Maschinen mit 2 Kernen oder weniger oder mit 2 GB Speicher oder weniger | `theme.js:48-49`, `apple.css:481-484` |

<a name="kontrast"></a>**Kontrast.** Gemessen mit der WCAG-Formel auf den vier Hintergrundebenen (`--bg`, `--surface`, `--surface-2`, `--surface-3`); angegeben ist der niedrigste Wert. Fließtext braucht 4.5:1.

| Paar | Dunkel | Hell |
|---|---|---|
| `--text` | 14.9:1 | 15.4:1 |
| `--text-2` | 9.7:1 | 8.3:1 |
| `--muted` | 5.1:1 | 5.0:1 |
| `--faint` | 4.9:1 | 5.1:1 |
| `--success` · `--warning` · `--danger` als Text | 9.4 · 9.4 · 5.4:1 | 4.7 · 4.6 · 4.8:1 |
| Links in `--acc2` (Standardblau · Gold von X Delta Core) | 6.7 · 9.7:1 | 5.3 · 6.3:1 |
| X Delta Core `--acc` `#80622a` als Text | n. z. | 5.0:1 |
| `--acc-ink` auf `--acc-solid` (gefüllte Schaltflächen, jedes Preset) | 4.8:1 oder mehr | 5.7:1 oder mehr |
| `--acc-ink` auf reinem `--acc` für `t-azul` · `t-indigo` · `t-esmeralda` · `t-rubi` | **3.8 · 3.9 · 2.5 · 3.7:1** | n. z. |

Die letzte Zeile ist überall relevant, wo weißer Text auf dem reinen Akzent statt auf `--acc-solid` steht.

<a name="bewegung"></a>
<img src="../assets/v1/design-de-08.svg" width="100%" alt="08 — Bewegung"/>

| Token | Wert | Verwendung |
|---|---|---|
| `--ease` | `cubic-bezier(.2, .8, .2, 1)` | Allgemeine Übergänge (`style.css:28`) |
| `--spring` | `cubic-bezier(.32, .72, 0, 1)` | Dialoge, Schubladen, die Seitenleiste (`glass.css:14`) |
| `--side-t` | .26 s | Öffnen und Schließen der Seitenleiste (`apple.css:122`) |

Dauern sind feste Werte, meist .15 s bis .42 s: Dialoge erscheinen in .38 s und Schubladen in .42 s mit `--spring` (`glass.css:144-145`). Seiten steigen gestaffelt mit .04 s pro Block ein (`glass-rise`). Keyframes decken das Erscheinen und Verschwinden von Modals, Schubladen und Toasts ab, den Schimmer der Skeletons, Spinner, das Pulsieren der Zwei-Faktor-Zelle und das Driften des Hintergrunds bei der Anmeldung.

<a name="hell-dunkel-und-automatisch"></a>
<img src="../assets/v1/design-de-09.svg" width="100%" alt="09 — Hell, dunkel und automatisch"/>

`web/theme.js` entscheidet über das Aussehen, bevor die Seite gezeichnet wird:

1. Es liest `xdc-theme` (Akzent-Preset, Standard `azul`), `xdc-mode` (`dark`, `light` oder `auto`), `xdc-accent`, `xdc-fx` und `xdc-side` aus `localStorage`. Eine neue Installation ohne gespeicherte Werte startet in `auto` (`theme.js:19`).
2. Der helle Modus ist aktiv, wenn das Theme `claro` ist, der Modus `light` ist oder der Modus `auto` ist und das System hell bevorzugt (`matchMedia('(prefers-color-scheme: light)')`). In `auto` folgt es dem System live (`theme.js:5`, `theme.js:22`, `theme.js:52`).
3. Es setzt `t-<theme>` (und im hellen Modus `t-claro`) auf `<html>` und berechnet für das Keel-Standardgold, einen eigenen Akzent oder ein Preset auf hellem Hintergrund die Tintenfarbe nach Leuchtdichte und verschiebt `--acc2`, bis es 4.5:1 gegenüber der Fläche erreicht (`theme.js:11-15`, `theme.js:27-38`).
4. Es setzt `<meta name="theme-color">` auf `#0b0c0f` oder `#f2f4f7`, damit die Browseroberfläche dazu passt.

<br/>

<img src="../assets/v1/footer-de.svg" width="100%" alt="XDC Keel von X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
