# PMU Engine Repair — 2026-12-01

## Preserved

- Existing Streamlit layout and PMU API flow.
- Existing public functions `rank_pmu_horses()` and `generate_pmu_tickets()`.
- Existing column names used by the app, with additional analytical columns.
- Existing project structure; no full rebuild.

## Changes

1. Reworked `pmu_engine.py` to filter NP/Forfait runners consistently, normalize music and numeric inputs, and avoid using horse number as a proxy for class.
2. Market probabilities are de-vigged only for runners with valid odds. Missing odds are left missing rather than assigned invented market shares.
3. Added bounded `Surprise/10`, outsider profile, consistency, Top3/Top5 historical frequency, and data-quality indicators. High odds alone do not create a surprise bonus; at least three independent signals and low fault risk are required for the qualified profile.
4. Added record-time parsing and field-relative speed comparison when a valid record is present. Missing track, distance, draw, and equipment evidence is not fabricated.
5. Changed simulation to an explicit Plackett-Luce exponential-race process, with deterministic seed support and a 5,000-simulation default. Expected totals are 100% Win, 300% Top3 and 500% Top5 across a full field (subject to display rounding).
6. Added a strict ML artifact schema and JSON manifest gate. The old pickle is ignored because it has no compatible manifest and its training features differ from inference features. ML is not silently treated as active.
7. Reworked ticket construction to use all valid runners, prioritize portfolio coverage, avoid duplicate combinations, cap overlap at two for five-ticket Quinté portfolios when feasible, and make ticket #5 exclude the actual lowest-odds market favorite.
8. Replaced the old training script that hardcoded a short set of result dates with a historical-data trainer requiring race IDs, official Win/Top3/Top5 labels, 30+ distinct races, grouped calibration folds, and chronological holdout.
9. Added optional `requirements-ml.txt`; the main UI dependencies remain unchanged.
10. Updated the existing app display to show engine diagnostics and ticket type without changing the overall layout.

## Verification

- `python -m unittest discover -v`: 18 passed.
- `python -m py_compile app.py pmu_engine.py train_pmu_ml.py`: passed.
- Training was intentionally not performed: supplied history has 126 rows over 8 dates and lacks `race_id`, `y_win`, `speed_norm`, `odds_move`, and `data_quality`. Current legacy model remains on disk but is not loaded.

## Important limitation

Current Win/Top3/Top5 figures remain heuristic simulation estimates until a sufficiently large, race-grouped historical dataset and a compatible calibrated model are available. No win rate or financial return is claimed.
