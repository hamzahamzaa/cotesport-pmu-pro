# CoteSport Pro — PMU partial-data engine update (2026-12-07)

## Changes
- PMU ranking no longer depends on CatBoost being trained or activated.
- Missing signals are excluded from the heuristic score and the remaining component weights are renormalized.
- Missing form, odds, fault-risk, and consistency values remain unknown (`None`/blank) instead of being presented as observed values.
- A single published odds quote is not normalized into a false 100% market probability; market scoring requires at least two real quotes.
- When no performance signals are available, the app still builds a neutral ranking and can generate combinations, while explicitly warning that this is not an informative prediction.
- UI now explains that the hybrid fallback is active when CatBoost is unavailable.

## Validation
- Python compilation: `pmu_engine.py`, `app.py`
- Tests: `40 passed`

## Important
CatBoost remains optional and is activated only when compatible trained artifacts and sufficient valid inputs are available. The rules-based fallback keeps analysis operational; it does not manufacture missing source data or calibrated probabilities.
