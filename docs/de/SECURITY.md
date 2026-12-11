<p align="center"><a href="../../SECURITY.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/SECURITY.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/SECURITY.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/SECURITY.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/SECURITY.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<img src="../assets/v1/lang-de-on.svg" height="34" alt="Deutsch (current)"/></p>

<img src="../assets/v1/page-security-de.svg" width="100%" alt="XDC Keel · Sicherheit — vertraulich melden. Wie du eine Schwachstelle meldest und was danach passiert."/>

# Sicherheitsrichtlinie

XDC Keel läuft auf dem Server, den es verwaltet, mit den Rechten, die es braucht, um diesen Server zu verändern: Dienste, Websites, Firewall, Datenbanken und Backups. Eine Lücke darin kann schwerer wiegen als eine Lücke in den meisten Web-Apps, daher sind Meldungen willkommen und werden ernst genommen.

## Eine Schwachstelle melden

**Öffne für eine Schwachstelle kein öffentliches Issue, keine Diskussion und keinen Pull Request.**

Schick eine E-Mail an **operations@xdeltacore.com** oder eine private Nachricht an den Autor auf GitHub ([@Leonwardo](https://github.com/Leonwardo)), mit:

- was betroffen ist (das Panel in `server/` oder `web/`, der Installer in `scripts/install.sh`, Panel-Updates, die Vigil-Kopplung auf Seite des Panels) und die Version oder der Commit;
- den Schritten zum Nachstellen oder einem Proof of Concept;
- was ein Angreifer gewinnt und was er vorher braucht (Position im Netzwerk, ein angemeldetes Konto und dessen Rolle, Zugang zum Server…);
- ob du genannt werden möchtest, und unter welchem Namen.

Bitte nutze nur Testserver. Greif nicht auf Daten zu, die dir nicht gehören, beeinträchtige keine fremden Server und gib uns eine angemessene Frist, das Problem zu beheben, bevor du öffentlich darüber sprichst.

## Was danach passiert

1. Du erhältst eine Eingangsbestätigung.
2. Die Meldung wird nachgestellt und ihr Schweregrad bewertet.
3. Die Korrektur wird vertraulich vorbereitet. Liegt das Problem im Kopplungsprotokoll, wird es in XDC Keel und in [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server) gemeinsam behoben, weil beide denselben [Vertrag](../vigil-pairing.md) (auf Englisch) umsetzen.
4. Eine neue Version wird veröffentlicht, und der [CHANGELOG](../../CHANGELOG.md) (auf Englisch) nennt, was behoben wurde. Installierte Panels sehen sie unter **Panel-Update verfügbar**. Wenn du möchtest, wirst du genannt.

## Geltungsbereich

Im Geltungsbereich: das Panel und seine Oberfläche (`server/`, `web/`), der Installer und Deinstaller (`scripts/install.sh`), Update und Rollback des Panels, die Statusanzeige (`xdc-screen`), die Vigil-Kopplung und signierte Geräteanfragen, wie sie in `server/vigil.py` umgesetzt sind, das private Netz des Servers in `server/privatenet.py` und alles, was es jemandem erlauben würde:

- sich anzumelden, eine Sitzung zu halten oder zu handeln, ohne die Prüfungen, die das Panel anwendet: das Cookie `xdc_session` (HttpOnly, SameSite=Strict, nur als SHA-256-Hash gespeichert), der Header `x-csrf-token` und die Origin-Prüfung bei jeder Änderung, das Limit von 10 Versuchen pro Adresse in 15 Minuten, Rollen (Admin, Operator, Nur-Lesen) und Zwei-Faktor-Authentifizierung (TOTP, mit einmaligen Wiederherstellungscodes, die nur als Hashes gespeichert sind);
- das Panel aus dem Netzwerk zu erreichen, während es auf „nur SSH-Tunnel“ eingestellt ist, oder über das private Netz, nachdem dieses abgeschaltet wurde;
- eine Geräteroute von Vigil von außerhalb des privaten Netzes des Servers zu erreichen oder das Panel dazu zu bringen, eine öffentliche Adresse in einen Kopplungscode zu legen;
- einen Befehl über eine Shell auszuführen oder aus dem isolierten Systembenutzer einer Website oder API auszubrechen;
- Geheimnisse zu lesen, die das Panel ruhend verschlüsselt aufbewahrt (Tokens, SMTP-Passwörter, 2FA-Geheimnisse, versiegelt mit einem Schlüssel in `secret.key` außerhalb der Datenbank), oder `.env`-Werte, die nie an den Browser zurückgehen;
- das Panel dazu zu bringen, anderen Code als den exakt bestätigten Commit zu installieren, oder die Prüfungen zu umgehen, die vor dem Ersetzen durch ein Update stattfinden;
- ein Vigil-Gerät hinzuzufügen, sich als eines auszugeben oder es gekoppelt zu halten, ohne das Passwort des Administrators, 2FA und den passenden 6-stelligen Code, wie in der [Architektur](architecture.md#kopplung-mit-vigil) beschrieben.

**Vigil und das private Netz.** Die Routen von Vigil sind nie dem öffentlichen Internet ausgesetzt. Die App spricht mit dem Panel nur über das private Netz des Servers (Tailscale empfohlen, NetBird, ZeroTier, das lokale Netz oder ein anderes VPN), die Adresse in einem Kopplungscode ist immer eine private, und die Geräterouten antworten mit 403 auf jede Adresse außerhalb der Adressbereiche dieses Netzes, selbst mit gültiger Signatur. Ein gestohlener Geräteschlüssel reicht daher allein nicht aus: Ein Angreifer muss außerdem im privaten Netz sein.

Nicht im Geltungsbereich: Probleme, die bereits root auf dem Server voraussetzen, Angriffe auf GitHub, Cloudflare oder andere Dienste, mit denen das Panel spricht, und Meldungen automatischer Scanner ohne funktionierendes Beispiel.

Zu den `XDC-SIG`-Zeilen: Sie sind ein Urheberschaftsvermerk, dessen Entfernung die Lizenz verbietet, und werden beim Start von `server/provenance.py` geprüft. Sie sind ein SHA-256 aus Autor und Dateipfad, keine kryptografische Signatur, und sagen daher für sich allein nichts darüber aus, ob Code sicher ist. Ein Panel-Update vertraut dem exakten Commit, den du auf GitHub bestätigt hast, und, wenn du es unter **Einstellungen → Panel-Updates** einschaltest, einer von GitHub verifizierten Commit-Signatur.

Probleme in Vigil selbst gehen an dieselbe Adresse; seine eigene Richtlinie steht in der `SECURITY.md` des [Vigil-Repositorys](https://github.com/X-Delta-Core/xdc-vigil.server).

## Unterstützte Versionen

XDC Keel ist in der Phase 0.x (heute 0.9.2). Sicherheitskorrekturen gehen in die neueste Version auf dem Branch `main`, auf die jedes installierte Panel über **Einstellungen → Panel-Updates** oder durch erneutes Ausführen des Installationsbefehls aktualisieren kann. Ältere Versionen erhalten keine separaten Korrekturen.

<br/>

<img src="../assets/v1/footer-de.svg" width="100%" alt="XDC Keel von X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
