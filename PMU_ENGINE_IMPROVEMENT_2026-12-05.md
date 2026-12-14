# PMU engine improvement — 2026-12-05

## Changes in this package
- Keeps the existing PMU app, API, interface and function signatures.
- Adds a recent-form acceleration signal, a bounded regression penalty and a best-recent-performance contribution to the heuristic form score.
- Calculates `Top4%` from the same no-replacement race simulation. Where a compatible Top3/Top5 compact model is active, Top4 is projected between them so the per-horse estimates remain coherent.
- Ticket selection now follows the requested bet size: 3 selections use `Top3%`, 4 use `Top4%`, and 5 use `Top5%`. Existing multi-ticket diversification and the fifth-ticket outsider/chaos rule remain.
- Evaluation now reports Top3/Top4/Top5 recall and precision when the relevant actual and predicted sets are supplied.
- Adds tests for Top4 totals, Trio target selection and the new form features.

## Validation
Run from the project folder:
```powershell
python -m unittest -v
```

## Important limitations
- The compact CatBoost folder in this ZIP contains its README only; no trained compact model manifest or model files are present. Therefore the engine continues to use the heuristic Plackett-Luce simulation unless a compatible model is trained and installed.
- `Win%`, `Top3%`, `Top4%` and `Top5%` are model/simulation estimates, not calibrated guarantees.
- These changes optimize the ranking and combination objective; they do not establish that the first 3/4/5 finishers will be captured. Historical, race-by-race backtesting on a larger dataset is needed before claiming improved hit rate.
- Check official starters, withdrawals and odds immediately before any race.

## Mise à jour sélection TopN — 2026-12-05 (révision)
- La sélection d'une combinaison privilégie maintenant davantage le signal de la zone visée : Top3 pour Tiercé, Top4 pour Quarté, Top5 pour Quinté.
- Le score générique et le signal Win restent secondaires; le risque de faute récent est pénalisé de façon bornée.
- Un bonus de cohésion par paires favorise le regroupement des meilleurs profils dans la même combinaison, sans remplacer le signal TopN.
- L'interface affiche la somme du signal TopN des chevaux sélectionnés et leur risque de faute moyen.
- Les cotes absentes ne sont toujours pas inventées. Les sorties restent indicatives et non calibrées tant qu'un modèle validé n'est pas entraîné.
