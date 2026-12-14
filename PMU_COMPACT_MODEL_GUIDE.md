# Modèle PMU compact — 13 variables natives

Le projet sépare maintenant deux approches :

- **Modèle compact PMU (13 variables)** : variables calculées directement par `pmu_engine.py` (forme pondérée, fréquence Top 3/Top 5, régularité, risque de faute, marché, gains relatifs, numéro, ferrure, driver, âge et taille du peloton).
- **Modèle étendu (49 variables)** : reste optionnel et dépend de champs historiques/externes parfois absents du flux PMU public (ELO, statistiques 90 jours, etc.).

Le compact ne compte que les valeurs réellement fournies au moteur. Les 13/13 décrivent la couverture de son schéma d'entrée, pas la précision du modèle.

## Entraînement

Le fichier `pmu_history.csv` fourni contient actuellement seulement 8 dates de courses. C'est insuffisant pour entraîner un modèle utilisable. Le script refuse donc l'entraînement tant qu'il n'a pas au moins 30 dates/courses distinctes, avec une validation chronologique séparée.

Après avoir accumulé au moins 30 courses historiques avec résultats confirmés et les colonnes `y_t3` / `y_t5` :

```powershell
python train_pmu_compact.py
```

Le script produit `pmu_models_compact/top3.cbm`, `top5.cbm` et `manifest.json`. Les estimations WIN restent issues du classement/simulation du moteur tant qu'un historique gagnant suffisant n'est pas intégré.

## Pas de données inventées

Aucune valeur ELO, poids, valeur handicap ou statistique 90/365 jours n'est imputée artificiellement. Les champs manquants restent manquants. Les modèles sont expérimentaux et doivent être évalués sur plusieurs saisons avant un usage opérationnel.
