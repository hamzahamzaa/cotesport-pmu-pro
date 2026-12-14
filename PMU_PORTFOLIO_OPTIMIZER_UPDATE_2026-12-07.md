# Mise à jour — Optimisation du portefeuille PMU (07/12/2026)

- Le générateur construit désormais des scénarios Top-N simulés à partir des signaux Top3/Top4/Top5 réellement disponibles.
- Les combinaisons sont choisies par gain marginal attendu du meilleur ticket du portefeuille, avec un bonus limité de qualité individuelle et de diversité des partants.
- Le chevauchement entre tickets reste plafonné à deux chevaux pour un portefeuille Quinté de cinq tickets ou plus, lorsque c'est possible.
- Le ticket « Chaos » qui excluait artificiellement le favori du marché a été supprimé : le 5e ticket est lui aussi optimisé.
- L'indicateur cumulé TopN est affiché comme score non probabiliste, et la couverture des numéros est nommée diversité des partants.
- Les scénarios sont reproductibles pour une même course et un même classement (graine déterministe).

## Limites

Cette optimisation ne garantit aucun résultat. Les scénarios utilisent les signaux du modèle comme poids relatifs, pas comme probabilités calibrées. Il faut accumuler des courses historiques et faire un backtest chronologique pour mesurer Top3/Top5, 3/5, 4/5 et 5/5 sur des données hors entraînement.
