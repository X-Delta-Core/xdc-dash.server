<p align="center"><a href="../../README.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/README.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/README.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/README.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/README.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<img src="../assets/v1/lang-de-on.svg" height="34" alt="Deutsch (current)"/></p>

<div align="center">

<img src="../assets/v1/header-de.svg" width="100%" alt="XDC Keel — Verwaltungspanel für Linux-Server, direkt auf der Maschine installiert. Es ändert nie etwas ohne deine Bestätigung."/>

<br/><br/>

<a href="#installieren"><img src="../assets/v1/btn-install-de.svg" height="46" alt="Installieren"/></a>&nbsp;
<a href="#funktionen-in-aktion"><img src="../assets/v1/btn-features-de.svg" height="46" alt="Funktionen"/></a>&nbsp;
<a href="#sicherheitsmodell"><img src="../assets/v1/btn-security-de.svg" height="46" alt="Sicherheit"/></a>

</div>

> **Status: Version 0.9.1 (Phase 0.x).** Es funktioniert und ist im Einsatz, entwickelt sich aber noch schnell weiter und kann sich zwischen Versionen ändern. Version 1.0 kommt, sobald Installer und Updates auf mehreren Distributionen validiert sind. Was sich in jeder Version geändert hat, steht im [CHANGELOG](../../CHANGELOG.md).
>
> **Neuer Name.** XDC Keel ist der neue Name von XDC Control, und das Repository ist jetzt [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server); die alte Adresse `xdc-dash.server` leitet hierher weiter. Der Dienst (`xdc-panel`), die Ordner (`/opt/xdc-panel`, `/var/lib/xdc-panel`, `/etc/xdc-panel`) und alle Befehle unten behalten ihre Namen. Bestehende Installationen brauchen nichts zu tun: Sie wechseln beim nächsten Update von selbst zur neuen Adresse.

<a name="was-es-ist"></a>
<img src="../assets/v1/sec-01-de.svg" width="100%" alt="01 — Was es ist"/>

**XDC Keel ist ein Verwaltungspanel für einen Linux-Server, installiert auf genau diesem Server.** Es zeigt die Maschine in Echtzeit, veröffentlicht Websites und Anwendungen direkt aus GitHub, verwaltet Domains und HTTPS, Datenbanken, Container und die Firewall, sichert alles und öffnet ein Terminal und einen Dateibrowser in deinem Browser. Es läuft als ein einziger, schlanker Dienst auf der Maschine, die es verwaltet, ist standardmäßig nur über einen SSH-Tunnel erreichbar und ändert nie etwas ohne deine Bestätigung.

Es ist für Leute gedacht, die ihren eigenen Linux-Server betreiben, ob gemieteter VPS oder eine Maschine zu Hause oder im Büro hinter einem Router, und einen einzigen Ort wollen, um ihn zu beobachten, darauf zu veröffentlichen und ihn sicher zu halten, ohne ihn einem externen Dienst zu überlassen.

<a name="funktionen-in-aktion"></a>
<img src="../assets/v1/sec-02-de.svg" width="100%" alt="02 — Funktionen in Aktion"/>

<sub>Aufgenommen auf einer lokalen Entwicklungsinstanz, nur mit Demodaten: Rechnername, Adressen und Konten sind durch Demowerte ersetzt, und der Markenname ist in den Einstellungen auf XDC Keel gesetzt. Diese Instanz läuft unter Windows, daher zeigen Funktionen, die Linux brauchen (Firewall-Engine, Docker, Terminal), ihren leeren Zustand. Die aufgenommene Oberfläche ist auf Englisch.</sub>

<img src="../assets/v1/flow-install-de.svg" width="100%" alt="01 — Installation und Login. Der Installer läuft auf dem Server; der erste Besuch legt mit dem Einrichtungsschlüssel den Administrator an. Installer nachgestellt, Login aufgenommen."/>

<img src="../assets/v1/flows/installer.gif" width="100%" alt="Nachgestellte Installation: Der curl-Befehl startet install.sh, die Sprache wird gewählt, dann erscheinen die Schritte: System vorbereiten, Repository holen, Python-Abhängigkeiten installieren, Konsolenkonto anlegen, sichere Optimierungen anwenden, Dienst starten und Statusanzeige einrichten, am Ende ALL SET — DASHBOARD RUNNING, der Befehl für den SSH-Tunnel, die zu öffnende Adresse und der Einrichtungsschlüssel."/>
<sub>Der Installer läuft auf einem Linux-Server, daher ist dieser Teil eine Nachstellung und keine Bildschirmaufnahme: <code>docs/brand/tools/record_installer.py</code> zeichnet ein Terminal mit den Meldungen, die <code>scripts/install.sh</code> bei einer Erstinstallation ausgibt (auf Englisch, der Standardsprache), und verweigert die Erstellung, wenn das Skript sie nicht mehr ausgibt. Die Ausgabe der Paketmanager zwischen den Schritten ist weggelassen; Benutzer, Adresse und Einrichtungsschlüssel sind Demowerte.</sub>

<img src="../assets/v1/flows/first-login.gif" width="100%" alt="Erste Anmeldung: Der Einrichtungsbildschirm fragt nach einem Benutzernamen, zweimal nach dem Passwort und nach dem Einrichtungsschlüssel, legt dann den Administrator an und öffnet die Übersicht."/>

<img src="../assets/v1/flow-overview-de.svg" width="100%" alt="02 — Übersicht und Überwachung. Live-Diagramme für CPU, Speicher, Disk und Netzwerk, die mit jedem neuen Messwert weiterlaufen."/>

<img src="../assets/v1/flows/overview-monitoring.gif" width="100%" alt="Übersicht: Karten für CPU, Speicher, Disk, Netzwerk, Swap und Websites mit Live-Diagrammen, der Zeitraum auf eine Stunde umgestellt, dann weiter unten die Bereiche Prozessor, Speicher, Netzwerkverkehr, Disk und Server bereit."/>

<img src="../assets/v1/flow-deploy-de.svg" width="100%" alt="03 — Deploy aus GitHub. Repository einfügen, Zugriff prüfen, das Panel den Stack erkennen lassen und den Zugang wählen."/>

<img src="../assets/v1/flows/deploy-github.gif" width="100%" alt="Assistent für ein neues Projekt: Ein öffentliches GitHub-Repository wird eingefügt und geprüft, das Panel erkennt eine statische HTML-Website, das Projekt erhält einen Namen, der Zugang über Server-IP und Port wird gewählt, und die Schritte Ausführung und Überprüfung werden gezeigt. Die Aufnahme endet, bevor das Projekt angelegt wird."/>

<img src="../assets/v1/flow-domains-de.svg" width="100%" alt="04 — Domains und HTTPS. Hauptdomains, Zertifikate, die schon auf dem Server bedienten Domains und die Cloudflare-Token-Anleitung."/>

<img src="../assets/v1/flows/domains-https.gif" width="100%" alt="Domains und SSL: die Reiter Auf diesem Server, Zertifikate und Hauptdomains, der Dialog Hauptdomain verbinden mit Cloudflare oder einem anderen DNS-Anbieter, und die Anleitung, die erklärt, wie man das Cloudflare-Token erstellt."/>

<img src="../assets/v1/flow-firewall-de.svg" width="100%" alt="05 — Firewall und Docker. Schutzwert, offene Angriffsfläche und empfohlene Aktionen; Docker wird aus dem Panel installiert."/>

<img src="../assets/v1/flows/firewall-docker.gif" width="100%" alt="Netzwerk und Firewall: Schutzwert, Firewall-Status, öffentliche Ports und Verbindungen, dann die empfohlenen Aktionen, die offene Angriffsfläche, die aktivsten Quellen und die Sperren; die Seite Container bietet anschließend an, Docker zu installieren."/>

<img src="../assets/v1/flow-console-de.svg" width="100%" alt="06 — Web-Terminal und Dateien. Ein echtes Terminal und ein Dateibrowser im Browser, für Administratoren, im Audit-Protokoll erfasst. Screenshots aus 0.9."/>

<table><tr>
<td width="50%"><img src="../screenshots/10-consola.jpg" width="100%" alt="Frühere Version: die Serverkonsole mit einem offenen Terminal auf einer virtuellen Testmaschine"/></td>
<td width="50%"><img src="../screenshots/11-ficheiros.jpg" width="100%" alt="Frühere Version: der Dateibrowser des Servers mit den Ordnern im Wurzelverzeichnis"/></td>
</tr></table>
<sub>Terminal und Dateibrowser brauchen Linux, daher werden sie als Screenshots gezeigt, die auf einer virtuellen Testmaschine aufgenommen wurden.</sub>

<img src="../assets/v1/flow-backups-de.svg" width="100%" alt="07 — Backups. Backup-Engine, automatische Aufgaben und Ziele: eine lokale Disk, ein anderer Server oder die Cloud."/>

<img src="../assets/v1/flows/backups.gif" width="100%" alt="Backups: Schutzstatus, die Engine aus restic und rclone, automatische Aufgaben, Ziele, Wiederherstellung mit einem vorhandenen Schlüssel, Datenbank-Dumps und der automatische Wiederherstellungstest, dann der Dialog zur Wahl eines lokalen Ziels, eines entfernten Servers oder der Cloud."/>

<a name="alles-was-es-verwaltet"></a>
<img src="../assets/v1/sec-03-de.svg" width="100%" alt="03 — Alles, was es verwaltet"/>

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

Jeder Bereich mit seinen Optionen, Grenzen und Screenshots ist im **[vollständigen Handbuch](guide.md)** beschrieben: einen Server ohne öffentliche IP erreichen, Cloudflare Tunnel und die Token-Berechtigungen, Projektvariablen und Datenbanken, ASP.NET, die Statusanzeige auf dem Monitor des Servers, Backups des Panels und die Einstellungen in `panel.env`.

| Dokument | Was drinsteht |
|---|---|
| **[Handbuch](guide.md)** | Jeder Bereich des Panels, seine Konfiguration und seine Befehle |
| **[Architektur](architecture.md)** | Komponenten, Anfragefluss, Daten, Sicherheit und Signaturen, Panel-Updates, Tunnel und das Kopplungsprotokoll von [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server), mit Diagrammen |
| **[Design System](design-system.md)** | Farbe, Schrift, Form, Komponenten, Icons, Zustände und Bewegung, aus dem Code der Oberfläche |
| **[Produktanforderungen](prd.md)** | Problem, Nutzer, Ziele, Funktionen nach Bereich, nicht-funktionale Anforderungen, Metriken und Roadmap |
| **[Vigil-Kopplungsprotokoll](../vigil-pairing.md)** (auf Englisch) | Der Vertrag zwischen dem Panel und der App [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server): QR-Angebot, Beanspruchung, 6-stellige Bestätigung, signierte Anfragen und die Geräte-API |
| **[Changelog](../../CHANGELOG.md)** (auf Englisch) · **[Mitwirken](CONTRIBUTING.md)** | Jede Version seit 0.1.0 · wie man eine Verbesserung vorschlägt |
| **[Sicherheitsrichtlinie](SECURITY.md)** | Wie du eine Schwachstelle vertraulich meldest, was danach passiert und was in den Geltungsbereich fällt |

<a name="voraussetzungen"></a>
<img src="../assets/v1/sec-04-de.svg" width="100%" alt="04 — Voraussetzungen"/>

| Voraussetzung | Detail |
|---|---|
| **System** | Ein Linux-Server mit **systemd** |
| **Python** | **3.11 oder neuer** |
| **Zugang** | Ein Benutzer mit `sudo` und SSH von deinem Computer zum Server |
| **Validiert auf** | **Ubuntu Server 24.04**, in einer virtuellen Maschine und in den automatischen Tests auf GitHub |
| **Vorbereitet, noch nicht validiert** | Debian, Fedora, RHEL, Rocky, Alma, Arch und Alpine. Wenn du eines davon ausprobierst, sag uns bitte, wie es lief |
| **Konten** | Keine. Das Repository ist öffentlich; ein Lese-Token ist nur für einen privaten Mirror oder Fork nötig ([Handbuch](guide.md#lese-token-nur-private-repositories)) |

<a name="installieren"></a>
<img src="../assets/v1/sec-05-de.svg" width="100%" alt="05 — Installieren"/>

Auf dem Server ausführen:

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash
```

Der Installer installiert die Abhängigkeiten, legt die Python-Umgebung an, registriert den Dienst `xdc-panel`, legt das **Linux-Konto der Konsole** an (`xdcadmin`, mit sudo, ohne Passwort und ohne SSH-Login), wendet sichere Systemoptimierungen an und prüft, ob das Panel antwortet. Außerdem bietet er an, den Server mit Tailscale zu verbinden, seinem privaten Netz: Er fragt nach einem Auth-Key oder liest `XDC_TAILSCALE_AUTHKEY`, und `XDC_TAILSCALE=0` überspringt das. Der Server kann auch später über das Panel beitreten, indem du dich im Browser bei Tailscale anmeldest. Schlägt ein Update fehl, **stellt er die vorherige Version von selbst wieder her**. Am Ende gibt er **ALL SET — DASHBOARD RUNNING** aus (auf Portugiesisch «TUDO PRONTO — DASHBOARD ATIVO»), mit der installierten Version, dem bereits ausgefüllten Port-Forwarding-Befehl (Benutzer und Server-IP), der zu öffnenden Adresse und dem **Einrichtungsschlüssel**.

Optionen wie das Festlegen eines Commits, das Überspringen der Systemoptimierungen oder die Wahl eines anderen Ports stehen bei den [nützlichen Befehlen](guide.md#nützliche-befehle).

<a name="erste-schritte"></a>
<img src="../assets/v1/sec-06-de.svg" width="100%" alt="06 — Erste Schritte"/>

1. **Öffne den Tunnel.** Auf deinem Computer, in einem Terminal, das du offen lässt:

   ```bash
   ssh -L 8095:127.0.0.1:8095 BENUTZER@SERVER-IP
   ```

2. **Lege den Administrator an.** Öffne **http://127.0.0.1:8095**, füge den Einrichtungsschlüssel ein und wähle Benutzername und Passwort. Danach wird der Schlüssel gelöscht, und der Einrichtungsbildschirm erscheint nie wieder. Um den Schlüssel vor dem Anlegen des Administrators zu sehen: `sudo cat /var/lib/xdc-panel/setup-token`.
3. **Mach die Tour.** Die Kompass-Schaltfläche oben erklärt jede Seite und jeden Dialog; in jedem Dialog erklärt die Schaltfläche **?**, was du gerade siehst.
4. **Arbeite die Checkliste ab.** **Server bereit** zeigt, was noch fehlt, etwa die Zwei-Faktor-Authentifizierung im Panel, ein getesteter Warnkanal und ein gespeicherter Wiederherstellungsschlüssel für die Backups.
5. **Veröffentliche ein erstes Projekt.** **Websites & Apps → Neues Projekt**, füge ein GitHub-Repository ein und folge dem Assistenten (siehe die Aufnahme oben).
6. **Erreiche es von überall.** Ohne öffentliche IP nutze Tailscale, einen temporären öffentlichen Link oder Cloudflare Tunnel ([Handbuch](guide.md#deinen-server-von-überall-erreichen)).

Du willst das Panel lieber ohne Tunnel öffnen? Wähle unter **Einstellungen → Sicherheit → Panel-Zugriff** den *Direktzugriff* (er fragt nach deinem Passwort). Die Anmeldung ist immer erforderlich; HTTPS und die Beschränkung auf deine IP in der Firewall werden empfohlen. Oder richte unter **Einstellungen → Privates Netz** ein privates Netz ein (Tailscale empfohlen): Das Panel öffnet sich dann auch darüber, mit Anmeldung und Zwei-Schritt-Verifizierung.

<a name="sicherheitsmodell"></a>
<img src="../assets/v1/sec-07-de.svg" width="100%" alt="07 — Sicherheitsmodell"/>

**Es lebt auf deinem Server.** XDC Keel läuft als Dienst auf der Maschine, die es verwaltet. Es gibt keinen externen Dienst und kein Konto, das man anlegen müsste: Das Panel, seine Daten (`/var/lib/xdc-panel`, Modus 0700) und seine Einstellungen (`/etc/xdc-panel/panel.env`) bleiben auf dem Server.

**Standardmäßig öffnet es sich nur über einen SSH-Tunnel.** Port 8095 antwortet nicht im Netzwerk, bis du unter **Einstellungen → Sicherheit** den *Direktzugriff* wählst, der nach deinem Passwort fragt. Mit einem unter **Einstellungen → Privates Netz** eingerichteten privaten Netz öffnet sich das Panel auch über dieses Netz, mit Anmeldung und Zwei-Schritt-Verifizierung, sofern du das nicht abschaltest.

**Es ändert nie etwas ohne deine Bestätigung.** Jede Operation läuft über eine auditierte Warteschlange, jede gefährliche Aktion verlangt eine Bestätigung, und Befehle werden immer als Argumentlisten ausgeführt, nie über eine Shell. Das Audit-Protokoll lässt sich (als CSV) exportieren, um es außerhalb des Servers aufzubewahren.

| Schicht | Was sie schützt |
|---|---|
| Anmeldung | HttpOnly-Cookie, CSRF-Schutz, begrenzte Anmeldeversuche, Zwei-Faktor-Authentifizierung und Rollen (Admin, Operator, Nur-Lesen); Sitzungen werden aufgelistet und können beendet werden |
| Konsole | Nur für Administratoren; sie fragt nach deinem Passwort, wird auditiert und schließt sich nach 20 Minuten ohne Tastendruck von selbst |
| Websites und APIs | Jede läuft als isolierter Systembenutzer; Builds laufen nie als root |
| Geheimnisse | Tokens, SMTP-Passwörter und 2FA-Geheimnisse werden ruhend verschlüsselt, mit dem Schlüssel außerhalb der Datenbank; Werte aus `.env` gehen nie zurück an den Browser |
| Firewall | SSH wird abgesichert, bevor die Sperre aktiviert wird, und das Panel lehnt Regeln ab, die dich aussperren würden |
| Updates | Der exakte Commit wird abgelehnt, wenn die Signaturen des Autors fehlen; schlägt nach der Installation etwas fehl, wird die vorherige Version von selbst wiederhergestellt |

Eine Schwachstelle gefunden? Öffne kein öffentliches Issue: Schick dem Autor eine private Nachricht auf GitHub ([@Leonwardo](https://github.com/Leonwardo)) oder folge der [Sicherheitsrichtlinie](SECURITY.md).

<a name="update-und-entfernen"></a>
<img src="../assets/v1/sec-08-de.svg" width="100%" alt="08 — Update und Entfernen"/>

**Aus dem Panel.** Das Panel prüft das öffentliche Repository im Hintergrund, alle 5 Minuten ohne Konto oder alle 30 Sekunden mit einem verknüpften GitHub-Konto. Gibt es neue Commits, zeigt **Panel-Update verfügbar** die Liste der Änderungen. Nimmst du es an, lädt es den exakten Commit herunter und prüft seine Signaturen, sichert die Daten und den Code des Panels, ersetzt nur `server/`, `web/`, `scripts/` und die Lizenz- und Dokumentationsdateien, testet den Start und startet neu. **Daten, Websites, Domains, Datenbanken und Einstellungen werden nie angefasst.** Unter **Einstellungen → Panel-Updates** kannst du den Kanal wählen, von GitHub verifizierte Signaturen verlangen und mit einem Klick zu einer früheren Version zurückkehren. Vor jedem Update wird eine Kopie des Panels angelegt, und die 8 neuesten werden aufbewahrt.

**Vom Server aus.** Den Installationsbefehl erneut auszuführen bewirkt dasselbe und lässt alles intakt.

| Situation | Befehl |
|---|---|
| Installieren oder aktualisieren | `curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh \| sudo bash` |
| Panel entfernen, Daten und Websites behalten | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall` |
| **Alles entfernen** (der Server kehrt in seinen vorherigen Zustand zurück) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall --purge` |

`…/install.sh` ist die vollständige Adresse aus dem ersten Befehl. Bei installiertem Panel kannst du auch die lokale Datei verwenden: `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall --purge`.

`--purge` löscht das Panel, seine Daten, die von ihm veröffentlichten Websites und APIs (Dienste, Nginx-vhosts, `xdc-*`-Container), die Konten `xdc-*` und `xdcadmin` sowie die von ihm geschriebenen Einstellungen für cron, sudo, SSH, Fail2ban und den Kernel. Pakete (Nginx, Docker, PHP, Node…) und die Firewall bleiben; um die Firewall zurückzusetzen: `sudo ufw reset`.

<a name="faq"></a>
<img src="../assets/v1/sec-09-de.svg" width="100%" alt="09 — FAQ"/>

<details>
<summary><b>Braucht mein Server eine öffentliche IP?</b></summary>

Nein. Ein Server hinter einem Router oder CGNAT ist über Tailscale, einen temporären öffentlichen Link (ohne Konto, Domain oder offene Ports) oder Cloudflare Tunnel mit deiner eigenen Domain erreichbar. Das Panel zeigt alle Adressen jedes Projekts und wer sie öffnen kann. Siehe [Deinen Server von überall erreichen](guide.md#deinen-server-von-überall-erreichen).
</details>

<details>
<summary><b>Fasst es die Websites und Container an, die schon auf meinem Server laufen?</b></summary>

Es listet auf, was bereits läuft: Docker-Anwendungen und die Domains, die von Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy oder einem Cloudflare-Tunnel bedient werden. Es kann eine bestehende Docker-Compose-Anwendung mit Git verknüpfen und Domains über das Nginx des Systems oder Nginx Proxy Manager leiten; Apache, Caddy und außerhalb des Panels angelegte Tunnel werden nur gelesen. Panel-Updates fassen nie Daten, Websites, Domains, Datenbanken oder Einstellungen an.
</details>

<details>
<summary><b>Was passiert, wenn ein Update schiefgeht?</b></summary>

Das Update testet nach der Installation den Start; schlägt etwas fehl, wird die vorherige Version von selbst wiederhergestellt. Du kannst auch mit einem Klick unter **Einstellungen → Panel-Updates** zurückkehren oder eine der Kopien des Panels wiederherstellen, die vor jedem Update angelegt werden.
</details>

<details>
<summary><b>Welche Distributionen werden unterstützt?</b></summary>

Validiert ist es auf Ubuntu Server 24.04. Der Installer bereitet auch Debian, Fedora, RHEL, Rocky, Alma, Arch und Alpine vor, die noch nicht validiert sind.
</details>

<details>
<summary><b>Welche Sprachen spricht die Oberfläche?</b></summary>

Englisch (Standard), Portugiesisch aus Portugal und Brasilien, Spanisch, Französisch und Deutsch. Englisch und Portugiesisch decken das ganze Panel ab; in den anderen Sprachen erscheint, was fehlt, auf Englisch. Jede Person wählt auf dem Anmeldebildschirm oder unter **Einstellungen → Allgemein**.
</details>

<details>
<summary><b>Kann ich es unter Windows oder macOS betreiben?</b></summary>

Nur für die Entwicklung. Unter Windows zeigt das Panel echte Daten des Rechners, und Linux-Operationen (Konsole, Firewall, cron…) sind nicht verfügbar. Siehe [Mitwirken](CONTRIBUTING.md#entwicklung).
</details>

<details>
<summary><b>Warum heißt es in den Befehlen noch <code>xdc-panel</code>?</b></summary>

XDC Keel ist der neue Name von XDC Control. Das Repository heißt jetzt `xdc-keel.server` (die alte Adresse leitet weiter), aber Dienst, Ordner und Befehle behalten ihre Namen, damit bestehende Installationen und Skripte weiter funktionieren.
</details>

<details>
<summary><b>Ist es Open Source?</b></summary>

Nein. Der Code ist öffentlich lesbar und kostenlos nutzbar, auch innerhalb eines Unternehmens, unter der XDC Source-Available License 1.0; er darf nicht verändert, weiterverkauft, weiterverbreitet oder als Dienst angeboten werden. Siehe [Lizenz](#lizenz).
</details>

<a name="vigil"></a>
<img src="../assets/v1/sec-10-de.svg" width="100%" alt="10 — Vigil, in Entwicklung"/>

<a href="https://github.com/X-Delta-Core/xdc-vigil.server"><img src="../assets/v1/vigil-de.svg" width="100%" alt="Vigil — Desktop- und Mobil-App, in Entwicklung. Die Begleit-App für XDC Keel: Server immer im Blick auf macOS, Windows und Android, später iOS, über einen verschlüsselten Kanal."/></a>

**[Vigil](https://github.com/X-Delta-Core/xdc-vigil.server) (in Entwicklung)** ist die Begleit-App von XDC Keel: eine kleine Ansicht aller Server auf dem Desktop und eine Handy-App mit Status, Warnungen und Schnellaktionen. Unter *Einstellungen → Vigil-App* bietet das Panel zuerst an, sie zu installieren: Ein QR-Code lädt die Android-App aus dem neuesten Vigil-Release auf GitHub herunter, daneben stehen die Downloads für Windows und macOS; das iPhone folgt in einer späteren Phase. Ein Server wird dann nur hinzugefügt, indem man den QR-Code scannt, den sein eigenes XDC Keel anzeigt, oder, bei einem Computer ohne Handy, indem man einen 5 Minuten gültigen Code einfügt. Beides erfordert einen Administrator mit Zwei-Schritt-Verifizierung, der das Passwort und den 6-stelligen Code eingibt und danach das Gerät genehmigt, und jede Anfrage danach wird vom Gerät signiert. Vigil funktioniert nur über das private Netz des Servers (*Einstellungen → Privates Netz*), dem auch Handy und Computer beitreten: Tailscale (empfohlen), NetBird, ZeroTier, das lokale Netz oder ein anderes VPN. Vigil-Anfragen aus dem öffentlichen Internet werden abgelehnt, auch wenn sie signiert sind. Das Panel teilt Vigil außerdem mit, welche Art von Maschine der Server ist, damit die App sie anzeigen kann. Die Seite des Panels ist fertig; die App ist ein Prototyp, noch in Entwicklung, und ihr Code ist öffentlich unter [X-Delta-Core/xdc-vigil.server](https://github.com/X-Delta-Core/xdc-vigil.server). Schritt für Schritt: [Handbuch → Vigil-App](guide.md#vigil-app); wie die Kopplung funktioniert: [Architektur → Kopplung mit Vigil](architecture.md#kopplung-mit-vigil); das vollständige Protokoll, das Panel und App teilen: [docs/vigil-pairing.md](../vigil-pairing.md) (auf Englisch).

<a name="lizenz"></a>
<img src="../assets/v1/sec-11-de.svg" width="100%" alt="11 — Lizenz"/>

Der Code ist **öffentlich, für alle lesbar und kostenlos nutzbar**, auch innerhalb eines Unternehmens, unter der [XDC Source-Available License 1.0](../../LICENSE). Er ist nicht Open Source: Er **darf nicht verändert, weiterverkauft, weiterverbreitet oder als Dienst angeboten werden**, und die Signaturen des Autors dürfen nicht entfernt werden.

- Jede Code-Datei trägt eine `XDC-SIG`-Signatur, und das Panel prüft sie beim Start; ohne sie **startet es nicht**.
- Du willst eine Verbesserung vorschlagen? Öffne einen Pull Request: Unterschreibe einmal die [CLA](CLA.md) (ein Bot fragt im PR selbst danach), die Tests laufen automatisch, und der PR bleibt offen, bis der Autor ihn prüft und annimmt. Siehe [Mitwirken](CONTRIBUTING.md).
- «X Delta Core», «XDC», «XDC Keel» (früher «XDC Control») und das Logo kennzeichnen dieses Produkt und dürfen nicht für ein anderes verwendet werden.

<br/>

<img src="../assets/v1/footer-de.svg" width="100%" alt="XDC Keel von X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>

<p align="center"><sub>© 2026 X Delta Core · Autor <a href="https://github.com/Leonwardo">@Leonwardo</a> · Grafiken erzeugt von <code>build_docs_assets.py</code> und <code>build_docs_pages.py</code>, Aufnahmen von <code>record_flows.py</code> und <code>record_installer.py</code> in <code>docs/brand/tools/</code></sub></p>
