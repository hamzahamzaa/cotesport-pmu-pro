# Intégration des modèles CatBoost PMU

- Modèles intégrés dans `pmu_models/` : WIN, TOP3 et TOP5.
- Manifeste et ordre exact des 49 variables conservés.
- `pmu_catboost_adapter.py` construit les variables à partir des attributs disponibles dans le flux PMU.
- Les valeurs absentes restent NaN pour les variables numériques et `UNKNOWN` pour les catégories; aucune statistique manquante n'est inventée.
- Le modèle est désactivé automatiquement si moins de 30% des cellules de variables sont renseignées. Le moteur retombe alors sur son classement heuristique et l'affiche dans les diagnostics.
- Les modèles sont expérimentaux : entraînement sur 390 courses, test temporel sur deux dates. Les métriques ne constituent pas une garantie de performance.
