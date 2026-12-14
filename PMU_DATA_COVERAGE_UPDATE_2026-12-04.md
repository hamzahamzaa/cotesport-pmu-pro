# PMU data coverage update — 2026-12-04

## What changed

- Preserve the raw public PMU participant payload so additional published attributes are not discarded during normalization.
- Map additional published participant fields when PMU provides them (owner, career counts, rest, previous weight/handicap values, and optional historical/model attributes).
- Derive only transparent statistics from available data:
  - lifetime win rate = published career wins / published career starts;
  - lifetime place rate = published career places / published career starts;
  - recent-music incident rate = fault markers / parsed music tokens;
  - recent-music finishing-position dispersion (`Sigma_Horse`).
- Keep unavailable ELO, 90-day performance, trainer/jockey ranking, and other proprietary/history-dependent features missing. No fabricated defaults are counted as observed data.
- Report actual feature-cell coverage. `UNKNOWN` categorical sentinels and numeric NaNs do not increase the coverage percentage.
- Fix the Trot gains-ratio calculation order and recognize the `_race_discipline` metadata already attached by the Streamlit app.
- Fix/retain recognition of D4 / 4-pieds equipment strings.

## Important limitation

The public live participant feed does not expose every one of the 49 model features. In particular, ELO ratings, recent 90/365-day jockey/horse/trainer statistics, owner/breeder ratings, and some historical deltas may be absent. Therefore 100% real coverage cannot be promised from this source alone. The engine deliberately leaves those values missing rather than manufacturing them. CatBoost remains gated below its configured minimum coverage.

## Validation

- `python -m unittest discover -v`
- 24 tests passed.
- Python compilation passed for the changed engine, adapter, API, and tests.


## Correctif complémentaire — enrichissement optionnel et seuil CatBoost

- Ajout d'un connecteur facultatif Turf.bzh pour récupérer les indicateurs d'une course via `/api/v1/courses/{date}/{R}C{C}`. Il requiert une clé API avec licence et abonnement actifs.
- Le flux PMU demeure prioritaire ; les données externes ne remplissent que les valeurs absentes.
- Ajout de la prise en charge des noms de champs snake_case (ex. `elo_cheval`, `taux_victoire`, `record_distance_sec`).
- Le seuil d'activation CatBoost passe de 30 % à 70 % par défaut. À 32 %, le modèle ne sera plus annoncé comme actif. Le seuil est configurable par `PMU_CATBOOST_MIN_COVERAGE`.
- Sans clé Turf.bzh, le mode PMU public continue de fonctionner et le statut explique pourquoi l'enrichissement n'est pas actif.
