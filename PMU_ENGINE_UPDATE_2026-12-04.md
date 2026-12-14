# PMU engine update — 2026-12-04

This update preserves the existing public function signatures:
- `rank_pmu_horses(data, race_date=None, n_sims=5000, seed=42)`
- `generate_pmu_tickets(ranked, horses_per_ticket, ticket_count)`
- `evaluate_metrics(...)`

## Changes
- Fixed ferrure normalization so digits survive normalization; D4 and 4-pieds labels can now be recognized.
- Added bounded trot priors when race metadata explicitly identifies TROT/ATTELÉ/MONTÉ: numbers 12–18 receive a small prior and higher career-gains ratios receive a small prior.
- Added bounded galop/flat/hurdle priors when race metadata explicitly identifies GALOP/PLAT/HAIES/OBSTACLE: numbers 1–9 receive a small prior and lighter handicap weights receive a relative bonus.
- Exposed discipline and handicap bonuses in the ranking output for transparency.

## Notes
- Discipline bonuses are disabled if the race metadata does not identify the discipline.
- These are bounded heuristic adjustments, not learned effects or guarantees. Probabilities remain heuristic/simulation estimates unless a compatible trained model is active.
