<p align="right"><b>🇬🇧 English</b> · <a href="docs/pt-PT/CONTRIBUTING.md">🇵🇹 Português</a> · <a href="docs/pt-BR/CONTRIBUTING.md">🇧🇷 Português (BR)</a> · <a href="docs/es/CONTRIBUTING.md">🇪🇸 Español</a> · <a href="docs/fr/CONTRIBUTING.md">🇫🇷 Français</a> · <a href="docs/de/CONTRIBUTING.md">🇩🇪 Deutsch</a></p>

# Contributing to XDC Control

The code is public for anyone to read and use, but **nothing is merged without the author's approval**. Thank you for wanting to help.

## How it works

1. **Fork** the repository and create your branch.
2. Open a **pull request** to `main` with a clear description of what changes and why.
3. **Sign the CLA** (once): a bot comments on the PR and you just reply with the sentence it shows. The text is in [CLA.md](CLA.md).
4. The tests run automatically on GitHub and must pass. Locally: `python -m unittest discover -s tests`.
5. The PR stays **pending**: the author (`@Leonwardo`) reviews it, may ask for changes and is the only one who accepts or declines it. Nobody can push directly to `main`.

## Terms

- You confirm the code is yours and you accept the [CLA](CLA.md) and **section 4 of the [licence](LICENSE)**: X Delta Core may use, modify and relicense your contribution as part of XDC Control. You keep authorship.
- Do not remove or change the `XDC-SIG` header lines in the files or the integrity check. New files get the header with `python scripts/sign.py`.
- Security: do not open public issues for vulnerabilities. Send a private message to the author on GitHub.
- No new dependencies without prior discussion; the panel is lightweight on purpose.
- Adding a language? Add a column to the table in `web/i18n.js`; strings missing from it simply stay in Portuguese. English and Brazilian Portuguese have their own files (`web/lang-en.js`, `web/lang-br.js`).
- Documentation: English files in the repository root are the reference; translations go in `docs/<language>/`.

The author is not obliged to accept any contribution.
