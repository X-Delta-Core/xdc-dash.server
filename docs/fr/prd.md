<p align="center"><a href="../prd.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/prd.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/prd.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/prd.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<img src="../assets/v1/lang-fr-on.svg" height="34" alt="Français (current)"/>&nbsp;<a href="../de/prd.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-prd-fr.svg" width="100%" alt="XDC Keel · Exigences produit — à quoi il sert, et ce qu'il doit faire. Problème, utilisateurs, objectifs, exigences, indicateurs et feuille de route."/>

Exigences produit de XDC Keel 0.9.2 (anciennement XDC Control). Cette page dit à quoi sert le produit et ce qu'il doit continuer à faire. Les fonctionnalités listées sont celles qui existent dans le code aujourd'hui ; tout ce qui est prévu est signalé comme tel. Sa construction est décrite dans [Architecture](architecture.md) ; son apparence, dans le [Design system](design-system.md).

<a name="probleme"></a>
<img src="../assets/v1/prd-fr-01.svg" width="100%" alt="01 — Problème"/>

Gérer son propre serveur Linux, c'est jongler avec beaucoup d'outils et de commandes séparés : sessions SSH, fichiers Nginx, certificats, Docker, unités systemd, règles de pare-feu, dumps de bases de données, sauvegardes, journaux. Chaque changement se tape à la main, rien ne montre toute la machine d'un coup, et une erreur (une règle de pare-feu, un `rm` malheureux, un déploiement raté) est facile à faire et difficile à défaire.

Les alternatives habituelles sacrifient chacune quelque chose. Les panneaux de contrôle hébergés exigent un service extérieur ou un compte. Les gros panneaux prennent le contrôle du serveur et remplacent ce qui s'y trouve déjà. Le SSH brut donne un contrôle total, mais ni vue d'ensemble ni filet de sécurité.

**XDC Keel met tout le serveur sur un seul écran, installé sur le serveur lui-même, et ne modifie jamais rien sans la confirmation de la personne.**

<a name="utilisateurs"></a>
<img src="../assets/v1/prd-fr-02.svg" width="100%" alt="02 — Utilisateurs"/>

| Qui | Situation | Ce dont ils ont besoin |
|---|---|---|
| **Développeur indépendant ou freelance** | Un VPS loué pour ses sites et ses API | Publier depuis GitHub, domaines et HTTPS, sauvegardes, sans apprendre chaque outil |
| **Petite équipe ou entreprise** | Un serveur au bureau ou à la maison, souvent derrière un routeur ou un CGNAT | Plusieurs comptes avec des rôles, 2FA, un journal d'audit, un accès de partout sans ouvrir de ports |
| **Administrateur expérimenté** | Des serveurs qui font déjà tourner Docker, Nginx ou d'autres proxys | Une vue d'ensemble et des raccourcis sûrs qui respectent l'existant, et une découverte en lecture seule du reste |
| **Responsable d'astreinte** (avec Vigil, en développement) | Loin de l'ordinateur | État, alertes et quelques actions rapides sur le téléphone ou l'ordinateur |

Rôles dans le panneau : **administrateur** (tout, y compris la console et les réglages d'accès), **opérateur** (opérations du quotidien) et **lecture seule** (`server/accounts.py:24`).

<a name="objectifs-et-non-objectifs"></a>
<img src="../assets/v1/prd-fr-03.svg" width="100%" alt="03 — Objectifs et non-objectifs"/>

| Objectifs | Non-objectifs |
|---|---|
| Voir l'état du serveur en cinq secondes, et agir depuis le même endroit | Gérer de nombreux serveurs depuis un seul panneau (chaque serveur a son propre Keel ; Vigil les réunit) |
| Publier sites et API depuis GitHub avec retour arrière | Remplacer Nginx, Docker ou un proxy existant |
| Garder le serveur sûr par défaut : accès par tunnel uniquement, confirmations, audit, secrets chiffrés | Un service hébergé ou un compte chez X Delta Core |
| Garder les données en sécurité : sauvegardes chiffrées, incrémentales et testées | Être un outil généraliste de synchronisation de fichiers ou un serveur de messagerie |
| Rester léger : un processus, cinq dépendances Python, pas d'étape de build | L'open source : le code est public et gratuit à l'usage, mais pas à modifier ni à revendre |
| Se mettre à jour sans risque, et annuler n'importe quelle mise à jour | Les serveurs Windows ou macOS (uniquement pour le développement) |

<a name="fonctionnalites-actuelles"></a>
<img src="../assets/v1/prd-fr-04.svg" width="100%" alt="04 — Fonctionnalités actuelles"/>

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

| Domaine | Ce qu'il fait aujourd'hui |
|---|---|
| **Vue d'ensemble et supervision** | CPU, mémoire, disque, réseau et charge en direct (Server-Sent Events toutes les 5 s) ; moniteurs de disponibilité ; alertes par e-mail, Telegram, Discord, Slack, Microsoft Teams, ntfy, Gotify ou un webhook signé ; fenêtres de maintenance ; visites de chaque site à partir des journaux Nginx, sans cookies ni scripts ; qualité de la connexion internet |
| **Serveur** | Processus, matériel et températures, profils de réglage (réversibles), maintenance et nettoyage, tâches planifiées, accès SSH avec garde-fous contre le verrouillage, liste de contrôle « serveur prêt », écran d'état sur le moniteur du serveur lui-même |
| **Sites et apps** | Statiques, Node.js, PHP, Python, Docker Compose et ASP.NET depuis GitHub ; applications full-stack ; versions atomiques avec retour arrière ; historique des déploiements ; éditeur `.env` ; métriques, contrôles de santé, tâches planifiées et audit de sécurité par projet ; liens d'aperçu ; états hors ligne, en développement et éteint |
| **API protégées** | Passerelle avec clés, portées, limites de débit et isolement par utilisateur |
| **Bases de données** | PostgreSQL et MariaDB, sur l'hôte ou dans Docker : tables, données, structure, console SQL, utilisateurs, import et export, une base de données par projet, migration MariaDB → PostgreSQL, dumps planifiés |
| **Conteneurs et services** | Docker et stacks Compose, un catalogue d'applications prêtes à l'emploi, liaison d'une app Compose existante à Git, services systemd |
| **Domaines et SSL** | Domaines principaux et sous-domaines, Let's Encrypt, gestion Cloudflare (DNS, cache, protection, certificats, statistiques), Cloudflare Tunnel, liens publics temporaires, accès privé par projet, domaines déjà servis par d'autres proxys |
| **Réseau et pare-feu** | UFW et firewalld, ports exposés avec un score de protection et des actions recommandées, Fail2ban et adresses bloquées, un serveur TURN pour les appels vidéo |
| **Console** | Un vrai terminal et un navigateur de fichiers façon SFTP dans le navigateur ; administrateurs uniquement, mot de passe requis, audité, fermeture après 20 minutes sans frappe au clavier |
| **Sauvegardes** | restic et rclone vers un disque local, un autre serveur ou le cloud ; plusieurs tâches et destinations ; chiffrées, incrémentales ; clé de récupération ; test de restauration planifié (mensuel par défaut) ; espace utilisé et libre sur chaque destination |
| **Comptes et panneau** | Rôles, 2FA TOTP (exigible), sessions, un réseau privé pour le serveur (Tailscale et autres), export de l'audit, six langues d'interface, personnalisation de la marque, mises à jour automatiques avec retour arrière (versions stables ou chaque commit, installation automatique facultative), visite guidée |

<a name="exigences-non-fonctionnelles"></a>
<img src="../assets/v1/prd-fr-05.svg" width="100%" alt="05 — Exigences non fonctionnelles"/>

| Exigence | Règle que le produit respecte | Comment elle est tenue aujourd'hui |
|---|---|---|
| **Sûreté des changements** | Rien ne change sur le serveur sans confirmation explicite ; les actions destructrices demandent une confirmation avec le focus sur « Annuler » | Confirmations, file de tâches auditée, listes d'arguments au lieu de shells |
| **Exposition réseau** | Pas joignable depuis le réseau tant que le propriétaire ne l'a pas choisi | Tunnel uniquement par défaut ; l'accès direct exige le mot de passe de l'administrateur |
| **Sécurité au repos** | Les secrets ne sont jamais stockés en clair ni renvoyés au navigateur | Fernet avec la clé hors de la base de données ; scrypt pour les mots de passe |
| **Traçabilité** | Chaque opération et chaque connexion est enregistrée et exportable | Table `audit`, export CSV/JSON jusqu'à 100 000 lignes |
| **Réversibilité** | Chaque mise à jour du panneau et chaque déploiement peut être annulé | Copies avant chaque mise à jour, restauration en cas d'échec du test de démarrage, déploiements par versions |
| **Respect du serveur** | Ne remplace jamais un logiciel installé autrement ; les données, sites et réglages survivent aux mises à jour et à la désinstallation sauf si `--purge` est demandé | La découverte est en lecture seule ; les mises à jour ne remplacent que le code et la documentation |
| **Empreinte** | Un seul processus, petit et plafonné | Cinq dépendances Python, `MemoryMax=768M`, `CPUQuota=60%`, mode d'effets léger sur les petites machines |
| **Accessibilité** | Utilisable au clavier, avec un lecteur d'écran et selon les préférences du système | Anneaux de focus, `aria-invalid`, mouvement et transparence réduits, accents au contraste vérifié, cibles tactiles de 44 px |
| **Langues** | Chaque écran dans la langue de la personne | Anglais, portugais (Portugal et Brésil), espagnol, français et allemand ; le texte source est en portugais, l'anglais dispose d'un dictionnaire complet, le portugais du Brésil en est dérivé par des règles, et l'espagnol, le français et l'allemand se replient sur l'anglais pour ce qui manque ; certaines pages plus récentes (par exemple *Réglages → App Vigil*) affichent encore du texte en portugais dans les autres langues |
| **Intégrité** | Le panneau ne tourne qu'avec le code de son auteur | `XDC-SIG` vérifié au démarrage et avant chaque mise à jour |
| **Compatibilité** | Linux avec systemd et Python 3.11+ | Validé sur Ubuntu Server 24.04 ; Debian, Fedora, RHEL, Rocky, Alma, Arch et Alpine préparés |

<a name="indicateurs"></a>
<img src="../assets/v1/prd-fr-06.svg" width="100%" alt="06 — Indicateurs"/>

Le panneau n'envoie aucune télémétrie, il n'y a donc aucun chiffre d'utilisation à montrer ici. Voici les mesures auxquelles le produit est tenu, vérifiées dans les tests et sur des serveurs de test ; les cibles sont des objectifs, pas des résultats mesurés.

| Mesure | Cible | Comment c'est vérifié |
|---|---|---|
| De l'installation à la première connexion | Une commande, la clé d'installation affichée à la fin | Installateur sur une machine virtuelle Ubuntu Server 24.04 neuve |
| Mise à jour du panneau ratée | Version précédente de nouveau en marche sans étape manuelle | Le test de démarrage et la restauration dans `panel_apply` ; `install.sh` restaure en cas d'échec de l'import |
| Temps pour voir l'état | Vue d'ensemble affichée avec les métriques d'abord, le reste se complétant ensuite | La vue d'ensemble charge les métriques avant les lectures plus lentes |
| Confiance dans la restauration | Une sauvegarde testée, pas seulement réalisée | Test de restauration planifié (mensuel par défaut) |
| Tests automatiques | Chaque pull request passe la suite | `python -m unittest discover -s tests` sur GitHub |
| Seuil d'accessibilité | Aucun texte sous 11 px, cibles tactiles de 44 px, focus visible | Éléments 12.1, 12.11 et 12.17 de l'audit d'interface de la feuille de route |

<a name="feuille-de-route"></a>
<img src="../assets/v1/prd-fr-07.svg" width="100%" alt="07 — Feuille de route"/>

<img src="../assets/v1/prd-roadmap-fr.svg" width="100%" alt="Feuille de route 0.9 d'après docs/roadmap-0.9.md : douze domaines avec le nombre d'éléments et d'éléments P1 dans chacun."/>

Le plan détaillé se trouve dans [roadmap-0.9.md](../roadmap-0.9.md) (en portugais) : douze domaines, chaque élément dimensionné S, M ou L et priorisé de P1 à P3. Le thème de la 0.9 est **« voir l'état et agir sans chercher »**. Les versions 0.9.0 à 0.9.2 ont apporté le nouveau menu avec Supervision et Sauvegardes, des états de site cohérents, davantage de canaux d'alerte et des fenêtres de maintenance, l'avertissement avant la fin d'une session, les visites de chaque site, un serveur TURN géré, un canal de versions stable avec installation automatique facultative, des vérifications d'espace disque et de copie des données avant une mise à jour du panneau, et un diagnostic d'accès de Vigil ([CHANGELOG](../../CHANGELOG.md), en anglais).

Reste pour la 1.0, dans l'ordre : restaurer une base de données depuis la sauvegarde automatique, un historique des sauvegardes visible, des règles d'alerte par métrique, les passkeys, une palette de commandes avec actions, des raccourcis par projet, faire du canal stable le canal par défaut (depuis la 0.9.2 il existe en option), la réparation de ce qu'une mise à jour du panneau ne modifie pas, et une documentation et une interface avec les mêmes chiffres. **La 1.0 arrivera quand l'installateur et les mises à jour auront été validés sur plusieurs distributions.**

<a name="appairage-avec-vigil"></a>
<img src="../assets/v1/prd-fr-08.svg" width="100%" alt="08 — Appairage avec Vigil"/>

<img src="../assets/v1/vigil-fr.svg" width="100%" alt="Vigil — app de bureau et mobile, en développement. L'app compagnon de XDC Keel : vos serveurs toujours sous les yeux sur macOS, Windows et Android, iOS plus tard, par un canal chiffré."/>

**Vigil** est l'app compagnon (en développement) : une petite vue de tous les serveurs sur l'ordinateur et une app pour téléphone avec l'état, les alertes et des actions rapides. La partie Keel suit [vigil-pairing.md](../vigil-pairing.md) (en anglais) et se trouve dans `server/vigil.py` et *Réglages → App Vigil* ; l'app elle-même est un prototype, en développement. Exigences que l'appairage respecte :

| # | Exigence |
|---|---|
| V1 | Un serveur ne s'ajoute que par un code affiché dans son propre Keel : un QR pour un téléphone (120 s), ou un texte à coller dans l'app de bureau quand il n'y a pas de téléphone (5 minutes). L'administrateur doit avoir la vérification en deux étapes activée et ressaisit le mot de passe et le code 2FA ; une session ouverte depuis Vigil ne peut pas appairer, et seul l'administrateur qui a créé le code peut l'approuver |
| V2 | Chaque appareil a sa propre clé Ed25519 dans le stockage sécurisé de la plateforme ; Keel ne garde que des clés publiques |
| V3 | Le téléphone épingle la clé publique de Keel lue dans le QR et abandonne si la réponse n'est pas signée par elle |
| V4 | Chaque appairage se termine par le même code à 6 chiffres sur les deux écrans, confirmé dans Keel |
| V5 | Après l'appairage, chaque requête est signée, liée à une fenêtre de temps de 60 s et utilisée une seule fois ; pas de jetons porteurs (bearer tokens) |
| V6 | Les appareils reçoivent un rôle (opérateur ou administrateur) ; les actions réservées aux administrateurs le restent |
| V7 | Chaque appareil est listé dans *Réglages → App Vigil* et peut être révoqué immédiatement ; révoquer un téléphone révoque les ordinateurs qu'il a délégués |
| V8 | Les échecs sont audités et limités en débit par adresse |
| V9 | Avant l'appairage, le panneau propose l'app elle-même : un QR code pour l'APK Android et les téléchargements pour Windows et macOS, directement depuis la dernière version de Vigil publiée sur GitHub ; l'iPhone viendra dans une phase ultérieure |
| V10 | Keel indique à Vigil de quel type de machine il s'agit, détecté localement et corrigeable par l'administrateur |
| V11 | Vigil ne parle à Keel que par le réseau privé du serveur (*Réglages → Réseau privé* : Tailscale recommandé, NetBird, ZeroTier, le réseau local ou un autre VPN) que les appareils rejoignent aussi : le code transporte toujours une adresse privée, et les routes des appareils refusent les requêtes venant de l'extérieur de ce réseau, même signées |

Le déroulement du protocole est illustré dans [Architecture → Appairage avec Vigil](architecture.md#appairage-avec-vigil).

<br/>

<img src="../assets/v1/footer-fr.svg" width="100%" alt="XDC Keel par X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
