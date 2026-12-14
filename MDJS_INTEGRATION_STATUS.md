# État de l'intégration MDJS — 2026-12-02

## Ce qui est corrigé
- URL de programme localisée vers la page publique MDJS actuelle.
- Navigation Playwright en mode headless, avec délai court, trois tentatives et fermeture garantie du navigateur.
- Le délai d'attente de chargement complet ne bloque plus toute la synchronisation : la navigation attend la réception initiale (`commit`).
- Un statut explicite `mdjs_unavailable` est écrit à chaque synchronisation non vérifiée.
- Les anciens caches de football ont été retirés de cette livraison : ils contenaient des prix/markets non vérifiables.
- Le générateur refuse les caches historiques non signés par le schéma vérifié.
- Le parseur texte non fiable est neutralisé : il ne transforme plus une séquence de nombres en cotes 1/X/2.

## Limitation honnête
La page officielle est publique et consultable, mais l'endpoint JSON/API interne contenant les événements et leurs marchés n'a pas encore été capturé puis validé. Une page qui s'ouvre ne prouve pas que les cotes ont été récupérées. En conséquence, cette version ne fabrique aucune cote et ne prétend pas que le générateur Football est opérationnel tant que le flux structuré n'est pas validé.

## PMU / Quinté+
- Le moteur de classement, la simulation Plackett–Luce, la diversification des tickets et l'adaptateur CatBoost sont conservés.
- CatBoost n'est activé que si le schéma des variables est compatible et si la couverture des données live atteint le seuil défini. Les probabilités restent expérimentales, pas garanties.
- Le programme et les partants PMU dépendent de la disponibilité de l'API publique PMU.

## Vérifications locales
- Compilation Python : à exécuter sur la livraison.
- Tests unitaires : à exécuter sur la livraison.
- Test réseau MDJS/PMU : non garanti depuis l'environnement de construction, qui n'a pas accès DNS au domaine MDJS.
