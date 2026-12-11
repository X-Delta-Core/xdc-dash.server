<p align="center"><a href="../architecture.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/arquitetura.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/architecture.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/architecture.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<img src="../assets/v1/lang-fr-on.svg" height="34" alt="Français (current)"/>&nbsp;<a href="../de/architecture.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-arch-fr.svg" width="100%" alt="XDC Keel · Architecture — comment il est construit. Composants, flux des requêtes, données, sécurité, mises à jour et appairage."/>

Comment XDC Keel est assemblé, tel que le font aujourd'hui le code de `server/` et de `web/`. Les chemins et numéros de ligne renvoient au code pour que chaque affirmation puisse être vérifiée. Pour savoir à quoi sert le produit, voir les [exigences produit](prd.md) ; pour son apparence, le [design system](design-system.md) ; pour le protocole de l'app Vigil, [vigil-pairing.md](../vigil-pairing.md) (en anglais).

<a name="vue-densemble"></a>
<img src="../assets/v1/arch-fr-01.svg" width="100%" alt="01 — Vue d'ensemble"/>

<img src="../assets/v1/arch-overview-fr.svg" width="100%" alt="Vue d'ensemble du système : le navigateur de votre ordinateur atteint le service xdc-panel sur le serveur Linux par un tunnel SSH par défaut, par l'accès direct s'il est activé, ou par Cloudflare Access. À l'intérieur, middleware, routeurs, une file de tâches auditée et system.run pilotent Nginx, Docker, systemd, le pare-feu, les bases de données, les sauvegardes et cloudflared. Les données vivent dans /var/lib/xdc-panel et /etc/xdc-panel ; GitHub fournit le code, les déploiements et les mises à jour ; xdc-screen affiche l'état sur le moniteur du serveur."/>

XDC Keel est **un seul processus Python sur le serveur qu'il gère** : le service systemd `xdc-panel` lance `uvicorn server.app:app` (FastAPI) depuis `/opt/xdc-panel`, avec `--no-proxy-headers` et `--limit-concurrency 128`. Il n'y a ni service extérieur, ni agent sur d'autres machines, ni compte à créer.

| Élément | Où | Ce que c'est |
|---|---|---|
| Service | `/etc/systemd/system/xdc-panel.service` (d'après `scripts/xdc-panel.service`) | Tourne en root, avec `CPUQuota=60%`, `MemoryMax=768M`, `PrivateTmp` et `ProtectHome` |
| Code | `/opt/xdc-panel` | `server/`, `web/`, `scripts/`, un environnement virtuel dans `.venv` et `.xdc-commit` avec le commit installé |
| Données | `/var/lib/xdc-panel` (mode 0700) | Bases de données, clé de chiffrement, sauvegardes du panneau lui-même |
| Réglages | `/etc/xdc-panel/panel.env` | Port, adresse d'écoute, origine, langue, compte de la console |
| Interface | `web/`, servie par le même processus | HTML, CSS et JavaScript sans étape de build |
| Écran du moniteur | `scripts/xdc-screen`, `server/screen.py` | Un navigateur en mode kiosque sur le moniteur du serveur lui-même, alimenté depuis `127.0.0.1:8096` |

Python 3.11 ou plus récent ; cinq dépendances (`requirements.txt`) : `fastapi`, `uvicorn`, `psutil`, `httpx` et `cryptography`. Version `0.9.2` (`server/app.py:29`), exposée par `/api/health`.

<a name="composants"></a>
<img src="../assets/v1/arch-fr-02.svg" width="100%" alt="02 — Composants"/>

**`server/`**, un module par domaine :

| Domaine | Modules |
|---|---|
| Application et routage | `app.py` (application, middleware, connexion, file de tâches, flux, audit, enregistrement des routeurs), `features.py`, `panel.py` (réglages du panneau, marque, mode d'accès, mises à jour), `explain.py` (erreurs en langage clair), `readiness.py` (liste de contrôle « serveur prêt »), `statusstrip.py`, `compat.py`, `discovery.py` (découverte en lecture seule de ce qui tourne déjà), `bootstrap.py`, `reset.py` |
| Comptes | `accounts.py` (rôles `admin`, `operator`, `viewer` ; TOTP selon la RFC 6238 ; codes de récupération hachés), `cfaccess.py` (connexion par Cloudflare Access), `githublink.py` (device flow GitHub) |
| Stockage | `store.py` (SQLite en mode WAL), `vault.py` (chiffrement des secrets), `snapshots.py` (instantanés des données du panneau) |
| Opérations | `ops.py` (maintenance et nettoyage), `schedules.py` (tâches planifiées par projet) |
| Supervision | `system.py` (mesures de l'hôte et `run()`), `appmetrics.py`, `hardware.py` (matériel, températures, réglages), `netquality.py`, `healthmonitor.py`, `visitstats.py`, `siteanalytics.py`, `alerts.py` (e-mail, Telegram, webhooks signés), `heartbeat.py` |
| Sites et apps | `deploy.py` (déploiements par versions avec retour arrière), `gitops.py` (GitHub, détection des mises à jour, mise à jour automatique du panneau), `stack.py`, `staging.py`, `deployhistory.py`, `envfile.py`, `adopt.py`, `runtimes.py`, `links.py`, `favicons.py`, `previews.py`, `offline.py`, `siteaudit.py`, `htaccess.py`, `apis.py` (passerelle d'API protégée par clés) |
| Domaines et réseau | `zones.py`, `nginx.py`, `routing.py`, `proxyscan.py`, `cfmanage.py`, `cfsecurity.py`, `tunnel.py`, `privateaccess.py`, `localdns.py`, `fwaccess.py` (UFW), `firewalld.py`, `netsec.py` (connexions, Fail2ban), `turn.py` (serveur TURN pour les appels vidéo) |
| Conteneurs | `containers.py`, `catalog.py` |
| Bases de données | `dbexplorer.py`, `dbhub.py`, `dbusers.py`, `projectdb.py`, `dbproject.py`, `pgserver.py`, `pgmigrate.py` (MariaDB → PostgreSQL) |
| Sauvegardes | `backups.py` (dumps de bases de données), `backupsets.py` (restic), `backupconnect.py` (remotes rclone), `restoretest.py` (test de restauration mensuel) |
| Console | `terminal.py` (un vrai PTY ; saisie et redimensionnement par HTTP), `files.py` |
| Vigil | `vigil.py` (appairage par QR, API signée des appareils et téléchargements de l'app, voir plus bas), `machine.py` (type de machine affiché dans Vigil) |
| Réseau privé | `privatenet.py` (Tailscale, NetBird, ZeroTier, le réseau local ou un autre VPN ; `/api/privatenet`) |
| Écran et divers | `screen.py`, `qr.py` (encodeur QR sans dépendance), `provenance.py` (vérification des signatures) |

**`web/`** : `index.html`, `app.js` et `core.js` (routeur, icônes, utilitaires), un `pages*.js` par domaine, `adopt.js`, `detected.js`, `github.js`, `staging.js`, `console.js`, `files.js`, `site-wizard.js`, `tour.js`, `guides.js`, `select.js`, `theme.js`, `oauth-done.js`, `vigil.js` (*Réglages → App Vigil*) et `privatenet.js` (*Réglages → Réseau privé*) ; langues dans `i18n.js`, `i18n-br.js`, `lang-en.js`, `lang-br.js` (`pt`, `pt-br`, `en`, `es`, `fr`, `de`) ; styles dans `style.css`, `xdc.css`, `glass.css`, `apple.css`, `metrics.css`, `sitesec.css` ; `brand/` (logos), `offline/` (pages hors ligne publiques) et `screen/` (la page du moniteur).

<a name="flux-des-requetes"></a>
<img src="../assets/v1/arch-fr-03.svg" width="100%" alt="03 — Flux des requêtes"/>

<img src="../assets/v1/arch-request-fr.svg" width="100%" alt="Flux des requêtes : TrustedProxy, Compress, détection d'un proxy local, contrôle du tunnel uniquement, chemins publics, cookie de session, contrôle du rôle, 2FA exigée, jeton CSRF, contrôle de l'Origin, puis le routeur ; les opérations longues passent par la file de tâches auditée."/>

Chaque requête traverse trois middlewares, du plus extérieur au plus intérieur (`server/app.py`) :

1. **TrustedProxy** (`app.py:1486-1507`). Uniquement avec `XDC_TRUSTED_PROXY=cloudflare` et un pair en loopback (et pas pour l'adresse d'accès de Vigil) : l'adresse du client devient `CF-Connecting-IP`.
2. **Compress**. Gzip au niveau 5 pour les corps de 800 octets ou plus, jamais pour `/api/stream`.
3. **security** (`app.py:360`), dans cet ordre :
   - une requête en loopback qui porte `CF-Connecting-IP`, `X-Real-IP` ou `X-Forwarded-For` est passée par un proxy local et elle est traitée comme venant du réseau, pas du tunnel SSH (`app.py:270-290`), sauf si `XDC_ORIGIN` est défini, ce qui indique que le proxy a été mis en place volontairement ;
   - **tunnel uniquement** : tant que ce mode est actif, toute requête venant d'ailleurs que du loopback reçoit un 403 (une page d'aide pour le navigateur, `tunnel_required` pour l'API), sauf les webhooks, une connexion Cloudflare Access valide, un tunnel temporaire ouvert par Vigil tant qu'il dure, et les requêtes venant du réseau privé du serveur (les routes des appareils de Vigil, et le panneau lui-même seulement quand *Réglages → Réseau privé* l'autorise ; par défaut il ne l'autorise pas avec Tailscale) ;
   - les chemins publics (connexion, installation, santé, marque, webhooks, le callback OAuth de GitHub, et les chemins de Vigil qui portent leurs propres vérifications de signature) passent ;
   - tout le reste sous `/api/` exige le cookie `xdc_session` (recherché par son SHA-256), un rôle autorisé pour ce chemin (`accounts.forbidden_for`), la double authentification configurée quand la règle l'exige, et pour chaque modification un `x-csrf-token` qui correspond (comparaison en temps constant) et une `Origin` qui correspond à `XDC_ORIGIN` ou à l'adresse du panneau lui-même ;
   - chaque réponse reçoit `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, une Content Security Policy stricte et `no-store` sur l'API.

**Sessions.** HttpOnly, `SameSite=Strict`, `Secure` en HTTPS ; 8 heures par défaut, prolongeables jusqu'à 3× et jamais au-delà de 72 heures après la connexion. Les tentatives de connexion sont limitées à 10 par 15 minutes et par adresse.

**Les opérations longues** passent par `enqueue(kind, callback)` (`app.py:609-650`) : une ligne dans `jobs`, une entrée dans le journal d'audit, au plus 8 en attente ou en cours (429 au-delà), deux threads de travail sérialisés par un verrou d'opération unique, le journal plafonné à 120 000 caractères, et `kind.success` ou `kind.failed` audité à la fin. Les opérations encore en cours quand le service s'arrête sont marquées *interrompues* au démarrage suivant.

**Commandes.** `system.run` et `run_stream` (`system.py:51-101`) passent toujours des listes d'arguments à `subprocess`, jamais une chaîne de shell.

**Données en direct.** `/api/stream` utilise les Server-Sent Events : `retry: 1000`, un événement `metrics` toutes les 5 secondes, un événement `expired` quand la session se termine, et il se ferme aussitôt quand le service s'arrête. Des boucles en arrière-plan échantillonnent les métriques toutes les 5 s (conservées 7 jours), les processus toutes les 15 s, le surveillant Git toutes les 30 s et la maintenance toutes les 60 s.

<a name="donnees"></a>
<img src="../assets/v1/arch-fr-04.svg" width="100%" alt="04 — Données"/>

| Élément | Où | Remarques |
|---|---|---|
| Base de données principale | `/var/lib/xdc-panel/panel.sqlite` | SQLite en mode WAL : réglages, utilisateurs, sessions, sites, métriques, points de métriques, tâches, audit, API et clés, domaines, zones, utilisation des API (`store.py:18-50`) ; les tables de Vigil (`vigil_offers`, `vigil_requests`, `vigil_devices`, `vigil_nonces`, `vigil_links`) sont créées au premier usage (`vigil.py:83-102`) |
| Visites | `/var/lib/xdc-panel/visits.sqlite` | Comptages lus dans les journaux Nginx (`visitstats.py:52`) |
| Clé de chiffrement | `/var/lib/xdc-panel/secret.key` (0600) ou `XDC_SECRET_KEY` | Utilisée par `vault.py` |
| Clé d'installation | `/var/lib/xdc-panel/setup-token` (0600) | 32 octets aléatoires, uniquement tant qu'il n'y a aucun utilisateur ; supprimée dès que l'administrateur existe |
| Sauvegardes du code du panneau | `/var/lib/xdc-panel/panel-backups/` | Une avant chaque mise à jour ; les 3 plus récentes sont conservées |
| Instantanés des données du panneau | `/var/lib/xdc-panel/panel-snapshots/` | Base de données, clé de chiffrement et marque, plus les fichiers partagés des sites si on le demande ; un avant chaque mise à jour ; les 8 plus récents sont conservés (`snapshots.py`) |
| Jeton du tunnel | `/var/lib/xdc-panel/tunnel.env` | Lu par l'unité `xdc-tunnel` |
| Jeton du tunnel de Vigil | `/var/lib/xdc-panel/vigil-tunnel.env` | Lu par l'unité `xdc-vigil-tunnel` |
| Réglages | `/etc/xdc-panel/panel.env` | `XDC_DATA`, `XDC_BIND`, `XDC_PORT` (8095), `XDC_ORIGIN`, `XDC_SECURE_COOKIE`, `XDC_ALLOW_REMOTE`, `XDC_TRUSTED_PROXY`, `XDC_LANG` |
| Sites et stacks | `/srv/xdc/sites`, `/srv/xdc/apis`, `/srv/xdc/www`, `/srv/xdc/stacks` | Créés par l'installateur |

**Les mots de passe** sont hachés avec scrypt (`n=16384, r=8, p=1`, `store.py:116`). **Les secrets** (jetons Cloudflare et GitHub, secrets de webhooks, mots de passe SMTP, secrets 2FA) sont chiffrés avec Fernet et stockés sous la forme `enc:v1:…` ; les valeurs en clair des anciennes versions sont migrées au démarrage (`vault.py`, `store.py:97`). Les valeurs des fichiers `.env` ne sont jamais renvoyées au navigateur.

<a name="securite"></a>
<img src="../assets/v1/arch-fr-05.svg" width="100%" alt="05 — Sécurité"/>

| Couche | Comment |
|---|---|
| Exposition | Uniquement par un tunnel SSH par défaut ; *Accès direct* demande le mot de passe de l'administrateur et il est audité (`panel.py:437-452`) |
| Connexion | Cookie de session, jeton CSRF, contrôle de l'Origin, limitation des tentatives, double authentification TOTP avec codes de récupération, rôles, sessions qui peuvent être listées et fermées |
| Opérations | File d'attente auditée, listes d'arguments au lieu de shells, confirmations pour les actions destructrices |
| Secrets | Fernet au repos, clé hors de la base de données |
| Audit | La table `audit` ; les 200 dernières entrées dans le panneau, export de 100 000 au maximum en CSV (protégé contre les formules de tableur) ou en JSON (`app.py:1397-1429`) |
| Paternité du code | Lignes `XDC-SIG`, vérifiées au démarrage et avant chaque mise à jour (voir ci-dessous) |

**XDC-SIG.** Chaque fichier de `server/`, `web/` et `scripts/` avec une extension de code (`.py .js .css .html .sh .ps1 .service .example`) porte, dans ses quatre premières lignes, un commentaire avec `sha256("XDC|X Delta Core|<relative path>")[:16]` (`provenance.py:21-27`, `provenance.py:50-59`). `server/app.py:26` appelle `provenance.enforce()` à l'import : si une marque manque ou est incorrecte, le panneau affiche l'avis de licence et quitte avec le code 78. `python scripts/sign.py` écrit ou corrige la ligne, en gardant en premier un shebang, un doctype ou une ligne d'encodage ; `--check` ne fait que vérifier. La marque est un marqueur d'auteur et de licence, pas de la cryptographie : elle ne dépend que du chemin, elle montre donc d'où vient un fichier, pas qu'il n'a pas été modifié.

<a name="mises-a-jour-du-panneau"></a>
<img src="../assets/v1/arch-fr-06.svg" width="100%" alt="06 — Mises à jour du panneau"/>

<img src="../assets/v1/arch-update-fr.svg" width="100%" alt="Mise à jour du panneau : vérifier GitHub, confirmer, relire la tête, télécharger le commit exact, extraire en sécurité, vérifier les signatures, prendre un instantané des données, sauvegarder le code, remplacer les fichiers, installer les dépendances si besoin, tester le démarrage (restauration en cas d'échec), redémarrer."/>

`server/gitops.py:448-695` et `server/panel.py:398-503` :

1. **Vérifier.** Il existe deux canaux de mise à jour (le réglage `channel`, `branch` ou `stable`). Sur le canal `branch`, celui par défaut, le panneau demande à GitHub la tête de sa branche (`main` par défaut) avec l'ETag enregistré, si bien que « rien de nouveau » ne coûte aucun quota. Sur le canal `stable`, il prend la dernière release GitHub, en ignorant les brouillons et les préversions et en exigeant une étiquette comme `v0.9.2`, et se met à jour vers le commit de cette étiquette (`panel_target`). Avec la vérification automatique activée (le défaut), il interroge toutes les 30 secondes avec un compte GitHub lié, toutes les 5 minutes sans ; désactivée, toutes les `interval` minutes (5 par défaut). Le dépôt est `X-Delta-Core/xdc-keel.server` (`gitops.py:28`) ; les installations qui pointent encore vers l'ancien nom `xdc-dash.server` sont basculées vers le nouveau (`gitops.py:32`).
2. **Confirmer.** *Mise à jour du panneau disponible* liste les commits ; par défaut, rien ne se passe tant qu'un administrateur n'accepte pas un commit précis. Avec l'*installation automatique* activée (désactivée par défaut), l'observateur Git applique, sous Linux, un commit en avance sur celui installé, une fois par commit, sauf s'il a été refusé ou si la règle des commits signés le refuse (`watch_once`) ; la tentative est auditée comme `panel.update.automatic`.
3. **Appliquer** (`panel_apply`) : relire la cible et s'arrêter si elle a bougé ; refuser en option les commits sans signature vérifiée par GitHub ; s'arrêter s'il n'y a pas au moins 128 Mio libres, à la fois dans le dossier de données et dans `/opt/xdc-panel` ; télécharger ce commit exact (80 Mo au plus) ; l'extraire dans `panel-staging` en ignorant les chemins absolus, `..`, les liens et les périphériques ; exiger `server/app.py` et `web/index.html` ; vérifier chaque marque `XDC-SIG` ; prendre un instantané des données du panneau (s'il est impossible, la mise à jour est annulée) ; sauvegarder le code ; remplacer `server/`, `web/`, `scripts/`, `requirements.txt` et les fichiers de licence et de documentation par des renommages `.next`/`.old` ; lancer `pip install` si `requirements.txt` a changé ; et tester que `server.app` s'importe. Si le test échoue, la sauvegarde est restaurée et la version en cours reste en place.
4. **Redémarrer** une seconde plus tard via `systemd-run` (d'abord le service de données de l'écran du moniteur, puis `xdc-panel`). Le retour à n'importe quelle copie conservée se fait en un clic (`POST /panel/rollback`).

Les données, sites, domaines, bases de données et réglages ne sont jamais touchés par une mise à jour. Relancer l'installateur (`scripts/install.sh`) remplace aussi le code depuis le serveur (il conserve les 3 copies de code les plus récentes, lance `pip install` et vérifie que `server.app` s'importe) et restaure de lui-même la version précédente si la nouvelle échoue à sa vérification ; il ne prend pas d'instantané des données et ne vérifie pas l'espace disque.

<a name="acces-distant-et-tunnels"></a>
<img src="../assets/v1/arch-fr-07.svg" width="100%" alt="07 — Accès distant et tunnels"/>

| Point d'entrée | Fonctionnement |
|---|---|
| **Tunnel SSH** (par défaut) | `ssh -L 8095:127.0.0.1:8095 user@server`. Le réglage `panel:access.tunnel_only` est actif par défaut (`app.py:301-311`) ; `XDC_ALLOW_REMOTE=1` le force à désactivé |
| **Accès direct** | Activé dans *Réglages → Sécurité → Accès au panneau* avec le mot de passe de l'administrateur ; la connexion reste obligatoire |
| **Cloudflare Access** | Avec `XDC_CF_ACCESS_*`, un jeton Cloudflare Access valide pour un utilisateur associé ouvre une session (`cfaccess.py`) |
| **Cloudflare Tunnel** pour les sites | `tunnel.py` installe `cloudflared` dans `/usr/local/bin`, le lance comme unité `xdc-tunnel` avec `tunnel.env`, et crée le tunnel via l'API Cloudflare (avec des CNAME, `*.domain`, l'apex et `www` en option) ou à partir d'un jeton collé. Nginx ne fait confiance à `CF-Connecting-IP` que depuis 127.0.0.1 et ::1 |
| **Lien public temporaire** | Les unités `xdc-quick-<site>` lancent un tunnel `trycloudflare.com` pour un projet, sans compte ni domaine (`tunnel.py:595-668`) |

<a name="appairage-avec-vigil"></a>
<img src="../assets/v1/arch-fr-08.svg" width="100%" alt="08 — Appairage avec Vigil"/>

<img src="../assets/v1/arch-pairing-fr.svg" width="100%" alt="Appairage Vigil, protocole v1, partie Keel dans server/vigil.py et app en développement : offre avec mot de passe et 2FA, QR avec l'adresse, un jeton à usage unique et la clé publique de Keel, revendication avec la clé de l'appareil et un nonce, réponse avec un identifiant de demande, un SAS à 6 chiffres et une signature Ed25519, approbation par l'administrateur, interrogation signée de l'état, puis requêtes signées, limitées dans le temps et à usage unique."/>

> **État.** La partie Keel se trouve dans `server/vigil.py` (API, avec le routeur enregistré dans `app.py`) et `web/vigil.js` (*Réglages → App Vigil*) ; l'app Vigil elle-même est en développement dans `X-Delta-Core/xdc-vigil.server`. Le contrat que les deux suivent est [docs/vigil-pairing.md](../vigil-pairing.md) (protocole v1, en anglais) ; ses vecteurs de test sont vérifiés dans `tests/test_vigil.py`.

| Étape | Requête | Ce qui se passe |
|---|---|---|
| Offre | `POST /api/vigil/pair/offer` `{password, otp, role, target}` | Uniquement un administrateur avec la vérification en deux étapes activée, qui ressaisit le mot de passe et le code 2FA ; une session ouverte depuis Vigil est refusée. Keel place son adresse sur le réseau privé dans `u` (section 1.2 du contrat) et renvoie `vigil://pair?v=1&u=…&t=…&k=…`, sous forme de QR pour un téléphone (`target: phone`) ou de texte à coller dans l'app de bureau (`target: desktop`, section 1.1 du contrat) : son adresse, un jeton de 16 octets valable 120 s (300 s pour le code de bureau) et à usage unique (stocké en SHA-256) et la clé d'identité Ed25519 de Keel, gardée chiffrée dans le coffre. L'URI reste sous 213 octets pour que le code tienne dans un QR version 10 ; le nom du serveur arrive plus tard, dans la réponse approuvée. Au plus 3 offres ouvertes. L'écran du QR suit l'offre via `GET /api/vigil/pair/offer/{id}` |
| Revendication | `POST /api/vigil/pair/claim` (sans session) | Le téléphone envoie sa propre clé publique Ed25519, un nom, la plateforme et un nonce de 16 octets. Keel consomme le jeton, calcule `SHA-256("XDC-VIGIL-PAIR-v1" ‖ t ‖ keel_key ‖ device_key ‖ nonce)`, et renvoie un identifiant de demande, un SAS à 6 chiffres issu de cette transcription et une signature Ed25519 de celle-ci. Le téléphone vérifie la signature avec la clé du QR et s'arrête si elle échoue |
| Confirmation | `GET /api/vigil/pair/pending`, `POST /api/vigil/pair/pending/{request}` | L'administrateur voit les mêmes 6 chiffres que le téléphone et approuve ; seul l'administrateur qui a fait l'offre peut l'approuver, et les demandes en attente expirent après 5 minutes |
| État | `POST /api/vigil/pair/status` signé | Le téléphone interroge toutes les 2 s pendant 5 minutes au plus : en attente, rejetée, expirée ou approuvée |
| Ensuite | en-têtes `X-Vigil-Device`, `X-Vigil-Time`, `X-Vigil-Nonce`, `X-Vigil-Signature` | Chaque requête est signée sur la méthode, le chemin, l'heure, le nonce et le SHA-256 du corps ; elle est refusée si l'horloge est décalée de plus de 60 s, si le nonce a été vu dans les 10 dernières minutes, si l'appareil a été révoqué ou si la signature échoue. Pas de jetons porteurs (bearer tokens) |

L'API des appareils v1 est réduite : résumé et alertes (opérateur ; pour chaque projet le résumé porte `deployed_at`, sa dernière publication, et `restart_status`, l'état de sa dernière opération de redémarrage), un lien de connexion au tableau de bord à usage unique valable 60 s qui s'ouvre via `GET /api/vigil/open/{token}` (opérateur), la lecture de l'état du tunnel d'accès (opérateur), le redémarrage d'un projet publié avec un runtime géré (administrateur), l'ouverture du tunnel d'accès de 5 à 120 minutes et sa fermeture (administrateur), la délégation d'une clé d'ordinateur depuis un téléphone appairé (administrateur ; au plus 5 ordinateurs par téléphone) et le désappairage de l'appareil lui-même.

Le tunnel d'accès est un tunnel Cloudflare nommé et dédié, sur un nom d'hôte que l'administrateur choisit dans une zone Cloudflare connectée (`vigil.<zone>` par défaut ; `PUT /api/vigil/tunnel/config`). Keel crée le tunnel et un CNAME proxifié à la première ouverture et le lance comme l'unité `xdc-vigil-tunnel`, pointée vers le port local du panneau. Le panneau accepte ce nom d'hôte même en mode tunnel uniquement, et seulement jusqu'à l'expiration de la fenêtre (`vigil.tunnel_host_allowed`, vérifié dans le middleware de sécurité). Après la première ouverture, le connecteur reste actif et répond par une page 403 quand la fenêtre est fermée. La session de navigateur ouverte par un lien du tableau de bord dépend aussi d'une preuve de réseau privé que l'app renouvelle et qui expire au bout de 25 s (`PRIVATE_LEASE_TTL`) ; quand elle expire, ou que la fenêtre se ferme, la session est refusée. La longueur du code PIN de l'app mobile (4 ou 6 chiffres, ou facultatif) se règle avec `PUT /api/vigil/tunnel/pin-policy`.

Les appareils sont listés dans *Réglages → App Vigil* (`GET /api/vigil/devices`) et peuvent être révoqués (`DELETE /api/vigil/devices/{id}`) ; révoquer un téléphone révoque aussi les ordinateurs qu'il a délégués, et chaque action de Vigil est consignée dans le journal d'audit. La même page affiche le diagnostic d'accès (`diagnostics` dans cette réponse) : le nom d'hôte publié, si la fenêtre d'accès est ouverte et le connecteur en marche, le dernier contact authentifié et le dernier accès refusé. Une visite refusée sur le nom d'hôte du tunnel est auditée comme `vigil.tunnel.denied` (adresse, pays ou ville quand Cloudflare les envoie, et navigateur ; au plus une entrée par adresse toutes les 5 minutes) et déclenche une notification dans le panneau. Un relais et des notifications push sont prévus pour la v2.

**Réseau privé.** Vigil ne parle à Keel que par le réseau privé du serveur (`server/privatenet.py`, *Réglages → Réseau privé*, routes sous `/api/privatenet`) : Tailscale (recommandé), NetBird, ZeroTier, le réseau local ou un autre VPN avec ses propres plages. `u` est toujours l'adresse de ce serveur sur ce réseau : avec Tailscale, `https://<host>.<tailnet>.ts.net` quand Tailscale Serve est actif, sinon `http://<100.x>:8095` ; pour les autres, l'IP privée ou l'adresse définie par l'administrateur. Keel refuse une offre avec un 409 tant que le réseau n'est pas prêt, ainsi que tout `u` hors des plages privées (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10`, `fc00::/7`). Dans le middleware de sécurité, chaque route des appareils de Vigil (`/api/vigil/pair/claim`, `/pair/status`, `/v1/*`, `/open/*`) répond 403 avec `private_network_required` sauf si l'adresse réelle du client, après un proxy local comme Tailscale Serve, se trouve dans les plages du réseau ; les requêtes signées venant de l'internet public sont donc refusées elles aussi. Avec Tailscale, l'adresse source doit aussi être un nœud du tailnet en marche (vérifié avec `tailscale status`). Le panneau lui-même ne s'ouvre par le réseau privé que si *Réglages → Réseau privé* l'autorise (par défaut pas avec Tailscale ; avec la connexion et la 2FA comme d'habitude). Pour Tailscale, `POST /api/privatenet/tailscale/login` fait ce que fait `tailscale up` (en installant Tailscale avec le script officiel s'il manque) et renvoie le lien de connexion, affiché avec un QR code ; `POST /api/privatenet/tailscale/key` rejoint le tailnet avec une clé d'authentification transmise par un fichier 0600, jamais par la ligne de commande ; et `POST /api/privatenet/tailscale/serve` active le HTTPS à l'intérieur du tailnet. L'installateur fait de même avec `XDC_TAILSCALE_AUTHKEY`.

Avant l'appairage, `GET /api/vigil/app` (administrateur) lit la dernière version de Vigil sur GitHub (gardée 30 minutes) et renvoie les liens de `vigil-android.apk`, `Vigil-Setup-x64.exe` et `Vigil-macOS.dmg`, ainsi qu'un code QR pour l'APK ; les fichiers se téléchargent directement depuis GitHub, sans jamais passer par le panneau. La réponse d'appairage approuvé et le résumé contiennent `hardware`, le type de machine détecté par `server/machine.py` à partir de ce que le système expose déjà (DMI, device tree, `systemd-detect-virt`, `hostnamectl`), que l'administrateur peut corriger avec `POST /api/vigil/hardware`.

<br/>

<img src="../assets/v1/footer-fr.svg" width="100%" alt="XDC Keel par X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
