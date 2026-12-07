<p align="right"><b>English</b> · <a href="docs/pt-PT/CONTRIBUTING.md">Português</a> · <a href="docs/pt-BR/CONTRIBUTING.md">Português (Brasil)</a> · <a href="docs/es/CONTRIBUTING.md">Español</a> · <a href="docs/fr/CONTRIBUTING.md">Français</a> · <a href="docs/de/CONTRIBUTING.md">Deutsch</a></p>

<img src="docs/assets/v1/page-contributing-en.svg" width="100%" alt="XDC Keel · Contributing — propose an improvement. Pull requests, the CLA, automatic tests and the author's review."/>

# Contributing to XDC Keel

The code is public for anyone to read and use, but **nothing is merged without the author's approval**. Thank you for wanting to help.

## How it works

1. **Fork** the repository and create your branch.
2. Open a **pull request** to `main` with a clear description of what changes and why.
3. **Sign the CLA** (once): a bot comments on the PR and you just reply with the sentence it shows. The text is in [CLA.md](CLA.md).
4. The tests run automatically on GitHub and must pass. Locally: `python -m unittest discover -s tests`.
5. The PR stays **pending**: the author (`@Leonwardo`) reviews it, may ask for changes and is the only one who accepts or declines it. Nobody can push directly to `main`.

## Terms

- You confirm the code is yours and you accept the [CLA](CLA.md) and **section 4 of the [licence](LICENSE)**: X Delta Core may use, modify and relicense your contribution as part of XDC Keel (formerly XDC Control). You keep authorship.
- Do not remove or change the `XDC-SIG` header lines in the files or the integrity check. New files get the header with `python scripts/sign.py`.
- Security: do not open public issues for vulnerabilities. Send a private message to the author on GitHub.
- No new dependencies without prior discussion; the panel is lightweight on purpose.
- Adding a language? Add a column to the table in `web/i18n.js`; strings missing from it simply stay in Portuguese. English and Brazilian Portuguese have their own files (`web/lang-en.js`, `web/lang-br.js`).
- Documentation: English files in the repository root are the reference; translations go in `docs/<language>/`.

## Development

```bash
git clone https://github.com/X-Delta-Core/xdc-dash.server.git && cd xdc-dash.server
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn server.app:app --port 8095
python -m unittest discover -s tests
```

If you add code files in a contribution, run `python scripts/sign.py` to give them the signature (`--check` only verifies). On Windows the panel shows real data from the computer; Linux operations (console, firewall, cron…) are unavailable. Layout: `server/` (FastAPI), `web/` (HTML, CSS and JS with no build; `xdc.css` + `glass.css` are the design, `i18n.js` the languages), `scripts/` (installer, systemd unit, Nginx example, test VM, `sign.py`), `tests/`, `docs/` (translations, the guide, images and recordings for the README), `.github/` (CODEOWNERS and automatic tests/CLA).

### Documentation visuals

The README images are generated, not drawn by hand:

| Tool | What it does |
|---|---|
| `python docs/brand/tools/build_docs_assets.py` | Writes the animated SVG cards (header, buttons, section titles, features, captions, footer) to `docs/assets/v1/`, in English and Portuguese, and validates each one as XML |
| `python docs/brand/tools/record_flows.py [flow …]` | Starts the panel locally with a temporary data folder and a test account, records each flow with Playwright and converts it to GIF and MP4 in `docs/assets/v1/flows/`. The machine name, user, addresses and e-mails are replaced by demo values. Needs `playwright` and `imageio-ffmpeg` (not part of `requirements.txt`) and Microsoft Edge or Chrome |

When the visuals change, raise `VERSION` in the generator (`v1` → `v2`) and update the paths in the `.md` files, so no browser or GitHub's image cache shows the old version.

The author is not obliged to accept any contribution.

<img src="docs/assets/v1/footer-en.svg" width="100%" alt="XDC Keel by X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
