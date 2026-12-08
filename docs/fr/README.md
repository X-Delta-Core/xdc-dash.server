<p align="center"><a href="../../README.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/README.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/README.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/README.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<img src="../assets/v1/lang-fr-on.svg" height="34" alt="Français (current)"/>&nbsp;<a href="../de/README.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<div align="center">

<img src="../assets/v1/header-fr.svg" width="100%" alt="XDC Keel — panneau de gestion pour serveurs Linux, installé sur la machine elle-même. Il ne modifie jamais rien sans votre confirmation."/>

<br/><br/>

<a href="#installer"><img src="../assets/v1/btn-install-fr.svg" height="46" alt="Installer"/></a>&nbsp;
<a href="#fonctionnalites-en-action"><img src="../assets/v1/btn-features-fr.svg" height="46" alt="Fonctionnalités"/></a>&nbsp;
<a href="#modele-de-securite"><img src="../assets/v1/btn-security-fr.svg" height="46" alt="Sécurité"/></a>

</div>

> **État : version 0.9.1 (phase 0.x).** Il fonctionne et il est utilisé, mais il évolue encore vite et peut changer d'une version à l'autre. La version 1.0 arrivera quand l'installateur et les mises à jour auront été validés sur plusieurs distributions. Les changements de chaque version sont dans le [CHANGELOG](../../CHANGELOG.md) (en anglais).
>
> **Nouveau nom.** XDC Keel est le nouveau nom de XDC Control, et le dépôt s'appelle désormais [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server) ; l'ancienne adresse `xdc-dash.server` redirige ici. Le service (`xdc-panel`), les dossiers (`/opt/xdc-panel`, `/var/lib/xdc-panel`, `/etc/xdc-panel`) et toutes les commandes ci-dessous gardent leurs noms. Les installations existantes n'ont rien à faire : elles passent d'elles-mêmes à la nouvelle adresse lors de leur prochaine mise à jour.

<a name="ce-que-cest"></a>
<img src="../assets/v1/sec-01-fr.svg" width="100%" alt="01 — Ce que c'est"/>

**XDC Keel est un panneau de gestion pour un serveur Linux, installé sur ce même serveur.** Il affiche la machine en temps réel, déploie sites et applications directement depuis GitHub, gère les domaines et le HTTPS, les bases de données, les conteneurs et le pare-feu, sauvegarde tout, et ouvre un terminal et un navigateur de fichiers dans votre navigateur. Il tourne comme un seul service léger sur la machine qu'il gère, ne s'ouvre par défaut que par un tunnel SSH et ne modifie jamais rien sans votre confirmation.

Il s'adresse à celles et ceux qui gèrent leur propre serveur Linux, qu'il s'agisse d'un VPS loué ou d'une machine à la maison ou au bureau derrière un routeur, et qui veulent un seul endroit pour le surveiller, y publier et le garder sûr, sans le confier à un service extérieur.

<a name="fonctionnalites-en-action"></a>
<img src="../assets/v1/sec-02-fr.svg" width="100%" alt="02 — Fonctionnalités en action"/>

<sub>Enregistré sur une instance locale de développement, avec des données de démonstration uniquement : le nom de la machine, les adresses et les comptes sont remplacés par des valeurs de démonstration, et le nom de marque est réglé sur XDC Keel dans les Réglages. Cette instance tourne sous Windows, donc les fonctions qui ont besoin de Linux (le moteur de pare-feu, Docker, le terminal) affichent leur état vide. L'interface enregistrée est en anglais.</sub>

<img src="../assets/v1/flow-install-fr.svg" width="100%" alt="01 — Installation et première connexion. L'installateur tourne sur le serveur ; la première visite crée l'administrateur avec la clé d'installation. Installateur rejoué, connexion enregistrée."/>

<img src="../assets/v1/flows/installer.gif" width="100%" alt="Relecture de l'installateur : la commande curl lance install.sh, la langue est choisie, puis les étapes apparaissent : préparation du système, récupération du dépôt, installation des dépendances Python, création du compte de la console, application des optimisations sûres, démarrage du service et mise en place de l'écran d'état, pour finir sur ALL SET — DASHBOARD RUNNING, la commande du tunnel SSH, l'adresse à ouvrir et la clé d'installation."/>
<sub>L'installateur tourne sur un serveur Linux, donc cette partie est une relecture et non un enregistrement d'écran : <code>docs/brand/tools/record_installer.py</code> dessine un terminal avec les messages qu'affiche <code>scripts/install.sh</code> lors d'une première installation, et refuse de générer l'image si le script ne les affiche plus. La sortie des gestionnaires de paquets entre les étapes est omise ; l'utilisateur, l'adresse et la clé d'installation sont des valeurs de démonstration.</sub>

<img src="../assets/v1/flows/first-login.gif" width="100%" alt="Première connexion : l'écran d'installation demande un nom d'utilisateur, deux fois le mot de passe et la clé d'installation, puis crée l'administrateur et ouvre la vue d'ensemble."/>

<img src="../assets/v1/flow-overview-fr.svg" width="100%" alt="02 — Vue d'ensemble et supervision. Graphiques en direct du CPU, de la mémoire, du disque et du réseau, qui défilent à chaque nouvel échantillon."/>

<img src="../assets/v1/flows/overview-monitoring.gif" width="100%" alt="Vue d'ensemble : cartes CPU, mémoire, disque, réseau, swap et sites avec graphiques en direct, la plage de temps passée à une heure, puis plus bas les panneaux processeur, mémoire, trafic réseau, disque et serveur prêt."/>

<img src="../assets/v1/flow-deploy-fr.svg" width="100%" alt="03 — Déployer depuis GitHub. Collez un dépôt, vérifiez l'accès, laissez le panneau détecter la stack et choisissez comment y accéder."/>

<img src="../assets/v1/flows/deploy-github.gif" width="100%" alt="Assistant de nouveau projet : un dépôt GitHub public est collé et vérifié, le panneau détecte un site HTML statique, le projet est nommé, l'accès par IP et port du serveur est choisi, et les étapes d'exécution et de vérification sont affichées. L'enregistrement s'arrête avant la création du projet."/>

<img src="../assets/v1/flow-domains-fr.svg" width="100%" alt="04 — Domaines et HTTPS. Domaines principaux, certificats, les domaines déjà servis sur le serveur et le guide du jeton Cloudflare."/>

<img src="../assets/v1/flows/domains-https.gif" width="100%" alt="Domaines et SSL : les onglets Sur ce serveur, Certificats et Domaines principaux, la fenêtre Connecter un domaine principal avec Cloudflare ou un autre fournisseur DNS, et le guide qui explique comment créer le jeton Cloudflare."/>

<img src="../assets/v1/flow-firewall-fr.svg" width="100%" alt="05 — Pare-feu et Docker. Score de protection, surface exposée et actions recommandées ; Docker s'installe depuis le panneau."/>

<img src="../assets/v1/flows/firewall-docker.gif" width="100%" alt="Réseau et pare-feu : score de protection, état du pare-feu, ports publics et connexions, puis les actions recommandées, la surface exposée, les sources les plus actives et les bannissements ; la page Conteneurs propose ensuite d'installer Docker."/>

<img src="../assets/v1/flow-console-fr.svg" width="100%" alt="06 — Terminal web et fichiers. Un vrai terminal et un navigateur de fichiers dans le navigateur, pour les administrateurs, consignés dans le journal d'audit. Captures de la 0.9."/>

<table><tr>
<td width="50%"><img src="../screenshots/10-consola.jpg" width="100%" alt="Version précédente : la console du serveur avec un terminal ouvert sur une machine virtuelle de test"/></td>
<td width="50%"><img src="../screenshots/11-ficheiros.jpg" width="100%" alt="Version précédente : le navigateur de fichiers du serveur listant les dossiers racine"/></td>
</tr></table>
<sub>Le terminal et le navigateur de fichiers ont besoin de Linux, ils sont donc montrés par des captures prises sur une machine virtuelle de test.</sub>

<img src="../assets/v1/flow-backups-fr.svg" width="100%" alt="07 — Sauvegardes. Moteur de sauvegarde, tâches automatiques et destinations : un disque local, un autre serveur ou le cloud."/>

<img src="../assets/v1/flows/backups.gif" width="100%" alt="Sauvegardes : état de la protection, le moteur restic et rclone, les tâches automatiques, les destinations, la récupération avec une clé existante, les dumps de bases de données et le test de restauration automatique, puis la fenêtre pour choisir une destination locale, un serveur distant ou le cloud."/>

<a name="tout-ce-quil-gere"></a>
<img src="../assets/v1/sec-03-fr.svg" width="100%" alt="03 — Tout ce qu'il gère"/>

<p>
<img src="../assets/v1/feat-overview-fr.svg" width="49%" alt="Vue d'ensemble et supervision : CPU, mémoire, disque, réseau et charge en graphiques en direct, alertes et visites des sites."/>
<img src="../assets/v1/feat-server-fr.svg" width="49%" alt="Serveur : processus, matériel, profils de réglage, maintenance, tâches planifiées, accès SSH et disponibilité."/>
</p>
<p>
<img src="../assets/v1/feat-sites-fr.svg" width="49%" alt="Sites et apps : statiques, Node.js, PHP, Python, Docker et ASP.NET depuis GitHub, avec retour arrière."/>
<img src="../assets/v1/feat-apis-fr.svg" width="49%" alt="API protégées : passerelle avec clés, portées, limites de débit et isolement par utilisateur."/>
</p>
<p>
<img src="../assets/v1/feat-db-fr.svg" width="49%" alt="Bases de données : PostgreSQL et MariaDB avec tables, console SQL, utilisateurs et sauvegardes planifiées."/>
<img src="../assets/v1/feat-containers-fr.svg" width="49%" alt="Conteneurs et services : Docker, stacks Compose, un catalogue de conteneurs prêts à l'emploi et services systemd."/>
</p>
<p>
<img src="../assets/v1/feat-domains-fr.svg" width="49%" alt="Domaines et SSL : Cloudflare ou wildcard, Cloudflare Tunnel, sous-domaines en une étape et Let's Encrypt."/>
<img src="../assets/v1/feat-network-fr.svg" width="49%" alt="Réseau et pare-feu : UFW et firewalld, ports exposés, Fail2ban et une configuration recommandée."/>
</p>
<p>
<img src="../assets/v1/feat-console-fr.svg" width="49%" alt="Console : un vrai terminal et un navigateur de fichiers façon SFTP, audités, réservés aux administrateurs."/>
<img src="../assets/v1/feat-backups-fr.svg" width="49%" alt="Sauvegardes : copies chiffrées et incrémentales avec restic vers le cloud, un autre disque ou un autre serveur."/>
</p>

Chaque domaine, avec ses options, ses limites et ses captures, est décrit dans le **[guide complet](guide.md)** : atteindre un serveur sans IP publique, Cloudflare Tunnel et les autorisations du jeton, les variables et bases de données des projets, ASP.NET, l'écran d'état sur le moniteur du serveur, les sauvegardes du panneau et les réglages de `panel.env`.

| Document | Ce qu'il contient |
|---|---|
| **[Guide](guide.md)** | Chaque domaine du panneau, sa configuration et ses commandes |
| **[Architecture](architecture.md)** | Composants, flux des requêtes, données, sécurité et signatures, mises à jour du panneau, tunnels et protocole d'appairage de [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server), avec schémas |
| **[Design system](design-system.md)** | Couleur, typographie, formes, composants, icônes, états et mouvement, tirés du code de l'interface |
| **[Exigences produit](prd.md)** | Problème, utilisateurs, objectifs, fonctionnalités par domaine, exigences non fonctionnelles, indicateurs et feuille de route |
| **[Protocole d'appairage de Vigil](../vigil-pairing.md)** (en anglais) | Le contrat entre le panneau et l'app [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server) : offre par QR, revendication, confirmation à 6 chiffres, requêtes signées et API des appareils |
| **[Changelog](../../CHANGELOG.md)** (en anglais) · **[Contribuer](CONTRIBUTING.md)** | Toutes les versions depuis la 0.1.0 · comment proposer une amélioration |
| **[Politique de sécurité](SECURITY.md)** | Comment signaler une vulnérabilité en privé, ce qui se passe ensuite et ce qui est couvert |

<a name="prerequis"></a>
<img src="../assets/v1/sec-04-fr.svg" width="100%" alt="04 — Prérequis"/>

| Prérequis | Détail |
|---|---|
| **Système** | Un serveur Linux avec **systemd** |
| **Python** | **3.11 ou plus récent** |
| **Accès** | Un utilisateur avec `sudo`, et SSH depuis votre ordinateur vers le serveur |
| **Validé sur** | **Ubuntu Server 24.04**, dans une machine virtuelle et dans les tests automatiques sur GitHub |
| **Préparé, pas encore validé** | Debian, Fedora, RHEL, Rocky, Alma, Arch et Alpine. Si vous en essayez une, dites-nous comment cela s'est passé |
| **Comptes** | Aucun. Le dépôt est public ; un jeton de lecture n'est nécessaire que pour un miroir ou un fork privé ([guide](guide.md#jeton-de-lecture-dépôts-privés-uniquement)) |

<a name="installer"></a>
<img src="../assets/v1/sec-05-fr.svg" width="100%" alt="05 — Installer"/>

Lancez sur le serveur :

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash
```

L'installateur installe les dépendances, crée l'environnement Python, enregistre le service `xdc-panel`, crée le **compte Linux de la console** (`xdcadmin`, avec sudo, sans mot de passe et sans connexion SSH), applique des optimisations système sûres et vérifie que le panneau répond. Il propose aussi de connecter le serveur à Tailscale, son réseau privé : il demande une clé d'authentification, ou lit `XDC_TAILSCALE_AUTHKEY`, et `XDC_TAILSCALE=0` saute cette étape. Le serveur peut aussi le rejoindre plus tard depuis le panneau, en se connectant à Tailscale dans le navigateur. Si une mise à jour échoue, il **restaure de lui-même la version précédente**. À la fin, il affiche **ALL SET — DASHBOARD RUNNING** (en portugais, « TUDO PRONTO — DASHBOARD ATIVO ») avec la version installée, la commande de redirection de port déjà remplie (utilisateur et IP du serveur), l'adresse à ouvrir et la **clé d'installation**.

Les options comme fixer un commit, ignorer les optimisations système ou choisir un autre port se trouvent dans les [commandes utiles](guide.md#commandes-utiles).

<a name="premiers-pas"></a>
<img src="../assets/v1/sec-06-fr.svg" width="100%" alt="06 — Premiers pas"/>

1. **Ouvrez le tunnel.** Sur votre ordinateur, dans un terminal que vous laissez ouvert :

   ```bash
   ssh -L 8095:127.0.0.1:8095 USER@SERVER-IP
   ```

2. **Créez l'administrateur.** Ouvrez **http://127.0.0.1:8095**, collez la clé d'installation et choisissez un nom d'utilisateur et un mot de passe. La clé est alors supprimée et l'écran d'installation ne réapparaît plus. Pour voir la clé avant de créer l'administrateur : `sudo cat /var/lib/xdc-panel/setup-token`.
3. **Faites la visite guidée.** Le bouton boussole en haut explique chaque page et chaque fenêtre ; dans n'importe quelle fenêtre, le bouton **?** explique ce que vous regardez.
4. **Terminez la liste de contrôle.** **Serveur prêt** indique ce qui manque encore, comme la double authentification sur le panneau, un canal d'alerte testé et une clé de récupération des sauvegardes enregistrée.
5. **Publiez un premier projet.** **Sites et apps → Nouveau projet**, collez un dépôt GitHub et suivez l'assistant (voir l'enregistrement ci-dessus).
6. **Accédez-y de partout.** Sans IP publique, utilisez Tailscale, un lien public temporaire ou Cloudflare Tunnel ([guide](guide.md#accéder-à-votre-serveur-de-partout)).

Vous préférez ouvrir le panneau sans le tunnel ? Dans **Réglages → Sécurité → Accès au panneau**, choisissez *Accès direct* (votre mot de passe est demandé). La connexion reste toujours obligatoire ; le HTTPS et la restriction de votre IP dans le pare-feu sont recommandés. Ou configurez un réseau privé dans **Réglages → Réseau privé** (Tailscale recommandé) : le panneau s'ouvre alors aussi par ce réseau, avec la connexion et la vérification en deux étapes.

<a name="modele-de-securite"></a>
<img src="../assets/v1/sec-07-fr.svg" width="100%" alt="07 — Modèle de sécurité"/>

**Il vit sur votre serveur.** XDC Keel tourne comme un service sur la machine qu'il gère. Il n'y a ni service extérieur ni compte à créer : le panneau, ses données (`/var/lib/xdc-panel`, mode 0700) et ses réglages (`/etc/xdc-panel/panel.env`) restent sur le serveur.

**Par défaut, il ne s'ouvre que par un tunnel SSH.** Le port 8095 ne répond pas sur le réseau tant que vous n'avez pas choisi *Accès direct* dans **Réglages → Sécurité**, qui demande votre mot de passe. Avec un réseau privé configuré dans **Réglages → Réseau privé**, le panneau s'ouvre aussi par ce réseau, avec la connexion et la vérification en deux étapes, sauf si vous le désactivez.

**Il ne modifie jamais rien sans votre confirmation.** Chaque opération passe par une file d'attente auditée, toute action dangereuse demande une confirmation, et les commandes sont toujours exécutées comme des listes d'arguments, jamais à travers un shell. Le journal d'audit peut être exporté (CSV) pour être conservé hors du serveur.

| Couche | Ce qui la protège |
|---|---|
| Connexion | Cookie HttpOnly, protection CSRF, tentatives limitées, double authentification et rôles (admin, opérateur, lecture seule) ; les sessions sont listées et peuvent être fermées |
| Console | Administrateurs uniquement ; elle demande votre mot de passe, est auditée et se ferme d'elle-même après 20 minutes sans frappe au clavier |
| Sites et API | Chacun tourne sous un utilisateur système isolé ; les builds ne tournent jamais en root |
| Secrets | Les jetons, mots de passe SMTP et secrets 2FA sont chiffrés au repos, avec la clé hors de la base de données ; les valeurs du `.env` ne reviennent jamais au navigateur |
| Pare-feu | L'accès SSH est garanti avant l'activation du blocage, et le panneau refuse les règles qui vous enfermeraient dehors |
| Mises à jour | Le commit exact est refusé s'il manque les signatures de l'auteur ; si quelque chose échoue après l'installation, la version précédente est restaurée d'elle-même |

Vous avez trouvé une vulnérabilité ? N'ouvrez pas d'issue publique : envoyez un message privé à l'auteur sur GitHub ([@Leonwardo](https://github.com/Leonwardo)) ou suivez la [politique de sécurité](SECURITY.md).

<a name="mettre-a-jour-et-desinstaller"></a>
<img src="../assets/v1/sec-08-fr.svg" width="100%" alt="08 — Mettre à jour et désinstaller"/>

**Depuis le panneau.** Le panneau consulte le dépôt public en arrière-plan, toutes les 5 minutes sans compte ou toutes les 30 secondes avec un compte GitHub lié. Quand il y a de nouveaux commits, **Mise à jour du panneau disponible** affiche la liste des changements. L'accepter télécharge le commit exact et vérifie ses signatures, sauvegarde les données et le code du panneau, remplace uniquement `server/`, `web/`, `scripts/` et les fichiers de licence et de documentation, teste le démarrage et redémarre. **Les données, sites, domaines, bases de données et réglages ne sont jamais touchés.** Dans **Réglages → Mises à jour du panneau**, vous pouvez choisir le canal, exiger des signatures vérifiées par GitHub et revenir à une version précédente en un clic. Une copie du panneau est faite avant chaque mise à jour, et les 8 plus récentes sont conservées.

**Depuis le serveur.** Relancer la commande d'installation fait la même chose et garde tout intact.

| Situation | Commande |
|---|---|
| Installer ou mettre à jour | `curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh \| sudo bash` |
| Supprimer le panneau, garder les données et les sites | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall` |
| **Tout supprimer** (le serveur revient à son état antérieur) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall --purge` |

`…/install.sh` est l'adresse complète de la première commande. Avec le panneau installé, vous pouvez aussi utiliser le fichier local : `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall --purge`.

`--purge` supprime le panneau, ses données, les sites et API qu'il a publiés (services, vhosts Nginx, conteneurs `xdc-*`), les comptes `xdc-*` et `xdcadmin`, ainsi que les réglages cron, sudo, SSH, Fail2ban et noyau qu'il a écrits. Les paquets (Nginx, Docker, PHP, Node…) et le pare-feu restent ; pour réinitialiser le pare-feu : `sudo ufw reset`.

<a name="faq"></a>
<img src="../assets/v1/sec-09-fr.svg" width="100%" alt="09 — FAQ"/>

<details>
<summary><b>Mon serveur a-t-il besoin d'une IP publique ?</b></summary>

Non. Un serveur derrière un routeur ou un CGNAT reste joignable par Tailscale, par un lien public temporaire (sans compte, domaine ni port ouvert) ou par Cloudflare Tunnel avec votre propre domaine. Le panneau affiche toutes les adresses de chaque projet et qui peut les ouvrir. Voir [Accéder à votre serveur de partout](guide.md#accéder-à-votre-serveur-de-partout).
</details>

<details>
<summary><b>Va-t-il toucher aux sites et conteneurs déjà présents sur mon serveur ?</b></summary>

Il liste ce qui tourne déjà : les applications Docker et les domaines servis par Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy ou un tunnel Cloudflare. Il peut lier une application Docker Compose existante à Git et router des domaines via le Nginx du système ou Nginx Proxy Manager ; Apache, Caddy et les tunnels créés hors du panneau sont en lecture seule. Les mises à jour du panneau ne touchent jamais aux données, sites, domaines, bases de données ni réglages.
</details>

<details>
<summary><b>Que se passe-t-il si une mise à jour tourne mal ?</b></summary>

La mise à jour teste le démarrage après l'installation ; si quelque chose échoue, la version précédente est restaurée d'elle-même. Vous pouvez aussi revenir en arrière en un clic dans **Réglages → Mises à jour du panneau**, ou restaurer l'une des copies du panneau faites avant chaque mise à jour.
</details>

<details>
<summary><b>Quelles distributions sont prises en charge ?</b></summary>

Il est validé sur Ubuntu Server 24.04. L'installateur prépare aussi Debian, Fedora, RHEL, Rocky, Alma, Arch et Alpine, qui ne sont pas encore validées.
</details>

<details>
<summary><b>Dans quelles langues l'interface est-elle disponible ?</b></summary>

Anglais (par défaut), portugais du Portugal et du Brésil, espagnol, français et allemand. L'anglais et le portugais couvrent tout le panneau ; dans les autres langues, ce qui manque s'affiche en anglais. Chaque personne choisit sur l'écran de connexion ou dans **Réglages → Général**.
</details>

<details>
<summary><b>Puis-je le faire tourner sous Windows ou macOS ?</b></summary>

Seulement pour le développement. Sous Windows, le panneau affiche les vraies données de l'ordinateur, et les opérations Linux (console, pare-feu, cron…) sont indisponibles. Voir [Contribuer](CONTRIBUTING.md#developpement).
</details>

<details>
<summary><b>Pourquoi les commandes disent-elles encore <code>xdc-panel</code> ?</b></summary>

XDC Keel est le nouveau nom de XDC Control. Le dépôt s'appelle désormais `xdc-keel.server` (l'ancienne adresse redirige), mais le service, les dossiers et les commandes gardent leurs noms pour que les installations et scripts existants continuent de fonctionner.
</details>

<details>
<summary><b>Est-ce open source ?</b></summary>

Non. Le code est public en lecture et gratuit à l'usage, y compris en entreprise, sous la XDC Source-Available License 1.0 ; il ne peut être ni modifié, ni revendu, ni redistribué, ni proposé comme service. Voir [Licence](#licence).
</details>

<a name="vigil"></a>
<img src="../assets/v1/sec-10-fr.svg" width="100%" alt="10 — Vigil, en développement"/>

<a href="https://github.com/X-Delta-Core/xdc-vigil.server"><img src="../assets/v1/vigil-fr.svg" width="100%" alt="Vigil — app de bureau et mobile, en développement. L'app compagnon de XDC Keel : vos serveurs toujours sous les yeux sur macOS, Windows et Android, iOS plus tard, par un canal chiffré."/></a>

**[Vigil](https://github.com/X-Delta-Core/xdc-vigil.server) (en développement)** est l'app compagnon de XDC Keel : une petite vue de tous les serveurs sur l'ordinateur et une app pour téléphone avec l'état, les alertes et des actions rapides. Dans *Réglages → App Vigil*, le panneau propose d'abord de l'installer : un QR code télécharge l'app Android depuis la dernière version de Vigil publiée sur GitHub, avec à côté les téléchargements pour Windows et macOS ; l'iPhone viendra dans une phase ultérieure. Un serveur ne s'ajoute ensuite qu'en scannant le QR code affiché dans son propre XDC Keel ou, pour un ordinateur sans téléphone, en collant un code valable 5 minutes. Les deux exigent un administrateur avec la vérification en deux étapes, qui saisit son mot de passe et le code à 6 chiffres puis approuve l'appareil, et chaque requête ensuite est signée par l'appareil. Vigil ne fonctionne que par le réseau privé du serveur (*Réglages → Réseau privé*), que le téléphone et l'ordinateur rejoignent aussi : Tailscale (recommandé), NetBird, ZeroTier, le réseau local ou un autre VPN. Les requêtes de Vigil venant de l'internet public sont refusées, même signées. Le panneau indique aussi à Vigil de quel type de machine il s'agit, pour que l'app puisse l'afficher. La partie panneau est en place ; l'app est un prototype, encore en développement, et son code est public sur [X-Delta-Core/xdc-vigil.server](https://github.com/X-Delta-Core/xdc-vigil.server). Pas à pas : [Guide → App Vigil](guide.md#app-vigil) ; fonctionnement de l'appairage : [Architecture → Appairage avec Vigil](architecture.md#appairage-avec-vigil) ; le protocole complet partagé par le panneau et l'app : [docs/vigil-pairing.md](../vigil-pairing.md) (en anglais).

<a name="licence"></a>
<img src="../assets/v1/sec-11-fr.svg" width="100%" alt="11 — Licence"/>

Le code est **public : chacun peut le lire et l'utiliser gratuitement**, y compris en entreprise, sous la [XDC Source-Available License 1.0](../../LICENSE). Ce n'est pas de l'open source : il **ne peut être ni modifié, ni revendu, ni redistribué, ni proposé comme service**, et les signatures de l'auteur ne peuvent pas être retirées.

- Chaque fichier de code porte une signature `XDC-SIG` et le panneau les vérifie au démarrage ; sans elles, il **ne démarre pas**.
- Vous voulez proposer une amélioration ? Ouvrez une pull request : signez le [CLA](CLA.md) une fois (un bot le demande dans la PR elle-même), les tests tournent automatiquement et la PR reste en attente jusqu'à ce que l'auteur la relise et l'accepte. Voir [Contribuer](CONTRIBUTING.md).
- « X Delta Core », « XDC », « XDC Keel » (anciennement « XDC Control ») et le logo identifient ce produit et ne peuvent pas être utilisés pour un autre.

<br/>

<img src="../assets/v1/footer-fr.svg" width="100%" alt="XDC Keel par X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>

<p align="center"><sub>© 2026 X Delta Core · auteur <a href="https://github.com/Leonwardo">@Leonwardo</a> · visuels générés par <code>build_docs_assets.py</code> et <code>build_docs_pages.py</code>, enregistrements par <code>record_flows.py</code> et <code>record_installer.py</code> dans <code>docs/brand/tools/</code></sub></p>
