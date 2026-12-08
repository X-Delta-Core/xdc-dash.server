<p align="center"><img src="assets/v1/lang-en-on.svg" height="34" alt="English (current)"/>&nbsp;<a href="pt-PT/arquitetura.md"><img src="assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="pt-BR/architecture.md"><img src="assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="es/architecture.md"><img src="assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="fr/architecture.md"><img src="assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="de/architecture.md"><img src="assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="assets/v1/page-arch-en.svg" width="100%" alt="XDC Keel · Architecture — how it is built. Components, request flow, data, security, updates and pairing."/>

How XDC Keel is put together, as the code in `server/` and `web/` does it today. Paths and line numbers point at the code so each statement can be checked. For what the product is for, see the [product requirements](prd.md); for how it looks, the [design system](design-system.md); for the Vigil app protocol, [vigil-pairing.md](vigil-pairing.md).

<a name="overview"></a>
<img src="assets/v1/arch-en-01.svg" width="100%" alt="01 — Overview"/>

<img src="assets/v1/arch-overview-en.svg" width="100%" alt="System overview: the browser on your computer reaches the xdc-panel service on the Linux server through an SSH tunnel by default, direct access when enabled, or Cloudflare Access. Inside, middleware, routers, an audited job queue and system.run drive Nginx, Docker, systemd, the firewall, databases, backups and cloudflared. Data lives in /var/lib/xdc-panel and /etc/xdc-panel; GitHub provides code, deploys and updates; xdc-screen shows status on the server's monitor."/>

XDC Keel is **one Python process on the server it manages**: the systemd service `xdc-panel` runs `uvicorn server.app:app` (FastAPI) from `/opt/xdc-panel`, with `--no-proxy-headers` and `--limit-concurrency 128`. There is no outside service, no agent on other machines and no account to create.

| Piece | Where | What it is |
|---|---|---|
| Service | `/etc/systemd/system/xdc-panel.service` (from `scripts/xdc-panel.service`) | Runs as root, with `CPUQuota=60%`, `MemoryMax=768M`, `PrivateTmp` and `ProtectHome` |
| Code | `/opt/xdc-panel` | `server/`, `web/`, `scripts/`, a virtual environment in `.venv` and `.xdc-commit` with the installed commit |
| Data | `/var/lib/xdc-panel` (mode 0700) | Databases, encryption key, backups of the panel itself |
| Settings | `/etc/xdc-panel/panel.env` | Port, bind address, origin, language, console account |
| Interface | `web/`, served by the same process | HTML, CSS and JavaScript with no build step |
| Monitor screen | `scripts/xdc-screen`, `server/screen.py` | A kiosk browser on the server's own monitor, fed from `127.0.0.1:8096` |

Python 3.11 or newer; five dependencies (`requirements.txt`): `fastapi`, `uvicorn`, `psutil`, `httpx` and `cryptography`. Version `0.9.1` (`server/app.py:29`), exposed by `/api/health`.

<a name="components"></a>
<img src="assets/v1/arch-en-02.svg" width="100%" alt="02 — Components"/>

**`server/`**, one module per area:

| Area | Modules |
|---|---|
| Application and routing | `app.py` (app, middleware, sign-in, job queue, stream, audit, router registration), `features.py`, `panel.py` (panel settings, branding, access mode, updates), `explain.py` (plain-language errors), `readiness.py` (server-ready checklist), `statusstrip.py`, `compat.py`, `discovery.py` (read-only discovery of what already runs), `bootstrap.py`, `reset.py` |
| Accounts | `accounts.py` (roles `admin`, `operator`, `viewer`; TOTP per RFC 6238; hashed recovery codes), `cfaccess.py` (Cloudflare Access sign-in), `githublink.py` (GitHub device flow) |
| Storage | `store.py` (SQLite in WAL mode), `vault.py` (encryption of secrets), `snapshots.py` (panel data snapshots) |
| Operations | `ops.py` (maintenance and clean-up), `schedules.py` (per-project scheduled tasks) |
| Monitoring | `system.py` (host readings and `run()`), `appmetrics.py`, `hardware.py` (hardware, temperatures, tuning), `netquality.py`, `healthmonitor.py`, `visitstats.py`, `siteanalytics.py`, `alerts.py` (e-mail, Telegram, signed webhooks), `heartbeat.py` |
| Sites and apps | `deploy.py` (release-based deploys with rollback), `gitops.py` (GitHub, update detection, panel self-update), `stack.py`, `staging.py`, `deployhistory.py`, `envfile.py`, `adopt.py`, `runtimes.py`, `links.py`, `favicons.py`, `previews.py`, `offline.py`, `siteaudit.py`, `htaccess.py`, `apis.py` (key-protected API gateway) |
| Domains and network | `zones.py`, `nginx.py`, `routing.py`, `proxyscan.py`, `cfmanage.py`, `cfsecurity.py`, `tunnel.py`, `privateaccess.py`, `localdns.py`, `fwaccess.py` (UFW), `firewalld.py`, `netsec.py` (connections, Fail2ban), `turn.py` (TURN server for video calls) |
| Containers | `containers.py`, `catalog.py` |
| Databases | `dbexplorer.py`, `dbhub.py`, `dbusers.py`, `projectdb.py`, `dbproject.py`, `pgserver.py`, `pgmigrate.py` (MariaDB → PostgreSQL) |
| Backups | `backups.py` (database dumps), `backupsets.py` (restic), `backupconnect.py` (rclone remotes), `restoretest.py` (monthly restore test) |
| Console | `terminal.py` (a real PTY; input and resize over HTTP), `files.py` |
| Vigil | `vigil.py` (QR pairing, the signed device API and the app downloads, below), `machine.py` (machine type shown in Vigil) |
| Private network | `privatenet.py` (Tailscale, NetBird, ZeroTier, the local network or another VPN; `/api/privatenet`) |
| Screen and misc. | `screen.py`, `qr.py` (QR encoder with no dependency), `provenance.py` (signature check) |

**`web/`**: `index.html`, `app.js` and `core.js` (router, icons, helpers), one `pages*.js` per area, `console.js`, `files.js`, `site-wizard.js`, `tour.js`, `guides.js`, `select.js`, `theme.js`; languages in `i18n.js`, `i18n-br.js`, `lang-en.js`, `lang-br.js` (`pt`, `pt-br`, `en`, `es`, `fr`, `de`); styles in `style.css`, `xdc.css`, `glass.css`, `apple.css`, `metrics.css`, `sitesec.css`; `brand/` (logos), `offline/` (public offline pages) and `screen/` (the monitor page).

<a name="request-flow"></a>
<img src="assets/v1/arch-en-03.svg" width="100%" alt="03 — Request flow"/>

<img src="assets/v1/arch-request-en.svg" width="100%" alt="Request flow: TrustedProxy, Compress, local-proxy detection, tunnel-only check, public paths, session cookie, role check, required 2FA, CSRF token, Origin check, then the router; long operations go to the audited job queue."/>

Every request passes three middlewares, outermost first (`server/app.py`):

1. **TrustedProxy** (`app.py:1453-1476`). Only with `XDC_TRUSTED_PROXY=cloudflare` and a loopback peer: the client address becomes `CF-Connecting-IP`.
2. **Compress**. Gzip at level 5 for bodies of 800 bytes or more, never for `/api/stream`.
3. **security** (`app.py:360`), in this order:
   - a loopback request that carries `CF-Connecting-IP`, `X-Real-IP` or `X-Forwarded-For` came through a local proxy and is treated as coming from the network, not from the SSH tunnel (`app.py:270-289`);
   - **tunnel only**: while it is on, any request from outside loopback gets 403 (a help page for the browser, `tunnel_required` for the API), except webhooks, a valid Cloudflare Access sign-in, a temporary tunnel opened by Vigil while it lasts, and requests from the server's private network (Vigil device routes, and the panel itself unless that is switched off);
   - public paths (sign-in, setup, health, branding, webhooks, the GitHub OAuth callback, and the Vigil paths that carry their own signature checks) pass;
   - everything else under `/api/` needs the `xdc_session` cookie (looked up by its SHA-256), a role allowed for that path (`accounts.forbidden_for`), two-factor set up when the rule requires it, and for every change an `x-csrf-token` that matches (constant-time comparison) and an `Origin` that matches `XDC_ORIGIN` or the panel's own address;
   - every response gets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, a strict Content Security Policy and `no-store` on the API.

**Sessions.** HttpOnly, `SameSite=Strict`, `Secure` over HTTPS; 8 hours by default, extendable up to 3× and never past 72 hours after sign-in. Sign-in attempts are limited to 10 per 15 minutes per address.

**Long operations** go through `enqueue(kind, callback)` (`app.py:589-630`): a row in `jobs`, an entry in the audit log, at most 8 queued or running (429 beyond that), two worker threads serialised by one operation lock, the log capped at 120 000 characters, and `kind.success` or `kind.failed` audited at the end. Operations still running when the service stops are marked *interrupted* at the next start.

**Commands.** `system.run` and `run_stream` (`system.py:51-71`) always pass argument lists to `subprocess`, never a shell string.

**Live data.** `/api/stream` is Server-Sent Events: `retry: 1000`, a `metrics` event every 5 seconds, an `expired` event when the session ends, and it closes at once when the service stops. Background loops sample metrics every 5 s (kept 7 days), processes every 15 s, the Git watcher every 30 s and maintenance every 60 s.

<a name="data"></a>
<img src="assets/v1/arch-en-04.svg" width="100%" alt="04 — Data"/>

| Item | Where | Notes |
|---|---|---|
| Main database | `/var/lib/xdc-panel/panel.sqlite` | SQLite in WAL mode: settings, users, sessions, sites, metrics, metric points, jobs, audit, APIs and keys, domains, zones, API usage (`store.py:18-50`) |
| Visits | `/var/lib/xdc-panel/visits.sqlite` | Counts read from the Nginx logs (`visitstats.py:52`) |
| Encryption key | `/var/lib/xdc-panel/secret.key` (0600) or `XDC_SECRET_KEY` | Used by `vault.py` |
| Setup key | `/var/lib/xdc-panel/setup-token` (0600) | 32 random bytes, only while there is no user; deleted once the administrator exists |
| Panel code backups | `/var/lib/xdc-panel/panel-backups/` | One before each update; the 3 most recent are kept |
| Panel data snapshots | `/var/lib/xdc-panel/panel-snapshots/` | Database and data files |
| Tunnel token | `/var/lib/xdc-panel/tunnel.env` | Read by the `xdc-tunnel` unit |
| Settings | `/etc/xdc-panel/panel.env` | `XDC_DATA`, `XDC_BIND`, `XDC_PORT` (8095), `XDC_ORIGIN`, `XDC_SECURE_COOKIE`, `XDC_ALLOW_REMOTE`, `XDC_TRUSTED_PROXY`, `XDC_LANG` |
| Sites and stacks | `/srv/xdc/sites`, `/srv/xdc/apis`, `/srv/xdc/www`, `/srv/xdc/stacks` | Created by the installer |

**Passwords** are hashed with scrypt (`n=16384, r=8, p=1`, `store.py:116`). **Secrets** (Cloudflare and GitHub tokens, webhook secrets, SMTP passwords, 2FA secrets) are encrypted with Fernet and stored as `enc:v1:…`; plain values from older versions are migrated at startup (`vault.py`, `store.py:97`). Values from `.env` files are never sent back to the browser.

<a name="security"></a>
<img src="assets/v1/arch-en-05.svg" width="100%" alt="05 — Security"/>

| Layer | How |
|---|---|
| Reach | Only through an SSH tunnel by default; *Direct access* asks for the administrator's password and is audited (`panel.py:422-437`) |
| Sign-in | Session cookie, CSRF token, Origin check, rate limit, TOTP two-factor with recovery codes, roles, sessions that can be listed and ended |
| Operations | Audited queue, argument lists instead of shells, confirmations for destructive actions |
| Secrets | Fernet at rest, key outside the database |
| Audit | The `audit` table; the last 200 entries in the panel, export of up to 100 000 as CSV (protected against spreadsheet formulas) or JSON (`app.py:1374-1400`) |
| Code authorship | `XDC-SIG` lines, checked at startup and before every update (below) |

**XDC-SIG.** Every file in `server/`, `web/` and `scripts/` with a code extension (`.py .js .css .html .sh .ps1 .service .example`) carries, in its first four lines, a comment with `sha256("XDC|X Delta Core|<relative path>")[:16]` (`provenance.py:21-27`, `provenance.py:50-59`). `server/app.py:26` calls `provenance.enforce()` on import: if any mark is missing or wrong, the panel prints the licence notice and exits with code 78. `python scripts/sign.py` writes or fixes the line, keeping a shebang, doctype or encoding line first; `--check` only verifies. The mark is an authorship and licence marker, not cryptography: it depends only on the path, so it shows where a file comes from, not that it was not changed.

<a name="panel-updates"></a>
<img src="assets/v1/arch-en-06.svg" width="100%" alt="06 — Panel updates"/>

<img src="assets/v1/arch-update-en.svg" width="100%" alt="Panel update: check GitHub, confirm, re-read the head, download the exact commit, extract safely, check signatures, snapshot data, back up code, replace files, install dependencies if needed, start test (restore on failure), restart."/>

`server/gitops.py:421-651` and `server/panel.py:388-483`:

1. **Check.** The panel asks GitHub for the head of its branch (`main` by default) with the stored ETag, so «nothing new» costs no quota: every 30 seconds with a linked GitHub account, every 5 minutes without one. The repository is `X-Delta-Core/xdc-keel.server` (`gitops.py:28`); installations that still point at the old `xdc-dash.server` name are moved to the new one (`gitops.py:32`).
2. **Confirm.** *Panel update available* lists the commits; nothing happens until an administrator accepts a specific commit.
3. **Apply** (`panel_apply`): re-read the head and stop if it moved; optionally refuse commits without a GitHub-verified signature; download that exact commit (at most 80 MB); extract it into `panel-staging`, skipping absolute paths, `..`, links and devices; require `server/app.py` and `web/index.html`; check every `XDC-SIG` mark; take a snapshot of the panel data; back up the code; replace `server/`, `web/`, `scripts/`, `requirements.txt` and the licence and documentation files through `.next`/`.old` renames; run `pip install` if `requirements.txt` changed; and test that `server.app` imports. If the test fails, the backup is restored and the running version stays.
4. **Restart** one second later through `systemd-run`. Rollback to any kept copy is one click (`POST /panel/rollback`).

Data, sites, domains, databases and settings are never touched by an update. Running the installer again (`scripts/install.sh`) does the same from the server, and also restores the previous version by itself if the new one fails its check.

<a name="remote-access-and-tunnels"></a>
<img src="assets/v1/arch-en-07.svg" width="100%" alt="07 — Remote access and tunnels"/>

| Way in | How it works |
|---|---|
| **SSH tunnel** (default) | `ssh -L 8095:127.0.0.1:8095 user@server`. The setting `panel:access.tunnel_only` is on by default (`app.py:301-311`); `XDC_ALLOW_REMOTE=1` forces it off |
| **Direct access** | Turned on in *Settings → Security → Panel access* with the administrator's password; sign-in is still required |
| **Cloudflare Access** | With `XDC_CF_ACCESS_*`, a valid Cloudflare Access token for a mapped user opens a session (`cfaccess.py`) |
| **Cloudflare Tunnel** for sites | `tunnel.py` installs `cloudflared` in `/usr/local/bin`, runs it as the `xdc-tunnel` unit with `tunnel.env`, and creates the tunnel through the Cloudflare API (with CNAMEs, `*.domain`, optional apex and `www`) or from a pasted token. Nginx trusts `CF-Connecting-IP` only from 127.0.0.1 |
| **Temporary public link** | `xdc-quick-<site>` units run a `trycloudflare.com` tunnel for one project, no account or domain needed (`tunnel.py:595-667`) |

<a name="pairing-with-vigil"></a>
<img src="assets/v1/arch-en-08.svg" width="100%" alt="08 — Pairing with Vigil"/>

<img src="assets/v1/arch-pairing-en.svg" width="100%" alt="Vigil pairing, protocol v1, Keel side in server/vigil.py and the app in development: offer with password and 2FA, QR with the address, a single-use token and Keel's public key, claim with the device key and a nonce, reply with a request id, a 6-digit SAS and an Ed25519 signature, approval by the administrator, signed status polling, then signed, time-bound, single-use requests."/>

> **Status.** Keel's side is in `server/vigil.py` (API, with the router registered in `app.py`) and `web/vigil.js` (*Settings → Vigil app*); the Vigil app itself is in development in `X-Delta-Core/xdc-vigil.server`. The contract both follow is [docs/vigil-pairing.md](vigil-pairing.md) (protocol v1); its test vectors are checked in `tests/test_vigil.py`.

| Step | Request | What happens |
|---|---|---|
| Offer | `POST /api/vigil/pair/offer` `{password, otp, role, target}` | Only an administrator with two-step verification on, who re-enters the password and the 2FA code; a session opened from Vigil is refused. Keel puts its private-network address in `u` (contract section 1.2) and returns `vigil://pair?v=1&u=…&t=…&k=…`, as a QR for a phone (`target: phone`) or as text to paste into the desktop app (`target: desktop`, contract section 1.1): its address, a 16-byte token valid 120 s (300 s for the desktop code) and used once (stored as SHA-256) and Keel's Ed25519 identity key, kept encrypted in the vault. The URI stays under 213 bytes so the code fits QR version 10; the server name arrives later, in the approved answer. At most 3 open offers. The QR screen follows the offer through `GET /api/vigil/pair/offer/{id}` |
| Claim | `POST /api/vigil/pair/claim` (no session) | The phone sends its own Ed25519 public key, a name, the platform and a 16-byte nonce. Keel burns the token, computes `SHA-256("XDC-VIGIL-PAIR-v1" ‖ t ‖ keel_key ‖ device_key ‖ nonce)`, and returns a request id, a 6-digit SAS from that transcript and an Ed25519 signature over it. The phone checks the signature against the key from the QR and stops if it fails |
| Confirm | `GET /api/vigil/pair/pending`, `POST /api/vigil/pair/pending/{request}` | The administrator sees the same 6 digits as the phone and approves; only the administrator who made the offer can approve it, and pending requests expire after 5 minutes |
| Status | signed `POST /api/vigil/pair/status` | The phone asks every 2 s for up to 5 minutes: pending, rejected, expired or approved |
| Afterwards | headers `X-Vigil-Device`, `X-Vigil-Time`, `X-Vigil-Nonce`, `X-Vigil-Signature` | Each request is signed over method, path, time, nonce and the SHA-256 of the body; refused if the clock is off by more than 60 s, the nonce was seen in the last 10 minutes, the device was revoked or the signature fails. No bearer tokens |

The device API v1 is small: summary and alerts (operator), a one-time dashboard sign-in link valid 60 s that opens through `GET /api/vigil/open/{token}` (operator), reading, opening and closing a temporary access tunnel of 5 to 120 minutes (administrator), delegating a desktop key from a paired phone (administrator) and unpairing itself. The temporary tunnel is a `trycloudflare.com` address that the panel accepts even in tunnel-only mode, and only until it expires (`vigil.tunnel_host_allowed`, checked in the security middleware). Devices are listed in *Settings → Vigil app* (`GET /api/vigil/devices`) and can be revoked (`DELETE /api/vigil/devices/{id}`); revoking a phone also revokes the desktops it delegated, and every Vigil action is recorded in the audit log. A relay and push notifications are planned for v2.

**Private network.** Vigil talks to Keel only over the server's private network (`server/privatenet.py`, *Settings → Private network*, routes under `/api/privatenet`): Tailscale (recommended), NetBird, ZeroTier, the local network or another VPN with its own ranges. `u` is always this server's address on that network: with Tailscale `https://<host>.<tailnet>.ts.net` when Tailscale Serve is on, otherwise `http://<100.x>:8095`; for the others, the private IP or the address the administrator set. Keel refuses an offer with 409 while the network is not ready, and any `u` outside the private ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10`, `fc00::/7`). In the security middleware every Vigil device route (`/api/vigil/pair/claim`, `/pair/status`, `/v1/*`, `/open/*`) answers 403 with `private_network_required` unless the real client address, after a local proxy such as Tailscale Serve, is inside the network's ranges, so signed requests from the public internet are refused too. The panel itself also opens over the private network, with sign-in and 2FA as usual, unless the administrator switches that off. For Tailscale, `POST /api/privatenet/tailscale/login` does what `tailscale up` does (installing Tailscale with the official script if missing) and returns the sign-in link, shown with a QR code; `POST /api/privatenet/tailscale/key` joins with an auth key passed through a 0600 file, never on the command line; and `POST /api/privatenet/tailscale/serve` turns on HTTPS inside the tailnet. The installer does the same with `XDC_TAILSCALE_AUTHKEY`.

Before pairing, `GET /api/vigil/app` (administrator) reads the latest Vigil release on GitHub (kept for 30 minutes) and returns the links for `vigil-android.apk`, `Vigil-Setup-x64.exe` and `Vigil-macOS.dmg`, plus a QR code for the APK; the files are downloaded straight from GitHub, never through the panel. The approved pairing answer and the summary carry `hardware`, the machine type detected by `server/machine.py` from what the system already exposes (DMI, device tree, `systemd-detect-virt`, `hostnamectl`), which the administrator can override with `POST /api/vigil/hardware`.

<br/>

<img src="assets/v1/footer-en.svg" width="100%" alt="XDC Keel by X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
