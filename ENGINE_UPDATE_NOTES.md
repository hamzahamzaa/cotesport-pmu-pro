# CoteSport – notes de la première mise à jour du moteur

## Changements
- Correction de l'indentation qui empêchait `app.py` de se compiler.
- Le bouton de synchronisation utilise maintenant `main.collect_picks()` lorsque `API_FOOTBALL_KEY` est configurée. Les résultats sont produits par `decision_engine.py` (API-Football + Poisson).
- Le cache API conserve les probabilités 1X2, buts et GG, les buts attendus et les paramètres lambda.
- Ajout du champ `Probability` : probabilité brute estimée du marché sélectionné. `Conf` reste un score de confiance ajusté par la forme, l'accord API et la qualité des données ; ce n'est pas une probabilité calibrée.
- Normalisation de la matrice de Poisson tronquée pour que les probabilités se totalisent correctement.
- Les caches issus du mode historique sont identifiés comme estimations, et l'interface affiche un avertissement.
- Le flux de réservation ne renvoie plus un faux code `TEST123` ni ne prétend qu'un pari a été placé.
- Ajout des dépendances Streamlit, Pandas et curl_cffi à `requirements.txt`.

## Configuration
1. Installer les dépendances : `python -m pip install -r requirements.txt`
2. Copier `.env.example` vers `.env`.
3. Renseigner une vraie clé `API_FOOTBALL_KEY` dans `.env`.
4. Lancer : `streamlit run app.py`

## Limites connues
- API-Football predictions ne fournit pas les cotes réelles du bookmaker MDJS. Le moteur ne doit donc pas présenter ses valeurs calculées comme des cotes en direct.
- Les marchés corners et mi-temps ne sont pas modélisés par le nouveau moteur ; les valeurs de secours de l'interface ne constituent pas des prédictions vérifiées.
- Le score `Conf` n'est pas calibré historiquement. Il faut un historique de résultats réels pour mesurer Brier score, log loss et calibration avant de l'interpréter comme fiabilité.
- La réservation automatique sur CoteSport n'est pas implémentée.


## Correctifs PMU (29/11/2026)
- Exclusion des chevaux marqués NON_PARTANT / NP / FORFAIT / RETIRE dans le classement et les combinaisons.
- Affichage du statut PMU dans le tableau des participants.
- Génération des tickets avec une diversification prioritaire (au moins deux chevaux différents entre tickets lorsque le pool le permet), puis assouplissement si nécessaire pour atteindre le nombre demandé.
- Tests ajoutés pour vérifier l'exclusion des non-partants et la diversification.

## Amélioration du moteur PMU – couverture et diversité (29/11/2026)
- Nouveau score relatif combinant forme récente, cote disponible et poids relatif lorsque les données de poids sont suffisamment complètes.
- Les cotes absentes ne sont pas inventées ; le moteur indique les sources réellement utilisées.
- Le poids, la valeur handicap, le jockey et l'entraîneur sont conservés séparément. Aucun score jockey/entraîneur ou handicap n'est inventé sans historique exploitable.
- Pool de génération élargi (jusqu'à 16 chevaux) et sélection itérative qui équilibre qualité moyenne, couverture des chevaux et recouvrement entre tickets.
- Exclusion des non-partants conservée et renforcée pour plusieurs libellés de statut.
- Scores toujours indicatifs, non calibrés comme probabilités ; une validation historique reste nécessaire.


## Correctif supplémentaire – couverture complète des partants (29/11/2026)
- Correction du pool : pour les pelotons jusqu'à 20 chevaux, tous les partants valides sont désormais candidats. Cela évite d'écarter automatiquement le dernier cheval classé (cas observé avec 16 partants et 5 tickets).
- Le premier ticket conserve la meilleure qualité moyenne du classement. Les suivants privilégient les chevaux encore non couverts, avec un seuil de qualité relatif et une limite de recouvrement plus stricte quand le pool le permet.
- L'interface affiche maintenant le nombre et les numéros des partants couverts par l'ensemble des tickets. Ce taux mesure la diversité/couverture du peloton, pas la probabilité d'un Top 5.
- Tests ajoutés : présence du 16e partant dans les tickets, couverture large et recouvrement contrôlé.
