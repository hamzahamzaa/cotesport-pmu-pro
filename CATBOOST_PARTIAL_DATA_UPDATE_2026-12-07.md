# CatBoost avec données live partielles — 07/12/2026

- Suppression du seuil global de couverture (70 %) qui bloquait l'inférence CatBoost 49 variables.
- Les valeurs numériques absentes restent NaN et sont traitées nativement par CatBoost.
- Les catégories absentes restent représentées par le marqueur UNKNOWN, sans être comptées comme données observées.
- Le modèle WIN/TOP3/TOP5 est exécuté avec les colonnes et l'ordre du manifeste; le statut affiche la couverture réelle et un avertissement si elle est faible.
- Le modèle compact n'impose plus une couverture live de 100 % lorsqu'un modèle compact entraîné existe.
- Aucun entraînement n'est fabriqué : si les fichiers de modèle ou l'historique d'entraînement requis sont absents, l'application le signale.

Validation locale : `python -m py_compile *.py` et `python -m pytest -q`.
