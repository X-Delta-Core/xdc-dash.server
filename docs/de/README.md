<p align="center"><a href="../../README.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/README.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/README.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/README.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/README.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<img src="../assets/v1/lang-de-on.svg" height="34" alt="Deutsch (current)"/></p>

<img src="../assets/v1/page-translation-en.svg" width="100%" alt="XDC Keel — Verwaltungsoberfläche für Linux-Server, direkt auf dem Server installiert."/>

# XDC Keel

**Verwaltungsoberfläche für Linux-Server, direkt auf der Maschine installiert.** Server in Echtzeit beobachten, Websites und Anwendungen aus GitHub veröffentlichen, Domains und HTTPS, Datenbanken, Container und Firewall verwalten, mit Terminal und Dateien im Browser.

<img src="../assets/v1/flows/overview-monitoring.gif" width="100%" alt="Übersicht von XDC Keel mit Live-Diagrammen (Demodaten)"/>

> **Neuer Name:** XDC Keel ist der neue Name von XDC Control. Das Repository heißt jetzt [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server) (die alte Adresse `xdc-dash.server` leitet hierher weiter). Dienst (`xdc-panel`), Ordner und Befehle behalten ihre Namen; bestehende Installationen wechseln beim nächsten Update von selbst zur neuen Adresse.

> Dies ist eine Kurzanleitung. Die vollständige, maßgebliche Dokumentation ist auf [Englisch](../../README.md).

## Installieren (ein Befehl)

Voraussetzungen: Linux mit systemd, Python 3.11 oder neuer und ein Benutzer mit `sudo`. Getestet unter Ubuntu Server 24.04.

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash
```

## Oberfläche öffnen

Aus Sicherheitsgründen öffnet sich die Oberfläche nur über einen SSH-Tunnel. Auf deinem Computer:

```bash
ssh -L 8095:127.0.0.1:8095 USER@SERVER-IP
```

Dann **http://127.0.0.1:8095** öffnen und den vom Installer angezeigten Einrichtungsschlüssel einfügen.

## Funktionen

- Live-Übersicht: CPU, Speicher, Datenträger, Netzwerk und Warnungen.
- Websites und Anwendungen (statisch, Node.js, PHP, Python, Docker) mit Releases und Rollback.
- Domains, Subdomains, HTTPS sowie PostgreSQL- und MariaDB-Datenbanken.
- Firewall, Fail2ban, verschlüsselte Sicherungen, Benutzer und 2FA.

## Von überall zugreifen

Keine öffentliche IP? Nutze Tailscale, den **temporären öffentlichen Link** jedes Projekts oder **Cloudflare Tunnel** unter *Domains und SSL* (Token mit Zone · DNS · Edit und Account · Cloudflare Tunnel · Edit). E-Mail-Einträge werden nie verändert.

![Zugriffswege auf ein Projekt](../screenshots/13-how-to-access.jpg)

## Aktualisieren und entfernen

Aktualisiere über die Oberfläche oder durch erneutes Ausführen des Installationsbefehls. Oberfläche entfernen, Daten behalten:

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash -s -- --uninstall
```

## .env-Variablen, Datenbanken und ASP.NET

Jedes Projekt hat den Reiter **Umgebung** für die `.env` (sie bleibt nur auf dem Server, Rechte 600; Werte gehen nie zurück an den Browser), das Anlegen einer MariaDB- oder PostgreSQL-Datenbank mit eigenem Konto und den Import von `.sql`/`.sql.gz`. ASP.NET-Projekte werden mit `dotnet publish` veröffentlicht. Details im [englischen README](../guide.md#project-configuration-databases-and-aspnet).

Auf der Domain-Karte bündelt **In Cloudflare verwalten** Token, Sicherheit, Cache, DNS, Sperren, Statistiken und E-Mail-Anmeldung. Die Token-Berechtigungen stehen im [englischen README](../guide.md#managing-cloudflare-from-the-panel).

## Lizenz

Öffentlicher, kostenlos nutzbarer Code unter der [XDC Source-Available License 1.0](../../LICENSE): keine Änderung, kein Weiterverkauf, keine Weitergabe.

© 2026 X Delta Core

<img src="../assets/v1/footer-en.svg" width="100%" alt="XDC Keel by X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
