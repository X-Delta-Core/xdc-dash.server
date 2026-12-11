<p align="center"><a href="../design-system.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<img src="../assets/v1/lang-pt-on.svg" height="34" alt="Português (current)"/>&nbsp;<a href="../pt-BR/design-system.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/design-system.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/design-system.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/design-system.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-design-pt.svg" width="100%" alt="XDC Keel · Design system — o design system do painel. Cor, tipografia, forma, componentes e estados, tirados do código."/>

A interface do XDC Keel é HTML, CSS e JavaScript simples em `web/`, sem passo de build e sem biblioteca de interface. Esta página descreve o design tal como está hoje no código: cada valor abaixo é lido de `web/style.css`, `web/xdc.css`, `web/glass.css`, `web/apple.css`, `web/theme.js` e `web/core.js`, com o ficheiro e a linha onde vive, para se poder confirmar e manter em dia.

## Keel e Vigil

Os dois produtos partilham o grafite, o dourado quente e a geometria das unidades de bastidor. A abertura da Vigil identifica a monitorização e o casco aberto do Keel identifica o painel de gestão. A marca predefinida é `keel` (nome «Keel», subtítulo «X DELTA CORE», símbolo `web/brand/keel-mark.svg`, `server/panel.py:21`). Enquanto está ativa, sem tema de cor nem logótipo próprio escolhidos, o `theme.js` define um destaque dourado: `#ddba72` no modo escuro e um `#80622a` mais profundo no modo claro, para controlos legíveis (`theme.js:28-30`).

O `web/index.html` carrega as folhas de estilo por esta ordem, e as últimas ganham: `style.css` → `xdc.css` → `glass.css` → `apple.css` → `metrics.css` → `sitesec.css`. O `apple.css` vem no fim e tem a tipografia, os raios e os tamanhos de controlo finais.

<a name="principios"></a>
<img src="../assets/v1/design-pt-01.svg" width="100%" alt="01 — Princípios"/>

| Princípio | O que significa no ecrã |
|---|---|
| **O aspeto do próprio sistema** | Fontes do sistema, botões em cápsula, cantos concêntricos e materiais que seguem as Human Interface Guidelines da Apple. Vidro líquido só na navegação (barra lateral, barra de topo, diálogos, menus, avisos); o conteúdo assenta em materiais sólidos. |
| **Calmo por omissão** | Superfícies grafite escuras, uma cor de destaque, cores de estado só onde há um estado. Os números usam algarismos tabulares para não saltarem quando mudam. |
| **O que é perigoso fica discreto e é confirmado** | As ações destrutivas vivem num menu «Mais» ou num botão de perigo; as confirmações põem o foco em «Cancelar», para que um Enter por engano não faça nada. |
| **Respeitar as definições da pessoa** | Movimento reduzido, transparência reduzida, contraste aumentado e cores forçadas são respeitados; o modo de efeitos «Leve» tira o desfoque em máquinas pequenas. |
| **Marca sem estragar o contraste** | Qualquer cor de destaque escolhida é ajustada no `theme.js` até o texto sobre ela e as ligações nela chegarem a um contraste de 4,5:1. |

<a name="cor"></a>
<img src="../assets/v1/design-pt-02.svg" width="100%" alt="02 — Cor"/>

<img src="../assets/v1/ds-palette-pt.svg" width="100%" alt="Tokens de cor de base nos modos escuro e claro, de web/style.css, linhas 6 a 44."/>

| Token | Escuro | Claro | Uso |
|---|---|---|---|
| `--bg` · `--bg-2` | `#0b0c0f` · `#0f1115` | `#f2f4f7` · `#eaedf2` | Fundo da página |
| `--surface` · `-2` · `-3` | `#121419` · `#16181e` · `#1c1f27` | `#ffffff` · `#f7f8fb` · `#eef1f5` | Cartões, camadas elevadas, hover (`--hover` = `--surface-3`) |
| `--border` · `--border-strong` | `#23262e` · `#2f333d` | `#e1e5ec` · `#cbd1dc` | Filetes e contornos de campos |
| `--text` · `--text-2` · `--muted` | `#f2f4f0` · `#c3c7cf` · `#8a8f99` | `#141a22` · `#3d4756` · `#5d6878` | Texto por ênfase |
| `--faint` | `#868c97` (`xdc.css:788`) | `#5d6678` (`xdc.css:869`) | Placeholders e as indicações menos importantes |
| `--acc` · `--acc-ink` | `#2f6bff` · `#fff` | `#3b55d9` | Destaque e o texto desenhado sobre ele |
| `--acc-solid` | destaque misturado para o preto (`xdc.css:806-810`) | destaque simples | Botões preenchidos e caixas de seleção com contraste seguro |
| `--success` | `#4ade80` | `#087a52` (`xdc.css:876`, por cima de `#0a8a5c` em `style.css:40`) | Online, passou, guardado |
| `--warning` | `#ffb547` | `#9a5f05` | Precisa de atenção em breve |
| `--danger` | `#ff5a5f` | `#c4304a` | Falhou, destrutivo |
| `--info` | `var(--acc2)` | `var(--acc2)` | Informação neutra |

Cada cor de estado tem um par `-soft` (alfa de 12% no modo escuro, um tom claro no modo claro) para o fundo de etiquetas e avisos.

<img src="../assets/v1/ds-accents-pt.svg" width="100%" alt="Cores de destaque t-azul, t-indigo, t-esmeralda, t-ambar, t-rubi e custom, o dourado da marca X Delta Core em escuro e claro, e as quatro cores das séries dos gráficos."/>

**Cores de destaque.** O tema é uma classe no `<html>`: `t-azul` `#3d7bff`, `t-indigo` `#7c6cff`, `t-esmeralda` `#10b981`, `t-ambar` `#f5a524` (tinta escura `#17120a`), `t-rubi` `#f43f5e`, mais `custom` (começa em `#ff4fa3`) e `claro` (`style.css:31-35`, `theme.js:20`).

**Marcas.** *Definições → Aparência e marca* oferece quatro marcas prontas (`BRAND_CARDS` em `web/pages-system.js:209-214`; predefinições em `server/panel.py:25`): **Keel** (a predefinida, `data-brand="keel"`, com o dourado posto pelo `theme.js` como acima), **XDC Control** (a marca original, azul e com o X, que continua listada com o nome antigo; `data-brand` vazio), **X Delta Core** (`data-brand="xdeltacore"`) e **TechLab**. Com a predefinição X Delta Core e sem cor própria, o destaque passa a dourado em CSS: `#c9a45c` com tinta `#141008` e `--acc2` `#e2c385` no modo escuro, `#80622a` com `--acc2` `#6f5420` no modo claro (`xdc.css:1017-1021`). A predefinição TechLab só troca os logótipos; não muda os tokens de cor.

**Gráficos.** `--c1` é o destaque, depois `#2dd4bf`, `#fbbf24` e `#a78bfa` (claro: `#0d9488`, `#d08a2a`, `#7c3aed`).

**Materiais.** Tokens de vidro em `glass.css:7-21` (`--glass`, `--glass-line`, `--glass-blur: blur(22px) saturate(1.7)`) e os materiais HIG em `apple.css:8-27` (`--material`, `--hairline`, `--liquid`, `--liquid-blur: blur(30px) saturate(1.9)`), cada um com valor para o modo claro.

<a name="tipografia"></a>
<img src="../assets/v1/design-pt-03.svg" width="100%" alt="03 — Tipografia"/>

<img src="../assets/v1/ds-type-pt.svg" width="100%" alt="Escala tipográfica: título da página 28 px peso 750, título 1 1,75 rem peso 700, métrica 2 rem peso 680, título 2 0,95 rem peso 650, título 3 0,875 rem peso 600, corpo 13,5 px, etiqueta 11,5 px peso 600, e a pilha monoespaçada."/>

- **Texto:** `--font` é a fonte do próprio sistema: `-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", Inter, system-ui, Roboto, sans-serif` (`apple.css:9`).
- **Código:** `--mono` é `ui-monospace, "SF Mono", SFMono-Regular, "Cascadia Code", "JetBrains Mono", Consolas, monospace` (`apple.css:10`).
- **Base:** raiz de 16 px; corpo de texto de 13,5 px com espaçamento `-0.006em` (`apple.css:29`). O texto corrido usa uma altura de linha entre 1,55 e 1,7.
- **Números:** algarismos tabulares em tabelas, contadores, KPIs e valores de métricas (`apple.css:794`, `style.css:261`).

| Papel | Tamanho e peso | Onde |
|---|---|---|
| Título da página | 28 px · 750 | `.page-head h1` (`xdc.css:7`) |
| Título 1 | 1,75 rem · 700 · `-0.022em` (1,5 rem no telemóvel) | `apple.css:33` |
| Título 2 | 0,95 rem · 650 | `style.css:53`, `apple.css:34` |
| Título 3 | 0,875 rem · 600 | `style.css` |
| Valor de métrica | 2 rem · 680 · altura de linha 1,15 | `style.css:261` |
| Etiqueta | 11,5 px · 600 | `apple.css:36-37` |

Ainda não há tokens de escala tipográfica: os tamanhos são valores literais em cada regra. Uma escala única é o item 12.1 do [roadmap 0.9](../roadmap-0.9.md).

<a name="forma-e-espacamento"></a>
<img src="../assets/v1/design-pt-04.svg" width="100%" alt="04 — Forma e espaçamento"/>

<img src="../assets/v1/ds-shape-pt.svg" width="100%" alt="Raios de canto de 24, 18, 13, 11 e 999 píxeis, cantos concêntricos e alturas de controlo de 28, 36 e 44 píxeis, que sobem para 44 em ecrãs táteis."/>

| Token | Valor | Uso |
|---|---|---|
| `--r-window` | 24 px | Diálogos e janelas |
| `--r-card` | 18 px | Cartões e painéis |
| encaixado | 13 px | Um painel dentro de outro, para os cantos ficarem concêntricos (`apple.css:45`) |
| `--r-field` | 11 px | Campos de texto |
| `--r-ctl` | 999 px | Botões, separadores e pílulas são cápsulas |
| `--side-w` · `--rail-w` | 264 px · 68 px | Barra lateral aberta · barra de ícones |
| `--top-h` · `--inset` | 60 px · 10 px | Altura da barra de topo · margem da janela |

**Alturas dos controlos** (`apple.css:785-790`), com um ponteiro fino: `.button` 36 px, `.sm` e `.tiny` 28 px, `.lg` 44 px, `.icon-button` 32 px. Em ecrãs táteis (`pointer: coarse`) todos os controlos passam a ter pelo menos 44 px (os pequenos 40 px, `apple.css:778-783`); o alvo mais pequeno em qualquer sítio é de 24 px (`xdc.css:814-818`).

**Espaçamento** sem tokens: os intervalos mais comuns são 18 px entre itens de grelha (`style.css:171`) e 16, 12 e 10 px dentro dos cartões.

**Pontos de quebra.** A barra lateral passa a gaveta aos 860 px; os diálogos passam a folhas inferiores abaixo de 640 px. Outros pontos em uso: 1280, 1200, 1100, 760, 720, 560, 520, 480, 420 e 350 px.

**Camadas** (z-index): barra de topo 20, véu 25, barra lateral 30 (40 no computador), popovers 40, seletor de cor 60, menu «Mais» 90, ecrã de energia 100, menus de seleção 400, avisos 1000, visita guiada por cima de tudo.

<a name="componentes"></a>
<img src="../assets/v1/design-pt-05.svg" width="100%" alt="05 — Componentes"/>

<img src="../assets/v1/ds-components-pt.svg" width="100%" alt="Componentes desenhados com a predefinição X Delta Core no modo escuro: botões principal, normal, de perigo e discreto, etiquetas de estado, separadores em cápsula, um campo com foco e um campo inválido com a mensagem, interruptores, caixas de seleção, o código de dois passos em seis células, um aviso com progresso e um cartão de métrica com gráfico."/>

| Componente | Classes | Notas |
|---|---|---|
| Botão | `.button` + `.primary` `.danger` `.danger.solid` `.ghost` `.sm` `.tiny` `.lg` `.full` `.icon-only` | Raio de cápsula; o preenchimento principal é `--acc-solid`; `.is-busy` mostra um indicador de carregamento (`style.css:200-216`, `apple.css:50-58`) |
| Botão de ícone | `.icon-button`, `.button-group` | Redondo, 32 px (`apple.css:59`) |
| Cartão | `.panel` com `.panel-head` `.panel-body` `.panel-foot`; `.card`, `.metric-card`, `.kpi`, `.status-card` | Material sólido, raio de 18 px (`apple.css:40-45`) |
| Etiqueta e pílula | `.badge` ok · warn · bad · info · mute; `.pill`, `.status-pill`, `.chip`, `.count` | Cor de estado sobre o seu fundo `-soft` (`xdc.css:24-25`) |
| Separadores | `.tabs` (controlo segmentado em cápsula), `.seg`, `.mode-switch`, `.vtab` | Passam à linha no computador, deslizam de lado no ecrã tátil (`glass.css:126-128`, `apple.css:313`, `apple.css:772`) |
| Diálogo | `dialog.ui-dialog` com `.sm` 440 px, `.lg` 760 px, `.xl` 1040 px, `.drawer`, `.palette` | Vidro, raio de 24 px; folha inferior com pega abaixo de 640 px (`apple.css:68-74`, `apple.css:291-299`) |
| Menus | `.popover`, `.more-menu` / `.more-item`, `.sel-menu` / `.sel-row` | `.sel-menu` é a seleção própria do `select.js`, com grupos, pesquisa e teclado |
| Avisos | `.toast` em `#toasts` (sucesso, erro, aviso, com barra de progresso), `.notice`, `.empty`, `.error-state` | `style.css:406-414`, `style.css:521-535` |
| Campo de formulário | `.field` com etiqueta, entradas com pelo menos 40 px, `.field.invalid`, `.field-error` | As seleções nativas têm uma seta; caixas de seleção e botões de opção de 18 px com raio de 6 px (`apple.css:205`, `apple.css:239-253`) |
| Interruptor | `.switch`, `.switch-btn` 44 × 24 px | `xdc.css:817` |
| Código de dois passos | `.otp` com seis `input.otp-cell` | Células de 50 × 60 px, raio de 15 px, 26 px monoespaçado, um intervalo depois da terceira; escrever avança, colar preenche todas (`glass.css:223-244`) |
| Gráficos | `.chart-area`, `.chart-tooltip`, `svg.donut`, `.bar` | Desenhados em SVG pelo próprio painel, sem biblioteca de gráficos |
| A carregar | `.skeleton` (`.sk-title`, `.sk-card`, `.sk-chart`), `.spinner`, `.progress-line` | Brilho de 1,4 s (`style.css:594-599`) |
| Estrutura | `.sidebar` (barra de ícones, `.side-open`, `.side-pinned`), `.nav-a`, `.topbar`, `.command-trigger` | Barra de topo flutuante em vidro (`apple.css:78-160`) |

<a name="icones"></a>
<img src="../assets/v1/design-pt-06.svg" width="100%" alt="06 — Ícones"/>

Os ícones são um mapa de caminhos SVG, `ICONS`, em `web/core.js:11-62`. A função `icon(name)` devolve `<svg viewBox="0 0 24 24" aria-hidden="true">` com o caminho (e cai em `server` se o nome não existir), e o HTML escrito como `<i data-icon="nome">` é preenchido ao desenhar (`core.js:136`). Não há ficheiro sprite nem fonte de ícones.

Todos os ícones partilham um estilo (`style.css:65`): grelha de 24 unidades, sem preenchimento, `stroke: currentColor`, traço de 1,8, pontas e junções redondas, desenhados a 18 × 18 px por omissão (13 px nos botões pequenos, 15 px nos botões, 20 px nos mosaicos grandes). Como usam `currentColor`, um ícone fica sempre com a cor do texto ao lado. O logótipo é um `svg.x-mark` à parte, no `index.html`.

<a name="estados-e-acessibilidade"></a>
<img src="../assets/v1/design-pt-07.svg" width="100%" alt="07 — Estados e acessibilidade"/>

<img src="../assets/v1/ds-states-pt.svg" width="100%" alt="Estados de um botão: repouso, cursor por cima, premido com escala 0,97 e brilho 0,94, foco com anel de 3 px a 2 px de distância, ocupado com indicador e desativado com opacidade 0,5."/>

| Estado | Como se vê | Onde |
|---|---|---|
| Foco | Anel sólido de 3 px na cor de destaque a 70%, afastado 2 px, igual em botões e campos de texto | `apple.css:64`, `apple.css:802` |
| Premido | Escala 0,97 e brilho 0,94 (os botões de ícone 0,94) | `apple.css:54` |
| Desativado | Opacidade 0,5 (0,45 em caixas de seleção e linhas de menu) | `style.css:62` |
| Ocupado | Indicador `.is-busy` no botão, esqueletos nas páginas | `style.css:214-215`, `style.css:594-599` |
| Inválido | `.field.invalid` com a mensagem por baixo do campo; o `core.js:609-652` também põe `aria-invalid="true"` e liga a mensagem com `aria-describedby` | `glass.css:119`, `style.css:434` |

| Definição da pessoa | O que o painel faz | Onde |
|---|---|---|
| `prefers-reduced-motion` | Animações e transições passam a quase zero | `style.css:660`, `glass.css:218`, `apple.css:179` |
| `prefers-reduced-transparency` ou `forced-colors` | Sem desfoque, superfícies sólidas | `glass.css:211`, `apple.css:174`, `apple.css:405` |
| `prefers-contrast: more` | Filetes mais fortes, barras opacas | `apple.css:169-173` |
| `forced-colors` | Voltam as caixas de seleção nativas | `apple.css:256` |
| Sem suporte de `backdrop-filter` | Alternativa sólida | `glass.css:215` |
| Efeitos «Leve» (`html.lite`) | Sem desfoque, camadas flutuantes opacas, sem animação decorativa. Ligado por escolha, ou sozinho em máquinas com 2 núcleos ou menos, ou 2 GB de memória ou menos | `theme.js:48-49`, `apple.css:481-484` |

<a name="contraste"></a>**Contraste.** Medido com a fórmula WCAG nas quatro camadas de fundo (`--bg`, `--surface`, `--surface-2`, `--surface-3`); mostra-se o valor mais baixo. O texto corrido precisa de 4,5:1.

| Par | Escuro | Claro |
|---|---|---|
| `--text` | 14,9:1 | 15,4:1 |
| `--text-2` | 9,7:1 | 8,3:1 |
| `--muted` | 5,1:1 | 5,0:1 |
| `--faint` | 4,9:1 | 5,1:1 |
| `--success` · `--warning` · `--danger` como texto | 9,4 · 9,4 · 5,4:1 | 4,7 · 4,6 · 4,8:1 |
| Links em `--acc2` (azul por omissão · dourado X Delta Core) | 6,7 · 9,7:1 | 5,3 · 6,3:1 |
| `--acc` X Delta Core `#80622a` como texto | n/a | 5,0:1 |
| `--acc-ink` sobre `--acc-solid` (botões preenchidos, todas as predefinições) | 4,8:1 ou mais | 5,7:1 ou mais |
| `--acc-ink` sobre o `--acc` simples em `t-azul` · `t-indigo` · `t-esmeralda` · `t-rubi` | **3,8 · 3,9 · 2,5 · 3,7:1** | n/a |

A última linha conta onde houver texto branco sobre a cor de destaque simples em vez de `--acc-solid`.
<a name="movimento"></a>
<img src="../assets/v1/design-pt-08.svg" width="100%" alt="08 — Movimento"/>

| Token | Valor | Uso |
|---|---|---|
| `--ease` | `cubic-bezier(.2, .8, .2, 1)` | Transições em geral (`style.css:28`) |
| `--spring` | `cubic-bezier(.32, .72, 0, 1)` | Diálogos, gavetas, barra lateral (`glass.css:14`) |
| `--side-t` | 0,26 s | Abrir e fechar a barra lateral (`apple.css:122`) |

As durações são literais, em geral entre 0,15 s e 0,42 s: os diálogos entram em 0,38 s e as gavetas em 0,42 s com `--spring` (`glass.css:144-145`). As páginas sobem por blocos com 0,04 s de intervalo (`glass-rise`). Os keyframes cobrem a entrada e saída de diálogos, gavetas e avisos, o brilho dos esqueletos, os indicadores de carregamento, o pulso das células do código de dois passos e o fundo da página de entrada.

<a name="claro-escuro-e-automatico"></a>
<img src="../assets/v1/design-pt-09.svg" width="100%" alt="09 — Claro, escuro e automático"/>

O `web/theme.js` decide o aspeto antes de a página ser desenhada:

1. Lê do `localStorage` `xdc-theme` (cor de destaque, por omissão `azul`), `xdc-mode` (`dark`, `light` ou `auto`), `xdc-accent`, `xdc-fx` e `xdc-side`. Uma instalação nova, sem nada guardado, começa em `auto` (`theme.js:19`).
2. O modo claro liga-se quando o tema é `claro`, o modo é `light`, ou o modo é `auto` e o sistema prefere claro (`matchMedia('(prefers-color-scheme: light)')`). Em `auto` acompanha o sistema em tempo real (`theme.js:5`, `theme.js:22`, `theme.js:52`).
3. Põe `t-<tema>` (e `t-claro` no modo claro) no `<html>` e, para o dourado predefinido do Keel, uma cor própria ou uma cor predefinida sobre fundo claro, calcula a cor do texto pela luminância e ajusta `--acc2` até chegar a 4,5:1 contra a superfície (`theme.js:11-15`, `theme.js:27-38`).
4. Define `<meta name="theme-color">` como `#0b0c0f` ou `#f2f4f7`, para a moldura do browser acompanhar.

<br/>

<img src="../assets/v1/footer-pt.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
