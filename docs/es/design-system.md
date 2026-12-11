<p align="center"><a href="../design-system.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/design-system.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/design-system.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<img src="../assets/v1/lang-es-on.svg" height="34" alt="Español (current)"/>&nbsp;<a href="../fr/design-system.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/design-system.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-design-es.svg" width="100%" alt="XDC Keel · Design system — el design system del panel. Color, tipografía, forma, componentes y estados, tomados del código."/>

La interfaz de XDC Keel es HTML, CSS y JavaScript sin más, en `web/`, sin paso de compilación y sin biblioteca de interfaz. Esta página describe el diseño tal como está hoy en el código: cada valor de abajo se lee de `web/style.css`, `web/xdc.css`, `web/glass.css`, `web/apple.css`, `web/theme.js` y `web/core.js`, con el archivo y la línea donde está, para que se pueda comprobar y mantener al día.

## Keel y Vigil

Los dos productos comparten el grafito, el dorado cálido y la geometría de las unidades de rack. La apertura de Vigil identifica la monitorización y el casco abierto de Keel identifica el panel de gestión. La marca predeterminada es `keel` (nombre «Keel», subtítulo «X DELTA CORE», símbolo `web/brand/keel-mark.svg`, `server/panel.py:21`). Mientras está activa, sin tema de color ni logotipo propio elegidos, `theme.js` fija un acento dorado: `#ddba72` en modo oscuro y un `#80622a` más profundo en modo claro, para controles legibles (`theme.js:28-30`).

`web/index.html` carga las hojas de estilo en este orden, y las posteriores ganan: `style.css` → `xdc.css` → `glass.css` → `apple.css` → `metrics.css` → `sitesec.css`. `apple.css` va al final y contiene la tipografía, los radios y los tamaños de control definitivos.

<a name="principios"></a>
<img src="../assets/v1/design-es-01.svg" width="100%" alt="01 — Principios"/>

| Principio | Qué significa en pantalla |
|---|---|
| **El aspecto propio del sistema** | Fuentes del sistema, botones en cápsula, esquinas concéntricas y materiales que siguen las Human Interface Guidelines de Apple. Vidrio líquido solo en la navegación (barra lateral, barra superior, diálogos, menús, avisos); el contenido se apoya en materiales sólidos. |
| **Calma por defecto** | Superficies de grafito oscuro, un solo color de acento, colores de estado solo donde hay un estado. Los números usan cifras tabulares para que no salten al actualizarse. |
| **Lo peligroso es discreto y se confirma** | Las acciones destructivas viven en un menú «Más» o en un botón de peligro; las confirmaciones ponen el foco en «Cancelar», así que un Enter accidental no hace nada. |
| **Respetar los ajustes de la persona** | Se respetan el movimiento reducido, la transparencia reducida, el contraste aumentado y los colores forzados; un modo de efectos «Ligero» quita el desenfoque en máquinas pequeñas. |
| **Marca sin romper el contraste** | Cualquier acento que la persona elija se ajusta en `theme.js` hasta que el texto sobre él y los enlaces en él alcanzan un contraste de 4.5:1. |

<a name="color"></a>
<img src="../assets/v1/design-es-02.svg" width="100%" alt="02 — Color"/>

<img src="../assets/v1/ds-palette-es.svg" width="100%" alt="Tokens de color base en modo oscuro y claro, de web/style.css, líneas 6 a 44."/>

| Token | Oscuro | Claro | Uso |
|---|---|---|---|
| `--bg` · `--bg-2` | `#0b0c0f` · `#0f1115` | `#f2f4f7` · `#eaedf2` | Fondo de la página |
| `--surface` · `-2` · `-3` | `#121419` · `#16181e` · `#1c1f27` | `#ffffff` · `#f7f8fb` · `#eef1f5` | Tarjetas, capas elevadas, hover (`--hover` = `--surface-3`) |
| `--border` · `--border-strong` | `#23262e` · `#2f333d` | `#e1e5ec` · `#cbd1dc` | Líneas finas y contornos de campos |
| `--text` · `--text-2` · `--muted` | `#f2f4f0` · `#c3c7cf` · `#8a8f99` | `#141a22` · `#3d4756` · `#5d6878` | Texto según el énfasis |
| `--faint` | `#868c97` (`xdc.css:788`) | `#5d6678` (`xdc.css:869`) | Placeholders y las indicaciones menos importantes |
| `--acc` · `--acc-ink` | `#2f6bff` · `#fff` | `#3b55d9` | Acento y el texto dibujado sobre él |
| `--acc-solid` | acento mezclado hacia el negro (`xdc.css:806-810`) | acento sin mezcla | Botones rellenos y casillas con contraste seguro |
| `--success` | `#4ade80` | `#087a52` (`xdc.css:876`, sobre `#0a8a5c` en `style.css:40`) | En línea, superado, guardado |
| `--warning` | `#ffb547` | `#9a5f05` | Conviene mirarlo pronto |
| `--danger` | `#ff5a5f` | `#c4304a` | Fallido, destructivo |
| `--info` | `var(--acc2)` | `var(--acc2)` | Información neutra |

Cada color de estado tiene un compañero `-soft` (alfa del 12% en modo oscuro, un tinte pálido en modo claro) para el fondo de insignias y avisos.

<img src="../assets/v1/ds-accents-es.svg" width="100%" alt="Presets de acento t-azul, t-indigo, t-esmeralda, t-ambar, t-rubi y custom, la marca dorada de X Delta Core en oscuro y claro, y los cuatro colores de las series de gráficos."/>

**Presets de acento.** El tema es una clase en `<html>`: `t-azul` `#3d7bff`, `t-indigo` `#7c6cff`, `t-esmeralda` `#10b981`, `t-ambar` `#f5a524` (tinta oscura `#17120a`), `t-rubi` `#f43f5e`, además de `custom` (empieza en `#ff4fa3`) y `claro` (`style.css:31-35`, `theme.js:20`).

**Marcas.** *Ajustes → Apariencia y marca* ofrece cuatro marcas listas (`BRAND_CARDS` en `web/pages-system.js:209-214`; presets en `server/panel.py:25`): **Keel** (la predeterminada, `data-brand="keel"`, con el dorado que pone `theme.js` como arriba), **XDC Control** (la marca original, azul y con la X, que sigue listada con su nombre anterior; `data-brand` vacío), **X Delta Core** (`data-brand="xdeltacore"`) y **TechLab**. Con el preset X Delta Core y sin acento personalizado, el acento pasa a dorado en CSS: `#c9a45c` con tinta `#141008` y `--acc2` `#e2c385` en modo oscuro, `#80622a` con `--acc2` `#6f5420` en modo claro (`xdc.css:1017-1021`). El preset TechLab solo cambia los logotipos; no cambia los tokens de color.

**Gráficos.** `--c1` es el acento, luego `#2dd4bf`, `#fbbf24` y `#a78bfa` (claro: `#0d9488`, `#d08a2a`, `#7c3aed`).

**Materiales.** Tokens de vidrio en `glass.css:7-21` (`--glass`, `--glass-line`, `--glass-blur: blur(22px) saturate(1.7)`) y los materiales HIG en `apple.css:8-27` (`--material`, `--hairline`, `--liquid`, `--liquid-blur: blur(30px) saturate(1.9)`), cada uno con un valor para el modo claro.

<a name="tipografia"></a>
<img src="../assets/v1/design-es-03.svg" width="100%" alt="03 — Tipografía"/>

<img src="../assets/v1/ds-type-es.svg" width="100%" alt="Escala tipográfica: título de página 28 px peso 750, encabezado 1 1.75 rem peso 700, métrica 2 rem peso 680, encabezado 2 0.95 rem peso 650, encabezado 3 0.875 rem peso 600, cuerpo 13.5 px, etiqueta 11.5 px peso 600, y la pila monoespaciada."/>

- **Texto:** `--font` es la fuente propia del sistema: `-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", Inter, system-ui, Roboto, sans-serif` (`apple.css:9`).
- **Código y números en código:** `--mono` es `ui-monospace, "SF Mono", SFMono-Regular, "Cascadia Code", "JetBrains Mono", Consolas, monospace` (`apple.css:10`).
- **Base:** raíz de 16 px; texto del cuerpo de 13.5 px con un espaciado entre letras de `-0.006em` (`apple.css:29`). El texto largo usa una altura de línea entre 1.55 y 1.7.
- **Números:** cifras tabulares en tablas, contadores, KPI y valores de métricas (`apple.css:794`, `style.css:261`).

| Función | Tamaño y peso | Dónde |
|---|---|---|
| Título de página | 28 px · 750 | `.page-head h1` (`xdc.css:7`) |
| Encabezado 1 | 1.75 rem · 700 · `-0.022em` (1.5 rem en teléfonos) | `apple.css:33` |
| Encabezado 2 | .95 rem · 650 | `style.css:53`, `apple.css:34` |
| Encabezado 3 | .875 rem · 600 | `style.css` |
| Valor de métrica | 2 rem · 680 · altura de línea 1.15 | `style.css:261` |
| Etiqueta | 11.5 px · 600 | `apple.css:36-37` |

Todavía no hay tokens de escala tipográfica: los tamaños son valores literales en cada regla. Una escala única es el punto 12.1 del [roadmap 0.9](../roadmap-0.9.md) (en portugués).

<a name="forma-y-espaciado"></a>
<img src="../assets/v1/design-es-04.svg" width="100%" alt="04 — Forma y espaciado"/>

<img src="../assets/v1/ds-shape-es.svg" width="100%" alt="Radios de esquina de 24, 18, 13, 11 y 999 píxeles, esquinas concéntricas, y alturas de control de 28, 36 y 44 píxeles, que suben a 44 en pantallas táctiles."/>

| Token | Valor | Uso |
|---|---|---|
| `--r-window` | 24 px | Diálogos y ventanas |
| `--r-card` | 18 px | Tarjetas y paneles |
| anidado | 13 px | Un panel dentro de otro, para que las esquinas sigan siendo concéntricas (`apple.css:45`) |
| `--r-field` | 11 px | Campos de texto |
| `--r-ctl` | 999 px | Botones, pestañas y píldoras son cápsulas |
| `--side-w` · `--rail-w` | 264 px · 68 px | Barra lateral abierta · riel de iconos |
| `--top-h` · `--inset` | 60 px · 10 px | Altura de la barra superior · margen interior de la ventana |

**Alturas de control** (`apple.css:785-790`), con un puntero fino: `.button` 36 px, `.sm` y `.tiny` 28 px, `.lg` 44 px, `.icon-button` 32 px. En pantallas táctiles (`pointer: coarse`) cada control crece hasta al menos 44 px (los pequeños hasta 40 px, `apple.css:778-783`); el objetivo más pequeño en cualquier lugar es de 24 px (`xdc.css:814-818`).

**El espaciado** no está tokenizado: los huecos habituales son 18 px entre elementos de la cuadrícula (`style.css:171`) y 16, 12 y 10 px dentro de las tarjetas.

**Puntos de corte.** La barra lateral pasa a ser un cajón a 860 px; los diálogos pasan a ser hojas inferiores por debajo de 640 px. Otros puntos de corte en uso: 1280, 1200, 1100, 760, 720, 560, 520, 480, 420 y 350 px.

**Capas** (z-index): barra superior 20, velo 25, barra lateral 30 (40 en escritorio), popovers 40, selector de color 60, menú «Más» 90, capa de apagado 100, menús de selección 400, toasts 1000, recorrido guiado por encima de todo.

<a name="componentes"></a>
<img src="../assets/v1/design-es-05.svg" width="100%" alt="05 — Componentes"/>

<img src="../assets/v1/ds-components-es.svg" width="100%" alt="Componentes dibujados con el preset X Delta Core en modo oscuro: botones principal, por defecto, de peligro y fantasma, insignias de estado, pestañas en cápsula, un campo con foco y un campo no válido con su mensaje, interruptores, casillas, el código de dos factores de seis celdas, un toast con progreso y una tarjeta de métrica con un gráfico."/>

| Componente | Clases | Notas |
|---|---|---|
| Botón | `.button` + `.primary` `.danger` `.danger.solid` `.ghost` `.sm` `.tiny` `.lg` `.full` `.icon-only` | Radio de cápsula; el relleno principal es `--acc-solid`; `.is-busy` muestra un indicador de carga (`style.css:200-216`, `apple.css:50-58`) |
| Botón de icono | `.icon-button`, `.button-group` | Redondo, 32 px (`apple.css:59`) |
| Tarjeta | `.panel` con `.panel-head` `.panel-body` `.panel-foot`; `.card`, `.metric-card`, `.kpi`, `.status-card` | Material sólido, radio de 18 px (`apple.css:40-45`) |
| Insignia y píldora | `.badge` ok · warn · bad · info · mute; `.pill`, `.status-pill`, `.chip`, `.count` | Color de estado sobre su fondo `-soft` (`xdc.css:24-25`) |
| Pestañas | `.tabs` (control segmentado en cápsula), `.seg`, `.mode-switch`, `.vtab` | Se ajustan en varias líneas en escritorio, se desplazan de lado en pantallas táctiles (`glass.css:126-128`, `apple.css:313`, `apple.css:772`) |
| Diálogo | `dialog.ui-dialog` con `.sm` 440 px, `.lg` 760 px, `.xl` 1040 px, `.drawer`, `.palette` | Vidrio, radio de 24 px; una hoja inferior con asa por debajo de 640 px (`apple.css:68-74`, `apple.css:291-299`) |
| Menús | `.popover`, `.more-menu` / `.more-item`, `.sel-menu` / `.sel-row` | `.sel-menu` es el select personalizado de `select.js`, con grupos, búsqueda y soporte de teclado |
| Avisos | `.toast` en `#toasts` (éxito, error, advertencia, con barra de progreso), `.notice`, `.empty`, `.error-state` | `style.css:406-414`, `style.css:521-535` |
| Campo de formulario | `.field` con etiqueta, entradas de al menos 40 px de alto, `.field.invalid`, `.field-error` | Los select nativos llevan un chevron; las casillas y los botones de opción miden 18 px con un radio de 6 px (`apple.css:205`, `apple.css:239-253`) |
| Interruptor | `.switch`, `.switch-btn` 44 × 24 px | `xdc.css:817` |
| Código de dos factores | `.otp` con seis `input.otp-cell` | Celdas de 50 × 60 px, radio de 15 px, monoespaciada de 26 px, un hueco después de la tercera; al escribir avanza, al pegar se rellenan todas (`glass.css:223-244`) |
| Gráficos | `.chart-area`, `.chart-tooltip`, `svg.donut`, `.bar` | Dibujados en SVG por el propio panel, sin biblioteca de gráficos |
| Carga | `.skeleton` (`.sk-title`, `.sk-card`, `.sk-chart`), `.spinner`, `.progress-line` | Brillo de 1.4 s (`style.css:594-599`) |
| Estructura | `.sidebar` (riel, `.side-open`, `.side-pinned`), `.nav-a`, `.topbar`, `.command-trigger` | Barra superior flotante de vidrio (`apple.css:78-160`) |

<a name="iconos"></a>
<img src="../assets/v1/design-es-06.svg" width="100%" alt="06 — Iconos"/>

Los iconos son un mapa en línea de trazados SVG, `ICONS`, en `web/core.js:11-62`. `icon(name)` devuelve `<svg viewBox="0 0 24 24" aria-hidden="true">` con el trazado (con `server` como reserva), y el marcado escrito como `<i data-icon="name">` se rellena al renderizar (`core.js:136`). No hay archivo de sprites ni fuente de iconos.

Todos los iconos comparten un estilo (`style.css:65`): cuadrícula de 24 unidades, sin relleno, `stroke: currentColor`, grosor de trazo 1.8, extremos y uniones redondeados, dibujados a 18 × 18 px por defecto (13 px en botones diminutos, 15 px en botones, 20 px en mosaicos grandes). Como usan `currentColor`, un icono siempre toma el color del texto que tiene al lado. El logotipo es un `svg.x-mark` en línea aparte en `index.html`.

<a name="estados-y-accesibilidad"></a>
<img src="../assets/v1/design-es-07.svg" width="100%" alt="07 — Estados y accesibilidad"/>

<img src="../assets/v1/ds-states-es.svg" width="100%" alt="Estados del botón: reposo, hover, pulsado a escala 0.97 con brillo 0.94, foco con un anillo de 3 px a distancia 2, ocupado con indicador de carga, y desactivado con opacidad 0.5."/>

| Estado | Cómo se ve | Dónde |
|---|---|---|
| Foco | Anillo sólido de 3 px en el acento al 70%, separado 2 px, igual en botones y campos de texto | `apple.css:64`, `apple.css:802` |
| Pulsado | Escala .97 y brillo .94 (los botones de icono escalan a .94) | `apple.css:54` |
| Desactivado | Opacidad .5 (.45 en casillas y filas de menú) | `style.css:62` |
| Ocupado | Indicador de carga `.is-busy` en el botón, esqueletos en las páginas | `style.css:214-215`, `style.css:594-599` |
| No válido | `.field.invalid` con un mensaje bajo el campo; `core.js:609-652` también pone `aria-invalid="true"` y vincula el mensaje con `aria-describedby` | `glass.css:119`, `style.css:434` |

| Ajuste de la persona | Qué hace el panel | Dónde |
|---|---|---|
| `prefers-reduced-motion` | Las animaciones y transiciones bajan casi a cero | `style.css:660`, `glass.css:218`, `apple.css:179` |
| `prefers-reduced-transparency` o `forced-colors` | Sin desenfoque, superficies sólidas | `glass.css:211`, `apple.css:174`, `apple.css:405` |
| `prefers-contrast: more` | Líneas finas más marcadas, barras opacas | `apple.css:169-173` |
| `forced-colors` | Vuelven las casillas nativas | `apple.css:256` |
| Sin soporte de `backdrop-filter` | Alternativa sólida | `glass.css:215` |
| Efectos «Ligero» (`html.lite`) | Sin desenfoque, capas flotantes opacas, sin animación decorativa. Activado por elección, o automáticamente en máquinas con 2 núcleos o menos, o 2 GB de memoria o menos | `theme.js:48-49`, `apple.css:481-484` |

<a name="contraste"></a>**Contraste.** Medido con la fórmula WCAG sobre las cuatro capas de fondo (`--bg`, `--surface`, `--surface-2`, `--surface-3`); se muestra el valor más bajo. El texto del cuerpo necesita 4.5:1.

| Par | Oscuro | Claro |
|---|---|---|
| `--text` | 14.9:1 | 15.4:1 |
| `--text-2` | 9.7:1 | 8.3:1 |
| `--muted` | 5.1:1 | 5.0:1 |
| `--faint` | 4.9:1 | 5.1:1 |
| `--success` · `--warning` · `--danger` como texto | 9.4 · 9.4 · 5.4:1 | 4.7 · 4.6 · 4.8:1 |
| Enlaces en `--acc2` (azul por defecto · dorado de X Delta Core) | 6.7 · 9.7:1 | 5.3 · 6.3:1 |
| `--acc` de X Delta Core `#80622a` como texto | n/a | 5.0:1 |
| `--acc-ink` sobre `--acc-solid` (botones rellenos, todos los presets) | 4.8:1 o más | 5.7:1 o más |
| `--acc-ink` sobre `--acc` sin mezcla para `t-azul` · `t-indigo` · `t-esmeralda` · `t-rubi` | **3.8 · 3.9 · 2.5 · 3.7:1** | n/a |

La última fila importa allí donde haya texto blanco sobre el acento sin mezcla en lugar de `--acc-solid`.

<a name="movimiento"></a>
<img src="../assets/v1/design-es-08.svg" width="100%" alt="08 — Movimiento"/>

| Token | Valor | Uso |
|---|---|---|
| `--ease` | `cubic-bezier(.2, .8, .2, 1)` | Transiciones generales (`style.css:28`) |
| `--spring` | `cubic-bezier(.32, .72, 0, 1)` | Diálogos, cajones, la barra lateral (`glass.css:14`) |
| `--side-t` | .26 s | Apertura y cierre de la barra lateral (`apple.css:122`) |

Las duraciones son literales, normalmente de .15 s a .42 s: los diálogos entran en .38 s y los cajones en .42 s con `--spring` (`glass.css:144-145`). Las páginas aparecen subiendo con un escalonado de .04 s por bloque (`glass-rise`). Los keyframes cubren la entrada y salida de modales, cajones y toasts, el brillo de los esqueletos, los indicadores de carga, el pulso de la celda de dos factores y la deriva del fondo de la pantalla de inicio de sesión.

<a name="claro-oscuro-y-automatico"></a>
<img src="../assets/v1/design-es-09.svg" width="100%" alt="09 — Claro, oscuro y automático"/>

`web/theme.js` decide el aspecto antes de que se dibuje la página:

1. Lee `xdc-theme` (preset de acento, `azul` por defecto), `xdc-mode` (`dark`, `light` o `auto`), `xdc-accent`, `xdc-fx` y `xdc-side` de `localStorage`. Una instalación nueva sin nada guardado empieza en `auto` (`theme.js:19`).
2. El modo claro se activa cuando el tema es `claro`, el modo es `light`, o el modo es `auto` y el sistema prefiere el claro (`matchMedia('(prefers-color-scheme: light)')`). En `auto` sigue al sistema en vivo (`theme.js:5`, `theme.js:22`, `theme.js:52`).
3. Pone `t-<theme>` (y `t-claro` en modo claro) en `<html>`, y para el dorado predeterminado de Keel, un acento personalizado o un preset sobre fondo claro calcula el color de la tinta por luminancia y ajusta `--acc2` hasta que alcanza 4.5:1 frente a la superficie (`theme.js:11-15`, `theme.js:27-38`).
4. Pone `<meta name="theme-color">` en `#0b0c0f` o `#f2f4f7`, para que el marco del navegador coincida.

<br/>

<img src="../assets/v1/footer-es.svg" width="100%" alt="XDC Keel, de X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
