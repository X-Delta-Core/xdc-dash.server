<p align="center"><img src="docs/assets/v1/lang-en-on.svg" height="34" alt="English (current)"/>&nbsp;<a href="docs/pt-PT/CONTRIBUTING.md"><img src="docs/assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="docs/pt-BR/CONTRIBUTING.md"><img src="docs/assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="docs/es/CONTRIBUTING.md"><img src="docs/assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="docs/fr/CONTRIBUTING.md"><img src="docs/assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="docs/de/CONTRIBUTING.md"><img src="docs/assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="docs/assets/v1/page-contributing2-en.svg" width="100%" alt="XDC Keel · Contributing — propose an improvement. Pull requests, the CLA, automatic tests and the author's review."/>

XDC Keel (formerly XDC Control) is public for anyone to read and use, and improvements are welcome. **Nothing is merged without the author's approval.** Thank you for wanting to help.

<a name="how-it-works"></a>
<img src="docs/assets/v1/contrib-en-01.svg" width="100%" alt="01 — How it works"/>

<img src="docs/assets/v1/contrib-step1-en.svg" width="100%" alt="1. Fork and branch. Fork the repository on GitHub and create a branch for your change."/>
<img src="docs/assets/v1/contrib-step2-en.svg" width="100%" alt="2. Open a pull request to main. Describe what changes and why; one topic per pull request."/>
<img src="docs/assets/v1/contrib-step3-en.svg" width="100%" alt="3. Sign the CLA once. A bot comments on the pull request; reply with the sentence it shows."/>
<img src="docs/assets/v1/contrib-step4-en.svg" width="100%" alt="4. Let the tests pass. They run automatically on GitHub. Locally: python -m unittest discover -s tests"/>
<img src="docs/assets/v1/contrib-step5-en.svg" width="100%" alt="5. Wait for the review. The author reviews, may ask for changes, and is the only one who merges. Nobody pushes directly to main."/>

The CLA text is in [CLA.md](CLA.md). The repository is [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server). The CLA bot is the Contributor Assistant GitHub Action: it comments on your first pull request, you reply with «I have read the CLA and I accept its terms.» (a comment saying `recheck` runs the check again), and the signatures are kept on the `cla-signatures` branch.

<a name="terms"></a>
<img src="docs/assets/v1/contrib-en-02.svg" width="100%" alt="02 — Terms"/>

<p>
<img src="docs/assets/v1/contrib-term1-en.svg" width="49%" alt="CLA and licence: You accept the CLA and section 4 of the licence; you keep authorship of your work."/>
<img src="docs/assets/v1/contrib-term2-en.svg" width="49%" alt="XDC-SIG lines: Never remove or change them. New files get the line with python scripts/sign.py."/>
</p>
<p>
<img src="docs/assets/v1/contrib-term3-en.svg" width="49%" alt="Security issues: No public issues for vulnerabilities: send a private message to the author."/>
<img src="docs/assets/v1/contrib-term4-en.svg" width="49%" alt="No new dependencies: Not without discussing it first: the panel is lightweight on purpose."/>
</p>
<p>
<img src="docs/assets/v1/contrib-term5-en.svg" width="49%" alt="Languages: Add a column to web/i18n.js; missing strings fall back to Portuguese."/>
<img src="docs/assets/v1/contrib-term6-en.svg" width="49%" alt="Documentation: English in the repository root is the reference; translations go in docs/<lang>/."/>
</p>

| Rule | In detail |
|---|---|
| **CLA and licence** | You confirm the code is yours and accept the [CLA](CLA.md) and **section 4 of the [licence](LICENSE)**: X Delta Core may use, modify and relicense your contribution as part of XDC Keel. You keep authorship. |
| **XDC-SIG** | Every code file in `server/`, `web/` and `scripts/` carries an `XDC-SIG` line in its first lines, and the panel checks them at startup. `python scripts/sign.py` adds it to new files; `--check` only verifies. |
| **Security** | Vulnerabilities go to the author in a private message on GitHub ([@Leonwardo](https://github.com/Leonwardo)), never in a public issue. |
| **Dependencies** | The panel depends on five packages (`fastapi`, `uvicorn`, `psutil`, `httpx`, `cryptography`). A new one needs a discussion first. |
| **Languages** | The panel's source text is Portuguese. `web/i18n.js` holds the translation table (a column each for Portuguese, English, Spanish, French and German); `web/lang-en.js` is the full English dictionary, and Brazilian Portuguese is derived by rules (`web/i18n-br.js`) plus the phrases in `web/lang-br.js`. Spanish, French and German fall back to English for strings missing from their column, and everything falls back to Portuguese when no translation exists. |
| **Documentation** | Root files are in English; translations live in `docs/pt-PT/`, `docs/pt-BR/`, `docs/es/`, `docs/fr/` and `docs/de/`. |

<a name="development"></a>
<img src="docs/assets/v1/contrib-en-03.svg" width="100%" alt="03 — Development"/>

```bash
git clone https://github.com/X-Delta-Core/xdc-keel.server.git && cd xdc-keel.server
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn server.app:app --port 8095
python -m unittest discover -s tests
```

Python 3.11 or newer is required (GitHub runs the tests on 3.12). On Windows the panel shows real data from the computer; Linux operations (console, firewall, cron…) are unavailable. How the pieces fit together is in [Architecture](docs/architecture.md); the look of the interface is in the [Design system](docs/design-system.md).

| Folder | What it holds |
|---|---|
| `server/` | The FastAPI application, one module per area |
| `web/` | HTML, CSS and JavaScript with no build step; `xdc.css`, `glass.css` and `apple.css` are the design, `i18n.js` the languages |
| `scripts/` | Installer, systemd unit, Nginx example, the monitor-screen script (`xdc-screen`), test VM and `sign.py` |
| `tests/` | `unittest` suite, run on every pull request and every push to `main`, together with `python scripts/sign.py --check` and a syntax check of the installer and monitor screen |
| `docs/` | Translations, guide, architecture, design system, product requirements, roadmap, the Vigil pairing contract, images and recordings, and the generators in `docs/brand/tools/` |
| `.github/` | `CODEOWNERS` and the automatic tests and CLA workflows |

<a name="documentation-visuals"></a>
<img src="docs/assets/v1/contrib-en-04.svg" width="100%" alt="04 — Documentation visuals"/>

The images in the documentation are generated, not drawn by hand. The tools need `playwright` and `imageio-ffmpeg` (not part of `requirements.txt`) and Microsoft Edge or Chrome.

| Tool | What it does |
|---|---|
| `python docs/brand/tools/build_docs_assets.py` | README cards: header, buttons, section titles, features, captions, Vigil and footer, in English and Portuguese |
| `python docs/brand/tools/build_docs_pages.py` | Language buttons, CHANGELOG timeline and version cards, CONTRIBUTING in six languages, design system, architecture diagrams and the product requirements roadmap |
| `python docs/brand/tools/record_flows.py [flow …]` | Starts the panel locally with a temporary data folder and a test account, records each flow with Playwright and converts it to a GIF. The machine name, user, addresses and e-mails are replaced by demo values |
| `python docs/brand/tools/record_installer.py` | Replays a first installation in a drawn terminal with the messages `scripts/install.sh` prints; it stops with an error if the script no longer prints one of them |

Every SVG is validated as XML before it is written, and everything lands in `docs/assets/v1/`. When the visuals change, raise `VERSION` in the generators (`v1` → `v2`) and update the paths in the `.md` files, so no browser or GitHub's image cache shows the old version.

The author is not obliged to accept any contribution.

<br/>

<img src="docs/assets/v1/footer-en.svg" width="100%" alt="XDC Keel by X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
