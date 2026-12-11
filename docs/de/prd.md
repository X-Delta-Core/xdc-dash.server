<p align="center"><a href="../prd.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/prd.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/prd.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/prd.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/prd.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<img src="../assets/v1/lang-de-on.svg" height="34" alt="Deutsch (current)"/></p>

<img src="../assets/v1/page-prd-de.svg" width="100%" alt="XDC Keel · Produktanforderungen — wofür es da ist, und was es können muss. Problem, Nutzer, Ziele, Anforderungen, Metriken und Roadmap."/>

Produktanforderungen für XDC Keel 0.9.2 (früher XDC Control). Diese Seite sagt, wofür das Produkt da ist und was es weiterhin leisten muss. Die aufgeführten Funktionen sind die, die heute im Code stehen; alles Geplante ist als solches gekennzeichnet. Wie es gebaut ist, steht in der [Architektur](architecture.md); wie es aussieht, im [Design System](design-system.md).

<a name="problem"></a>
<img src="../assets/v1/prd-de-01.svg" width="100%" alt="01 — Problem"/>

Einen eigenen Linux-Server zu betreiben heißt, mit vielen getrennten Werkzeugen und Befehlen zu jonglieren: SSH-Sitzungen, Nginx-Dateien, Zertifikate, Docker, systemd-Units, Firewall-Regeln, Datenbank-Dumps, Backups, Logs. Jede Änderung wird von Hand eingetippt, nichts zeigt die ganze Maschine auf einmal, und ein Fehler (eine Firewall-Regel, ein falsches `rm`, ein gescheiterter Deploy) ist leicht gemacht und schwer rückgängig zu machen.

Die üblichen Alternativen geben jeweils etwas auf. Gehostete Control Panels brauchen einen externen Dienst oder ein Konto. Große Panels übernehmen den Server und ersetzen, was schon da ist. Reines SSH gibt volle Kontrolle, aber keinen Überblick und kein Sicherheitsnetz.

**XDC Keel bringt den ganzen Server auf einen Bildschirm, ist auf dem Server selbst installiert und ändert nie etwas ohne die Bestätigung der Person.**

<a name="nutzer"></a>
<img src="../assets/v1/prd-de-02.svg" width="100%" alt="02 — Nutzer"/>

| Wer | Situation | Was sie brauchen |
|---|---|---|
| **Solo-Entwickler oder Freelancer** | Ein gemieteter VPS für die eigenen Websites und APIs | Aus GitHub veröffentlichen, Domains und HTTPS, Backups, ohne jedes Werkzeug lernen zu müssen |
| **Kleines Team oder Unternehmen** | Ein Server im Büro oder zu Hause, oft hinter einem Router oder CGNAT | Mehrere Konten mit Rollen, 2FA, ein Audit-Protokoll, Zugriff von überall ohne offene Ports |
| **Erfahrener Administrator** | Server, auf denen schon Docker, Nginx oder andere Proxys laufen | Ein Überblick und sichere Abkürzungen, die respektieren, was schon da ist, und eine reine Leseerkennung des Rests |
| **Bereitschaftsverantwortliche** (mit Vigil, in Entwicklung) | Nicht am Computer | Status, Warnungen und ein paar Schnellaktionen auf dem Handy oder dem Desktop |

Rollen im Panel: **Administrator** (alles, einschließlich Konsole und Zugriffseinstellungen), **Operator** (Tagesbetrieb) und **Nur-Lesen** (`server/accounts.py:24`).

<a name="ziele-und-nicht-ziele"></a>
<img src="../assets/v1/prd-de-03.svg" width="100%" alt="03 — Ziele und Nicht-Ziele"/>

| Ziele | Nicht-Ziele |
|---|---|
| Den Zustand des Servers in fünf Sekunden sehen und am selben Ort handeln | Viele Server aus einem Panel verwalten (jeder Server hat sein eigenes Keel; Vigil bringt sie zusammen) |
| Websites und APIs aus GitHub mit Rollback veröffentlichen | Nginx, Docker oder einen vorhandenen Proxy ersetzen |
| Den Server standardmäßig sicher halten: Zugriff nur per Tunnel, Bestätigungen, Audit, verschlüsselte Geheimnisse | Ein gehosteter Dienst oder ein Konto bei X Delta Core |
| Daten sicher halten: verschlüsselte, inkrementelle, getestete Backups | Ein allgemeiner Dateisync oder E-Mail-Server sein |
| Schlank bleiben: ein Prozess, fünf Python-Abhängigkeiten, kein Build-Schritt | Open Source: Der Code ist öffentlich und kostenlos nutzbar, aber nicht zum Ändern oder Weiterverkaufen |
| Sich ohne Risiko selbst aktualisieren und jedes Update rückgängig machen | Windows- oder macOS-Server (nur für die Entwicklung) |

<a name="aktuelle-funktionen"></a>
<img src="../assets/v1/prd-de-04.svg" width="100%" alt="04 — Aktuelle Funktionen"/>

<p>
<img src="../assets/v1/feat-overview-de.svg" width="49%" alt="Übersicht und Überwachung: CPU, Speicher, Disk, Netzwerk und Last in Live-Diagrammen, Warnungen und Besuche der Websites."/>
<img src="../assets/v1/feat-server-de.svg" width="49%" alt="Server: Prozesse, Hardware, Tuning-Profile, Wartung, geplante Aufgaben, SSH-Zugang und Uptime."/>
</p>
<p>
<img src="../assets/v1/feat-sites-de.svg" width="49%" alt="Websites und Apps: statisch, Node.js, PHP, Python, Docker und ASP.NET aus GitHub, mit Rollback."/>
<img src="../assets/v1/feat-apis-de.svg" width="49%" alt="Geschützte APIs: Gateway mit Schlüsseln, Scopes, Ratenlimits und Isolation pro Benutzer."/>
</p>
<p>
<img src="../assets/v1/feat-db-de.svg" width="49%" alt="Datenbanken: PostgreSQL und MariaDB mit Tabellen, SQL-Konsole, Benutzern und geplanten Backups."/>
<img src="../assets/v1/feat-containers-de.svg" width="49%" alt="Container und Dienste: Docker, Compose-Stacks, ein Katalog fertiger Container und systemd-Dienste."/>
</p>
<p>
<img src="../assets/v1/feat-domains-de.svg" width="49%" alt="Domains und SSL: Cloudflare oder Wildcard, Cloudflare Tunnel, Subdomains in einem Schritt und Let's Encrypt."/>
<img src="../assets/v1/feat-network-de.svg" width="49%" alt="Netzwerk und Firewall: UFW und firewalld, offene Ports, Fail2ban und eine empfohlene Konfiguration."/>
</p>
<p>
<img src="../assets/v1/feat-console-de.svg" width="49%" alt="Konsole: ein echtes Terminal und ein Dateibrowser im SFTP-Stil, auditiert, nur für Administratoren."/>
<img src="../assets/v1/feat-backups-de.svg" width="49%" alt="Backups: verschlüsselte, inkrementelle Kopien mit restic in die Cloud, auf eine andere Disk oder einen anderen Server."/>
</p>

| Bereich | Was es heute tut |
|---|---|
| **Übersicht und Überwachung** | Live-CPU, -Speicher, -Disk, -Netzwerk und -Last (Server-Sent Events alle 5 s); Uptime-Monitore; Warnungen per E-Mail, Telegram, Discord, Slack, Microsoft Teams, ntfy, Gotify oder signiertem Webhook; Wartungsfenster; Besuche jeder Website aus den Nginx-Logs, ohne Cookies oder Skripte; Internetqualität |
| **Server** | Prozesse, Hardware und Temperaturen, Tuning-Profile (umkehrbar), Wartung und Aufräumen, geplante Aufgaben, SSH-Zugang mit Schutz vor dem Aussperren, Checkliste „Server bereit“, Statusanzeige auf dem eigenen Monitor des Servers |
| **Websites und Apps** | Statisch, Node.js, PHP, Python, Docker Compose und ASP.NET aus GitHub; Full-Stack-Apps; atomare Releases mit Rollback; Deploy-Verlauf; `.env`-Editor; Metriken, Health Checks, geplante Aufgaben und Sicherheitsaudit pro Projekt; Vorschau-Links; Zustände offline, in Entwicklung und ausgeschaltet |
| **Geschützte APIs** | Gateway mit Schlüsseln, Scopes, Ratenlimits und Isolation pro Benutzer |
| **Datenbanken** | PostgreSQL und MariaDB, auf dem Host oder in Docker: Tabellen, Daten, Struktur, SQL-Konsole, Benutzer, Import und Export, eine Datenbank pro Projekt, Migration MariaDB → PostgreSQL, geplante Dumps |
| **Container und Dienste** | Docker- und Compose-Stacks, ein Katalog fertiger Anwendungen, Verknüpfen einer bestehenden Compose-App mit Git, systemd-Dienste |
| **Domains und SSL** | Haupt- und Subdomains, Let's Encrypt, Cloudflare-Verwaltung (DNS, Cache, Schutz, Zertifikate, Statistiken), Cloudflare Tunnel, temporäre öffentliche Links, privater Zugriff pro Projekt, Domains, die schon von anderen Proxys bedient werden |
| **Netzwerk und Firewall** | UFW und firewalld, offene Ports mit Schutzwert und empfohlenen Aktionen, Fail2ban und gesperrte Adressen, ein TURN-Server für Videoanrufe |
| **Konsole** | Ein echtes Terminal und ein Dateibrowser im SFTP-Stil im Browser; nur für Administratoren, Passwort erforderlich, auditiert, schließt nach 20 Minuten ohne Tastendruck |
| **Backups** | restic und rclone auf eine lokale Disk, einen anderen Server oder in die Cloud; mehrere Aufgaben und Ziele; verschlüsselt, inkrementell; Wiederherstellungsschlüssel; geplanter Wiederherstellungstest (standardmäßig monatlich); belegter und freier Platz auf jedem Ziel |
| **Konten und Panel** | Rollen, TOTP-2FA (optional verpflichtend), Sitzungen, ein privates Netz für den Server (Tailscale und andere), Audit-Export, sechs Oberflächensprachen, Branding, Selbst-Updates mit Rollback (stabile Releases oder jeder Commit, optionale automatische Installation), geführte Tour |

<a name="nicht-funktionale-anforderungen"></a>
<img src="../assets/v1/prd-de-05.svg" width="100%" alt="05 — Nicht-funktionale Anforderungen"/>

| Anforderung | Regel, die das Produkt einhält | Wie sie heute erfüllt wird |
|---|---|---|
| **Sichere Änderungen** | Nichts ändert sich auf dem Server ohne ausdrückliche Bestätigung; destruktive Aktionen verlangen eine Bestätigung mit Fokus auf „Abbrechen“ | Bestätigungen, auditierte Job-Warteschlange, Argumentlisten statt Shells |
| **Erreichbarkeit** | Aus dem Netzwerk nicht erreichbar, bis der Eigentümer es so wählt | Standardmäßig nur per Tunnel; Direktzugriff braucht das Passwort des Administrators |
| **Sicherheit ruhender Daten** | Geheimnisse werden nie im Klartext gespeichert und nie an den Browser zurückgesendet | Fernet mit dem Schlüssel außerhalb der Datenbank; scrypt für Passwörter |
| **Nachvollziehbarkeit** | Jede Operation und Anmeldung wird erfasst und ist exportierbar | Tabelle `audit`, Export als CSV/JSON bis 100 000 Zeilen |
| **Umkehrbarkeit** | Jedes Panel-Update und jeder Deploy lässt sich rückgängig machen | Kopien vor jedem Update, Wiederherstellung bei gescheitertem Starttest, Deploys auf Release-Basis |
| **Respekt vor dem Server** | Ersetzt nie Software, die auf anderem Weg installiert wurde; Daten, Websites und Einstellungen überstehen Updates und Deinstallation, sofern nicht `--purge` verlangt wird | Die Erkennung ist reine Lesesache; Updates ersetzen nur Code und Dokumentation |
| **Ressourcenbedarf** | Ein Prozess, klein und begrenzt | Fünf Python-Abhängigkeiten, `MemoryMax=768M`, `CPUQuota=60%`, leichter Effektmodus auf kleinen Maschinen |
| **Barrierefreiheit** | Bedienbar mit Tastatur, Screenreadern und Systemeinstellungen | Fokusringe, `aria-invalid`, reduzierte Bewegung und Transparenz, auf Kontrast geprüfte Akzente, 44-px-Touch-Ziele |
| **Sprachen** | Jeder Bildschirm in der Sprache der Person | Englisch, Portugiesisch (Portugal und Brasilien), Spanisch, Französisch und Deutsch; der Quelltext ist Portugiesisch, Englisch hat ein vollständiges Wörterbuch, brasilianisches Portugiesisch wird per Regeln aus dem Portugiesischen abgeleitet, und Spanisch, Französisch und Deutsch fallen bei fehlenden Texten auf Englisch zurück; einige neuere Seiten (zum Beispiel *Einstellungen → Vigil-App*) zeigen in den anderen Sprachen noch portugiesischen Text |
| **Integrität** | Das Panel läuft nur mit dem Code seines Autors | `XDC-SIG`, geprüft beim Start und vor jedem Update |
| **Kompatibilität** | Linux mit systemd und Python 3.11+ | Validiert auf Ubuntu Server 24.04; Debian, Fedora, RHEL, Rocky, Alma, Arch und Alpine vorbereitet |

<a name="metriken"></a>
<img src="../assets/v1/prd-de-06.svg" width="100%" alt="06 — Metriken"/>

Das Panel sendet keine Telemetrie, daher gibt es hier keine Nutzungszahlen zu zeigen. Dies sind die Maßstäbe, an denen das Produkt gemessen wird, geprüft in Tests und auf Testservern; die Zielwerte sind Ziele, keine gemessenen Ergebnisse.

| Maßstab | Ziel | Wie es geprüft wird |
|---|---|---|
| Von der Installation zur ersten Anmeldung | Ein Befehl, der Einrichtungsschlüssel wird am Ende ausgegeben | Installer auf einer frischen virtuellen Maschine mit Ubuntu Server 24.04 |
| Gescheitertes Panel-Update | Vorherige Version läuft wieder, ohne manuellen Schritt | Starttest und Wiederherstellung in `panel_apply`; `install.sh` stellt bei gescheitertem Import wieder her |
| Zeit bis zum Überblick | Übersicht zeigt zuerst die Metriken, der Rest füllt sich nach | Die Übersicht lädt Metriken vor langsameren Abfragen |
| Vertrauen in die Wiederherstellung | Ein Backup, das getestet und nicht nur angelegt wird | Geplanter Wiederherstellungstest (standardmäßig monatlich) |
| Automatische Tests | Jeder Pull Request besteht die Testsuite | `python -m unittest discover -s tests` auf GitHub |
| Mindestmaß an Barrierefreiheit | Kein Text unter 11 px, 44-px-Touch-Ziele, sichtbarer Fokus | Punkte 12.1, 12.11 und 12.17 des Oberflächen-Audits in der Roadmap |

<a name="roadmap"></a>
<img src="../assets/v1/prd-de-07.svg" width="100%" alt="07 — Roadmap"/>

<img src="../assets/v1/prd-roadmap-de.svg" width="100%" alt="Roadmap 0.9 aus docs/roadmap-0.9.md: zwölf Bereiche mit der Zahl der Punkte und der P1-Punkte in jedem."/>

Der detaillierte Plan steht in [roadmap-0.9.md](../roadmap-0.9.md) (auf Portugiesisch): zwölf Bereiche, jeder Punkt mit der Größe S, M oder L und den Prioritäten P1 bis P3. Das Thema von 0.9 ist **„den Zustand sehen und handeln, ohne zu suchen“**. 0.9.0 bis 0.9.2 brachten das neue Menü mit Überwachung und Backups, einheitliche Zustände der Websites, mehr Warnkanäle und Wartungsfenster, die Warnung vor dem Ende einer Sitzung, Besuche für jede Website, einen verwalteten TURN-Server, einen stabilen Release-Kanal mit optionaler automatischer Installation, Prüfungen von Speicherplatz und Datensicherung vor einem Panel-Update sowie Vigil-Zugriffsdiagnose ([CHANGELOG](../../CHANGELOG.md), auf Englisch).

Für 1.0 bleibt, in dieser Reihenfolge: eine Datenbank aus dem automatischen Backup wiederherstellen, ein sichtbarer Backup-Verlauf, Warnregeln pro Metrik, Passkeys, eine Befehlspalette mit Aktionen, Verknüpfungen pro Projekt, den stabilen Kanal zum Standard machen (seit 0.9.2 gibt es ihn als Option), das Reparieren dessen, was ein Panel-Update nicht ändert, sowie Dokumentation und Oberfläche mit denselben Zahlen. **1.0 kommt, sobald Installer und Updates auf mehreren Distributionen validiert sind.**

<a name="kopplung-mit-vigil"></a>
<img src="../assets/v1/prd-de-08.svg" width="100%" alt="08 — Kopplung mit Vigil"/>

<img src="../assets/v1/vigil-de.svg" width="100%" alt="Vigil — Desktop- und Mobil-App, in Entwicklung. Die Begleit-App für XDC Keel: Server immer im Blick auf macOS, Windows und Android, später iOS, über einen verschlüsselten Kanal."/>

**Vigil** ist die Begleit-App (in Entwicklung): eine kleine Ansicht aller Server auf dem Desktop und eine Handy-App mit Status, Warnungen und Schnellaktionen. Die Seite von Keel folgt [vigil-pairing.md](../vigil-pairing.md) (auf Englisch) und liegt in `server/vigil.py` und unter *Einstellungen → Vigil-App*; die App selbst ist ein Prototyp, noch in Entwicklung. Anforderungen, die die Kopplung erfüllt:

| # | Anforderung |
|---|---|
| V1 | Ein Server wird nur über einen Code hinzugefügt, den sein eigenes Keel anzeigt: ein QR-Code für ein Handy (120 s) oder, wenn es kein Handy gibt, Text zum Einfügen in die Desktop-App (5 Minuten). Der Administrator muss die Zwei-Schritt-Verifizierung aktiviert haben und gibt das Passwort und den 2FA-Code erneut ein; eine aus Vigil geöffnete Sitzung kann nicht koppeln, und nur der Administrator, der den Code erzeugt hat, kann ihn bestätigen |
| V2 | Jedes Gerät hat seinen eigenen Ed25519-Schlüssel im sicheren Speicher der Plattform; Keel speichert nur öffentliche Schlüssel |
| V3 | Das Handy pinnt den öffentlichen Schlüssel von Keel aus dem QR-Code und bricht ab, wenn die Antwort nicht damit signiert ist |
| V4 | Jede Kopplung endet mit demselben 6-stelligen Code auf beiden Bildschirmen, bestätigt in Keel |
| V5 | Nach der Kopplung ist jede Anfrage signiert, an ein Zeitfenster von 60 s gebunden und nur einmal verwendbar; keine Bearer-Tokens |
| V6 | Geräte erhalten eine Rolle (Operator oder Administrator); Aktionen nur für Administratoren bleiben Administratoren vorbehalten |
| V7 | Jedes Gerät ist unter *Einstellungen → Vigil-App* aufgeführt und kann sofort widerrufen werden; das Widerrufen eines Handys widerruft die Desktops, die es delegiert hat |
| V8 | Fehlschläge werden auditiert und pro Adresse begrenzt |
| V9 | Vor der Kopplung bietet das Panel die App selbst an: einen QR-Code für die Android-APK und die Downloads für Windows und macOS, direkt aus dem neuesten Vigil-Release auf GitHub; das iPhone folgt in einer späteren Phase |
| V10 | Keel teilt Vigil mit, welche Art von Maschine der Server ist, lokal erkannt und vom Administrator korrigierbar |
| V11 | Vigil spricht mit Keel nur über das private Netz des Servers (*Einstellungen → Privates Netz*: Tailscale empfohlen, NetBird, ZeroTier, das lokale Netz oder ein anderes VPN), dem auch die Geräte beitreten: Der Code enthält immer eine private Adresse, und die Geräterouten lehnen Anfragen von außerhalb dieses Netzes ab, auch wenn sie signiert sind |

Wie das Protokoll abläuft, ist in [Architektur → Kopplung mit Vigil](architecture.md#kopplung-mit-vigil) gezeichnet.

<br/>

<img src="../assets/v1/footer-de.svg" width="100%" alt="XDC Keel von X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
