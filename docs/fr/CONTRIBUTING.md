<p align="center"><a href="../../CONTRIBUTING.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/CONTRIBUTING.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/CONTRIBUTING.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/CONTRIBUTING.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<img src="../assets/v1/lang-fr-on.svg" height="34" alt="Français (current)"/>&nbsp;<a href="../de/CONTRIBUTING.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-contributing2-fr.svg" width="100%" alt="XDC Keel · Contribuer — proposer une amélioration. Pull requests, le CLA, les tests automatiques et la revue de l'auteur."/>

XDC Keel (anciennement XDC Control) est public, lisible et utilisable par tous, et les améliorations sont bienvenues. **Rien n'est fusionné sans l'accord de l'auteur.** Merci de vouloir aider.

<a name="comment-ca-marche"></a>
<img src="../assets/v1/contrib-fr-01.svg" width="100%" alt="01 — Comment ça marche"/>

<img src="../assets/v1/contrib-step1-fr.svg" width="100%" alt="1. Fork et branche. Faites un fork du dépôt sur GitHub et créez une branche pour votre changement."/>
<img src="../assets/v1/contrib-step2-fr.svg" width="100%" alt="2. Ouvrez une pull request vers main. Décrivez ce qui change et pourquoi ; un sujet par pull request."/>
<img src="../assets/v1/contrib-step3-fr.svg" width="100%" alt="3. Signez le CLA une fois. Un bot commente la pull request ; répondez avec la phrase qu'il affiche."/>
<img src="../assets/v1/contrib-step4-fr.svg" width="100%" alt="4. Laissez passer les tests. Ils tournent automatiquement sur GitHub. En local : python -m unittest discover -s tests"/>
<img src="../assets/v1/contrib-step5-fr.svg" width="100%" alt="5. Attendez la revue. L'auteur relit, peut demander des changements et est le seul à fusionner. Personne ne pousse directement sur main."/>

Le texte du CLA est dans [CLA.md](CLA.md). Le dépôt est [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server). Le bot du CLA est la GitHub Action Contributor Assistant : il commente votre première pull request, vous répondez par « I have read the CLA and I accept its terms. » (un commentaire `recheck` relance la vérification) et les signatures sont conservées sur la branche `cla-signatures`.

<a name="conditions"></a>
<img src="../assets/v1/contrib-fr-02.svg" width="100%" alt="02 — Conditions"/>

<p>
<img src="../assets/v1/contrib-term1-fr.svg" width="49%" alt="CLA et licence : vous acceptez le CLA et la section 4 de la licence ; vous restez l'auteur de votre travail."/>
<img src="../assets/v1/contrib-term2-fr.svg" width="49%" alt="Lignes XDC-SIG : ne les retirez jamais et ne les modifiez pas. Les nouveaux fichiers la reçoivent avec python scripts/sign.py."/>
</p>
<p>
<img src="../assets/v1/contrib-term3-fr.svg" width="49%" alt="Failles de sécurité : pas d'issue publique pour une vulnérabilité ; envoyez un message privé à l'auteur."/>
<img src="../assets/v1/contrib-term4-fr.svg" width="49%" alt="Pas de nouvelle dépendance : pas sans en discuter d'abord ; le panneau est léger exprès."/>
</p>
<p>
<img src="../assets/v1/contrib-term5-fr.svg" width="49%" alt="Langues : ajoutez une colonne dans web/i18n.js ; ce qui manque s'affiche en portugais."/>
<img src="../assets/v1/contrib-term6-fr.svg" width="49%" alt="Documentation : l'anglais à la racine du dépôt fait référence ; les traductions vont dans docs/<langue>/."/>
</p>

| Règle | En détail |
|---|---|
| **CLA et licence** | Vous confirmez que le code est le vôtre et acceptez le [CLA](CLA.md) et la **section 4 de la [licence](../../LICENSE)** : X Delta Core peut utiliser, modifier et relicencier votre contribution au sein de XDC Keel. Vous restez l'auteur. |
| **XDC-SIG** | Chaque fichier de code dans `server/`, `web/` et `scripts/` porte une ligne `XDC-SIG` dans ses premières lignes, et le panneau les vérifie au démarrage. `python scripts/sign.py` l'ajoute aux nouveaux fichiers ; `--check` ne fait que vérifier. |
| **Sécurité** | Les vulnérabilités sont envoyées à l'auteur par message privé sur GitHub ([@Leonwardo](https://github.com/Leonwardo)), jamais dans une issue publique. |
| **Dépendances** | Le panneau dépend de cinq paquets (`fastapi`, `uvicorn`, `psutil`, `httpx`, `cryptography`). Une nouvelle dépendance se discute d'abord. |
| **Langues** | Le texte source du panneau est en portugais. `web/i18n.js` contient la table de traduction (une colonne pour le portugais, l'anglais, l'espagnol, le français et l'allemand) ; `web/lang-en.js` est le dictionnaire anglais complet, et le portugais du Brésil est dérivé par des règles (`web/i18n-br.js`) plus les phrases de `web/lang-br.js`. L'espagnol, le français et l'allemand se replient sur l'anglais pour ce qui manque dans leur colonne, et tout se replie sur le portugais quand il n'existe aucune traduction. |
| **Documentation** | Les fichiers à la racine sont en anglais ; les traductions se trouvent dans `docs/pt-PT/`, `docs/pt-BR/`, `docs/es/`, `docs/fr/` et `docs/de/`. |

<a name="developpement"></a>
<img src="../assets/v1/contrib-fr-03.svg" width="100%" alt="03 — Développement"/>

```bash
git clone https://github.com/X-Delta-Core/xdc-keel.server.git && cd xdc-keel.server
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn server.app:app --port 8095
python -m unittest discover -s tests
```

Python 3.11 ou plus récent est requis (GitHub exécute les tests sur la 3.12). Sous Windows, le panneau affiche les vraies données de l'ordinateur ; les opérations Linux (console, pare-feu, cron…) sont indisponibles. L'assemblage des pièces est décrit dans [Architecture](architecture.md) ; l'apparence de l'interface, dans le [Design system](design-system.md).

| Dossier | Contenu |
|---|---|
| `server/` | L'application FastAPI, un module par domaine |
| `web/` | HTML, CSS et JavaScript sans étape de build ; `xdc.css`, `glass.css` et `apple.css` forment le design, `i18n.js` les langues |
| `scripts/` | Installateur, unité systemd, exemple Nginx, le script de l'écran de supervision (`xdc-screen`), VM de test et `sign.py` |
| `tests/` | Suite `unittest`, lancée à chaque pull request et à chaque push sur `main`, avec `python scripts/sign.py --check` et un contrôle de syntaxe de l'installateur et de l'écran de supervision |
| `docs/` | Traductions, guide, architecture, design system, exigences produit, feuille de route, le contrat d'appairage de Vigil, images et enregistrements, et les générateurs dans `docs/brand/tools/` |
| `.github/` | `CODEOWNERS` et les workflows automatiques de tests et de CLA |

<a name="visuels"></a>
<img src="../assets/v1/contrib-fr-04.svg" width="100%" alt="04 — Visuels de la documentation"/>

Les images de la documentation sont générées, pas dessinées à la main. Les outils demandent `playwright` et `imageio-ffmpeg` (hors de `requirements.txt`) et Microsoft Edge ou Chrome.

| Outil | Ce qu'il fait |
|---|---|
| `python docs/brand/tools/build_docs_assets.py` | Cartes du README : en-tête, boutons, titres de section, fonctionnalités, légendes, Vigil et pied de page, en anglais et en portugais |
| `python docs/brand/tools/build_docs_pages.py` | Boutons de langue, frise et cartes de version du CHANGELOG, CONTRIBUTING en six langues, design system, schémas d'architecture et feuille de route des exigences produit |
| `python docs/brand/tools/record_flows.py [flow …]` | Lance le panneau en local avec un dossier de données temporaire et un compte de test, enregistre chaque parcours avec Playwright et le convertit en GIF. Le nom de la machine, l'utilisateur, les adresses et les e-mails sont remplacés par des valeurs de démonstration |
| `python docs/brand/tools/record_installer.py` | Rejoue une première installation dans un terminal dessiné avec les messages qu'affiche `scripts/install.sh` ; s'arrête en erreur si le script n'affiche plus l'un d'eux |

Chaque SVG est validé comme XML avant d'être écrit, et tout va dans `docs/assets/v1/`. Quand les visuels changent, augmentez `VERSION` dans les générateurs (`v1` → `v2`) et mettez à jour les chemins dans les fichiers `.md`, pour qu'aucun navigateur ni le cache d'images de GitHub n'affiche l'ancienne version.

L'auteur n'est tenu d'accepter aucune contribution.

<br/>

<img src="../assets/v1/footer-fr.svg" width="100%" alt="XDC Keel par X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
