<p align="center"><a href="../guide.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/GUIA.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/guide.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/guide.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/guide.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<img src="../assets/v1/lang-de-on.svg" height="34" alt="Deutsch (current)"/></p>

<img src="../assets/v1/page-guide-de.svg" width="100%" alt="XDC Keel · Handbuch — das vollständige Handbuch: jeder Bereich des Panels, seine Konfiguration und seine Befehle."/>

Das [README](README.md) ist die kurze Einführung: was XDC Keel ist, die Aufnahmen, Voraussetzungen, Installation, erste Schritte und das Sicherheitsmodell. Dieses Handbuch ist die Referenz für jeden Bereich des Panels. Befehle, Dienst und Ordner behalten ihre aktuellen Namen (`xdc-panel`, `/opt/xdc-panel`, `/etc/xdc-panel`).

## Lese-Token (nur private Repositories)

Wenn du einen privaten Mirror oder Fork nutzt, erstelle ein Token nur mit Leserechten:

1. GitHub → Settings → Developer settings → **Fine-grained tokens** → *Generate new token*.
2. **Resource owner:** das Konto oder die Organisation, der das Repository gehört. **Repository access:** *Only select repositories* → dein Repository.
3. **Permissions:** `Contents: Read-only`. Wähle ein beliebiges Ablaufdatum.

Gib es dem Installer mit `XDC_GITHUB_TOKEN=github_pat_…` mit (siehe [Nützliche Befehle](#nützliche-befehle)) oder verbinde es später unter **Einstellungen → GitHub**. Das Token wird **verschlüsselt** auf dem Server gespeichert, für private Repositories und Panel-Updates verwendet und erscheint nie in der Oberfläche. Widerrufe es auf GitHub, falls du es einmal irgendwo einfügst, wo es nicht hingehört.

## Nützliche Befehle

| Situation | Befehl |
|---|---|
| **Installieren oder aktualisieren** (Daten, Websites und Einstellungen bleiben intakt) | `curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh \| sudo bash` |
| Einen Commit festlegen | `curl -fsSL …/install.sh \| sudo env XDC_COMMIT=<sha> bash` |
| Systemoptimierungen überspringen | `curl -fsSL …/install.sh \| sudo env XDC_TUNE=0 bash` |
| Ein anderer Port | `curl -fsSL …/install.sh \| sudo env XDC_PORT=9000 bash` (nur bei der Erstinstallation; danach `/etc/xdc-panel/panel.env` bearbeiten) |
| Den Server bei der Installation mit Tailscale verbinden | `curl -fsSL …/install.sh \| sudo env XDC_TAILSCALE_AUTHKEY=tskey-auth-… bash` |
| Ohne Tailscale installieren | `curl -fsSL …/install.sh \| sudo env XDC_TAILSCALE=0 bash` |
| Den Einrichtungsschlüssel anzeigen (vor dem Anlegen des Administrators) | `sudo cat /var/lib/xdc-panel/setup-token` |
| Status des Panels | `systemctl status xdc-panel` · Logs: `journalctl -u xdc-panel -n 100` |
| Panel entfernen (Daten und Websites bleiben) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall` |
| **Alles entfernen** (der Server kehrt in seinen vorherigen Zustand zurück, ohne das Panel) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall --purge` |

`…/install.sh` ist die vollständige Adresse aus dem ersten Befehl. Bei bereits installiertem Panel kannst du auch die lokale Datei verwenden: `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall --purge`.

`--purge` löscht das Panel, seine Daten, die von ihm veröffentlichten Websites und APIs (Dienste, Nginx-vhosts, `xdc-*`-Container), die Konten `xdc-*` und `xdcadmin` sowie die von ihm geschriebenen Einstellungen für cron, sudo, SSH, Fail2ban und den Kernel. Pakete (Nginx, Docker, PHP, Node…) und die Firewall bleiben; um die Firewall zurückzusetzen: `sudo ufw reset`.

## Deinen Server von überall erreichen

Ein Server zu Hause oder im Büro hat meist **keine öffentliche IP** (er steht hinter einem Router oder CGNAT), oder du erreichst ihn nur über Tailscale. Ein Link wie `http://192.168.1.20:8100` funktioniert dann nur in diesem Netzwerk. XDC Keel zeigt alle Adressen jedes Projekts und wer sie öffnen kann, und bietet dir drei Wege nach draußen:

| Weg | Was du brauchst | Adresse | Gut für |
|---|---|---|---|
| **Tailscale** | Tailscale auf dem Server und auf deinem Gerät | `http://100.x.y.z:8100` | Privater Zugriff für dich und dein Team |
| **Temporärer öffentlicher Link** | Nichts: kein Konto, keine Domain, keine offenen Ports | `https://random-words.trycloudflare.com` | Ein Projekt sofort zeigen; die Adresse ändert sich nach einem Neustart |
| **Cloudflare Tunnel** | Eine Domain bei Cloudflare | `https://shop.yourdomain.com` | Produktion: feste Adressen, HTTPS, jede neue Subdomain sofort online |

![Wie man auf ein Projekt zugreift](../screenshots/13-how-to-access.jpg)

### Cloudflare Tunnel in vier Schritten

1. Erstelle in Cloudflare ein API-Token für deine Zone mit **Zone · DNS · Edit**, **Zone · Zone · Read** und **Account · Cloudflare Tunnel · Edit**.
2. Im Panel: **Domains und SSL → Hauptdomain verbinden → Cloudflare** und das Token einfügen (verschlüsselt auf dem Server gespeichert). Schon verbunden? Nutze **Token aktualisieren**.
3. Drücke auf der Karte der Domain **Tunnel einschalten**. Das Panel installiert `cloudflared`, legt den Tunnel an, fügt einen proxierten CNAME `*.yourdomain.com` hinzu und schreibt die Nginx-Hosts neu. Bestehende Subdomains funktionieren dann.
4. Um auch die **Hauptdomain und `www`** auszuliefern, veröffentliche diese Website zuerst hier und drücke dann **Hauptdomain einbeziehen**. Das Panel listet die Einträge auf, die es ersetzen wird, bevor es etwas tut.

E-Mail-Einträge (MX, SPF) werden nie angefasst. Das Ausschalten des Tunnels stellt die ersetzten Einträge wieder her. HTTPS übernimmt Cloudflare, daher wird auf dem Server kein Zertifikat ausgestellt. Du legst den Tunnel lieber selbst in Cloudflare Zero Trust an? Nutze **Tunnel-Token einfügen** und lass `*.yourdomain.com` auf `http://localhost:80` zeigen.

> Eine private Adresse (`192.168.x.x`, `10.x.x.x` oder eine Tailscale-Adresse `100.64.0.0/10`) lässt sich nie im öffentlichen DNS verwenden: Cloudflare lehnt sie hinter dem Proxy ab, und ohne den Proxy kann niemand außerhalb deines Netzwerks sie öffnen.

![Domains und Cloudflare Tunnel](../screenshots/14-domains-tunnel.jpg)

### Cloudflare aus dem Panel verwalten

Auf der Karte der Domain öffnet **Auf Cloudflare verwalten**:

| Reiter | Was du dort tust |
|---|---|
| **Übersicht** | Ein Schutzwert, jede Schwachstelle mit einer Schaltfläche **Beheben** und Profile mit einem Klick (empfohlen, Alltag, unter Angriff, Entwicklung) |
| **Sicherheit** | HTTPS-, TLS- und Leistungseinstellungen, jede erklärt und markiert, wenn sie vom empfohlenen Wert abweicht |
| **Schutz** | Firewall-Regeln (Sondierungen blockieren, einen Bereich schützen, nur einige Länder zulassen), ein Ratenlimit, Sperren nach IP und Land und die neuesten Sicherheitsereignisse mit einer Schaltfläche **Sperren** |
| **Cache** | Leeren, automatisches Leeren nach jedem Deploy und Cache-Regeln |
| **DNS** | Einträge anlegen, bearbeiten und löschen |
| **Zertifikate** | Edge-Zertifikate, DNSSEC und HSTS |
| **Statistiken** | 24 Stunden, 7 oder 30 Tage: Anfragen, Besucher, Traffic, Bedrohungen, Länder und Antwortcodes |
| **Domain** | Zonenstatus, Nameserver, Zustand des Tunnels, Ablauf der Registrierung und ein Scan auf schädliche Inhalte |
| **E-Mail-Anmeldung** | Cloudflare Access auf privaten Adressen |
| **Token** | Was das gespeicherte Token kann und was fehlt |

**Domains und SSL → Token erstellen** öffnet Cloudflare mit dem Namen und den meisten Berechtigungen bereits ausgewählt und listet auf, was du von Hand hinzufügen musst. Kontoberechtigungen kommen in eine eigene Richtlinie (**Add new policy → Account**).

| Bereich | Berechtigung | Wofür | Nötig |
|---|---|---|---|
| Zone | Zone · Read | Die Domain finden | Ja |
| Zone | DNS · Edit | Subdomains, Einträge, DNSSEC | Ja |
| Account | Cloudflare Tunnel · Edit | Ohne öffentliche IP online gehen | Ja |
| Zone | Zone Settings · Edit | HTTPS, TLS, Leistung, HSTS | Optional |
| Zone | Cache Purge · Purge | Den Cache nach einem Deploy leeren | Optional |
| Zone | Cache Rules · Edit | Cache-Regeln | Optional |
| Zone | Firewall Services · Edit | IPs und Länder sperren | Optional |
| Zone | Zone WAF · Edit | Firewall-Regeln und Ratenlimit | Optional |
| Zone | Analytics · Read | Statistiken und Sicherheitsereignisse | Optional |
| Zone | SSL and Certificates · Edit | Zertifikate | Optional |
| Account | Access: Apps and Policies · Edit | E-Mail-Anmeldung für private Bereiche | Optional |
| Account | Registrar: Domains · Read | Ablauf der Domain | Optional |
| Account | URL Scanner · Edit | Eine Adresse scannen | Optional |

Gib dem Token nichts weiter: Vermeide Registrar **Admin** und Zone **Edit**, mit denen sich deine Domain übertragen oder löschen lässt. Beschränke es auf dein Konto und deine Zone, gib ihm ein Ablaufdatum (das Panel warnt 15 Tage vorher) und füge es nur im Panel ein. Es gelten die Grenzen des kostenlosen Cloudflare-Tarifs (zum Beispiel 5 Firewall-Regeln und 1 Ratenlimit).

## Was es kann

| Bereich | Funktionen |
|---|---|
| **Übersicht** | CPU, Speicher, Disk, Netzwerk und Last in flüssig animierten Diagrammen, Warnungen und letzte Aktivität. |
| **Server** | Zusammenfassung, CPU, Speicher, Datenträger, Netzwerk, Prozesse, Temperatur, Hardware und Leistungs-**Optimierung**. Dazu **Wartung**, **Geplante Aufgaben**, **SSH-Zugänge** und **Verfügbarkeit**. Den Server neu starten oder herunterfahren. |
| **Websites und Apps** | Statisch, Node.js, PHP, Python, Docker Compose und **vollständige Anwendungen** (Frontend + ASP.NET, Node oder Python) aus GitHub (oder hochgeladenen Dateien). Zeigt, was schon auf dem Server läuft, und kann eine bestehende Docker-Compose-Anwendung mit Git verknüpfen. Erkennt den Stack (auch Repositories nur mit Dockerfile, Unterordner in Monorepos, SPA-Routing und die Node-Version, die das Projekt verlangt), öffnet auf Wunsch den Port in der Firewall, installiert, was fehlt (Node.js, Nginx, PHP, Docker), Releases mit Rollback, automatische Deploys, Umgebungsvariablen, Logs. Erreichbar über Domain, Subdomain oder IP + Port. |
| **Geschützte APIs** | Gateway mit Schlüsseln, Scopes, Ratenlimits und Isolation pro Benutzer. |
| **Datenbanken** | PostgreSQL und MariaDB (auf dem Host oder in Docker): eine Seite pro Datenbank mit Tabellen, bearbeitbaren Daten, Struktur, Tabellen-Designer, SQL-Konsole, Benutzern und geplanten Backups mit Aufbewahrung, externer Kopie und Wiederherstellung. |
| **Container und Dienste** | Docker, Compose-Stacks, ein **Katalog mit 16 installationsbereiten Containern**, Löschen und Aufräumen; systemd-Dienste, Katalog und Systemupdates. |
| **Domains und SSL** | Hauptdomain (Cloudflare oder Wildcard), **Cloudflare Tunnel** für Server ohne öffentliche IP, temporäre öffentliche Links, Subdomains in einem Schritt, Let's Encrypt und Wildcard. Zeigt und leitet die Domains bereits installierter Proxys (Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy, Cloudflare Tunnel). |
| **Netzwerk und Firewall** | UFW und firewalld, offene Ports, Fail2ban und eine **empfohlene Konfiguration**, die den Server analysiert. |
| **Konsole** | Ein echtes Terminal und ein Dateibrowser im SFTP-Stil. |
| **Einstellungen** | Benutzer und 2FA, Warnungen per E-Mail und Telegram, GitHub, Panel-Updates, Audit-Protokoll, das **private Netz**, die **Vigil-App** (Installation und Kopplung) und die **Sprache der Oberfläche** (Português aus Portugal und Brasilien, English, Español, Français, Deutsch). |

### Oberfläche

Design nach den Richtlinien von Apple (Liquid Glass in der Navigation, gut lesbare Inhalte). Die Seitenleiste klappt auf Icons zusammen, klappt bei Mauszeiger oder Tastaturfokus auf und lässt sich anheften.

### Sprachen

Die Oberfläche gibt es auf **Englisch (Standard), Portugiesisch (Portugal und Brasilien), Spanisch, Französisch und Deutsch**. Der Installer fragt nach der Sprache, und jede Person kann sie auf dem Anmeldebildschirm oder unter **Einstellungen → Allgemein** ändern; die Wahl bleibt im Browser, wo auch die Übersetzung stattfindet. Englisch und Portugiesisch decken das ganze Panel ab; in den anderen Sprachen erscheint, was fehlt, auf Englisch.

### Live-Diagramme

Die Kurven sind geglättet, mit Verlauf, Raster und Achsen. Kommt ein neuer Messwert, **gleitet** die Kurve nach links und die Spitze wächst, wie bei einem Echtzeitmonitor, ohne Neuladen oder Flackern.

### Leistungs- und Sicherheitsoptimierung

Fertige Profile (Ausgewogen, Websites und APIs, Datenbanken, Maximale Sicherheit), Suche, Filter und **mit einem Schieberegler bearbeitbare Werte**. Jede Einstellung zeigt den aktuellen und den empfohlenen Wert, wird ohne Neustart angewendet und lässt sich einzeln zurücksetzen.

![Frühere Version: der Reiter Optimierung des Servers mit dem Optimierungswert, den vier Profilen und den Einstellungen mit Schiebereglern](../screenshots/02-ajustes.jpg)

### Firewall mit empfohlener Konfiguration

Eine Note von A bis D, der Zustand jeder Schicht (Firewall, Richtlinie, SSH, Panel, Fail2ban, Ports und Kernel) und Empfehlungen nach Kategorie. SSH wird immer abgesichert, bevor die Sperre aktiviert wird, und das Panel lehnt Regeln ab, die dich aussperren würden.

![Frühere Version: der Dialog der empfohlenen Firewall-Konfiguration mit seiner Note, dem Zustand jeder Schicht und den empfohlenen Regeln](../screenshots/04-firewall-recomendada.jpg)

### Konsole: Terminal und SFTP

Ein vollständiges Terminal im Browser (Farben, `vim`, `htop`, Verlauf) mit **Kopieren und Einfügen per Rechtsklick**. Es fragt nach deinem Passwort, öffnet als root oder als anderer Benutzer, wird auditiert und schließt sich nach 20 Minuten ohne Tastendruck von selbst. Der Reiter **Dateien** durchsucht jeden Ordner, legt Ordner an, lädt hoch und herunter, benennt um und löscht.

![Frühere Version: die Serverkonsole mit einem offenen Terminal auf einer virtuellen Testmaschine](../screenshots/10-consola.jpg)

![Frühere Version: der Dateibrowser des Servers mit den Ordnern im Wurzelverzeichnis](../screenshots/11-ficheiros.jpg)

### Wartung, geplante Aufgaben, SSH-Zugänge und Verfügbarkeit

| | |
|---|---|
| ![Frühere Version: der Reiter Wartung](../screenshots/05-manutencao.jpg) **Wartung:** Platz pro Ordner und sicheres Aufräumen von Caches, Logs und Docker-Images. | ![Frühere Version: der Reiter Geplante Aufgaben](../screenshots/06-tarefas.jpg) **Geplante Aufgaben:** cron mit Zeitplänen in verständlicher Sprache und einem Protokoll jeder Ausführung. |
| ![Frühere Version: der Reiter SSH-Zugänge](../screenshots/07-acessos.jpg) **SSH-Zugänge:** Benutzer nur mit Schlüssel und Abschalten der Passwortanmeldung mit Schutz vor dem Aussperren. | ![Frühere Version: der Reiter Verfügbarkeit](../screenshots/08-disponibilidade.jpg) **Verfügbarkeit:** Überwachung von Websites und Ports mit Warnungen per E-Mail oder Telegram. |

### Sicherheit des Panel-Zugriffs

Unter **Einstellungen → Sicherheit** wählst du, wie das Panel erreichbar ist: **Nur SSH-Tunnel** (maximale Sicherheit, Port 8095 antwortet nicht im Netzwerk) oder **Direktzugriff**. Ein unter **Einstellungen → Privates Netz** eingerichtetes privates Netz öffnet das Panel ebenfalls über dieses Netz, sofern du das dort nicht abschaltest. Die Anmeldung ist immer erforderlich, Sitzungen werden aufgelistet und können beendet werden, und die Zwei-Faktor-Authentifizierung steht jedem Benutzer zur Verfügung.

![Frühere Version: Einstellungen, Sicherheit und Sitzungen, mit den Optionen Nur SSH-Tunnel und Direktzugriff](../screenshots/09-acesso-painel.jpg)

### Geführte Tour

Die Kompass-Schaltfläche oben öffnet eine **vollständige Tour**: das ganze Panel, jede Seite und Unterseite und jeder Dialog (Assistenten, Formulare, Firewall, Konsole, Operationsprotokoll), mit einer animierten Hervorhebung und einer Erklärung jeder Schaltfläche, jedes Icons und jeder Farbe. In jedem Dialog erklärt eine Schaltfläche **?**, was du gerade siehst.

![Frühere Version: ein Schritt der geführten Tour, der die Live-CPU-Anzeige in der Übersicht hervorhebt](../screenshots/12-tour.jpg)

## Projektkonfiguration, Datenbanken und ASP.NET

**Variablen (.env).** Jedes Projekt hat einen Reiter **Umgebung**: eine Variable hinzufügen, eine `.env` einfügen oder hochladen, ein Geheimnis auf dem Server erzeugen, löschen oder ersetzen. Du kannst sie auch im Erstellungsassistenten ausfüllen, vor dem ersten Deploy. Die Datei bleibt auf dem Server (`shared/.env`, Modus 600, im Besitz des isolierten Benutzers des Projekts), und die Werte werden nie an den Browser zurückgesendet. Builds erhalten nur öffentliche Frontend-Präfixe (`VITE_`, `REACT_APP_`, `NEXT_PUBLIC_`, `NUXT_PUBLIC_`, `PUBLIC_`); alles mit diesen Präfixen ist für Besucher sichtbar. `PORT`, `HOST`, `NODE_ENV` und `ASPNETCORE_URLS` setzt das Panel.

**Datenbank.** Im selben Reiter richtet **Datenbank anlegen** MariaDB oder PostgreSQL mit einem eigenen Konto ein und schreibt `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DATABASE_URL` und `ConnectionStrings__Default`. Nutze ein Präfix (`TIM_`) für eine zweite Datenbank. **.sql importieren** akzeptiert einen Export als `.sql` oder `.sql.gz` oder eine SQL-Datei aus dem Repository.

**ASP.NET.** Ein Repository mit einer `.csproj` wird mit `dotnet publish` veröffentlicht und läuft als Dienst hinter Nginx, allein oder neben einem Frontend (`frontend/` + `backend/`). Die Anwendung lauscht auf `ASPNETCORE_URLS`, liest Geheimnisse aus der Umgebung (`ConnectionStrings__Default`), und die SDK-Version, auf die das Projekt abzielt, wird installiert, wenn sie fehlt.

**Projekte auf demselben Server.** **Mit einem anderen Projekt verknüpfen** schreibt die Adresse eines anderen Projekts in die `.env`: Nutze die öffentliche Adresse für alles, was der Browser ausführt, und die interne `http://127.0.0.1:port` nur für Anfragen, die serverseitig gestellt werden. **Links testen** prüft jede Adresse und Datenbank vom Server aus. **Server → Wartung → ASP.NET prüfen** baut eine Test-App und führt sie aus, um zu zeigen, dass der Server bereit ist.

**Eine laufende Domain hierher umziehen.** 1. Lege das Projekt an und fülle seine `.env` aus. 2. Lege die Datenbank an und importiere die Daten. 3. Veröffentliche und prüfe es. 4. Schalte den Cloudflare Tunnel ein, dann **Domains und SSL → Einträge außerhalb des Tunnels → Auf diesen Server verschieben** für diesen Namen (**Hauptdomain einbeziehen** für die Hauptwebsite). Der vorherige Eintrag wird gespeichert und lässt sich wiederherstellen. Weder eine öffentliche IP noch offene Ports sind nötig: Besucher erreichen den Server nur über Cloudflare.

## Backups

Unter **Einstellungen → Backups** verbindest du ein oder mehrere Ziele, alles aus dem Panel:

- **Cloud:** Bei **Google Drive, Dropbox, OneDrive und Box** meldest du dich auf der offiziellen Seite des Anbieters an und wählst den Ordner. **MEGA, Amazon S3 und kompatible Dienste, Backblaze B2, Nextcloud/WebDAV** und jeder rclone-Dienst sind ebenfalls dabei.
- **Eine andere Disk:** Das Panel listet die Disks des Servers auf, hängt die gewählte ein (auch bei jedem Start) und lässt dich den Ordner wählen. Es formatiert nie Disks.
- **Ein anderer Server:** über **SFTP**.

Wähle, was hineinkommt (Datenbanken, Volumes, Websites, Panel-Daten und Ordner), den Zeitplan und die Aufbewahrung, oder sichere sofort. Nur Änderungen werden gesendet, komprimiert und verschlüsselt (restic). **Exportiere den Backup-Schlüssel und bewahre ihn außerhalb des Servers auf:** Ohne ihn lässt sich nichts wiederherstellen. Das Panel hat keinen Zugriff auf `/home` oder `/root`.

Die Karte jedes Ziels zeigt seinen Platz: die Größe der Kopien dieses Servers, wie viel des Kontos insgesamt belegt ist und wie viel frei ist. Er wird mit `rclone about` und `rclone size` gelesen, eine Stunde lang zwischengespeichert und nach jeder erfolgreichen Kopie neu gemessen, und die Karte warnt, wenn das Konto zu über 90 % voll ist. Eine langsame Cloud lässt eine Kopie nicht scheitern: Die erste Prüfung des Ziels wird wiederholt, und restic wartet bis zu 5 Minuten auf rclone (Google Drive kann so lange brauchen, um einen großen Ordner aufzulisten).

## Privates Netz

Unter **Einstellungen → Privates Netz** (Gruppe *Zugriff und Sicherheit*) verbindest du den Server mit einem privaten Netz zwischen deinen Geräten: Tailscale (empfohlen), NetBird, ZeroTier, das lokale Netz oder ein anderes VPN (WireGuard, Headscale usw.) mit seinen Adressbereichen. Nichts wird zum Internet hin geöffnet.

**Tailscale in vier Schritten.**

1. Gib optional einen Namen für diesen Server im Tailnet ein und drücke dann **Bei Tailscale anmelden**. Das tut, was `tailscale up` in einem Terminal tut: Das Panel installiert Tailscale mit dem offiziellen Skript, falls es fehlt, und zeigt den Anmeldelink `login.tailscale.com/a/…` mit einem QR-Code.
2. Öffne den Link auf einem beliebigen Gerät und melde dich mit deinem Tailscale-Konto an (Google, Microsoft, GitHub oder E-Mail). Die Seite aktualisiert sich von selbst, sobald der Server im Tailnet ist.
3. Für HTTPS aktivierst du **MagicDNS** und **HTTPS Certificates** auf der Seite **DNS** der Tailscale-Verwaltungskonsole und schaltest dann **HTTPS im Tailnet** (Tailscale Serve) ein. **Panel öffnen** zeigt danach `https://<host>.<tailnet>.ts.net`, nur innerhalb des Tailnets erreichbar.
4. Installiere Tailscale auf dem Handy und dem Computer und melde dich im selben Tailnet an.

Ohne Browser nutzt du stattdessen einen Auth-Key: Erstelle ihn in `login.tailscale.com` → **Settings → Keys** und füge ihn unter *Einen Auth-Key verwenden* ein; der Key läuft über eine Datei, die nur das Panel lesen kann, nie über die Befehlszeile. Der Installer bietet dasselbe an (`XDC_TAILSCALE_AUTHKEY`; `XDC_TAILSCALE=0` überspringt das), und ein ohne ihn installierter Server kann später über diese Seite beitreten.

**Was über das private Netz läuft.** Das Panel: Sobald ein Netz eingerichtet ist, öffnet es sich darüber, mit Anmeldung und Zwei-Schritt-Verifizierung; schalte das ab, um nur den SSH-Tunnel zu behalten. Die Vigil-App: Sie funktioniert nur über dieses Netz (siehe [Vigil-App](#vigil-app)).

## Vigil-App

Unter **Einstellungen → Vigil-App** koppelst du diesen Server mit [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server), der Begleit-App für Desktop und Handy (ein Prototyp, in Entwicklung). Nur Administratoren können Geräte koppeln, und nur, wenn die Zwei-Schritt-Verifizierung für ihr Konto aktiviert ist.

1. **Die App installieren.** Die Kopplung beginnt mit der Frage, ob das Handy Vigil schon hat. Wenn nicht, zeigt der Installationsdialog einen QR-Code, der die Android-APK direkt aus dem neuesten Vigil-Release auf GitHub herunterlädt (die Datei läuft nie über das Panel), sowie Download-Schaltflächen für Windows (`Vigil-Setup-x64.exe`) und macOS (`Vigil-macOS.dmg`). Das sind unsignierte Prototypen: Wähle unter Windows *Weitere Informationen → Trotzdem ausführen*; ziehe Vigil unter macOS in die Programme und öffne es beim ersten Mal mit Rechtsklick → *Öffnen*. Das iPhone folgt in einer späteren Phase. Ist noch kein Release veröffentlicht, sagt das Panel das, statt defekte Links zu zeigen.
2. **Ein Handy koppeln.** Gib dein Passwort und den 6-stelligen Code der Zwei-Schritt-Verifizierung ein, wähle den Zugriff des Geräts (Operator oder Administrator, der außerdem temporäre Tunnel öffnen und Computer autorisieren kann) und scanne dann den QR-Code mit Vigil. Du gibst keine Adresse ein: Der Code enthält die Adresse dieses Servers im privaten Netz (siehe unten). Der Code ist einmalig und 120 Sekunden gültig. Danach zeigen beide Bildschirme denselben 6-stelligen Code, und du genehmigst ihn im Panel. Nur der Administrator, der den Code erzeugt hat, kann ihn genehmigen, und eine aus Vigil geöffnete Sitzung kann keine weiteren Geräte koppeln.
3. **Einen Computer ohne Handy koppeln.** Wähle die Option für den Computer: Nach denselben Prüfungen zeigt das Panel den Kopplungscode als Text, den du kopierst und in die Desktop-App von Vigil einfügst, 5 Minuten gültig, gefolgt von derselben 6-stelligen Genehmigung.

**Privates Netz.** Vigil erreicht dieses Panel nur über das [private Netz](#privates-netz) des Servers, und Handy und Computer müssen ebenfalls darin sein. Die Adresse im Code ist die Adresse dieses Servers in diesem Netz (mit Tailscale `https://<host>.<tailnet>.ts.net`, wenn HTTPS aktiv ist, sonst `http://<100.x>:8095`), und die Kopplung wird abgelehnt, bis das Netz bereit ist. Vigil-Anfragen von überall sonst, auch aus dem öffentlichen Internet, werden abgelehnt, selbst wenn sie signiert sind. Die Seite der Vigil-App zeigt den Zustand des Netzes und verlinkt auf den Reiter *Privates Netz*.

Gekoppelte Geräte werden auf derselben Seite aufgeführt und können sofort widerrufen werden; das Widerrufen eines Handys widerruft auch die Computer, die es autorisiert hat. **Maschinentyp** legt das Bild fest, das Vigil für diesen Server zeigt (Mac mini, iMac, Laptop, Mini-PC, Raspberry Pi, NAS, VPS, Cloud und mehr): Das Panel erkennt ihn aus dem, was das System ohnehin preisgibt, nichts verlässt die Maschine, und du kannst ihn korrigieren. Jede Aktion von Vigil steht im Audit-Protokoll. Das vollständige Protokoll steht in [vigil-pairing.md](../vigil-pairing.md) (auf Englisch).

## Domains, Proxys und Firewall

**Domains und SSL → Auf diesem Server** listet die Domains auf, die der Server bereits über Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy oder einen Cloudflare-Tunnel ausliefert, mit dem Ziel, dem Ordner auf dem Server, dem Zertifikat und dem DNS-Zustand. **Eine Domain leiten** verbindet eine Domain mit einem Container, einem Port, einem Ordner oder einer anderen Adresse, über das Nginx des Systems oder Nginx Proxy Manager (mit verbundenem Konto; das Passwort wird verschlüsselt gespeichert). Apache, Caddy und außerhalb des Panels angelegte Tunnel werden nur gelesen.

Unter **Netzwerk und Firewall → Firewall** zeigt „Wer jeden Dienst erreichen kann“ jeden belegten Port und lässt dich ihn für alle, für das lokale Netzwerk oder nur für deine Adresse öffnen oder ihn schließen. SSH und dein eigener Weg ins Panel werden nie gekappt. Von Docker veröffentlichte Ports umgehen die Firewall und werden markiert.

## An deinen Server anpassen

**Server → Hardware** zeigt, was das Panel erkannt hat (Distribution, virtuelle oder physische Maschine, Docker, Proxy, Firewall, Sensoren, Monitor) und was fehlt. Auf Intel-Macs mit T2-Chip (etwa dem Mac mini von 2018) musst du in der macOS-Wiederherstellung den Start von externen Medien erlauben und Secure Boot lockern; WLAN, Bluetooth, Ton und Lüfter brauchen eventuell das Projekt [t2linux](https://t2linux.org). Der Installer verhindert den Ruhezustand auf Computern ohne Akku.

Hat der Server keine öffentliche IPv4 auf einer Netzwerkkarte (hinter einem Router), ermittelt das Panel sie mit einer Anfrage an `https://1.1.1.1/cdn-cgi/trace`, um das DNS zu prüfen. Setze `XDC_NO_PUBLIC_LOOKUP=1` oder `XDC_PUBLIC_IPS`, um das zu vermeiden.

## Statusanzeige auf dem Monitor des Servers

Ist ein Monitor direkt am Server angeschlossen, erscheint bei jedem Start eine grafische Vollbildseite, ohne Anmeldung, im selben Look wie das Panel: **das Logo und der Name, die du im Panel festgelegt hast**, Uhr, CPU, Speicher, Disk und Netzwerk mit Diagrammen, Systemzustand, Disks, Prozesse, Websites und Monitore, Dienste, Warnungen, Backups und wie man das Panel erreicht. Es ist eine statische, schreibgeschützte Seite, die sich alle 2 Sekunden aktualisiert und an jede Auflösung anpasst (1366×768 bis 4K). Sie läuft in einem Chromium im Kioskmodus (mit dem Compositor `cage`), beides vom Installer installiert; hat die Distribution kein Chromium, fällt sie auf die Textkonsole zurück. Die Seite wird nur auf `127.0.0.1:8096` ausgeliefert, nie im Netzwerk. Ohne Desktop belegt sie tty1 (`Alt+F2` öffnet eine Anmeldeaufforderung); mit Desktop nutzt sie tty11 (`Ctrl+Alt+F1` oder `F2` führt zum Desktop zurück). `sudo xdc-screen enable [auto|browser|text|window]`, `disable` oder `status`; `enable window` öffnet stattdessen nach der Anmeldung ein Fenster; `enable text` erzwingt die Textkonsole; ohne sie installieren mit `XDC_SCREEN=0`. `sudo xdc-screen fit` passt sie an den angeschlossenen Monitor an (läuft von selbst, wenn du einen Monitor anschließt oder wechselst). Optionen in `/etc/xdc-panel/panel.env`: `XDC_SCREEN_THEME` (azul, indigo, esmeralda, ambar, rubi, claro), `XDC_KIOSK_SCALE` und `XDC_KIOSK_FLAGS`.

## Panel-Backups

Unter **Einstellungen → Panel-Backups** erstellst du Kopien der Panel-Datenbank (Konten, Einstellungen, Projekte, Domains), des Verschlüsselungsschlüssels und optional der gemeinsamen Dateien der Websites, lädst sie herunter und stellst sie wieder her. Sie lassen sich mit einem Passwort schützen (verschlüsselt). Vor jedem Panel-Update wird automatisch eine Kopie angelegt, und die 8 neuesten werden aufbewahrt.

## Panel-Updates

Das Panel prüft das öffentliche Repository im Hintergrund: alle 5 Minuten ohne Konto, alle 30 Sekunden mit einem verknüpften GitHub-Konto (es nutzt ETag, um das Ratenlimit von GitHub zu schonen). Gibt es neue Commits, erscheint **Panel-Update verfügbar** mit der Liste der Änderungen. Wenn du annimmst:

1. lädt es den exakten Commit herunter und **lehnt ihn ab, wenn die Signaturen des Autors fehlen**, ohne etwas Laufendes anzufassen;
2. kopiert es die Panel-Daten und sichert den Code;
3. ersetzt es nur `server/`, `web/`, `scripts/` und die Lizenz- und Dokumentationsdateien;
4. installiert es neue Abhängigkeiten, testet den Start, startet neu und **stellt, wenn etwas fehlschlägt, das Backup von selbst wieder her**.

**Daten, Websites, Domains, Datenbanken und Einstellungen werden nie angefasst.** Unter *Einstellungen → Panel-Updates* kannst du den Kanal (Branch) wählen, Commits mit von GitHub verifizierter Signatur verlangen, mit einem Klick zu einer früheren Version zurückkehren oder auf dem Server den Installationsbefehl erneut ausführen, was dasselbe bewirkt.

In der Phase 0.x folgt das Panel dem Branch `main`: Jeder angenommene Commit ist eine neue Version (die Nummer steht in der Fußzeile und unter *Einstellungen → Panel-Updates*). Ein Update aus dem Panel ändert weder die systemd-Unit noch `panel.env`; ändert eine Version sie, sagt das [CHANGELOG](../../CHANGELOG.md) (auf Englisch) es, und du musst nur den Installationsbefehl erneut ausführen.

## Konfiguration

Datei `/etc/xdc-panel/panel.env` (danach: `sudo systemctl restart xdc-panel`):

| Variable | Standard | Beschreibung |
|---|---|---|
| `XDC_PORT` | `8095` | Port des Panels. |
| `XDC_BIND` | `0.0.0.0` | Lauschadresse. Der tatsächliche Zugriff wird unter Einstellungen → Sicherheit gesteuert (standardmäßig nur SSH-Tunnel). |
| `XDC_ORIGIN` / `XDC_SECURE_COOKIE` | — / `0` | Zum Veröffentlichen hinter HTTPS (`scripts/nginx-panel.conf.example`). |
| `XDC_DATA` | `/var/lib/xdc-panel` | Daten des Panels (0700). |
| `XDC_SITES`, `XDC_APIS`, `XDC_WWW`, `XDC_STACKS` | `/srv/xdc/…` | Verwaltete Ordner. |
| `XDC_PUBLIC_IPS` | erkannt | Öffentliche IP, falls hinter NAT. |
| `XDC_TRUSTED_PROXY` | — | `cloudflare`, wenn das Panel hinter einem Cloudflare Tunnel auf dieser Maschine steht: nutzt `CF-Connecting-IP` als Adresse des Besuchers (nur für Anfragen, die von dieser Maschine kommen). |
| `XDC_CF_ACCESS_TEAM` / `XDC_CF_ACCESS_AUD` / `XDC_CF_ACCESS_USERS` | — | Anmeldung über **Cloudflare Access**: Das Panel prüft das signierte Token von Cloudflare (Signatur, Aussteller, Anwendung und Ablauf) und öffnet die Sitzung des Panel-Benutzers, der der E-Mail zugeordnet ist (`email=user,*=user`). Aus, solange nicht alle drei gesetzt sind. |
| `XDC_ORIGIN` | — | Kann mehrere Origins durch Kommas getrennt auflisten (zum Beispiel die öffentliche Adresse und `http://127.0.0.1:8095`). |
| `XDC_SCREEN_SERVICES` | Standardliste | Dienste auf der Monitoranzeige, gruppiert: `E-mail=postfix+dovecot,Tunnel=cloudflared`. Fehlgeschlagene Units erscheinen immer. |
| `XDC_SCREEN_DISK_LABELS` / `XDC_SCREEN_MAX_SITES` | — / 30 | Anzeigenamen für Einhängepunkte (`/srv/nas=NAS`) und wie viele Domains die Anzeige prüft. |
| `XDC_SCREEN_BACKUPS` / `XDC_SCREEN_TRAFFIC` | — | JSON-Dateien, die deine eigenen Skripte schreiben: außerhalb des Panels erstellte Backups sowie Besuche, Sicherheitsereignisse, Mail-Warteschlange und Zustand der Disks. Mit `XDC_SCREEN_TRAFFIC` erhält der Monitor eine dritte Seite (Besuche, Sensoren, Speicher). |

## Sicherheit

- Standardmäßig antwortet es nur über einen **SSH-Tunnel**; der Direktzugriff ist optional und verlangt dein Passwort, und auch ein privates Netz (Tailscale und andere) kann es öffnen.
- HttpOnly-Cookie, CSRF, begrenzte Anmeldeversuche, 2FA und Rollen (Admin, Operator, Nur-Lesen). Konsole, Serverdateien und Neustart sind Administratoren vorbehalten.
- Befehle sind immer Argumentlisten (nie eine Shell), und Operationen laufen über eine auditierte Warteschlange. Unter *Einstellungen → Audit-Protokoll* kannst du das vollständige Protokoll (CSV) exportieren, um es außerhalb des Servers aufzubewahren.
- Liste der Änderungen pro Version im [CHANGELOG.md](../../CHANGELOG.md) (auf Englisch).
- Websites und APIs laufen als isolierte Systembenutzer; Builds laufen nie als root.
- Tokens, SMTP-Passwörter und 2FA-Geheimnisse werden ruhend verschlüsselt; der Schlüssel liegt außerhalb der Datenbank.
- Fehler bei Operationen werden mit der tatsächlichen Ursache und dem, was zu tun ist, erklärt.

<br/>

<img src="../assets/v1/footer-de.svg" width="100%" alt="XDC Keel von X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>

<p align="center"><sub><a href="README.md">Zurück zum README</a> · © 2026 X Delta Core</sub></p>
