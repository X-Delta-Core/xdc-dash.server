<p align="center"><img src="assets/v1/lang-en-on.svg" height="34" alt="English (current)"/>&nbsp;<a href="pt-PT/prd.md"><img src="assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="pt-BR/prd.md"><img src="assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="es/prd.md"><img src="assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="fr/prd.md"><img src="assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="de/prd.md"><img src="assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="assets/v1/page-prd-en.svg" width="100%" alt="XDC Keel · Product requirements — what it is for, and what it must do. Problem, users, goals, requirements, metrics and roadmap."/>

Product requirements for XDC Keel 0.9.2 (formerly XDC Control). This page says what the product is for and what it must keep doing. The features listed are the ones in the code today; anything planned is marked as such. How it is built is in [Architecture](architecture.md); how it looks, in the [Design system](design-system.md).

<a name="problem"></a>
<img src="assets/v1/prd-en-01.svg" width="100%" alt="01 — Problem"/>

Running your own Linux server means juggling many separate tools and commands: SSH sessions, Nginx files, certificates, Docker, systemd units, firewall rules, database dumps, backups, logs. Each change is typed by hand, nothing shows the whole machine at once, and a mistake (a firewall rule, a wrong `rm`, a failed deploy) is easy to make and hard to undo.

The usual alternatives each give something up. Hosted control panels need an outside service or an account. Large panels take over the server and replace what is already there. Raw SSH gives full control but no overview and no safety net.

**XDC Keel puts the whole server on one screen, installed on the server itself, and never changes anything without the person's confirmation.**

<a name="users"></a>
<img src="assets/v1/prd-en-02.svg" width="100%" alt="02 — Users"/>

| Who | Situation | What they need |
|---|---|---|
| **Solo developer or freelancer** | One rented VPS for their sites and APIs | Publish from GitHub, domains and HTTPS, backups, without learning every tool |
| **Small team or company** | A server at the office or at home, often behind a router or CGNAT | Several accounts with roles, 2FA, an audit log, reach from anywhere without opening ports |
| **Experienced administrator** | Servers that already run Docker, Nginx or other proxies | An overview and safe shortcuts that respect what is already there, and read-only discovery of the rest |
| **On-call owner** (with Vigil, in development) | Away from the computer | Status, alerts and a few quick actions on the phone or desktop |

Roles in the panel: **administrator** (everything, including the console and access settings), **operator** (day-to-day operations) and **read-only** (`server/accounts.py:24`).

<a name="goals-and-non-goals"></a>
<img src="assets/v1/prd-en-03.svg" width="100%" alt="03 — Goals and non-goals"/>

| Goals | Non-goals |
|---|---|
| See the state of the server in five seconds, and act from the same place | Managing many servers from one panel (each server has its own Keel; Vigil brings them together) |
| Publish sites and APIs from GitHub with rollback | Replacing Nginx, Docker or an existing proxy |
| Keep the server safe by default: tunnel-only access, confirmations, audit, encrypted secrets | A hosted service or an account with X Delta Core |
| Keep data safe: encrypted, incremental, tested backups | Being a general-purpose file sync or e-mail server |
| Stay light: one process, five Python dependencies, no build step | Open source: the code is public and free to use, but not to modify or resell |
| Update itself without risk, and undo any update | Windows or macOS servers (only for development) |

<a name="current-features"></a>
<img src="assets/v1/prd-en-04.svg" width="100%" alt="04 — Current features"/>

<p>
<img src="assets/v1/feat-overview-en.svg" width="49%" alt="Overview and monitoring: CPU, memory, disk, network and load in live charts, alerts and site visits."/>
<img src="assets/v1/feat-server-en.svg" width="49%" alt="Server: processes, hardware, tuning profiles, maintenance, scheduled tasks, SSH access and uptime."/>
</p>
<p>
<img src="assets/v1/feat-sites-en.svg" width="49%" alt="Sites and apps: static, Node.js, PHP, Python, Docker and ASP.NET from GitHub, with rollback."/>
<img src="assets/v1/feat-apis-en.svg" width="49%" alt="Protected APIs: gateway with keys, scopes, rate limits and per-user isolation."/>
</p>
<p>
<img src="assets/v1/feat-db-en.svg" width="49%" alt="Databases: PostgreSQL and MariaDB with tables, SQL console, users and scheduled backups."/>
<img src="assets/v1/feat-containers-en.svg" width="49%" alt="Containers and services: Docker, Compose stacks, a catalog of ready containers and systemd services."/>
</p>
<p>
<img src="assets/v1/feat-domains-en.svg" width="49%" alt="Domains and SSL: Cloudflare or wildcard, Cloudflare Tunnel, subdomains in one step and Let's Encrypt."/>
<img src="assets/v1/feat-network-en.svg" width="49%" alt="Network and firewall: UFW and firewalld, exposed ports, Fail2ban and a recommended setup."/>
</p>
<p>
<img src="assets/v1/feat-console-en.svg" width="49%" alt="Console: a real terminal and an SFTP-style file browser, audited, for administrators only."/>
<img src="assets/v1/feat-backups-en.svg" width="49%" alt="Backups: encrypted, incremental copies with restic to the cloud, another disk or another server."/>
</p>

| Area | What it does today |
|---|---|
| **Overview and monitoring** | Live CPU, memory, disk, network and load (Server-Sent Events every 5 s); uptime monitors; alerts by e-mail, Telegram, Discord, Slack, Microsoft Teams, ntfy, Gotify or a signed webhook; maintenance windows; visits to every site from the Nginx logs, with no cookies or scripts; internet quality |
| **Server** | Processes, hardware and temperatures, tuning profiles (reversible), maintenance and clean-up, scheduled tasks, SSH access with anti-lockout safeguards, server-ready checklist, status screen on the server's own monitor |
| **Sites and apps** | Static, Node.js, PHP, Python, Docker Compose and ASP.NET from GitHub; full-stack apps; atomic releases with rollback; deploy history; `.env` editor; per-project metrics, health checks, scheduled tasks and security audit; preview links; offline, in-development and switched-off states |
| **Protected APIs** | Gateway with keys, scopes, rate limits and per-user isolation |
| **Databases** | PostgreSQL and MariaDB, on the host or in Docker: tables, data, structure, SQL console, users, import and export, a database per project, MariaDB → PostgreSQL migration, scheduled dumps |
| **Containers and services** | Docker and Compose stacks, a catalog of ready applications, linking an existing Compose app to Git, systemd services |
| **Domains and SSL** | Main domains and subdomains, Let's Encrypt, Cloudflare management (DNS, cache, protection, certificates, statistics), Cloudflare Tunnel, temporary public links, private access per project, domains already served by other proxies |
| **Network and firewall** | UFW and firewalld, exposed ports with a protection score and recommended actions, Fail2ban and blocked addresses, a TURN server for video calls |
| **Console** | A real terminal and an SFTP-style file browser in the browser; administrators only, password required, audited, closes after 20 minutes without keystrokes |
| **Backups** | restic and rclone to a local disk, another server or the cloud; several tasks and destinations; encrypted, incremental; recovery key; scheduled restore test (monthly by default); space used and free on each destination |
| **Accounts and panel** | Roles, TOTP 2FA (optionally required), sessions, a private network for the server (Tailscale and others), audit export, six interface languages, branding, self-updates with rollback (stable releases or every commit, optional automatic install), guided tour |

<a name="non-functional-requirements"></a>
<img src="assets/v1/prd-en-05.svg" width="100%" alt="05 — Non-functional requirements"/>

| Requirement | Rule the product keeps | How it is met today |
|---|---|---|
| **Safety of changes** | Nothing changes on the server without an explicit confirmation; destructive actions ask for confirmation with focus on «Cancel» | Confirmations, audited job queue, argument lists instead of shells |
| **Reach** | Not reachable from the network until the owner chooses so | Tunnel-only by default; direct access needs the administrator's password |
| **Security at rest** | Secrets never stored in plain text and never sent back to the browser | Fernet with the key outside the database; scrypt for passwords |
| **Accountability** | Every operation and sign-in is recorded and exportable | `audit` table, CSV/JSON export up to 100 000 rows |
| **Reversibility** | Every panel update and every deploy can be undone | Copies before each update, restore on a failed start test, release-based deploys |
| **Respect for the server** | Never replaces software installed another way; data, sites and settings survive updates and uninstall unless `--purge` is asked | Discovery is read-only; updates replace only code and docs |
| **Footprint** | One process, small and capped | Five Python dependencies, `MemoryMax=768M`, `CPUQuota=60%`, light effects mode on small machines |
| **Accessibility** | Usable with keyboard, screen readers and system preferences | Focus rings, `aria-invalid`, reduced motion and transparency, contrast-checked accents, 44 px touch targets |
| **Languages** | Every screen in the person's language | English, Portuguese (Portugal and Brazil), Spanish, French and German; the source text is Portuguese, English has a full dictionary, Brazilian Portuguese is derived from the Portuguese by rules, and Spanish, French and German fall back to English for missing strings; some newer pages (for example *Settings → Vigil app*) still show Portuguese text in every other language |
| **Integrity** | The panel runs only with its author's code | `XDC-SIG` checked at startup and before each update |
| **Compatibility** | Linux with systemd and Python 3.11+ | Validated on Ubuntu Server 24.04; Debian, Fedora, RHEL, Rocky, Alma, Arch and Alpine prepared |

<a name="metrics"></a>
<img src="assets/v1/prd-en-06.svg" width="100%" alt="06 — Metrics"/>

The panel sends no telemetry, so there are no usage figures to show here. These are the measures the product is held to, checked in tests and on test servers; the targets are goals, not measured results.

| Measure | Target | How it is checked |
|---|---|---|
| Install to first sign-in | One command, the setup key printed at the end | Installer on a fresh Ubuntu Server 24.04 virtual machine |
| Failed panel update | Previous version running again with no manual step | The start test and restore in `panel_apply`; `install.sh` restores on a failed import |
| Time to see the state | Overview drawn with metrics first, the rest filling in | Overview loads metrics before slower reads |
| Restore confidence | A backup that is tested, not only taken | Restore test on a schedule (monthly by default) |
| Automated tests | Every pull request passes the suite | `python -m unittest discover -s tests` on GitHub |
| Accessibility floor | No text under 11 px, 44 px touch targets, visible focus | Interface audit items 12.1, 12.11 and 12.17 of the roadmap |

<a name="roadmap"></a>
<img src="assets/v1/prd-en-07.svg" width="100%" alt="07 — Roadmap"/>

<img src="assets/v1/prd-roadmap-en.svg" width="100%" alt="Roadmap 0.9 from docs/roadmap-0.9.md: twelve areas with the number of items and P1 items in each."/>

The detailed plan is in [roadmap-0.9.md](roadmap-0.9.md) (in Portuguese): twelve areas, each item sized S, M or L and prioritised P1 to P3. The 0.9 theme is **«see the state and act without searching»**. 0.9.0 to 0.9.2 delivered the new menu with Monitoring and Backups, consistent site states, more alert channels and maintenance windows, the warning before a session ends, visits for every site a managed TURN server, a stable release channel with optional automatic installation, disk-space and data-snapshot checks before a panel update, and Vigil access diagnostics ([CHANGELOG](../CHANGELOG.md)).

Left for 1.0, in order: restoring a database from the automatic backup, a visible backup history, alert rules per metric, passkeys, a command palette with actions, per-project shortcuts, making the stable channel the default (since 0.9.2 it exists as an option), repairing what a panel update does not change, and documentation and interface with the same numbers. **1.0 arrives once the installer and updates are validated on several distributions.**

<a name="pairing-with-vigil"></a>
<img src="assets/v1/prd-en-08.svg" width="100%" alt="08 — Pairing with Vigil"/>

<img src="assets/v1/vigil-en.svg" width="100%" alt="Vigil — desktop and mobile app, in development. The companion app for XDC Keel: servers always in view on macOS, Windows and Android, with iOS later, over an encrypted channel."/>

**Vigil** is the companion app (in development): a small view of every server on the desktop and a phone app with status, alerts and quick actions. Keel's side follows [vigil-pairing.md](vigil-pairing.md) and lives in `server/vigil.py` and *Settings → Vigil app*; the app itself is a prototype, in development. Requirements the pairing meets:

| # | Requirement |
|---|---|
| V1 | A server is added only through a code shown in its own Keel: a QR for a phone (120 s), or text to paste into the desktop app when there is no phone (5 minutes). The administrator must have two-step verification on and re-enters the password and the 2FA code; a session opened from Vigil cannot pair, and only the administrator who made the code can approve |
| V2 | Each device has its own Ed25519 key in the platform's secure store; Keel keeps only public keys |
| V3 | The phone pins Keel's public key from the QR and aborts if the reply is not signed by it |
| V4 | Every pairing ends with the same 6-digit code on both screens, confirmed in Keel |
| V5 | After pairing, every request is signed, bound to a time window of 60 s and used once; no bearer tokens |
| V6 | Devices get a role (operator or administrator); administrator-only actions stay administrator-only |
| V7 | Every device is listed in *Settings → Vigil app* and can be revoked at once; revoking a phone revokes the desktops it delegated |
| V8 | Failures are audited and rate-limited per address |
| V9 | Before pairing, the panel offers the app itself: a QR code for the Android APK and the Windows and macOS downloads, straight from the latest Vigil release on GitHub; iPhone comes in a later phase |
| V10 | Keel tells Vigil what kind of machine the server is, detected locally and correctable by the administrator |
| V11 | Vigil talks to Keel only over the server's private network (*Settings → Private network*: Tailscale recommended, NetBird, ZeroTier, the local network or another VPN) that the devices join too: the code always carries a private address, and device routes refuse requests from outside that network, even when signed |

How the protocol runs is drawn in [Architecture → Pairing with Vigil](architecture.md#pairing-with-vigil).

<br/>

<img src="assets/v1/footer-en.svg" width="100%" alt="XDC Keel by X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
