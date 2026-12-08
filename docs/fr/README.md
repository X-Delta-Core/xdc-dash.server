<p align="center"><a href="../../README.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/README.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/README.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/README.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<img src="../assets/v1/lang-fr-on.svg" height="34" alt="Français (current)"/>&nbsp;<a href="../de/README.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-translation-en.svg" width="100%" alt="XDC Keel — panneau de gestion pour serveurs Linux, installé sur le serveur lui-même."/>

# XDC Keel

**Panneau de gestion pour serveurs Linux, installé sur la machine elle-même.** Suivez le serveur en temps réel, publiez sites et applications depuis GitHub, gérez domaines et HTTPS, bases de données, conteneurs et pare-feu, avec terminal et fichiers dans le navigateur.

<img src="../assets/v1/flows/overview-monitoring.gif" width="100%" alt="Vue d'ensemble de XDC Keel avec graphiques en direct (données de démonstration)"/>

> **Nouveau nom :** XDC Keel est le nouveau nom de XDC Control. Le dépôt s'appelle désormais [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server) (l'ancienne adresse `xdc-dash.server` redirige ici). Le service (`xdc-panel`), les dossiers et les commandes gardent leurs noms ; les installations existantes passent seules à la nouvelle adresse à la prochaine mise à jour.

> Ceci est un guide résumé. La documentation complète et de référence est en [anglais](../../README.md).

## Installer (une commande)

Prérequis : Linux avec systemd, Python 3.11 ou plus et un utilisateur avec `sudo`. Testé sur Ubuntu Server 24.04.

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash
```

## Ouvrir le panneau

Par sécurité, le panneau ne s’ouvre que par un tunnel SSH. Sur votre ordinateur :

```bash
ssh -L 8095:127.0.0.1:8095 USER@SERVER-IP
```

Ouvrez ensuite **http://127.0.0.1:8095** et collez la clé d’installation affichée par l’installateur.

## Fonctions

- Vue d’ensemble en direct : CPU, mémoire, disque, réseau et alertes.
- Sites et applications (statiques, Node.js, PHP, Python, Docker) avec versions et retour arrière.
- Domaines, sous-domaines, HTTPS et bases PostgreSQL et MariaDB.
- Pare-feu, Fail2ban, sauvegardes chiffrées, utilisateurs et 2FA.

## Accéder de n’importe où

Pas d’IP publique ? Utilisez Tailscale, le **lien public temporaire** de chaque projet ou **Cloudflare Tunnel** dans *Domaines et SSL* (jeton avec Zone · DNS · Edit et Account · Cloudflare Tunnel · Edit). Les enregistrements e-mail ne sont jamais modifiés.

![Comment accéder à un projet](../screenshots/13-how-to-access.jpg)

## Mettre à jour et supprimer

Mettez à jour depuis le panneau ou en relançant la commande d’installation. Pour supprimer le panneau en gardant les données :

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash -s -- --uninstall
```

## Variables .env, bases de données et ASP.NET

Chaque projet a l’onglet **Environnement** pour le `.env` (il reste uniquement sur le serveur, permissions 600 ; les valeurs ne reviennent jamais au navigateur), la création d’une base MariaDB ou PostgreSQL avec son propre compte et l’import de `.sql`/`.sql.gz`. Les projets ASP.NET sont publiés avec `dotnet publish`. Détails dans le [README anglais](../guide.md#project-configuration-databases-and-aspnet).

Sur la carte du domaine, **Gérer sur Cloudflare** regroupe jeton, sécurité, cache, DNS, blocages, statistiques et connexion par e-mail. Les autorisations du jeton figurent dans le [README anglais](../guide.md#managing-cloudflare-from-the-panel).

## Licence

Code public et gratuit sous la [XDC Source-Available License 1.0](../../LICENSE) : ni modification, ni revente, ni redistribution.

© 2026 X Delta Core

<img src="../assets/v1/footer-en.svg" width="100%" alt="XDC Keel by X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
