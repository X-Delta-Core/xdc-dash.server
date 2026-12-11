<p align="center"><a href="../../SECURITY.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/SECURITY.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/SECURITY.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/SECURITY.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<img src="../assets/v1/lang-fr-on.svg" height="34" alt="Français (current)"/>&nbsp;<a href="../de/SECURITY.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-security-fr.svg" width="100%" alt="XDC Keel · Sécurité — signalez-le en privé. Comment divulguer une vulnérabilité, et ce qui se passe ensuite."/>

# Politique de sécurité

XDC Keel tourne sur le serveur qu'il gère, avec les droits nécessaires pour modifier ce serveur : services, sites, pare-feu, bases de données et sauvegardes. Une faille dans le panneau peut avoir plus de conséquences qu'une faille dans la plupart des applications web, c'est pourquoi les signalements sont bienvenus et pris au sérieux.

## Signaler une vulnérabilité

**N'ouvrez pas d'issue, de discussion ni de pull request publique pour une vulnérabilité.**

Envoyez un e-mail à **operations@xdeltacore.com**, ou un message privé à l'auteur sur GitHub ([@Leonwardo](https://github.com/Leonwardo)), avec :

- ce qui est touché (le panneau dans `server/` ou `web/`, l'installateur dans `scripts/install.sh`, les mises à jour du panneau, l'appairage Vigil côté panneau) et la version ou le commit ;
- les étapes pour le reproduire, ou une preuve de concept ;
- ce qu'un attaquant y gagne, et ce dont il a besoin au préalable (position sur le réseau, un compte connecté et son rôle, un accès au serveur…) ;
- si vous souhaitez être crédité, et sous quel nom.

Utilisez uniquement des serveurs de test. N'accédez pas à des données qui ne sont pas les vôtres, ne dégradez pas les serveurs d'autres personnes, et laissez-nous un délai raisonnable pour corriger le problème avant d'en parler publiquement.

## Ce qui se passe ensuite

1. Vous recevez un accusé de réception.
2. Le signalement est reproduit et sa gravité évaluée.
3. Le correctif est préparé en privé. Quand le problème se trouve dans le protocole d'appairage, il est corrigé à la fois dans XDC Keel et dans [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server), car les deux implémentent le même [contrat](../vigil-pairing.md) (en anglais).
4. Une version est publiée et le [CHANGELOG](../../CHANGELOG.md) (en anglais) indique ce qui a été corrigé. Les panneaux installés la voient sous **Mise à jour du panneau disponible**. Vous êtes crédité si vous le souhaitez.

## Périmètre

Dans le périmètre : le panneau et son interface (`server/`, `web/`), l'installateur et le désinstallateur (`scripts/install.sh`), la mise à jour et le retour arrière du panneau, l'écran d'état (`xdc-screen`), l'appairage Vigil et les requêtes signées des appareils tels qu'implémentés dans `server/vigil.py`, le réseau privé du serveur dans `server/privatenet.py`, et tout ce qui permettrait à quelqu'un de :

- se connecter, conserver une session ou agir sans les contrôles qu'applique le panneau : le cookie `xdc_session` (HttpOnly, SameSite=Strict, stocké uniquement sous forme de hash SHA-256), l'en-tête `x-csrf-token` et le contrôle de l'Origin à chaque modification, la limite de 10 tentatives par adresse en 15 minutes, les rôles (admin, opérateur, lecture seule) et la double authentification (TOTP, avec des codes de récupération à usage unique stockés uniquement sous forme de hash) ;
- atteindre le panneau depuis le réseau alors qu'il est réglé sur tunnel SSH uniquement, ou par le réseau privé après que cet accès a été désactivé ;
- atteindre une route des appareils de Vigil depuis l'extérieur du réseau privé du serveur, ou amener le panneau à placer une adresse publique dans un code d'appairage ;
- exécuter une commande à travers un shell, ou s'échapper de l'utilisateur système isolé d'un site ou d'une API ;
- lire les secrets que le panneau garde chiffrés au repos (jetons, mots de passe SMTP, secrets 2FA, scellés avec une clé dans `secret.key` hors de la base de données) ou les valeurs `.env` qui ne reviennent jamais au navigateur ;
- amener le panneau à installer un autre code que le commit exact qui a été confirmé, ou contourner les contrôles effectués avant qu'une mise à jour ne remplace quoi que ce soit ;
- ajouter un appareil Vigil, se faire passer pour l'un d'eux ou le garder appairé sans le mot de passe de l'administrateur, la 2FA et le code à 6 chiffres correspondant décrits dans l'[architecture](architecture.md#appairage-avec-vigil).

**Vigil et le réseau privé.** Les routes de Vigil ne sont jamais exposées à l'internet public. L'app ne parle au panneau que par le réseau privé du serveur (Tailscale recommandé, NetBird, ZeroTier, le réseau local ou un autre VPN), l'adresse placée dans un code d'appairage est toujours une adresse privée, et les routes des appareils répondent 403 à toute adresse hors des plages de ce réseau, même avec une signature valide. Une clé d'appareil volée ne suffit donc pas à elle seule : un attaquant doit aussi se trouver sur le réseau privé.

Hors périmètre : les problèmes qui nécessitent déjà un accès root au serveur, les attaques contre GitHub, Cloudflare ou d'autres services avec lesquels le panneau communique, et les rapports de scanners automatiques sans cas fonctionnel.

À propos des lignes `XDC-SIG` : ce sont une marque d'auteur que la licence interdit de retirer, vérifiée au démarrage par `server/provenance.py`. Il s'agit d'un SHA-256 de l'auteur et du chemin du fichier, pas d'une signature cryptographique, donc elles ne disent rien à elles seules sur la sûreté du code. Une mise à jour du panneau fait confiance au commit exact que vous avez confirmé sur GitHub et, si vous l'activez dans **Réglages → Mises à jour du panneau**, à une signature de commit vérifiée par GitHub.

Les problèmes propres à Vigil vont à la même adresse ; sa propre politique se trouve dans le `SECURITY.md` du [dépôt de Vigil](https://github.com/X-Delta-Core/xdc-vigil.server).

## Versions prises en charge

XDC Keel est en phase 0.x (0.9.2 aujourd'hui). Les correctifs de sécurité vont dans la dernière version de la branche `main`, vers laquelle chaque panneau installé peut se mettre à jour depuis **Réglages → Mises à jour du panneau** ou en relançant la commande d'installation. Les versions plus anciennes ne reçoivent pas de correctifs séparés.

<br/>

<img src="../assets/v1/footer-fr.svg" width="100%" alt="XDC Keel par X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
