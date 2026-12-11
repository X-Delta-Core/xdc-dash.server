<p align="center"><a href="../architecture.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/arquitetura.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/architecture.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/architecture.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/architecture.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<img src="../assets/v1/lang-de-on.svg" height="34" alt="Deutsch (current)"/></p>

<img src="../assets/v1/page-arch-de.svg" width="100%" alt="XDC Keel · Architektur — wie es gebaut ist. Komponenten, Anfragefluss, Daten, Sicherheit, Updates und Kopplung."/>

Wie XDC Keel aufgebaut ist, so wie es der Code in `server/` und `web/` heute umsetzt. Pfade und Zeilennummern verweisen auf den Code, damit sich jede Aussage prüfen lässt. Wofür das Produkt da ist, steht in den [Produktanforderungen](prd.md); wie es aussieht, im [Design System](design-system.md); das Protokoll der App Vigil in [vigil-pairing.md](../vigil-pairing.md) (auf Englisch).

<a name="ueberblick"></a>
<img src="../assets/v1/arch-de-01.svg" width="100%" alt="01 — Überblick"/>

<img src="../assets/v1/arch-overview-de.svg" width="100%" alt="Systemüberblick: Der Browser auf deinem Computer erreicht den Dienst xdc-panel auf dem Linux-Server standardmäßig über einen SSH-Tunnel, per Direktzugriff, wenn aktiviert, oder über Cloudflare Access. Darin steuern Middleware, Router, eine auditierte Job-Warteschlange und system.run Nginx, Docker, systemd, die Firewall, Datenbanken, Backups und cloudflared. Die Daten liegen in /var/lib/xdc-panel und /etc/xdc-panel; GitHub liefert Code, Deploys und Updates; xdc-screen zeigt den Status auf dem Monitor des Servers."/>

XDC Keel ist **ein einziger Python-Prozess auf dem Server, den es verwaltet**: Der systemd-Dienst `xdc-panel` führt `uvicorn server.app:app` (FastAPI) aus `/opt/xdc-panel` aus, mit `--no-proxy-headers` und `--limit-concurrency 128`. Es gibt keinen externen Dienst, keinen Agenten auf anderen Maschinen und kein Konto, das man anlegen müsste.

| Teil | Wo | Was es ist |
|---|---|---|
| Dienst | `/etc/systemd/system/xdc-panel.service` (aus `scripts/xdc-panel.service`) | Läuft als root, mit `CPUQuota=60%`, `MemoryMax=768M`, `PrivateTmp` und `ProtectHome` |
| Code | `/opt/xdc-panel` | `server/`, `web/`, `scripts/`, eine virtuelle Umgebung in `.venv` und `.xdc-commit` mit dem installierten Commit |
| Daten | `/var/lib/xdc-panel` (Modus 0700) | Datenbanken, Verschlüsselungsschlüssel, Backups des Panels selbst |
| Einstellungen | `/etc/xdc-panel/panel.env` | Port, Bind-Adresse, Origin, Sprache, Konsolenkonto |
| Oberfläche | `web/`, vom selben Prozess ausgeliefert | HTML, CSS und JavaScript ohne Build-Schritt |
| Monitor-Anzeige | `scripts/xdc-screen`, `server/screen.py` | Ein Kiosk-Browser auf dem eigenen Monitor des Servers, gespeist von `127.0.0.1:8096` |

Python 3.11 oder neuer; fünf Abhängigkeiten (`requirements.txt`): `fastapi`, `uvicorn`, `psutil`, `httpx` und `cryptography`. Version `0.9.2` (`server/app.py:29`), ausgegeben über `/api/health`.

<a name="komponenten"></a>
<img src="../assets/v1/arch-de-02.svg" width="100%" alt="02 — Komponenten"/>

**`server/`**, ein Modul pro Bereich:

| Bereich | Module |
|---|---|
| Anwendung und Routing | `app.py` (App, Middleware, Anmeldung, Job-Warteschlange, Stream, Audit, Registrierung der Router), `features.py`, `panel.py` (Panel-Einstellungen, Branding, Zugriffsmodus, Updates), `explain.py` (Fehler in verständlicher Sprache), `readiness.py` (Checkliste „Server bereit“), `statusstrip.py`, `compat.py`, `discovery.py` (reine Leseerkennung dessen, was schon läuft), `bootstrap.py`, `reset.py` |
| Konten | `accounts.py` (Rollen `admin`, `operator`, `viewer`; TOTP nach RFC 6238; gehashte Wiederherstellungscodes), `cfaccess.py` (Anmeldung über Cloudflare Access), `githublink.py` (GitHub Device Flow) |
| Speicher | `store.py` (SQLite im WAL-Modus), `vault.py` (Verschlüsselung von Geheimnissen), `snapshots.py` (Snapshots der Panel-Daten) |
| Betrieb | `ops.py` (Wartung und Aufräumen), `schedules.py` (geplante Aufgaben pro Projekt) |
| Überwachung | `system.py` (Messwerte des Hosts und `run()`), `appmetrics.py`, `hardware.py` (Hardware, Temperaturen, Tuning), `netquality.py`, `healthmonitor.py`, `visitstats.py`, `siteanalytics.py`, `alerts.py` (E-Mail, Telegram, signierte Webhooks), `heartbeat.py` |
| Websites und Apps | `deploy.py` (Deploys auf Release-Basis mit Rollback), `gitops.py` (GitHub, Update-Erkennung, Selbst-Update des Panels), `stack.py`, `staging.py`, `deployhistory.py`, `envfile.py`, `adopt.py`, `runtimes.py`, `links.py`, `favicons.py`, `previews.py`, `offline.py`, `siteaudit.py`, `htaccess.py`, `apis.py` (API-Gateway mit Schlüsselschutz) |
| Domains und Netzwerk | `zones.py`, `nginx.py`, `routing.py`, `proxyscan.py`, `cfmanage.py`, `cfsecurity.py`, `tunnel.py`, `privateaccess.py`, `localdns.py`, `fwaccess.py` (UFW), `firewalld.py`, `netsec.py` (Verbindungen, Fail2ban), `turn.py` (TURN-Server für Videoanrufe) |
| Container | `containers.py`, `catalog.py` |
| Datenbanken | `dbexplorer.py`, `dbhub.py`, `dbusers.py`, `projectdb.py`, `dbproject.py`, `pgserver.py`, `pgmigrate.py` (MariaDB → PostgreSQL) |
| Backups | `backups.py` (Datenbank-Dumps), `backupsets.py` (restic), `backupconnect.py` (rclone-Remotes), `restoretest.py` (monatlicher Wiederherstellungstest) |
| Konsole | `terminal.py` (ein echtes PTY; Eingabe und Größenänderung über HTTP), `files.py` |
| Vigil | `vigil.py` (QR-Kopplung, die signierte Geräte-API und die Downloads der App, siehe unten), `machine.py` (in Vigil angezeigter Maschinentyp) |
| Privates Netz | `privatenet.py` (Tailscale, NetBird, ZeroTier, das lokale Netz oder ein anderes VPN; `/api/privatenet`) |
| Anzeige und Sonstiges | `screen.py`, `qr.py` (QR-Encoder ohne Abhängigkeit), `provenance.py` (Signaturprüfung) |

**`web/`**: `index.html`, `app.js` und `core.js` (Router, Icons, Hilfsfunktionen), eine `pages*.js` pro Bereich, `adopt.js`, `detected.js`, `github.js`, `staging.js`, `console.js`, `files.js`, `site-wizard.js`, `tour.js`, `guides.js`, `select.js`, `theme.js`, `oauth-done.js`, `vigil.js` (*Einstellungen → Vigil-App*) und `privatenet.js` (*Einstellungen → Privates Netz*); Sprachen in `i18n.js`, `i18n-br.js`, `lang-en.js`, `lang-br.js` (`pt`, `pt-br`, `en`, `es`, `fr`, `de`); Stile in `style.css`, `xdc.css`, `glass.css`, `apple.css`, `metrics.css`, `sitesec.css`; `brand/` (Logos), `offline/` (öffentliche Offline-Seiten) und `screen/` (die Monitor-Seite).

<a name="anfragefluss"></a>
<img src="../assets/v1/arch-de-03.svg" width="100%" alt="03 — Anfragefluss"/>

<img src="../assets/v1/arch-request-de.svg" width="100%" alt="Anfragefluss: TrustedProxy, Compress, Erkennung lokaler Proxys, Prüfung „nur Tunnel“, öffentliche Pfade, Sitzungscookie, Rollenprüfung, Pflicht-2FA, CSRF-Token, Origin-Prüfung, dann der Router; lange Operationen gehen in die auditierte Job-Warteschlange."/>

Jede Anfrage durchläuft drei Middlewares, die äußerste zuerst (`server/app.py`):

1. **TrustedProxy** (`app.py:1486-1507`). Nur mit `XDC_TRUSTED_PROXY=cloudflare` und einem Loopback-Gegenüber (und nicht für die Zugangsadresse von Vigil): Die Client-Adresse wird zu `CF-Connecting-IP`.
2. **Compress**. Gzip auf Stufe 5 für Bodys ab 800 Bytes, nie für `/api/stream`.
3. **security** (`app.py:360`), in dieser Reihenfolge:
   - eine Loopback-Anfrage, die `CF-Connecting-IP`, `X-Real-IP` oder `X-Forwarded-For` trägt, kam über einen lokalen Proxy und wird so behandelt, als käme sie aus dem Netzwerk, nicht aus dem SSH-Tunnel (`app.py:270-290`), es sei denn, `XDC_ORIGIN` ist gesetzt, was anzeigt, dass der Proxy absichtlich eingerichtet wurde;
   - **nur Tunnel**: Solange diese Einstellung aktiv ist, erhält jede Anfrage von außerhalb des Loopbacks 403 (eine Hilfeseite für den Browser, `tunnel_required` für die API), außer Webhooks, einer gültigen Anmeldung über Cloudflare Access, einem temporären Tunnel, den Vigil geöffnet hat, solange er besteht, und Anfragen aus dem privaten Netz des Servers (Geräterouten von Vigil und das Panel selbst nur, wenn *Einstellungen → Privates Netz* es erlaubt; mit Tailscale erlaubt es das standardmäßig nicht);
   - öffentliche Pfade (Anmeldung, Einrichtung, Health, Branding, Webhooks, der GitHub-OAuth-Callback und die Pfade von Vigil, die eigene Signaturprüfungen haben) werden durchgelassen;
   - alles andere unter `/api/` braucht das Cookie `xdc_session` (über seinen SHA-256 nachgeschlagen), eine für diesen Pfad erlaubte Rolle (`accounts.forbidden_for`), eingerichtete Zwei-Faktor-Authentifizierung, wenn die Regel sie verlangt, und für jede Änderung ein passendes `x-csrf-token` (Vergleich in konstanter Zeit) und einen `Origin`, der `XDC_ORIGIN` oder der eigenen Adresse des Panels entspricht;
   - jede Antwort erhält `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, eine strenge Content Security Policy und `no-store` bei der API.

**Sitzungen.** HttpOnly, `SameSite=Strict`, `Secure` über HTTPS; standardmäßig 8 Stunden, bis zu 3× verlängerbar und nie über 72 Stunden nach der Anmeldung hinaus. Anmeldeversuche sind auf 10 pro 15 Minuten und Adresse begrenzt.

**Lange Operationen** laufen über `enqueue(kind, callback)` (`app.py:609-650`): eine Zeile in `jobs`, ein Eintrag im Audit-Protokoll, höchstens 8 wartend oder laufend (darüber 429), zwei Worker-Threads, die durch eine Operationssperre serialisiert werden, das Log auf 120 000 Zeichen begrenzt, und `kind.success` oder `kind.failed` am Ende auditiert. Operationen, die noch laufen, wenn der Dienst stoppt, werden beim nächsten Start als *unterbrochen* markiert.

**Befehle.** `system.run` und `run_stream` (`system.py:51-101`) übergeben `subprocess` immer Argumentlisten, nie einen Shell-String.

**Live-Daten.** `/api/stream` sind Server-Sent Events: `retry: 1000`, ein `metrics`-Ereignis alle 5 Sekunden, ein `expired`-Ereignis, wenn die Sitzung endet, und der Stream schließt sofort, wenn der Dienst stoppt. Hintergrundschleifen erfassen Metriken alle 5 s (7 Tage aufbewahrt), Prozesse alle 15 s, der Git-Watcher läuft alle 30 s und die Wartung alle 60 s.

<a name="daten"></a>
<img src="../assets/v1/arch-de-04.svg" width="100%" alt="04 — Daten"/>

| Element | Wo | Hinweise |
|---|---|---|
| Hauptdatenbank | `/var/lib/xdc-panel/panel.sqlite` | SQLite im WAL-Modus: Einstellungen, Benutzer, Sitzungen, Websites, Metriken, Messpunkte, Jobs, Audit, APIs und Schlüssel, Domains, Zonen, API-Nutzung (`store.py:18-50`); die Vigil-Tabellen (`vigil_offers`, `vigil_requests`, `vigil_devices`, `vigil_nonces`, `vigil_links`) werden bei der ersten Nutzung angelegt (`vigil.py:83-102`) |
| Besuche | `/var/lib/xdc-panel/visits.sqlite` | Aus den Nginx-Logs gelesene Zählungen (`visitstats.py:52`) |
| Verschlüsselungsschlüssel | `/var/lib/xdc-panel/secret.key` (0600) oder `XDC_SECRET_KEY` | Von `vault.py` verwendet |
| Einrichtungsschlüssel | `/var/lib/xdc-panel/setup-token` (0600) | 32 Zufallsbytes, nur solange es keinen Benutzer gibt; gelöscht, sobald der Administrator existiert |
| Backups des Panel-Codes | `/var/lib/xdc-panel/panel-backups/` | Eines vor jedem Update; die 3 neuesten werden aufbewahrt |
| Snapshots der Panel-Daten | `/var/lib/xdc-panel/panel-snapshots/` | Datenbank, Verschlüsselungsschlüssel und Branding, auf Wunsch zusätzlich die gemeinsamen Dateien der Websites; einer vor jedem Update; die 8 neuesten bleiben erhalten (`snapshots.py`) |
| Tunnel-Token | `/var/lib/xdc-panel/tunnel.env` | Von der Unit `xdc-tunnel` gelesen |
| Vigil-Tunnel-Token | `/var/lib/xdc-panel/vigil-tunnel.env` | Von der Unit `xdc-vigil-tunnel` gelesen |
| Einstellungen | `/etc/xdc-panel/panel.env` | `XDC_DATA`, `XDC_BIND`, `XDC_PORT` (8095), `XDC_ORIGIN`, `XDC_SECURE_COOKIE`, `XDC_ALLOW_REMOTE`, `XDC_TRUSTED_PROXY`, `XDC_LANG` |
| Websites und Stacks | `/srv/xdc/sites`, `/srv/xdc/apis`, `/srv/xdc/www`, `/srv/xdc/stacks` | Vom Installer angelegt |

**Passwörter** werden mit scrypt gehasht (`n=16384, r=8, p=1`, `store.py:116`). **Geheimnisse** (Cloudflare- und GitHub-Tokens, Webhook-Geheimnisse, SMTP-Passwörter, 2FA-Geheimnisse) werden mit Fernet verschlüsselt und als `enc:v1:…` gespeichert; Klartextwerte aus älteren Versionen werden beim Start migriert (`vault.py`, `store.py:97`). Werte aus `.env`-Dateien werden nie an den Browser zurückgesendet.

<a name="sicherheit"></a>
<img src="../assets/v1/arch-de-05.svg" width="100%" alt="05 — Sicherheit"/>

| Schicht | Wie |
|---|---|
| Erreichbarkeit | Standardmäßig nur über einen SSH-Tunnel; der *Direktzugriff* verlangt das Passwort des Administrators und wird auditiert (`panel.py:437-452`) |
| Anmeldung | Sitzungscookie, CSRF-Token, Origin-Prüfung, Ratenlimit, TOTP-Zwei-Faktor mit Wiederherstellungscodes, Rollen, Sitzungen, die aufgelistet und beendet werden können |
| Operationen | Auditierte Warteschlange, Argumentlisten statt Shells, Bestätigungen für destruktive Aktionen |
| Geheimnisse | Fernet im Ruhezustand, Schlüssel außerhalb der Datenbank |
| Audit | Die Tabelle `audit`; die letzten 200 Einträge im Panel, Export von bis zu 100 000 als CSV (gegen Tabellenkalkulationsformeln geschützt) oder JSON (`app.py:1397-1429`) |
| Urheberschaft des Codes | `XDC-SIG`-Zeilen, geprüft beim Start und vor jedem Update (siehe unten) |

**XDC-SIG.** Jede Datei in `server/`, `web/` und `scripts/` mit einer Code-Endung (`.py .js .css .html .sh .ps1 .service .example`) trägt in ihren ersten vier Zeilen einen Kommentar mit `sha256("XDC|X Delta Core|<relative path>")[:16]` (`provenance.py:21-27`, `provenance.py:50-59`). `server/app.py:26` ruft beim Import `provenance.enforce()` auf: Fehlt eine Markierung oder ist sie falsch, gibt das Panel den Lizenzhinweis aus und beendet sich mit Code 78. `python scripts/sign.py` schreibt oder korrigiert die Zeile und lässt dabei eine Shebang-, Doctype- oder Encoding-Zeile an erster Stelle; `--check` prüft nur. Die Markierung ist ein Urheberschafts- und Lizenzvermerk, keine Kryptografie: Sie hängt nur vom Pfad ab und zeigt daher, woher eine Datei stammt, nicht, dass sie unverändert ist.

<a name="panel-updates"></a>
<img src="../assets/v1/arch-de-06.svg" width="100%" alt="06 — Panel-Updates"/>

<img src="../assets/v1/arch-update-de.svg" width="100%" alt="Panel-Update: GitHub prüfen, bestätigen, den Head neu lesen, den exakten Commit herunterladen, sicher entpacken, Signaturen prüfen, Snapshot der Daten, Code sichern, Dateien ersetzen, bei Bedarf Abhängigkeiten installieren, Starttest (bei Fehler Wiederherstellung), Neustart."/>

`server/gitops.py:448-695` und `server/panel.py:398-503`:

1. **Prüfen.** Es gibt zwei Update-Kanäle (die Einstellung `channel`, `branch` oder `stable`). Auf dem Kanal `branch`, dem Standard, fragt das Panel GitHub mit dem gespeicherten ETag nach dem Head seines Branches (standardmäßig `main`), sodass „nichts Neues“ kein Kontingent kostet. Auf dem Kanal `stable` nimmt es das neueste GitHub-Release, ignoriert Entwürfe und Vorabversionen, verlangt ein Tag wie `v0.9.2` und aktualisiert auf den Commit dieses Tags (`panel_target`). Bei eingeschalteter automatischer Prüfung (Standard) fragt es alle 30 Sekunden mit einem verknüpften GitHub-Konto, alle 5 Minuten ohne; ausgeschaltet alle `interval` Minuten (standardmäßig 5). Das Repository ist `X-Delta-Core/xdc-keel.server` (`gitops.py:28`); Installationen, die noch auf den alten Namen `xdc-dash.server` zeigen, werden auf den neuen umgestellt (`gitops.py:32`).
2. **Bestätigen.** *Panel-Update verfügbar* listet die Commits auf; standardmäßig passiert nichts, bis ein Administrator einen bestimmten Commit annimmt. Bei eingeschalteter *automatischer Installation* (standardmäßig aus) wendet der Git-Beobachter unter Linux einen Commit an, der dem installierten voraus ist, einmal pro Commit, außer er wurde abgelehnt oder die Regel für signierte Commits lehnt ihn ab (`watch_once`); der Versuch wird als `panel.update.automatic` auditiert.
3. **Anwenden** (`panel_apply`): das Ziel neu lesen und abbrechen, wenn es sich bewegt hat; optional Commits ohne von GitHub verifizierte Signatur ablehnen; abbrechen, wenn nicht mindestens 128 MiB frei sind, sowohl im Datenordner als auch in `/opt/xdc-panel`; genau diesen Commit herunterladen (höchstens 80 MB); ihn nach `panel-staging` entpacken und dabei absolute Pfade, `..`, Links und Geräte überspringen; `server/app.py` und `web/index.html` verlangen; jede `XDC-SIG`-Markierung prüfen; einen Snapshot der Panel-Daten anlegen (gelingt das nicht, wird das Update abgebrochen); den Code sichern; `server/`, `web/`, `scripts/`, `requirements.txt` und die Lizenz- und Dokumentationsdateien über Umbenennungen nach `.next`/`.old` ersetzen; `pip install` ausführen, wenn sich `requirements.txt` geändert hat; und testen, ob sich `server.app` importieren lässt. Schlägt der Test fehl, wird das Backup wiederhergestellt und die laufende Version bleibt.
4. **Neustart** eine Sekunde später über `systemd-run` (zuerst der Datendienst des Monitor-Bildschirms, dann `xdc-panel`). Ein Rollback auf jede aufbewahrte Kopie ist ein Klick (`POST /panel/rollback`).

Daten, Websites, Domains, Datenbanken und Einstellungen werden von einem Update nie angefasst. Den Installer erneut auszuführen (`scripts/install.sh`) ersetzt den Code ebenfalls vom Server aus (er behält die 3 neuesten Code-Kopien, führt `pip install` aus und prüft, ob sich `server.app` importieren lässt) und stellt von selbst die vorherige Version wieder her, wenn die neue ihre Prüfung nicht besteht; er legt keinen Snapshot der Daten an und prüft den Speicherplatz nicht.

<a name="fernzugriff-und-tunnel"></a>
<img src="../assets/v1/arch-de-07.svg" width="100%" alt="07 — Fernzugriff und Tunnel"/>

| Zugang | Wie er funktioniert |
|---|---|
| **SSH-Tunnel** (Standard) | `ssh -L 8095:127.0.0.1:8095 user@server`. Die Einstellung `panel:access.tunnel_only` ist standardmäßig aktiv (`app.py:301-311`); `XDC_ALLOW_REMOTE=1` schaltet sie zwangsweise ab |
| **Direktzugriff** | Wird unter *Einstellungen → Sicherheit → Panel-Zugriff* mit dem Passwort des Administrators eingeschaltet; die Anmeldung bleibt erforderlich |
| **Cloudflare Access** | Mit `XDC_CF_ACCESS_*` öffnet ein gültiges Cloudflare-Access-Token für einen zugeordneten Benutzer eine Sitzung (`cfaccess.py`) |
| **Cloudflare Tunnel** für Websites | `tunnel.py` installiert `cloudflared` in `/usr/local/bin`, führt es als Unit `xdc-tunnel` mit `tunnel.env` aus und legt den Tunnel über die Cloudflare-API an (mit CNAMEs, `*.domain`, optional Apex und `www`) oder aus einem eingefügten Token. Nginx vertraut `CF-Connecting-IP` nur von 127.0.0.1 und ::1 |
| **Temporärer öffentlicher Link** | Units `xdc-quick-<site>` betreiben einen `trycloudflare.com`-Tunnel für ein Projekt, ohne Konto oder Domain (`tunnel.py:595-668`) |

<a name="kopplung-mit-vigil"></a>
<img src="../assets/v1/arch-de-08.svg" width="100%" alt="08 — Kopplung mit Vigil"/>

<img src="../assets/v1/arch-pairing-de.svg" width="100%" alt="Vigil-Kopplung, Protokoll v1, Keel-Seite in server/vigil.py und die App in Entwicklung: Angebot mit Passwort und 2FA, QR-Code mit der Adresse, einem einmaligen Token und dem öffentlichen Schlüssel von Keel, Beanspruchung mit dem Geräteschlüssel und einer Nonce, Antwort mit einer Anfrage-ID, einer 6-stelligen SAS und einer Ed25519-Signatur, Genehmigung durch den Administrator, signierte Statusabfrage, danach signierte, zeitgebundene, einmalige Anfragen."/>

> **Status.** Die Seite von Keel liegt in `server/vigil.py` (API, mit dem in `app.py` registrierten Router) und `web/vigil.js` (*Einstellungen → Vigil-App*); die App Vigil selbst ist in Entwicklung in `X-Delta-Core/xdc-vigil.server`. Der Vertrag, dem beide folgen, ist [docs/vigil-pairing.md](../vigil-pairing.md) (Protokoll v1, auf Englisch); seine Testvektoren werden in `tests/test_vigil.py` geprüft.

| Schritt | Anfrage | Was passiert |
|---|---|---|
| Angebot | `POST /api/vigil/pair/offer` `{password, otp, role, target}` | Nur ein Administrator mit aktivierter Zwei-Schritt-Verifizierung, der das Passwort und den 2FA-Code erneut eingibt; eine aus Vigil geöffnete Sitzung wird abgelehnt. Keel legt seine Adresse im privaten Netz in `u` (Abschnitt 1.2 des Vertrags) und gibt `vigil://pair?v=1&u=…&t=…&k=…` zurück, als QR-Code für ein Handy (`target: phone`) oder als Text zum Einfügen in die Desktop-App (`target: desktop`, Abschnitt 1.1 des Vertrags): seine Adresse, ein 16-Byte-Token, 120 s gültig (300 s für den Desktop-Code) und einmal verwendbar (als SHA-256 gespeichert), und den Ed25519-Identitätsschlüssel von Keel, verschlüsselt im Tresor aufbewahrt. Die URI bleibt unter 213 Bytes, damit der Code in QR-Version 10 passt; der Servername kommt später, in der genehmigten Antwort. Höchstens 3 offene Angebote. Der QR-Bildschirm verfolgt das Angebot über `GET /api/vigil/pair/offer/{id}` |
| Beanspruchung | `POST /api/vigil/pair/claim` (ohne Sitzung) | Das Handy sendet seinen eigenen öffentlichen Ed25519-Schlüssel, einen Namen, die Plattform und eine 16-Byte-Nonce. Keel verbrennt das Token, berechnet `SHA-256("XDC-VIGIL-PAIR-v1" ‖ t ‖ keel_key ‖ device_key ‖ nonce)` und gibt eine Anfrage-ID, eine 6-stellige SAS aus diesem Transkript und eine Ed25519-Signatur darüber zurück. Das Handy prüft die Signatur gegen den Schlüssel aus dem QR-Code und bricht ab, wenn sie fehlschlägt |
| Bestätigung | `GET /api/vigil/pair/pending`, `POST /api/vigil/pair/pending/{request}` | Der Administrator sieht dieselben 6 Ziffern wie das Handy und genehmigt; nur der Administrator, der das Angebot erstellt hat, kann es genehmigen, und offene Anfragen verfallen nach 5 Minuten |
| Status | signiertes `POST /api/vigil/pair/status` | Das Handy fragt alle 2 s, bis zu 5 Minuten lang: offen, abgelehnt, verfallen oder genehmigt |
| Danach | Header `X-Vigil-Device`, `X-Vigil-Time`, `X-Vigil-Nonce`, `X-Vigil-Signature` | Jede Anfrage ist über Methode, Pfad, Zeit, Nonce und den SHA-256 des Bodys signiert; abgelehnt, wenn die Uhr um mehr als 60 s abweicht, die Nonce in den letzten 10 Minuten schon gesehen wurde, das Gerät widerrufen ist oder die Signatur fehlschlägt. Keine Bearer-Tokens |

Die Geräte-API v1 ist klein: Zusammenfassung und Warnungen (Operator; für jedes Projekt enthält die Zusammenfassung `deployed_at`, seine letzte Veröffentlichung, und `restart_status`, den Status seiner letzten Neustart-Operation), ein einmaliger, 60 s gültiger Anmeldelink zum Dashboard, der sich über `GET /api/vigil/open/{token}` öffnet (Operator), Lesen des Zustands des Zugangstunnels (Operator), Neustart eines veröffentlichten Projekts mit verwalteter Runtime (Administrator), Öffnen des Zugangstunnels für 5 bis 120 Minuten und Schließen (Administrator), Delegieren eines Desktop-Schlüssels von einem gekoppelten Handy (Administrator; höchstens 5 Desktops pro Handy) und das Entkoppeln seiner selbst.

Der Zugangstunnel ist ein eigener, benannter Cloudflare-Tunnel auf einem Hostnamen, den der Administrator in einer verbundenen Cloudflare-Zone wählt (standardmäßig `vigil.<zone>`; `PUT /api/vigil/tunnel/config`). Keel legt beim ersten Öffnen den Tunnel und einen CNAME mit Proxy an und betreibt ihn als Unit `xdc-vigil-tunnel`, die auf den lokalen Port des Panels zeigt. Das Panel akzeptiert diesen Hostnamen auch im Modus „nur Tunnel“, und zwar nur bis das Fenster abläuft (`vigil.tunnel_host_allowed`, in der Sicherheits-Middleware geprüft). Nach dem ersten Öffnen bleibt der Konnektor aktiv und antwortet mit einer 403-Seite, wenn das Fenster geschlossen ist. Die Browser-Sitzung, die ein Dashboard-Link öffnet, hängt außerdem von einem Nachweis des privaten Netzes ab, den die App erneuert und der nach 25 s verfällt (`PRIVATE_LEASE_TTL`); verfällt er oder schließt das Fenster, wird die Sitzung abgelehnt. Die PIN-Länge der mobilen App (4 oder 6 Ziffern oder optional) wird mit `PUT /api/vigil/tunnel/pin-policy` festgelegt.

Geräte werden unter *Einstellungen → Vigil-App* aufgeführt (`GET /api/vigil/devices`) und können widerrufen werden (`DELETE /api/vigil/devices/{id}`); das Widerrufen eines Handys widerruft auch die Desktops, die es delegiert hat, und jede Aktion von Vigil wird im Audit-Protokoll erfasst. Dieselbe Seite zeigt die Zugangsdiagnose (`diagnostics` in dieser Antwort): den veröffentlichten Hostnamen, ob das Zugangsfenster offen und der Konnektor aktiv ist, den letzten authentifizierten Kontakt und den letzten abgelehnten Zugriff. Ein abgelehnter Besuch auf dem Hostnamen des Tunnels wird als `vigil.tunnel.denied` auditiert (Adresse, Land oder Stadt, wenn Cloudflare sie sendet, und Browser; höchstens ein Eintrag pro Adresse alle 5 Minuten) und löst eine Benachrichtigung im Panel aus. Ein Relay und Push-Benachrichtigungen sind für v2 geplant.

**Privates Netz.** Vigil spricht mit Keel nur über das private Netz des Servers (`server/privatenet.py`, *Einstellungen → Privates Netz*, Routen unter `/api/privatenet`): Tailscale (empfohlen), NetBird, ZeroTier, das lokale Netz oder ein anderes VPN mit eigenen Adressbereichen. `u` ist immer die Adresse dieses Servers in diesem Netz: mit Tailscale `https://<host>.<tailnet>.ts.net`, wenn Tailscale Serve aktiv ist, sonst `http://<100.x>:8095`; bei den anderen die private IP oder die Adresse, die der Administrator festgelegt hat. Keel lehnt ein Angebot mit 409 ab, solange das Netz nicht bereit ist, und ebenso jedes `u` außerhalb der privaten Bereiche (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10`, `fc00::/7`). In der Sicherheits-Middleware antwortet jede Geräteroute von Vigil (`/api/vigil/pair/claim`, `/pair/status`, `/v1/*`, `/open/*`) mit 403 und `private_network_required`, sofern die echte Client-Adresse, nach einem lokalen Proxy wie Tailscale Serve, nicht in den Adressbereichen des Netzes liegt, sodass auch signierte Anfragen aus dem öffentlichen Internet abgelehnt werden. Mit Tailscale muss die Quelladresse außerdem ein Knoten des laufenden Tailnets sein (geprüft mit `tailscale status`). Das Panel selbst öffnet sich nur dann über das private Netz, wenn *Einstellungen → Privates Netz* es erlaubt (mit Tailscale standardmäßig nicht; mit Anmeldung und 2FA wie gewohnt). Für Tailscale tut `POST /api/privatenet/tailscale/login`, was `tailscale up` tut (und installiert Tailscale mit dem offiziellen Skript, falls es fehlt), und gibt den Anmeldelink zurück, der mit einem QR-Code angezeigt wird; `POST /api/privatenet/tailscale/key` tritt mit einem Auth-Key bei, der über eine Datei mit 0600 übergeben wird, nie über die Befehlszeile; und `POST /api/privatenet/tailscale/serve` aktiviert HTTPS innerhalb des Tailnets. Der Installer macht dasselbe mit `XDC_TAILSCALE_AUTHKEY`.

Vor der Kopplung liest `GET /api/vigil/app` (Administrator) das neueste Vigil-Release auf GitHub (30 Minuten zwischengespeichert) und liefert die Links zu `vigil-android.apk`, `Vigil-Setup-x64.exe` und `Vigil-macOS.dmg` sowie einen QR-Code für die APK; die Dateien werden direkt von GitHub geladen, nie über das Panel. Die Antwort auf eine genehmigte Kopplung und die Zusammenfassung enthalten `hardware`, den Maschinentyp, den `server/machine.py` aus dem erkennt, was das System ohnehin offenlegt (DMI, Device Tree, `systemd-detect-virt`, `hostnamectl`), und den der Administrator mit `POST /api/vigil/hardware` korrigieren kann.

<br/>

<img src="../assets/v1/footer-de.svg" width="100%" alt="XDC Keel von X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
