<p align="center"><a href="../../CONTRIBUTING.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/CONTRIBUTING.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/CONTRIBUTING.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/CONTRIBUTING.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/CONTRIBUTING.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<img src="../assets/v1/lang-de-on.svg" height="34" alt="Deutsch (current)"/></p>

<img src="../assets/v1/page-contributing2-de.svg" width="100%" alt="XDC Keel · Mitwirken — Verbesserungen vorschlagen. Pull Requests, die CLA, automatische Tests und die Prüfung durch den Autor."/>

XDC Keel (früher XDC Control) ist öffentlich lesbar und frei nutzbar, und Verbesserungen sind willkommen. **Nichts wird ohne Zustimmung des Autors übernommen.** Danke, dass du helfen möchtest.

<a name="so-funktioniert-es"></a>
<img src="../assets/v1/contrib-de-01.svg" width="100%" alt="01 — So funktioniert es"/>

<img src="../assets/v1/contrib-step1-de.svg" width="100%" alt="1. Fork und Branch. Forke das Repository auf GitHub und lege einen Branch für deine Änderung an."/>
<img src="../assets/v1/contrib-step2-de.svg" width="100%" alt="2. Pull Request auf main öffnen. Beschreibe, was sich ändert und warum; ein Thema pro Pull Request."/>
<img src="../assets/v1/contrib-step3-de.svg" width="100%" alt="3. CLA einmal unterschreiben. Ein Bot kommentiert den Pull Request; antworte mit dem angezeigten Satz."/>
<img src="../assets/v1/contrib-step4-de.svg" width="100%" alt="4. Tests bestehen lassen. Sie laufen automatisch auf GitHub. Lokal: python -m unittest discover -s tests"/>
<img src="../assets/v1/contrib-step5-de.svg" width="100%" alt="5. Auf die Prüfung warten. Der Autor prüft, kann Änderungen verlangen und nimmt als Einziger an. Niemand pusht direkt auf main."/>

Der Text der CLA steht in [CLA.md](CLA.md). Das Repository ist [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server). Der CLA-Bot ist die GitHub Action Contributor Assistant: Er kommentiert den ersten Pull Request, darauf wird mit „I have read the CLA and I accept its terms.“ geantwortet (ein Kommentar `recheck` startet die Prüfung erneut), und die Signaturen liegen im Branch `cla-signatures`.

<a name="bedingungen"></a>
<img src="../assets/v1/contrib-de-02.svg" width="100%" alt="02 — Bedingungen"/>

<p>
<img src="../assets/v1/contrib-term1-de.svg" width="49%" alt="CLA und Lizenz: Du akzeptierst die CLA und Abschnitt 4 der Lizenz; die Urheberschaft bleibt bei dir."/>
<img src="../assets/v1/contrib-term2-de.svg" width="49%" alt="XDC-SIG-Zeilen: Nie entfernen oder ändern. Neue Dateien erhalten sie mit python scripts/sign.py."/>
</p>
<p>
<img src="../assets/v1/contrib-term3-de.svg" width="49%" alt="Sicherheitslücken: Keine öffentlichen Issues für Schwachstellen: schreib dem Autor eine private Nachricht."/>
<img src="../assets/v1/contrib-term4-de.svg" width="49%" alt="Keine neuen Abhängigkeiten: Nicht ohne vorherige Absprache: das Panel ist absichtlich schlank."/>
</p>
<p>
<img src="../assets/v1/contrib-term5-de.svg" width="49%" alt="Sprachen: Füge in web/i18n.js eine Spalte hinzu; was fehlt, erscheint auf Portugiesisch."/>
<img src="../assets/v1/contrib-term6-de.svg" width="49%" alt="Dokumentation: Englisch im Stammverzeichnis ist die Referenz; Übersetzungen liegen in docs/<sprache>/."/>
</p>

| Regel | Im Detail |
|---|---|
| **CLA und Lizenz** | Du bestätigst, dass der Code von dir stammt, und akzeptierst die [CLA](CLA.md) und **Abschnitt 4 der [Lizenz](../../LICENSE)**: X Delta Core darf deinen Beitrag als Teil von XDC Keel nutzen, ändern und neu lizenzieren. Die Urheberschaft bleibt bei dir. |
| **XDC-SIG** | Jede Code-Datei in `server/`, `web/` und `scripts/` trägt in den ersten Zeilen eine `XDC-SIG`-Zeile, und das Panel prüft sie beim Start. `python scripts/sign.py` fügt sie neuen Dateien hinzu; `--check` prüft nur. |
| **Sicherheit** | Schwachstellen gehen per privater Nachricht auf GitHub an den Autor ([@Leonwardo](https://github.com/Leonwardo)), nie in ein öffentliches Issue. |
| **Abhängigkeiten** | Das Panel hängt von fünf Paketen ab (`fastapi`, `uvicorn`, `psutil`, `httpx`, `cryptography`). Ein neues braucht vorher eine Absprache. |
| **Sprachen** | Der Quelltext des Panels ist Portugiesisch. `web/i18n.js` enthält die Übersetzungstabelle (je eine Spalte für Portugiesisch, Englisch, Spanisch, Französisch und Deutsch); `web/lang-en.js` ist das vollständige englische Wörterbuch, und brasilianisches Portugiesisch wird per Regeln (`web/i18n-br.js`) plus die Sätze in `web/lang-br.js` abgeleitet. Spanisch, Französisch und Deutsch fallen bei fehlenden Texten ihrer Spalte auf Englisch zurück, und alles fällt auf Portugiesisch zurück, wenn es keine Übersetzung gibt. |
| **Dokumentation** | Die Dateien im Stammverzeichnis sind auf Englisch; Übersetzungen liegen in `docs/pt-PT/`, `docs/pt-BR/`, `docs/es/`, `docs/fr/` und `docs/de/`. |

<a name="entwicklung"></a>
<img src="../assets/v1/contrib-de-03.svg" width="100%" alt="03 — Entwicklung"/>

```bash
git clone https://github.com/X-Delta-Core/xdc-keel.server.git && cd xdc-keel.server
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn server.app:app --port 8095
python -m unittest discover -s tests
```

Python 3.11 oder neuer ist erforderlich (GitHub führt die Tests mit 3.12 aus). Unter Windows zeigt das Panel echte Daten des Rechners; Linux-Funktionen (Konsole, Firewall, Cron…) sind nicht verfügbar. Wie die Teile zusammenspielen, steht in der [Architektur](architecture.md); das Aussehen der Oberfläche im [Design System](design-system.md).

| Ordner | Inhalt |
|---|---|
| `server/` | Die FastAPI-Anwendung, ein Modul pro Bereich |
| `web/` | HTML, CSS und JavaScript ohne Build-Schritt; `xdc.css`, `glass.css` und `apple.css` sind das Design, `i18n.js` die Sprachen |
| `scripts/` | Installer, systemd-Unit, Nginx-Beispiel, das Skript für den Monitor-Bildschirm (`xdc-screen`), Test-VM und `sign.py` |
| `tests/` | `unittest`-Suite, läuft bei jedem Pull Request und bei jedem Push auf `main`, zusammen mit `python scripts/sign.py --check` und einer Syntaxprüfung von Installer und Monitor-Bildschirm |
| `docs/` | Übersetzungen, Handbuch, Architektur, Design System, Produktanforderungen, Roadmap, den Kopplungsvertrag von Vigil, Bilder und Aufnahmen sowie die Generatoren in `docs/brand/tools/` |
| `.github/` | `CODEOWNERS` und die automatischen Test- und CLA-Workflows |

<a name="bilder"></a>
<img src="../assets/v1/contrib-de-04.svg" width="100%" alt="04 — Bilder der Dokumentation"/>

Die Bilder der Dokumentation werden generiert, nicht von Hand gezeichnet. Die Werkzeuge brauchen `playwright` und `imageio-ffmpeg` (nicht in `requirements.txt`) sowie Microsoft Edge oder Chrome.

| Werkzeug | Was es tut |
|---|---|
| `python docs/brand/tools/build_docs_assets.py` | README-Karten: Kopf, Schaltflächen, Abschnittstitel, Funktionen, Bildunterschriften, Vigil und Fußzeile, auf Englisch und Portugiesisch |
| `python docs/brand/tools/build_docs_pages.py` | Sprachschaltflächen, Zeitleiste und Versionskarten des CHANGELOG, CONTRIBUTING in sechs Sprachen, Design System, Architekturdiagramme und die Roadmap der Produktanforderungen |
| `python docs/brand/tools/record_flows.py [flow …]` | Startet das Panel lokal mit einem temporären Datenordner und einem Testkonto, nimmt jeden Ablauf mit Playwright auf und wandelt ihn in ein GIF um. Rechnername, Benutzer, Adressen und E-Mails werden durch Demowerte ersetzt |
| `python docs/brand/tools/record_installer.py` | Spielt eine Erstinstallation in einem gezeichneten Terminal mit den Meldungen von `scripts/install.sh` nach; bricht mit einem Fehler ab, wenn das Skript eine davon nicht mehr ausgibt |

Jedes SVG wird vor dem Schreiben als XML geprüft, und alles landet in `docs/assets/v1/`. Ändert sich das Aussehen, erhöhe `VERSION` in den Generatoren (`v1` → `v2`) und passe die Pfade in den `.md`-Dateien an, damit weder ein Browser noch der Bild-Cache von GitHub die alte Version zeigt.

Der Autor ist nicht verpflichtet, Beiträge anzunehmen.

<br/>

<img src="../assets/v1/footer-de.svg" width="100%" alt="XDC Keel von X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
