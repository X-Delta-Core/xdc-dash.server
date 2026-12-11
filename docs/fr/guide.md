<p align="center"><a href="../guide.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/GUIA.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/guide.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/guide.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<img src="../assets/v1/lang-fr-on.svg" height="34" alt="Français (current)"/>&nbsp;<a href="../de/guide.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-guide-fr.svg" width="100%" alt="XDC Keel · Guide — le guide complet : chaque domaine du panneau, sa configuration et ses commandes."/>

Le [README](README.md) est la courte introduction : ce qu'est XDC Keel, les enregistrements, les prérequis, l'installation, les premiers pas et le modèle de sécurité. Ce guide est la référence de chaque domaine du panneau. Les commandes, le service et les dossiers gardent leurs noms actuels (`xdc-panel`, `/opt/xdc-panel`, `/etc/xdc-panel`).

## Jeton de lecture (dépôts privés uniquement)

Si vous utilisez un miroir ou un fork privé, créez un jeton en lecture seule :

1. GitHub → Settings → Developer settings → **Fine-grained tokens** → *Generate new token*.
2. **Resource owner :** le compte ou l'organisation propriétaire du dépôt. **Repository access :** *Only select repositories* → votre dépôt.
3. **Permissions :** `Contents: Read-only`. Choisissez l'expiration que vous voulez.

Donnez-le à l'installateur avec `XDC_GITHUB_TOKEN=github_pat_…` (voir [Commandes utiles](#commandes-utiles)) ou connectez-le plus tard dans **Réglages → GitHub**. Le jeton est stocké **chiffré** sur le serveur, sert aux dépôts privés et aux mises à jour du panneau et n'apparaît jamais dans l'interface. Révoquez-le sur GitHub si vous le collez un jour là où il ne fallait pas.

## Commandes utiles

| Situation | Commande |
|---|---|
| **Installer ou mettre à jour** (les données, sites et réglages restent intacts) | `curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh \| sudo bash` |
| Fixer un commit | `curl -fsSL …/install.sh \| sudo env XDC_COMMIT=<sha> bash` |
| Dépôt privé (miroir ou fork) | `curl -fsSL …/install.sh \| sudo env XDC_GITHUB_TOKEN=github_pat_… bash` (le jeton est conservé chiffré pour les prochaines mises à jour ; voir [Jeton de lecture](#jeton-de-lecture-dépôts-privés-uniquement)) |
| Choisir la langue | `curl -fsSL …/install.sh \| sudo env XDC_LANG=fr bash` (`en`, `pt`, `pt-br`, `es`, `fr` ou `de` ; à la première installation, sans cela, l'installateur la demande dans le terminal, avec l'anglais par défaut) |
| Ignorer les optimisations système | `curl -fsSL …/install.sh \| sudo env XDC_TUNE=0 bash` |
| Un autre port | `curl -fsSL …/install.sh \| sudo env XDC_PORT=9000 bash` (première installation uniquement ; ensuite, modifiez `/etc/xdc-panel/panel.env`) |
| Connecter le serveur à Tailscale pendant l'installation | `curl -fsSL …/install.sh \| sudo env XDC_TAILSCALE_AUTHKEY=tskey-auth-… bash` |
| Installer sans Tailscale | `curl -fsSL …/install.sh \| sudo env XDC_TAILSCALE=0 bash` |
| Afficher la clé d'installation (avant de créer l'administrateur) | `sudo cat /var/lib/xdc-panel/setup-token` |
| État du panneau | `systemctl status xdc-panel` · journaux : `journalctl -u xdc-panel -n 100` |
| Supprimer le panneau (garde les données et les sites) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall` |
| **Tout supprimer** (le serveur revient à son état antérieur, sans le panneau) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall --purge` |

`…/install.sh` est l'adresse complète de la première commande. Avec le panneau déjà installé, vous pouvez aussi utiliser le fichier local : `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall --purge`.

`--purge` supprime le panneau, ses données, les sites et API qu'il a publiés (services, vhosts Nginx, conteneurs `xdc-*`), les comptes `xdc-*` et `xdcadmin`, ainsi que les réglages cron, sudo, SSH, Fail2ban et noyau qu'il a écrits. Les paquets (Nginx, Docker, PHP, Node…) et le pare-feu restent ; pour réinitialiser le pare-feu : `sudo ufw reset`.

## Accéder à votre serveur de partout

Un serveur à la maison ou au bureau n'a généralement **pas d'IP publique** (il est derrière un routeur ou un CGNAT), ou vous ne l'atteignez que par Tailscale. Un lien comme `http://192.168.1.20:8100` ne fonctionne alors que sur ce réseau. XDC Keel affiche toutes les adresses de chaque projet et qui peut les ouvrir, et vous donne trois moyens d'en sortir :

| Moyen | Ce qu'il faut | Adresse | Idéal pour |
|---|---|---|---|
| **Tailscale** | Tailscale sur le serveur et sur votre appareil | `http://100.x.y.z:8100` | Un accès privé pour vous et votre équipe |
| **Lien public temporaire** | Rien : ni compte, ni domaine, ni port ouvert | `https://random-words.trycloudflare.com` | Montrer un projet tout de suite ; l'adresse change après un redémarrage |
| **Cloudflare Tunnel** | Un domaine sur Cloudflare | `https://shop.yourdomain.com` | La production : adresses fixes, HTTPS, tout nouveau sous-domaine en ligne aussitôt |

![Comment accéder à un projet](../screenshots/13-how-to-access.jpg)

### Cloudflare Tunnel en quatre étapes

1. Dans Cloudflare, créez un jeton d'API pour votre zone avec **Zone · DNS · Edit**, **Zone · Zone · Read** et **Account · Cloudflare Tunnel · Edit**.
2. Dans le panneau : **Domaines et SSL → Connecter le domaine principal → Cloudflare** et collez le jeton (stocké chiffré sur le serveur). Déjà connecté ? Utilisez **Mettre à jour le jeton**.
3. Sur la carte du domaine, appuyez sur **Activer le tunnel**. Le panneau installe `cloudflared`, crée le tunnel, ajoute un CNAME `*.yourdomain.com` proxifié et réécrit les hôtes Nginx. Les sous-domaines existants se mettent à fonctionner.
4. Pour servir aussi le **domaine principal et `www`**, déployez d'abord ce site ici, puis appuyez sur **Inclure le domaine principal**. Le panneau liste les enregistrements qu'il va remplacer avant de faire quoi que ce soit.

Les enregistrements de messagerie (MX, SPF) ne sont jamais touchés. Désactiver le tunnel remet en place les enregistrements remplacés. Le HTTPS est géré par Cloudflare, donc aucun certificat n'est émis sur le serveur. Vous préférez créer le tunnel vous-même dans Cloudflare Zero Trust ? Utilisez **Coller le jeton du tunnel** et faites pointer `*.yourdomain.com` vers `http://localhost:80`.

> Une adresse privée (`192.168.x.x`, `10.x.x.x`, ou une adresse Tailscale `100.64.0.0/10`) ne peut jamais servir dans un DNS public : Cloudflare la refuse derrière le proxy, et sans le proxy personne en dehors de votre réseau ne peut l'ouvrir.

![Domaines et Cloudflare Tunnel](../screenshots/14-domains-tunnel.jpg)

### Gérer Cloudflare depuis le panneau

Sur la carte du domaine, **Gérer sur Cloudflare** ouvre :

| Onglet | Ce que vous y faites |
|---|---|
| **Vue d'ensemble** | Un score de protection, chaque point faible avec un bouton **Corriger**, et des profils en un clic (recommandé, quotidien, sous attaque, en développement) |
| **Sécurité** | Réglages HTTPS, TLS et performances, chacun expliqué et signalé quand il diffère de la valeur recommandée |
| **Protection** | Règles de pare-feu (bloquer les sondages, protéger une zone, n'autoriser que certains pays), une limite de débit, des blocages d'IP et de pays, et les derniers événements de sécurité avec un bouton **Bloquer** |
| **Cache** | Purge, purge automatique après chaque déploiement, et règles de cache |
| **DNS** | Créer, modifier et supprimer des enregistrements |
| **Certificats** | Certificats edge, DNSSEC et HSTS |
| **Statistiques** | 24 heures, 7 ou 30 jours : requêtes, visiteurs, trafic, menaces, pays et codes de réponse |
| **Domaine** | État de la zone, serveurs de noms, santé du tunnel, expiration de l'enregistrement et une analyse de contenu malveillant |
| **Connexion par e-mail** | Cloudflare Access sur les adresses privées |
| **Jeton** | Ce que le jeton enregistré peut faire et ce qui manque |

**Domaines et SSL → Créer le jeton** ouvre Cloudflare avec le nom et la plupart des autorisations déjà sélectionnés, et liste ce qu'il faut ajouter à la main. Les autorisations du compte vont dans une stratégie séparée (**Add new policy → Account**).

| Portée | Autorisation | Sert à | Nécessaire |
|---|---|---|---|
| Zone | Zone · Read | Trouver le domaine | Oui |
| Zone | DNS · Edit | Sous-domaines, enregistrements, DNSSEC | Oui |
| Account | Cloudflare Tunnel · Edit | Être en ligne sans IP publique | Oui |
| Zone | Zone Settings · Edit | HTTPS, TLS, performances, HSTS | Facultatif |
| Zone | Cache Purge · Purge | Purger le cache après un déploiement | Facultatif |
| Zone | Cache Rules · Edit | Règles de cache | Facultatif |
| Zone | Firewall Services · Edit | Bloquer des IP et des pays | Facultatif |
| Zone | Zone WAF · Edit | Règles de pare-feu et limite de débit | Facultatif |
| Zone | Analytics · Read | Statistiques et événements de sécurité | Facultatif |
| Zone | SSL and Certificates · Edit | Certificats | Facultatif |
| Account | Access: Apps and Policies · Edit | Connexion par e-mail sur les zones privées | Facultatif |
| Account | Registrar: Domains · Read | Expiration du domaine | Facultatif |
| Account | URL Scanner · Edit | Analyser une adresse | Facultatif |

Ne donnez rien d'autre au jeton : évitez Registrar **Admin** et Zone **Edit**, qui peuvent transférer ou supprimer votre domaine. Limitez-le à votre compte et à votre zone, donnez-lui une date d'expiration (le panneau prévient 15 jours avant) et ne le collez que dans le panneau. Les limites de l'offre gratuite de Cloudflare s'appliquent (par exemple 5 règles de pare-feu et 1 limite de débit).

## Ce qu'il fait

| Domaine | Fonctionnalités |
|---|---|
| **Vue d'ensemble** | CPU, mémoire, disque, réseau et charge en graphiques animés fluides, alertes et activité récente. |
| **Supervision** | **Visites** de tous les sites (à partir des journaux Nginx, sans script sur les sites), surveillances de **Disponibilité**, **Alertes et canaux** (e-mail et Telegram, fenêtre de maintenance), **Journaux système** et **Opérations et tâches** (ce que le panneau a fait). |
| **Serveur prêt** | Un assistant pas à pas, que l'on peut reprendre, qui vérifie ce qui manque encore pour que le serveur soit prêt. |
| **Serveur** | Résumé, CPU, mémoire, stockage, réseau, température, matériel, processus, système et **Optimisation** des performances. Plus **Maintenance** (y compris redémarrer ou éteindre le serveur), **Tâches planifiées** et **Accès SSH**. |
| **Sites et apps** | Statiques, Node.js, PHP, Python, ASP.NET, Docker Compose et **applications complètes** (frontend + ASP.NET, Node ou Python) depuis GitHub (ou des fichiers envoyés). Montre ce qui tourne déjà sur le serveur et peut relier à Git une application Docker Compose existante. Détecte la stack (y compris les dépôts avec seulement un Dockerfile, les sous-dossiers de monorepo, le routage SPA et la version de Node que le projet demande), ouvre le port du pare-feu quand vous le demandez, installe ce qui manque (Node.js, Nginx, PHP, Docker), versions avec retour arrière, déploiements automatiques, variables d'environnement, journaux. Accès par domaine, sous-domaine ou IP + port. |
| **API protégées** | Passerelle avec clés, portées, limites de débit et isolement par utilisateur. |
| **Bases de données** | PostgreSQL et MariaDB (sur l'hôte ou dans Docker) : une page par base de données avec tables, données modifiables, structure, concepteur de tables, console SQL et utilisateurs, plus des dumps manuels (les copies automatiques sont dans **Sauvegardes**). |
| **Conteneurs et services** | Docker, stacks Compose, un **catalogue de 16 conteneurs prêts à installer**, suppression et nettoyage ; services systemd, catalogue et mises à jour du système. |
| **Domaines et SSL** | Domaine principal (Cloudflare ou wildcard), **Cloudflare Tunnel** pour les serveurs sans IP publique, liens publics temporaires, sous-domaines en une étape, Let's Encrypt et wildcard. Montre et route les domaines des proxys déjà installés (Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy, Cloudflare Tunnel). |
| **Réseau et pare-feu** | UFW et firewalld, ports exposés, Fail2ban et une **configuration recommandée** qui analyse le serveur. |
| **Console** | Un vrai terminal et un navigateur de fichiers façon SFTP. |
| **Sauvegardes** | Copies chiffrées et incrémentales vers le cloud, un autre disque ou un autre serveur, avec clé de récupération, restauration et test de restauration (voir [Sauvegardes](#sauvegardes)). |
| **Réglages** | Général (dont la **langue de l'interface** : portugais du Portugal et du Brésil, anglais, espagnol, français, allemand), apparence et marque, écran du serveur, **Mises à jour du panneau**, **Sauvegardes du panneau**, **Réseau privé**, **App Vigil** (installation et appairage), Utilisateurs et 2FA, Sécurité et sessions, GitHub, journal d'audit et installation. |

### Interface

Design inspiré des recommandations d'Apple (verre liquide sur la navigation, contenu facile à lire). La barre latérale se réduit à des icônes, s'étend au survol ou au focus clavier et peut être épinglée.

### Langues

L'interface existe en **anglais (par défaut), portugais (Portugal et Brésil), espagnol, français et allemand**. L'installateur demande la langue et chaque personne peut la changer sur l'écran de connexion ou dans **Réglages → Général** ; le choix reste dans le navigateur, où se fait la traduction. L'anglais et le portugais couvrent tout le panneau ; dans les autres langues, ce qui manque s'affiche en anglais.

### Graphiques en direct

Les courbes sont fluides, avec dégradé, grille et axes. Quand un nouvel échantillon arrive, la courbe **glisse** vers la gauche et la pointe s'allonge, comme un moniteur en temps réel, sans rechargement ni scintillement.

### Optimisation des performances et de la sécurité

Des profils prêts à l'emploi (Équilibré, Sites et API, Bases de données, Sécurité maximale), une recherche, des filtres et des **valeurs modifiables avec un curseur**. Chaque réglage affiche la valeur actuelle et la valeur recommandée, s'applique sans redémarrage et peut être annulé individuellement.

![Version précédente : l'onglet Optimisation du serveur avec le score d'optimisation, les quatre profils et les réglages avec curseurs](../screenshots/02-ajustes.jpg)

### Pare-feu avec configuration recommandée

Une note de A à D, l'état de chaque couche (pare-feu, politique, SSH, panneau, Fail2ban, ports et noyau) et des recommandations par catégorie. L'accès SSH est toujours garanti avant l'activation du blocage, et le panneau refuse les règles qui vous enfermeraient dehors.

![Version précédente : la fenêtre de configuration recommandée du pare-feu avec sa note, l'état de chaque couche et les règles recommandées](../screenshots/04-firewall-recomendada.jpg)

### Console : terminal et SFTP

Un terminal complet dans le navigateur (couleurs, `vim`, `htop`, historique) avec **copier et coller au clic droit**. Il demande votre mot de passe, s'ouvre en root ou sous un autre utilisateur, est audité et se ferme de lui-même après 20 minutes sans frappe au clavier. L'onglet **Fichiers** parcourt tous les dossiers, crée des dossiers, envoie, télécharge, renomme et supprime.

![Version précédente : la console du serveur avec un terminal ouvert sur une machine virtuelle de test](../screenshots/10-consola.jpg)

![Version précédente : le navigateur de fichiers du serveur listant les dossiers racine](../screenshots/11-ficheiros.jpg)

### Maintenance, tâches planifiées, accès SSH et disponibilité

| | |
|---|---|
| ![Version précédente : l'onglet Maintenance](../screenshots/05-manutencao.jpg) **Maintenance :** espace par dossier et nettoyage sûr des caches, journaux et images Docker. | ![Version précédente : l'onglet Tâches planifiées](../screenshots/06-tarefas.jpg) **Tâches planifiées :** cron avec des horaires en langage clair et un journal de chaque exécution. |
| ![Version précédente : l'onglet Accès SSH](../screenshots/07-acessos.jpg) **Accès SSH :** utilisateurs avec clé uniquement et désactivation de la connexion par mot de passe, avec des garde-fous contre le blocage. | ![Version précédente : l'onglet Disponibilité](../screenshots/08-disponibilidade.jpg) **Disponibilité :** surveillance des sites et des ports avec alertes par e-mail ou Telegram (elle se trouve maintenant dans **Supervision → Disponibilité** ; les trois autres sont des onglets de **Serveur**). |

### Sécurité de l'accès au panneau

Dans **Réglages → Sécurité et sessions** (carte *Accès au panneau*), vous choisissez comment le panneau est joint : **Tunnel SSH uniquement** (sécurité maximale, le port du panneau, 8095 par défaut, ne répond pas sur le réseau) ou **Accès direct autorisé**. Un réseau privé configuré dans **Réglages → Réseau privé** ouvre aussi le panneau par ce réseau, sauf si vous le désactivez à cet endroit. La connexion est toujours obligatoire, les sessions sont listées et peuvent être fermées, et la double authentification est disponible pour chaque utilisateur.

![Version précédente : Réglages, Sécurité et sessions, avec les options Tunnel SSH uniquement et Accès direct](../screenshots/09-acesso-painel.jpg)

### Visite guidée

Le bouton boussole en haut ouvre une **visite complète** : tout le panneau, chaque page et sous-page, et chaque fenêtre (assistants, formulaires, pare-feu, console, journal des opérations), avec une mise en évidence animée et l'explication de chaque bouton, icône et couleur. Dans n'importe quelle fenêtre, un bouton **?** explique ce que vous regardez.

![Version précédente : une étape de la visite guidée mettant en évidence l'indicateur CPU en direct de la vue d'ensemble](../screenshots/12-tour.jpg)

## Configuration des projets, bases de données et ASP.NET

**Vue d'ensemble du projet.** L'onglet *Résumé* d'un projet commence par une carte *Opération du projet* : le dernier déploiement, le résultat du certificat lors du dernier audit de l'onglet *Sécurité* du projet (sans lancer de nouvelle vérification) et depuis combien de temps la dernière sauvegarde générale incluant les sites s'est terminée (avec un lien vers **Sauvegardes**).

**Variables (.env).** Chaque projet a un onglet **Environnement** : ajoutez une variable, collez ou envoyez un `.env`, générez un secret sur le serveur, supprimez ou remplacez. Vous pouvez aussi le remplir dans l'assistant de création, avant le premier déploiement. Le fichier reste sur le serveur (`shared/.env`, mode 600, appartenant à l'utilisateur isolé du projet) et les valeurs ne sont jamais renvoyées au navigateur. Les builds ne reçoivent que les préfixes publics de frontend (`VITE_`, `REACT_APP_`, `NEXT_PUBLIC_`, `NUXT_PUBLIC_`, `PUBLIC_`) ; tout ce qui porte ces préfixes est visible des visiteurs. `PORT`, `HOST`, `NODE_ENV`, `ASPNETCORE_URLS`, `PATH`, `HOME`, `LD_PRELOAD` et `LD_LIBRARY_PATH` sont gérés par le panneau.

**Base de données.** Dans le même onglet, **Créer une base de données** met en place MariaDB ou PostgreSQL avec un compte dédié et écrit `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DATABASE_URL` et `ConnectionStrings__Default`. Utilisez un préfixe (`TIM_`) pour une deuxième base de données : ses variables portent le préfixe (`TIM_DB_HOST`, …), la chaîne de connexion devient `ConnectionStrings__Tim` et `DATABASE_URL` n'est écrit que pour la base sans préfixe. **Importer .sql** accepte un export `.sql` ou `.sql.gz`, ou un fichier SQL du dépôt.

**ASP.NET.** Un dépôt avec un `.csproj` est publié avec `dotnet publish` et tourne comme un service derrière Nginx, seul ou à côté d'un frontend (`frontend/` + `backend/`). L'application écoute sur `ASPNETCORE_URLS`, lit ses secrets dans l'environnement (`ConnectionStrings__Default`) et la version du SDK visée par le projet est installée si elle manque.

**Projets sur le même serveur.** **Lier à un autre projet** écrit l'adresse d'un autre projet dans le `.env` : utilisez l'adresse publique pour tout ce que le navigateur exécute, et l'adresse interne `http://127.0.0.1:port` uniquement pour les requêtes faites côté serveur. **Tester les liens** vérifie chaque adresse et chaque base de données depuis le serveur. **Serveur → Maintenance → Vérifier ASP.NET** compile et lance une application d'essai pour prouver que le serveur est prêt.

**Amener ici un domaine en production.** 1. Créez le projet et remplissez son `.env`. 2. Créez la base de données et importez les données. 3. Déployez et vérifiez. 4. Activez le Cloudflare Tunnel, puis **Domaines et SSL → Enregistrements hors du tunnel → Déplacer vers ce serveur** pour ce nom (**Inclure le domaine principal** pour le site principal). L'enregistrement précédent est conservé et peut être restauré. Aucune IP publique ni aucun port ouvert ne sont nécessaires : les visiteurs n'atteignent le serveur qu'à travers Cloudflare.

## Sauvegardes

Sur la page **Sauvegardes** (menu principal, sous *Système*), vous connectez une ou plusieurs destinations, le tout depuis le panneau :

- **Cloud :** pour **Google Drive, Dropbox, OneDrive et Box**, vous vous connectez sur la page officielle du fournisseur et choisissez le dossier. **MEGA, Amazon S3 et compatibles, Backblaze B2, Nextcloud/WebDAV** et tout service rclone sont aussi disponibles.
- **Un autre disque :** le panneau liste les disques du serveur, monte celui que vous choisissez (à nouveau à chaque démarrage) et vous laisse choisir le dossier. Il ne formate jamais de disque.
- **Un autre serveur :** par **SFTP**.

Choisissez ce qui est inclus (bases de données, volumes, sites, configuration Nginx, données du panneau et dossiers), la planification et la rétention, ou sauvegardez sur-le-champ. Seules les modifications sont envoyées, compressées et chiffrées (restic). **Exportez la clé de sauvegarde et gardez-la hors du serveur :** sans elle, rien ne peut être restauré. Le panneau n'a pas accès à `/home` ni à `/root`.

Chaque carte de destination affiche son espace : la taille des copies de ce serveur, l'espace utilisé au total sur le compte et l'espace libre. Il est lu avec `rclone about` et `rclone size`, conservé une heure et mesuré à nouveau après chaque copie réussie, et la carte prévient quand le compte est plein à plus de 90 %. Un cloud lent ne fait pas échouer une copie : la première vérification de la destination réessaie, et restic attend rclone jusqu'à 5 minutes (Google Drive peut mettre ce temps à lister un gros dossier).

## Réseau privé

Dans **Réglages → Réseau privé** (groupe *Accès et sécurité*), vous connectez le serveur à un réseau privé entre vos appareils : Tailscale (recommandé), NetBird, ZeroTier, le réseau local, ou un autre VPN (WireGuard, Headscale, etc.) avec ses plages d'adresses. Rien n'est ouvert sur internet.

**Tailscale en quatre étapes.**

1. Saisissez si vous le souhaitez un nom pour ce serveur dans le tailnet, puis appuyez sur **Se connecter à Tailscale**. Cela fait ce que fait `tailscale up` dans un terminal : le panneau installe Tailscale avec le script officiel s'il manque et affiche le lien de connexion `login.tailscale.com/a/…` avec un QR code.
2. Ouvrez le lien sur n'importe quel appareil et connectez-vous avec votre compte Tailscale (Google, Microsoft, GitHub ou e-mail). La page se rafraîchit d'elle-même dès que le serveur est sur le tailnet.
3. Pour le HTTPS, activez **MagicDNS** et **HTTPS Certificates** sur la page **DNS** de la console d'administration de Tailscale, puis activez **HTTPS sur le tailnet** (Tailscale Serve). **Ouvrir le panneau** affiche alors `https://<host>.<tailnet>.ts.net`, joignable uniquement à l'intérieur du tailnet.
4. Installez Tailscale sur votre téléphone et votre ordinateur et connectez-vous au même tailnet.

Sans navigateur, utilisez plutôt une clé d'authentification : créez-la dans `login.tailscale.com` → **Settings → Keys** et collez-la sous *Utiliser une clé d'authentification* ; la clé passe par un fichier que seul le panneau peut lire, jamais par la ligne de commande. L'installateur propose la même chose (`XDC_TAILSCALE_AUTHKEY` ; `XDC_TAILSCALE=0` la saute), et un serveur installé sans elle peut rejoindre le réseau plus tard depuis cette page.

**Ce qui passe par le réseau privé.** Le panneau : une fois un réseau configuré, il s'ouvre par celui-ci, avec la connexion et la vérification en deux étapes ; désactivez-le pour garder le tunnel SSH uniquement. L'app Vigil : elle ne fonctionne que par ce réseau (voir [App Vigil](#app-vigil)).

## App Vigil

Dans **Réglages → App Vigil**, vous appairez ce serveur avec [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server), l'app compagnon pour l'ordinateur et le téléphone (un prototype, en développement). Seuls les administrateurs peuvent appairer des appareils, et seulement avec la vérification en deux étapes activée sur leur compte.

1. **Installer l'app.** L'appairage commence par demander si le téléphone a déjà Vigil. Sinon, la fenêtre d'installation affiche un QR code qui télécharge l'APK Android directement depuis la dernière version de Vigil publiée sur GitHub (le fichier ne passe jamais par le panneau), et des boutons de téléchargement pour Windows (`Vigil-Setup-x64.exe`) et macOS (`Vigil-macOS.dmg`). Ce sont des prototypes non signés : sous Windows, choisissez *Informations complémentaires → Exécuter quand même* ; sous macOS, faites glisser Vigil dans Applications et ouvrez-le la première fois avec clic droit → *Ouvrir*. L'iPhone viendra dans une phase ultérieure. Si aucune version n'est encore publiée, le panneau le dit au lieu d'afficher des liens cassés.
2. **Appairer un téléphone.** Saisissez votre mot de passe et le code à 6 chiffres de la vérification en deux étapes, choisissez l'accès de l'appareil (opérateur, ou administrateur, qui peut aussi ouvrir des tunnels temporaires et autoriser des ordinateurs), puis scannez le QR code avec Vigil. Vous ne saisissez aucune adresse : le code transporte l'adresse de ce serveur sur le réseau privé (voir ci-dessous). Le code est à usage unique et valable 120 secondes. Les deux écrans affichent ensuite le même code à 6 chiffres, et vous l'approuvez dans le panneau. Seul l'administrateur qui a créé le code peut l'approuver, et une session ouverte depuis Vigil ne peut pas appairer d'autres appareils.
3. **Appairer un ordinateur sans téléphone.** Choisissez l'option ordinateur : après les mêmes vérifications, le panneau affiche le code d'appairage sous forme de texte à copier et coller dans l'app de bureau Vigil, valable 5 minutes, suivi de la même approbation à 6 chiffres.

**Réseau privé.** Vigil n'atteint ce panneau que par le [réseau privé](#réseau-privé) du serveur, et le téléphone et l'ordinateur doivent aussi s'y trouver. L'adresse placée dans le code est l'adresse de ce serveur sur ce réseau (avec Tailscale, `https://<host>.<tailnet>.ts.net` quand le HTTPS est activé, sinon `http://<100.x>:8095`), et l'appairage est refusé tant que le réseau n'est pas prêt. Les requêtes de Vigil venant de n'importe où ailleurs, internet public compris, sont refusées même signées. La page de l'app Vigil affiche l'état du réseau et renvoie à l'onglet *Réseau privé*.

Les appareils appairés sont listés sur la même page et peuvent être révoqués immédiatement ; révoquer un téléphone révoque aussi les ordinateurs qu'il a autorisés. **Type de machine** définit l'image que Vigil affiche pour ce serveur (Mac mini, iMac, portable, mini PC, Raspberry Pi, NAS, VPS, cloud et plus encore) : le panneau le détecte à partir de ce que le système expose déjà, rien ne quitte la machine, et vous pouvez le corriger. Chaque action de Vigil figure dans le journal d'audit. Le protocole complet se trouve dans [vigil-pairing.md](../vigil-pairing.md) (en anglais).

**Diagnostic d'accès.** La carte *Diagnostic d'accès* affiche l'adresse privée de ce serveur, le domaine publié, si le connecteur Cloudflare tourne, si la fenêtre d'accès est ouverte, le dernier contact authentifié et le dernier accès refusé. *Adresse du tunnel Vigil* définit le domaine Cloudflare et l'adresse (par défaut `vigil.<votre domaine>`) du tunnel temporaire qu'un appareil administrateur peut ouvrir depuis l'app (de 5 à 120 minutes ; **Fermer maintenant** le ferme plus tôt), et si l'app demande un code à 4 ou 6 chiffres ou le laisse facultatif. Le résumé affiché par l'app inclut, pour chaque projet, le dernier déploiement et l'état du dernier redémarrage, et l'onglet *Résumé* de chaque projet a un raccourci *Diagnostic Vigil* vers cette page.

## Domaines, proxys et pare-feu

**Domaines et SSL → Sur ce serveur** liste les domaines que le serveur sert déjà par Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy ou un tunnel Cloudflare, avec la cible, le dossier sur le serveur, le certificat et l'état du DNS. **Router un domaine** connecte un domaine à un conteneur, un port, un dossier ou une autre adresse, par le Nginx du système ou par Nginx Proxy Manager (avec son compte connecté ; le mot de passe est stocké chiffré). Apache, Caddy et les tunnels créés hors du panneau sont en lecture seule.

Dans **Réseau et pare-feu → Pare-feu**, « Qui peut atteindre chaque service » affiche chaque port utilisé et vous permet de l'ouvrir à tous, au réseau local, à votre adresse uniquement, ou de le fermer. SSH et votre propre accès au panneau ne sont jamais coupés. Les ports publiés par Docker contournent le pare-feu et sont signalés.

## Adapter le panneau à votre serveur

**Serveur → Matériel** affiche ce que le panneau a reconnu (distribution, machine virtuelle ou physique, Docker, proxy, pare-feu, capteurs, moniteur) et ce qui manque. Sur les Mac Intel avec la puce T2 (comme le Mac mini de 2018), vous devez autoriser le démarrage externe et assouplir le démarrage sécurisé depuis la récupération macOS ; le Wi-Fi, le Bluetooth, le son et les ventilateurs peuvent nécessiter le projet [t2linux](https://t2linux.org). L'installateur empêche la mise en veille sur les ordinateurs sans batterie.

Si le serveur n'a pas d'IPv4 publique sur une carte réseau (derrière un routeur), le panneau demande à `https://1.1.1.1/cdn-cgi/trace` quelle est son adresse publique. Définissez `XDC_NO_PUBLIC_LOOKUP=1` ou `XDC_PUBLIC_IPS` pour l'éviter.

## Écran d'état sur le moniteur du serveur

Avec un moniteur branché directement sur le serveur, une page graphique en plein écran apparaît à chaque démarrage, sans connexion, avec le même aspect que le panneau : **le logo et le nom que vous avez définis dans le panneau**, l'horloge, le CPU, la mémoire, le disque et le réseau avec graphiques, la santé du système, les disques, les processus, les sites et les surveillances, les services, les avertissements, les sauvegardes et comment atteindre le panneau. C'est une page en lecture seule qui suit les données en direct toutes les 2 secondes et s'adapte à toute résolution (de 1366×768 à 4K). Par défaut, elle fait défiler trois pages (vue d'ensemble, graphiques et détail, et visites avec capteurs et stockage) ; dans **Réglages → Écran du serveur**, vous choisissez les pages, le thème, la langue et la rotation. Elle tourne dans un Chromium en mode kiosque (le compositeur `cage`), tous deux installés par l'installateur ; si la distribution n'a pas de Chromium, elle se rabat sur la console texte. La page n'est servie que sur `127.0.0.1:8096`, jamais sur le réseau. Sans bureau, elle prend tty1 (`Alt+F2` ouvre une invite de connexion) ; avec un bureau, elle utilise tty11 (`Ctrl+Alt+F1` ou `F2` ramène au bureau). `sudo xdc-screen enable [auto|browser|text|window]`, `disable` ou `status` ; `enable window` ouvre plutôt une fenêtre après la connexion ; `enable text` force la console texte ; installez sans elle avec `XDC_SCREEN=0`. `sudo xdc-screen fit` s'adapte au moniteur connecté (il se lance de lui-même quand vous branchez ou changez de moniteur). Options dans `/etc/xdc-panel/panel.env` : `XDC_SCREEN_THEME` (azul, indigo, esmeralda, ambar, rubi, claro), `XDC_KIOSK_SCALE` et `XDC_KIOSK_FLAGS`.

## Sauvegardes du panneau

Dans **Réglages → Sauvegardes du panneau**, vous créez, téléchargez et restaurez des copies de la base de données du panneau (comptes, réglages, projets, domaines), de la clé de chiffrement, de la marque et, en option, des fichiers partagés des sites (les fichiers de plus de 200 Mo sont exclus). Elles peuvent être protégées par mot de passe (chiffrées, 8 caractères minimum). Une copie est faite automatiquement avant chaque mise à jour du panneau et les 8 plus récentes sont conservées. Ce ne sont pas les copies du code du panneau décrites plus bas.

## Mises à jour du panneau

Le panneau consulte le dépôt public en arrière-plan : toutes les 5 minutes sans compte, toutes les 30 secondes avec un compte GitHub lié (il utilise l'ETag pour ménager la limite de débit de GitHub). Si vous désactivez *Vérifier automatiquement et notifier*, c'est l'intervalle choisi dans *Vérifier toutes les* qui s'applique. Quand il y a du nouveau, **Mise à jour du panneau disponible** apparaît avec la liste des changements, et rien n'est installé sans votre accord, sauf si vous activez l'installation automatique (ci-dessous). Quand vous acceptez :

1. il vérifie qu'il reste au moins 128 Mio libres dans le dossier de données et dans le dossier du panneau ;
2. il télécharge le commit exact et **le refuse s'il manque les signatures de l'auteur**, sans toucher à rien de ce qui tourne ;
3. il fait une copie des données du panneau (les **Sauvegardes du panneau** ci-dessus) ; **s'il ne peut pas la faire, la mise à jour est annulée** ;
4. il sauvegarde le code, en gardant les 3 copies de code les plus récentes, et remplace uniquement `server/`, `web/`, `scripts/`, `requirements.txt` et les fichiers de licence et de documentation ;
5. il installe les nouvelles dépendances, teste le démarrage, redémarre, et **si quelque chose échoue, il restaure la sauvegarde du code de lui-même**.

**Les données, sites, domaines, bases de données et réglages ne sont jamais touchés.** Dans *Réglages → Mises à jour du panneau*, vous pouvez revenir à une version précédente en un clic ou, sur le serveur, relancer la commande d'installation, qui fait la même chose. La même page définit la source des mises à jour :

- **Commits de la branche** (par défaut) : suit la branche indiquée, `main` par défaut ; chaque commit accepté est une nouvelle version.
- **Versions stables de GitHub** : suit la dernière version publiée sur GitHub (ni brouillon ni préversion) dont l'étiquette a la forme `vX.Y.Z`, et installe le commit de cette étiquette.

*Installer automatiquement* est facultatif et désactivé par défaut : une fois activé, une mise à jour en avance sur la version installée est installée par le panneau lui-même (uniquement sur un serveur Linux où le panneau tourne comme service systemd), une fois par version et sans les versions que vous avez refusées.

Le numéro de version s'affiche dans le pied de page et dans *Réglages → Mises à jour du panneau*. Mettre à jour depuis le panneau ne modifie ni l'unité systemd ni `panel.env` ; si une version les modifie, le [CHANGELOG](../../CHANGELOG.md) (en anglais) le dit et il suffit de relancer la commande d'installation.

## Configuration

Fichier `/etc/xdc-panel/panel.env` (ensuite : `sudo systemctl restart xdc-panel`) :

| Variable | Défaut | Description |
|---|---|---|
| `XDC_PORT` | `8095` | Port du panneau. |
| `XDC_BIND` | `0.0.0.0` | Adresse d'écoute. L'accès réel se contrôle dans Réglages → Sécurité et sessions (tunnel SSH uniquement par défaut). |
| `XDC_LANG` | `en` | Langue par défaut du panneau et de l'écran du serveur (`en`, `pt`, `pt-br`, `es`, `fr`, `de`) ; définie par l'installateur. |
| `XDC_CONSOLE_USER` | `xdcadmin` | Compte Linux utilisé par le terminal du panneau (sans mot de passe ni clé SSH). |
| `XDC_BROWSE_ROOTS` | — | Dossiers proposés par le navigateur de dossiers du panneau, séparés par `:`. |
| `XDC_ORIGIN` / `XDC_SECURE_COOKIE` | — / `0` | Pour publier derrière HTTPS (`scripts/nginx-panel.conf.example`). |
| `XDC_DATA` | `/var/lib/xdc-panel` | Données du panneau (0700). |
| `XDC_SITES`, `XDC_APIS`, `XDC_WWW`, `XDC_STACKS` | `/srv/xdc/…` | Dossiers gérés. |
| `XDC_PUBLIC_IPS` | détectée | IP publique (liste séparée par des virgules), si derrière un NAT. |
| `XDC_TRUSTED_PROXY` | — | `cloudflare` quand le panneau se trouve derrière un Cloudflare Tunnel sur cette machine : utilise `CF-Connecting-IP` comme adresse du visiteur (uniquement pour les requêtes qui viennent de cette machine). |
| `XDC_CF_ACCESS_TEAM` / `XDC_CF_ACCESS_AUD` / `XDC_CF_ACCESS_USERS` | — | Connexion par **Cloudflare Access** : le panneau vérifie le jeton signé de Cloudflare (signature, émetteur, application et expiration) et ouvre la session de l'utilisateur du panneau associé à l'e-mail (`email=user,*=user`). Désactivé tant que les trois ne sont pas définis. |
| `XDC_ORIGIN` | — | Peut lister plusieurs origines séparées par des virgules (par exemple l'adresse publique et `http://127.0.0.1:8095`). |
| `XDC_SCREEN_SERVICES` | liste par défaut | Services sur l'écran du moniteur, groupés : `E-mail=postfix+dovecot,Tunnel=cloudflared`. Les unités en échec s'affichent toujours. |
| `XDC_SCREEN_DISK_LABELS` / `XDC_SCREEN_MAX_SITES` | — / 30 | Noms d'affichage des points de montage (`/srv/nas=NAS`) et nombre de domaines que l'écran vérifie. |
| `XDC_SCREEN_BACKUPS` / `XDC_SCREEN_TRAFFIC` | — | Fichiers JSON écrits par vos propres scripts : sauvegardes faites hors du panneau, et visites, événements de sécurité, file d'attente du courrier et santé des disques. La troisième page du moniteur (visites, capteurs, stockage) lit les journaux Nginx, sauf si `XDC_SCREEN_TRAFFIC` est défini. |

## Sécurité

- Par défaut, il ne répond que par un **tunnel SSH** ; l'accès direct est facultatif et demande votre mot de passe, et un réseau privé (Tailscale et autres) peut aussi l'ouvrir.
- Cookie HttpOnly, CSRF, tentatives limitées, 2FA et rôles (admin, opérateur, lecture seule). La console, les fichiers du serveur et le redémarrage sont réservés aux administrateurs.
- Les commandes sont toujours des listes d'arguments (jamais un shell) et les opérations passent par une file d'attente auditée. Dans *Réglages → Journal d'audit*, vous pouvez exporter l'historique complet (CSV) pour le garder hors du serveur.
- Liste des changements par version dans le [CHANGELOG.md](../../CHANGELOG.md) (en anglais).
- Les sites et API tournent sous des utilisateurs système isolés ; les builds ne tournent jamais en root.
- Les jetons, mots de passe SMTP et secrets 2FA sont chiffrés au repos ; la clé se trouve hors de la base de données.
- Les erreurs d'opération sont expliquées avec la cause réelle et ce qu'il faut faire.

<br/>

<img src="../assets/v1/footer-fr.svg" width="100%" alt="XDC Keel par X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>

<p align="center"><sub><a href="README.md">Retour au README</a> · © 2026 X Delta Core</sub></p>
