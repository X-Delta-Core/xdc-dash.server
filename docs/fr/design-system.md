<p align="center"><a href="../design-system.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/design-system.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/design-system.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/design-system.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<img src="../assets/v1/lang-fr-on.svg" height="34" alt="Français (current)"/>&nbsp;<a href="../de/design-system.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-design-fr.svg" width="100%" alt="XDC Keel · Design system — le design system du panneau. Couleur, typographie, formes, composants et états, tirés du code."/>

L'interface de XDC Keel est du HTML, du CSS et du JavaScript simples dans `web/`, sans étape de build ni bibliothèque d'interface. Cette page décrit le design tel qu'il est dans le code aujourd'hui : chaque valeur ci-dessous est lue dans `web/style.css`, `web/xdc.css`, `web/glass.css`, `web/apple.css`, `web/theme.js` et `web/core.js`, avec le fichier et la ligne où elle se trouve, pour pouvoir la vérifier et la garder à jour.

## Keel et Vigil

Les deux produits partagent le graphite, l'or chaud et la géométrie des unités de baie. L'ouverture de Vigil identifie la supervision et la coque ouverte de Keel identifie le panneau de gestion. La marque par défaut est `keel` (nom « Keel », sous-titre « X DELTA CORE », symbole `web/brand/keel-mark.svg`, `server/panel.py:21`). Tant qu'elle est active, sans thème de couleur ni logo personnel choisis, `theme.js` fixe un accent or : `#ddba72` en mode sombre et un `#80622a` plus profond en mode clair, pour des contrôles lisibles (`theme.js:28-30`).

`web/index.html` charge les feuilles de style dans cet ordre, et les dernières l'emportent : `style.css` → `xdc.css` → `glass.css` → `apple.css` → `metrics.css` → `sitesec.css`. `apple.css` vient en dernier et fixe la typographie, les rayons et les tailles de contrôles définitifs.

<a name="principes"></a>
<img src="../assets/v1/design-fr-01.svg" width="100%" alt="01 — Principes"/>

| Principe | Ce que cela signifie à l'écran |
|---|---|
| **L'apparence du système lui-même** | Polices du système, boutons en capsule, coins concentriques et matériaux qui suivent les Human Interface Guidelines d'Apple. Le verre liquide uniquement pour la navigation (barre latérale, barre du haut, fenêtres, menus, notifications) ; le contenu repose sur des matériaux opaques. |
| **Calme par défaut** | Surfaces graphite sombres, une seule couleur d'accent, des couleurs d'état uniquement là où il y a un état. Les nombres utilisent des chiffres tabulaires pour ne pas sauter lors des mises à jour. |
| **Les choses dangereuses sont discrètes et confirmées** | Les actions destructrices se trouvent dans un menu « Plus » ou un bouton de danger ; les confirmations placent le focus sur « Annuler », pour qu'un Entrée malencontreux ne fasse rien. |
| **Respecter les réglages de la personne** | Mouvement réduit, transparence réduite, contraste augmenté et couleurs forcées sont tous respectés ; un mode d'effets « Léger » supprime le flou sur les petites machines. |
| **La marque sans casser le contraste** | Tout accent choisi par la personne est ajusté dans `theme.js` jusqu'à ce que le texte posé dessus et les liens de cette couleur atteignent un contraste de 4.5:1. |

<a name="couleur"></a>
<img src="../assets/v1/design-fr-02.svg" width="100%" alt="02 — Couleur"/>

<img src="../assets/v1/ds-palette-fr.svg" width="100%" alt="Tokens de couleur de base en mode sombre et clair, d'après web/style.css lignes 6 à 44."/>

| Token | Sombre | Clair | Usage |
|---|---|---|---|
| `--bg` · `--bg-2` | `#0b0c0f` · `#0f1115` | `#f2f4f7` · `#eaedf2` | Fond de page |
| `--surface` · `-2` · `-3` | `#121419` · `#16181e` · `#1c1f27` | `#ffffff` · `#f7f8fb` · `#eef1f5` | Cartes, couches surélevées, survol (`--hover` = `--surface-3`) |
| `--border` · `--border-strong` | `#23262e` · `#2f333d` | `#e1e5ec` · `#cbd1dc` | Filets et contours des champs |
| `--text` · `--text-2` · `--muted` | `#f2f4f0` · `#c3c7cf` · `#8a8f99` | `#141a22` · `#3d4756` · `#5d6878` | Texte par niveau d'importance |
| `--faint` | `#868c97` (`xdc.css:788`) | `#5d6678` (`xdc.css:869`) | Textes indicatifs et indications les moins importantes |
| `--acc` · `--acc-ink` | `#2f6bff` · `#fff` | `#3b55d9` | Accent et texte dessiné dessus |
| `--acc-solid` | accent mélangé vers le noir (`xdc.css:806-810`) | accent simple | Boutons pleins et cases à cocher avec un contraste sûr |
| `--success` | `#4ade80` | `#087a52` (`xdc.css:876`, par-dessus `#0a8a5c` dans `style.css:40`) | En ligne, réussi, enregistré |
| `--warning` | `#ffb547` | `#9a5f05` | À regarder bientôt |
| `--danger` | `#ff5a5f` | `#c4304a` | Échec, destructif |
| `--info` | `var(--acc2)` | `var(--acc2)` | Information neutre |

Chaque couleur d'état a un compagnon `-soft` (12 % d'alpha en mode sombre, une teinte pâle en mode clair) pour le fond des badges et des notifications.

<img src="../assets/v1/ds-accents-fr.svg" width="100%" alt="Préréglages d'accent t-azul, t-indigo, t-esmeralda, t-ambar, t-rubi et custom, la marque or X Delta Core en sombre et en clair, et les quatre couleurs des séries de graphiques."/>

**Préréglages d'accent.** Le thème est une classe sur `<html>` : `t-azul` `#3d7bff`, `t-indigo` `#7c6cff`, `t-esmeralda` `#10b981`, `t-ambar` `#f5a524` (encre sombre `#17120a`), `t-rubi` `#f43f5e`, plus `custom` (qui démarre à `#ff4fa3`) et `claro` (`style.css:31-35`, `theme.js:20`).

**Marques.** *Réglages → Apparence et marque* propose quatre marques prêtes (`BRAND_CARDS` dans `web/pages-system.js:209-214` ; préréglages dans `server/panel.py:25`) : **Keel** (celle par défaut, `data-brand="keel"`, avec l'or posé par `theme.js` comme ci-dessus), **XDC Control** (la marque d'origine, bleue avec le X, toujours listée sous son ancien nom ; `data-brand` vide), **X Delta Core** (`data-brand="xdeltacore"`) et **TechLab**. Avec le préréglage X Delta Core et sans accent personnalisé, l'accent devient or dans le CSS : `#c9a45c` avec l'encre `#141008` et `--acc2` `#e2c385` en mode sombre, `#80622a` avec `--acc2` `#6f5420` en mode clair (`xdc.css:1017-1021`). Le préréglage TechLab ne change que les logos ; il ne modifie pas les tokens de couleur.

**Graphiques.** `--c1` est l'accent, puis `#2dd4bf`, `#fbbf24` et `#a78bfa` (clair : `#0d9488`, `#d08a2a`, `#7c3aed`).

**Matériaux.** Tokens de verre dans `glass.css:7-21` (`--glass`, `--glass-line`, `--glass-blur: blur(22px) saturate(1.7)`) et matériaux HIG dans `apple.css:8-27` (`--material`, `--hairline`, `--liquid`, `--liquid-blur: blur(30px) saturate(1.9)`), chacun avec une valeur pour le mode clair.

<a name="typographie"></a>
<img src="../assets/v1/design-fr-03.svg" width="100%" alt="03 — Typographie"/>

<img src="../assets/v1/ds-type-fr.svg" width="100%" alt="Échelle typographique : titre de page 28 px graisse 750, titre 1 1.75 rem graisse 700, métrique 2 rem graisse 680, titre 2 0.95 rem graisse 650, titre 3 0.875 rem graisse 600, corps 13.5 px, libellé 11.5 px graisse 600, et la pile monospace."/>

- **Texte :** `--font` est la police du système lui-même : `-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", Inter, system-ui, Roboto, sans-serif` (`apple.css:9`).
- **Code et nombres dans le code :** `--mono` vaut `ui-monospace, "SF Mono", SFMono-Regular, "Cascadia Code", "JetBrains Mono", Consolas, monospace` (`apple.css:10`).
- **Base :** racine à 16 px ; texte courant à 13.5 px avec un espacement des lettres de `-0.006em` (`apple.css:29`). Les textes longs utilisent une hauteur de ligne entre 1.55 et 1.7.
- **Nombres :** chiffres tabulaires dans les tableaux, compteurs, KPI et valeurs de métriques (`apple.css:794`, `style.css:261`).

| Rôle | Taille et graisse | Où |
|---|---|---|
| Titre de page | 28 px · 750 | `.page-head h1` (`xdc.css:7`) |
| Titre 1 | 1.75 rem · 700 · `-0.022em` (1.5 rem sur téléphone) | `apple.css:33` |
| Titre 2 | .95 rem · 650 | `style.css:53`, `apple.css:34` |
| Titre 3 | .875 rem · 600 | `style.css` |
| Valeur de métrique | 2 rem · 680 · hauteur de ligne 1.15 | `style.css:261` |
| Libellé | 11.5 px · 600 | `apple.css:36-37` |

Il n'y a pas encore de tokens d'échelle typographique : les tailles sont des valeurs littérales dans chaque règle. Une échelle unique est l'élément 12.1 de la [feuille de route 0.9](../roadmap-0.9.md) (en portugais).

<a name="formes-et-espacements"></a>
<img src="../assets/v1/design-fr-04.svg" width="100%" alt="04 — Formes et espacements"/>

<img src="../assets/v1/ds-shape-fr.svg" width="100%" alt="Rayons de coin de 24, 18, 13, 11 et 999 pixels, coins concentriques, et hauteurs de contrôle de 28, 36 et 44 pixels, portées à 44 sur les écrans tactiles."/>

| Token | Valeur | Usage |
|---|---|---|
| `--r-window` | 24 px | Fenêtres de dialogue et fenêtres |
| `--r-card` | 18 px | Cartes et panneaux |
| imbriqué | 13 px | Un panneau dans un panneau, pour que les coins restent concentriques (`apple.css:45`) |
| `--r-field` | 11 px | Champs de texte |
| `--r-ctl` | 999 px | Boutons, onglets et pastilles sont des capsules |
| `--side-w` · `--rail-w` | 264 px · 68 px | Barre latérale ouverte · rail d'icônes |
| `--top-h` · `--inset` | 60 px · 10 px | Hauteur de la barre du haut · retrait de la fenêtre |

**Hauteurs de contrôle** (`apple.css:785-790`), avec un pointeur fin : `.button` 36 px, `.sm` et `.tiny` 28 px, `.lg` 44 px, `.icon-button` 32 px. Sur les écrans tactiles (`pointer: coarse`), chaque contrôle passe à au moins 44 px (les petits à 40 px, `apple.css:778-783`) ; la plus petite cible, où que ce soit, fait 24 px (`xdc.css:814-818`).

**L'espacement** n'est pas tokenisé : les écarts courants sont de 18 px entre les éléments de grille (`style.css:171`) et de 16, 12 et 10 px à l'intérieur des cartes.

**Points de rupture.** La barre latérale devient un tiroir à 860 px ; les fenêtres de dialogue deviennent des feuilles en bas d'écran sous 640 px. Autres points de rupture utilisés : 1280, 1200, 1100, 760, 720, 560, 520, 480, 420 et 350 px.

**Couches** (z-index) : barre du haut 20, voile 25, barre latérale 30 (40 sur ordinateur), popovers 40, sélecteur de couleur 60, menu « Plus » 90, superposition d'alimentation 100, menus de sélection 400, toasts 1000, visite guidée au-dessus de tout.

<a name="composants"></a>
<img src="../assets/v1/design-fr-05.svg" width="100%" alt="05 — Composants"/>

<img src="../assets/v1/ds-components-fr.svg" width="100%" alt="Composants dessinés avec le préréglage X Delta Core en mode sombre : boutons principal, par défaut, danger et fantôme, badges d'état, onglets en capsule, un champ avec le focus et un champ invalide avec son message, interrupteurs, cases à cocher, le code de double authentification à six cases, un toast avec progression, et une carte de métrique avec un graphique."/>

| Composant | Classes | Remarques |
|---|---|---|
| Bouton | `.button` + `.primary` `.danger` `.danger.solid` `.ghost` `.sm` `.tiny` `.lg` `.full` `.icon-only` | Rayon en capsule ; le remplissage principal est `--acc-solid` ; `.is-busy` affiche un indicateur de chargement (`style.css:200-216`, `apple.css:50-58`) |
| Bouton d'icône | `.icon-button`, `.button-group` | Rond, 32 px (`apple.css:59`) |
| Carte | `.panel` avec `.panel-head` `.panel-body` `.panel-foot` ; `.card`, `.metric-card`, `.kpi`, `.status-card` | Matériau opaque, rayon de 18 px (`apple.css:40-45`) |
| Badge et pastille | `.badge` ok · warn · bad · info · mute ; `.pill`, `.status-pill`, `.chip`, `.count` | Couleur d'état sur son fond `-soft` (`xdc.css:24-25`) |
| Onglets | `.tabs` (contrôle segmenté en capsule), `.seg`, `.mode-switch`, `.vtab` | Passent à la ligne sur ordinateur, défilent latéralement en tactile (`glass.css:126-128`, `apple.css:313`, `apple.css:772`) |
| Fenêtre de dialogue | `dialog.ui-dialog` avec `.sm` 440 px, `.lg` 760 px, `.xl` 1040 px, `.drawer`, `.palette` | Verre, rayon de 24 px ; une feuille en bas d'écran avec une poignée sous 640 px (`apple.css:68-74`, `apple.css:291-299`) |
| Menus | `.popover`, `.more-menu` / `.more-item`, `.sel-menu` / `.sel-row` | `.sel-menu` est la liste de sélection personnalisée de `select.js`, avec groupes, recherche et prise en charge du clavier |
| Notifications | `.toast` dans `#toasts` (succès, erreur, avertissement, avec une barre de progression), `.notice`, `.empty`, `.error-state` | `style.css:406-414`, `style.css:521-535` |
| Champ de formulaire | `.field` avec libellé, champs de saisie d'au moins 40 px de haut, `.field.invalid`, `.field-error` | Les listes de sélection natives reçoivent un chevron ; cases à cocher et boutons radio font 18 px avec un rayon de 6 px (`apple.css:205`, `apple.css:239-253`) |
| Interrupteur | `.switch`, `.switch-btn` 44 × 24 px | `xdc.css:817` |
| Code de double authentification | `.otp` avec six `input.otp-cell` | Cases de 50 × 60 px, rayon de 15 px, monospace 26 px, un écart après la troisième ; la saisie avance d'elle-même, le collage remplit tout (`glass.css:223-244`) |
| Graphiques | `.chart-area`, `.chart-tooltip`, `svg.donut`, `.bar` | Dessinés en SVG par le panneau lui-même, sans bibliothèque de graphiques |
| Chargement | `.skeleton` (`.sk-title`, `.sk-card`, `.sk-chart`), `.spinner`, `.progress-line` | Scintillement de 1.4 s (`style.css:594-599`) |
| Ossature | `.sidebar` (rail, `.side-open`, `.side-pinned`), `.nav-a`, `.topbar`, `.command-trigger` | Barre du haut en verre flottante (`apple.css:78-160`) |

<a name="icones"></a>
<img src="../assets/v1/design-fr-06.svg" width="100%" alt="06 — Icônes"/>

Les icônes sont une table en ligne de tracés SVG, `ICONS`, dans `web/core.js:11-62`. `icon(name)` renvoie `<svg viewBox="0 0 24 24" aria-hidden="true">` avec le tracé (en se rabattant sur `server`), et le balisage écrit sous la forme `<i data-icon="name">` est rempli au rendu (`core.js:136`). Il n'y a ni fichier sprite ni police d'icônes.

Toutes les icônes partagent un même style (`style.css:65`) : grille de 24 unités, sans remplissage, `stroke: currentColor`, épaisseur de trait 1.8, extrémités et jointures arrondies, dessinées à 18 × 18 px par défaut (13 px dans les très petits boutons, 15 px dans les boutons, 20 px dans les grandes tuiles). Comme elles utilisent `currentColor`, une icône prend toujours la couleur du texte voisin. Le logo est un `svg.x-mark` en ligne distinct dans `index.html`.

<a name="etats-et-accessibilite"></a>
<img src="../assets/v1/design-fr-07.svg" width="100%" alt="07 — États et accessibilité"/>

<img src="../assets/v1/ds-states-fr.svg" width="100%" alt="États des boutons : repos, survol, pressé à l'échelle 0.97 avec une luminosité de 0.94, focus avec un anneau de 3 px décalé de 2, occupé avec un indicateur de chargement, et désactivé à une opacité de 0.5."/>

| État | Apparence | Où |
|---|---|---|
| Focus | Anneau plein de 3 px dans l'accent à 70 %, décalé de 2 px, identique sur les boutons et les champs de texte | `apple.css:64`, `apple.css:802` |
| Pressé | Échelle .97 et luminosité .94 (les boutons d'icône passent à l'échelle .94) | `apple.css:54` |
| Désactivé | Opacité .5 (.45 sur les cases à cocher et les lignes de menu) | `style.css:62` |
| Occupé | Indicateur `.is-busy` sur le bouton, squelettes sur les pages | `style.css:214-215`, `style.css:594-599` |
| Invalide | `.field.invalid` avec un message sous le champ ; `core.js:609-652` définit aussi `aria-invalid="true"` et relie le message avec `aria-describedby` | `glass.css:119`, `style.css:434` |

| Réglage de la personne | Ce que fait le panneau | Où |
|---|---|---|
| `prefers-reduced-motion` | Les animations et transitions tombent presque à zéro | `style.css:660`, `glass.css:218`, `apple.css:179` |
| `prefers-reduced-transparency` ou `forced-colors` | Flou supprimé, surfaces opaques | `glass.css:211`, `apple.css:174`, `apple.css:405` |
| `prefers-contrast: more` | Filets plus marqués, barres opaques | `apple.css:169-173` |
| `forced-colors` | Les cases à cocher natives reviennent | `apple.css:256` |
| Pas de prise en charge de `backdrop-filter` | Repli sur des surfaces opaques | `glass.css:215` |
| Effets « Léger » (`html.lite`) | Pas de flou, couches flottantes opaques, pas d'animation décorative. Activé par choix, ou automatiquement sur les machines avec 2 cœurs ou moins, ou 2 Go de mémoire ou moins | `theme.js:48-49`, `apple.css:481-484` |

<a name="contraste"></a>**Contraste.** Mesuré avec la formule WCAG sur les quatre couches de fond (`--bg`, `--surface`, `--surface-2`, `--surface-3`) ; la valeur la plus basse est indiquée. Le texte courant exige 4.5:1.

| Paire | Sombre | Clair |
|---|---|---|
| `--text` | 14.9:1 | 15.4:1 |
| `--text-2` | 9.7:1 | 8.3:1 |
| `--muted` | 5.1:1 | 5.0:1 |
| `--faint` | 4.9:1 | 5.1:1 |
| `--success` · `--warning` · `--danger` comme texte | 9.4 · 9.4 · 5.4:1 | 4.7 · 4.6 · 4.8:1 |
| Liens en `--acc2` (bleu par défaut · or X Delta Core) | 6.7 · 9.7:1 | 5.3 · 6.3:1 |
| `--acc` X Delta Core `#80622a` comme texte | s.o. | 5.0:1 |
| `--acc-ink` sur `--acc-solid` (boutons pleins, tous les préréglages) | 4.8:1 ou plus | 5.7:1 ou plus |
| `--acc-ink` sur `--acc` brut pour `t-azul` · `t-indigo` · `t-esmeralda` · `t-rubi` | **3.8 · 3.9 · 2.5 · 3.7:1** | s.o. |

La dernière ligne compte partout où du texte blanc est posé sur l'accent simple au lieu de `--acc-solid`.

<a name="mouvement"></a>
<img src="../assets/v1/design-fr-08.svg" width="100%" alt="08 — Mouvement"/>

| Token | Valeur | Usage |
|---|---|---|
| `--ease` | `cubic-bezier(.2, .8, .2, 1)` | Transitions générales (`style.css:28`) |
| `--spring` | `cubic-bezier(.32, .72, 0, 1)` | Fenêtres de dialogue, tiroirs, la barre latérale (`glass.css:14`) |
| `--side-t` | .26 s | Ouverture et fermeture de la barre latérale (`apple.css:122`) |

Les durées sont littérales, généralement de .15 s à .42 s : les fenêtres de dialogue entrent en .38 s et les tiroirs en .42 s avec `--spring` (`glass.css:144-145`). Les pages apparaissent en montant, avec un décalage de .04 s par bloc (`glass-rise`). Les keyframes couvrent l'entrée et la sortie des fenêtres modales, des tiroirs et des toasts, le scintillement des squelettes, les indicateurs de chargement, la pulsation des cases de double authentification et la dérive du fond de l'écran de connexion.

<a name="clair-sombre-et-automatique"></a>
<img src="../assets/v1/design-fr-09.svg" width="100%" alt="09 — Clair, sombre et automatique"/>

`web/theme.js` décide de l'apparence avant que la page ne s'affiche :

1. Il lit `xdc-theme` (préréglage d'accent, `azul` par défaut), `xdc-mode` (`dark`, `light` ou `auto`), `xdc-accent`, `xdc-fx` et `xdc-side` dans `localStorage`. Une nouvelle installation sans rien d'enregistré démarre en `auto` (`theme.js:19`).
2. Le mode clair est actif quand le thème est `claro`, que le mode est `light`, ou que le mode est `auto` et que le système préfère le clair (`matchMedia('(prefers-color-scheme: light)')`). En `auto`, il suit le système en direct (`theme.js:5`, `theme.js:22`, `theme.js:52`).
3. Il applique `t-<theme>` (et `t-claro` en mode clair) sur `<html>` et, pour l'or par défaut de Keel, un accent personnalisé ou un préréglage sur fond clair, il calcule la couleur d'encre selon la luminance et ajuste `--acc2` jusqu'à atteindre 4.5:1 par rapport à la surface (`theme.js:11-15`, `theme.js:27-38`).
4. Il règle `<meta name="theme-color">` sur `#0b0c0f` ou `#f2f4f7`, pour que l'interface du navigateur s'accorde.

<br/>

<img src="../assets/v1/footer-fr.svg" width="100%" alt="XDC Keel par X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
