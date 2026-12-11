<p align="center"><img src="docs/assets/v1/lang-en-on.svg" height="34" alt="English (current)"/>&nbsp;<a href="docs/pt-PT/SECURITY.md"><img src="docs/assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="docs/pt-BR/SECURITY.md"><img src="docs/assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="docs/es/SECURITY.md"><img src="docs/assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="docs/fr/SECURITY.md"><img src="docs/assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="docs/de/SECURITY.md"><img src="docs/assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="docs/assets/v1/page-security-en.svg" width="100%" alt="XDC Keel · Security — report it privately. How to disclose a vulnerability, and what happens next."/>

# Security policy

XDC Keel runs on the server it manages, with the rights it needs to change that server: services, sites, firewall, databases and backups. A flaw in it can matter more than a flaw in most web apps, so reports are welcome and taken seriously.

## Reporting a vulnerability

**Do not open a public issue, discussion or pull request for a vulnerability.**

Send an e-mail to **operations@xdeltacore.com**, or a private message to the author on GitHub ([@Leonwardo](https://github.com/Leonwardo)), with:

- what is affected (the panel in `server/` or `web/`, the installer in `scripts/install.sh`, panel updates, the Vigil pairing on the panel side) and the version or commit;
- the steps to reproduce it, or a proof of concept;
- what an attacker gains, and what they need first (network position, a signed-in account and its role, access to the server…);
- whether you want to be credited, and under which name.

Please use test servers only. Do not access data that is not yours, do not degrade other people's servers, and give us a reasonable time to fix the problem before you talk about it publicly.

## What happens next

1. You receive an acknowledgement.
2. The report is reproduced and its severity assessed.
3. The fix is prepared privately. When the problem is in the pairing protocol, it is fixed in XDC Keel and in [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server) together, because both implement the same [contract](docs/vigil-pairing.md).
4. A release is published and the [CHANGELOG](CHANGELOG.md) says what was fixed. Installed panels see it under **Panel update available**. You are credited if you wish.

## Scope

In scope: the panel and its interface (`server/`, `web/`), the installer and uninstaller (`scripts/install.sh`), the panel update and rollback, the status screen (`xdc-screen`), the Vigil pairing and signed device requests as implemented in `server/vigil.py`, the server's private network in `server/privatenet.py`, and anything that would let someone:

- sign in, keep a session or act without the checks the panel applies: the `xdc_session` cookie (HttpOnly, SameSite=Strict, stored only as a SHA-256 hash), the `x-csrf-token` header and Origin check on every change, the limit of 10 attempts per address in 15 minutes, roles (admin, operator, read-only) and two-factor authentication (TOTP, with single-use recovery codes stored only as hashes);
- reach the panel from the network while it is set to SSH tunnel only, or over the private network after that was switched off;
- abuse the mail API (`/api/mail/v1/`, `server/mail*.py`): use or guess a site key, send as an address the key is not allowed to, send to a suppressed address, inject headers or extra recipients through any field, read the stored content or recipients of a message, or learn the SMTP password or the DKIM private key (keys are stored only as SHA-256 hashes and shown once; the API ignores sessions and cookies, rejects CR/LF/NUL, allows four headers, caps recipients, size and rate, answers only from this machine unless *Accept requests from other servers* is on, and stores content sealed with the vault and deleted after a retention period); the main residual risk is a stolen key, which an IP allowlist and quick revocation limit;
- reach a Vigil device route from outside the server's private network, or get the panel to put a public address in a pairing code;
- run a command through a shell, or escape the isolated system user of a site or API;
- read secrets the panel keeps encrypted at rest (tokens, SMTP passwords, 2FA secrets, sealed with a key in `secret.key` outside the database) or `.env` values that never return to the browser;
- get the panel to install code other than the exact commit that was confirmed, or skip the checks made before an update replaces anything;
- add a Vigil device, act as one or keep it paired without the administrator's password, 2FA and the matching 6-digit code described in the [architecture](docs/architecture.md#pairing-with-vigil).

**Vigil and the private network.** Vigil routes are never exposed to the public internet. The app talks to the panel only over the server's private network (Tailscale recommended, NetBird, ZeroTier, the local network or another VPN), the address in a pairing code is always a private one, and device routes answer 403 to any address outside that network's ranges, even with a valid signature. A stolen device key is therefore not enough on its own: an attacker also has to be on the private network.

Out of scope: problems that need root on the server already, attacks on GitHub, Cloudflare or other services the panel talks to, and reports from automated scanners without a working case.

About the `XDC-SIG` lines: they are a mark of authorship that the licence forbids removing, checked at startup by `server/provenance.py`. They are a SHA-256 of the author and the file path, not a cryptographic signature, so they say nothing on their own about whether code is safe. A panel update trusts the exact commit you confirmed on GitHub and, if you turn it on in **Settings → Panel updates**, a commit signature verified by GitHub.

Problems in Vigil itself go to the same address; its own policy is in the `SECURITY.md` of the [Vigil repository](https://github.com/X-Delta-Core/xdc-vigil.server).

## Threat model of the mail system

The mail API (`/api/mail/v1/`, [docs/mail.md](docs/mail.md)) is the one panel surface meant to be called by other servers, so it has its own model.

| Threat | Mitigation |
|---|---|
| Stolen or guessed site key | 256-bit random keys, stored only as SHA-256, shown once, revocable, optional IP allowlist, per-key rate limit and a daily ceiling; 10 wrong keys a minute from one address are answered with `rate_limited`. Residual risk: a stolen key can send as its allowed From addresses until revoked. |
| Spoofing another sender | A key can use only the From identities it was given; all identities are on the signed domain. |
| Header or recipient injection | CR/LF/NUL refused in every field, addresses follow a strict grammar without names or comments, only four caller headers are accepted, at most 5 recipients. |
| Using the panel as a spam or phishing relay | Per-key, global and daily limits, size cap, URL shorteners refused, bounces suppress non-existent mailboxes. |
| Reading mail content or recipients | Content is sealed with the vault key and deleted after the retention period (default 7 days); the log keeps only subject, masked recipient and status. Bodies and full addresses are never logged. |
| Leaking SMTP or DKIM secrets | Sealed at rest, never returned by any API, omitted from the test-send transcript. SMTP without TLS is refused except to this machine; certificates are verified. |
| Exposing the panel through the API | The API answers only this machine unless *Accept requests from other servers* is on; it never accepts panel sessions, and the panel itself stays closed in tunnel-only mode. Publish only `/api/mail/v1/*` through the proxy. |
| Suppression bypass | The only exception is an explicit setting for security mail tagged `security`, never to non-existent mailboxes and never for notifications. |
| Wrong DNS changes | Cloudflare record creation shows a preview, is bound to a plan hash, extends SPF instead of replacing it and never touches MX or PTR. |

## Supported versions

XDC Keel is in the 0.x phase (0.9.2 today). Security fixes go to the latest version on the `main` branch, which every installed panel can update to from **Settings → Panel updates** or by running the install command again. Older versions do not receive separate fixes.

<br/>

<img src="docs/assets/v1/footer-en.svg" width="100%" alt="XDC Keel by X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
