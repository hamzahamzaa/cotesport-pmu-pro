import unittest
from pmu_engine import parse_music, rank_pmu_horses, generate_pmu_tickets, evaluate_metrics

class PMUEngineTests(unittest.TestCase):
    def test_music_year_is_removed_and_recent_results_parsed(self):
        self.assertEqual([x['place'] for x in parse_music('5p5p8p(25)1p1p')], [5, 5, 8, 1, 1])

    def test_ranking_works_with_live_like_rows(self):
        rows = [
            {'N': 1, 'nom': 'ALPHA', 'musique': '1p2p3p', 'Cote': 3.2},
            {'N': 2, 'nom': 'BETA', 'musique': '8pDa0a', 'Cote': 8.0},
            {'N': 3, 'nom': 'GAMMA', 'musique': '2p2p1p', 'Cote': None},
            {'N': 4, 'nom': 'DELTA', 'musique': '3p4p2p', 'Cote': 5.0},
            {'N': 5, 'nom': 'EPSILON', 'musique': '1p1p1p', 'Cote': 6.0},
        ]
        ranked = rank_pmu_horses(rows)
        self.assertEqual(len(ranked), 5)
        self.assertIn('Score/10', ranked.columns)
        self.assertTrue(ranked['Score/10'].between(0, 10).all())

    def test_outsider_signal_is_added_and_bounded(self):
        ranked = rank_pmu_horses([
            {'N': 1, 'nom': 'FAVORI', 'musique': '1h2h1h', 'Cote': 2.5, 'handicap_poids': 60},
            {'N': 2, 'nom': 'OUTSIDER', 'musique': '2h3h4h', 'Cote': 18.0, 'handicap_poids': 53},
            {'N': 3, 'nom': 'LONGSHOT', 'musique': '0hAh9h', 'Cote': 90.0, 'handicap_poids': 62},
            {'N': 4, 'nom': 'MID', 'musique': '3h4h5h', 'Cote': 12.0, 'handicap_poids': 56},
        ])
        self.assertIn('Surprise/10', ranked.columns)
        self.assertIn('Profil outsider', ranked.columns)
        self.assertTrue(ranked['Surprise/10'].between(0, 10).all())

    def test_tickets_are_distinct(self):
        ranked = rank_pmu_horses([
            {'N': i, 'nom': f'H{i}', 'musique': '1p2p3p', 'Cote': float(i + 2)}
            for i in range(1, 9)
        ])
        tickets = generate_pmu_tickets(ranked, 5, 4)
        combos = [tuple(t['chevaux']) for t in tickets]
        self.assertEqual(len(combos), len(set(combos)))
        self.assertTrue(all(len(c) == 5 for c in combos))


    def test_non_partants_are_excluded_from_ranking_and_tickets(self):
        rows = [
            {'N': 1, 'nom': 'PARTANT', 'musique': '1h2h3h', 'Cote': 3.0, 'statut': 'PARTANT'},
            {'N': 2, 'nom': 'NON PARTANT', 'musique': '1h1h1h', 'Cote': 1.5, 'statut': 'NON_PARTANT'},
            {'N': 3, 'nom': 'FORFAIT', 'musique': '1h1h1h', 'Cote': 1.8, 'statut': 'FORFAIT'},
            {'N': 4, 'nom': 'AUTRE', 'musique': '2h2h2h', 'Cote': 4.0, 'statut': 'PARTANT'},
            {'N': 5, 'nom': 'AUTRE2', 'musique': '3h3h3h', 'Cote': 5.0, 'statut': 'PARTANT'},
        ]
        ranked = rank_pmu_horses(rows)
        self.assertEqual(set(ranked['N']), {1, 4, 5})
        tickets = generate_pmu_tickets(ranked, 3, 1)
        self.assertTrue(all(n not in {2, 3} for n in tickets[0]['chevaux']))

    def test_ticket_diversity_prefers_at_least_two_different_horses(self):
        ranked = rank_pmu_horses([
            {'N': i, 'nom': f'H{i}', 'musique': f'{i}p2p3p', 'Cote': float(i + 2)}
            for i in range(1, 11)
        ])
        tickets = generate_pmu_tickets(ranked, 5, 3)
        self.assertEqual(len(tickets), 3)
        for i in range(len(tickets)):
            for j in range(i + 1, len(tickets)):
                self.assertLessEqual(len(set(tickets[i]['chevaux']) & set(tickets[j]['chevaux'])), 3)


    def test_all_sixteen_runners_are_considered_for_five_quinte_tickets(self):
        ranked = rank_pmu_horses([
            {'N': i, 'nom': f'H{i}', 'musique': '3p4p5p', 'Cote': 5.0 + i * 0.1}
            for i in range(1, 17)
        ])
        tickets = generate_pmu_tickets(ranked, 5, 5)
        covered = {n for ticket in tickets for n in ticket['chevaux']}
        self.assertEqual(len(tickets), 5)
        self.assertIn(16, covered)
        self.assertGreaterEqual(len(covered), 15)

    def test_quinte_tickets_limit_pairwise_overlap_when_possible(self):
        ranked = rank_pmu_horses([
            {'N': i, 'nom': f'H{i}', 'musique': '2p3p4p', 'Cote': 4.0 + i * 0.2}
            for i in range(1, 17)
        ])
        tickets = generate_pmu_tickets(ranked, 5, 5)
        for i in range(len(tickets)):
            for j in range(i + 1, len(tickets)):
                self.assertLessEqual(len(set(tickets[i]['chevaux']) & set(tickets[j]['chevaux'])), 2)


    def test_market_odds_are_not_fabricated_when_missing(self):
        ranked = rank_pmu_horses([
            {'N': 1, 'nom': 'A', 'musique': '1p2p3p', 'Cote': None},
            {'N': 2, 'nom': 'B', 'musique': '2p3p4p', 'Cote': None},
            {'N': 3, 'nom': 'C', 'musique': '3p4p5p', 'Cote': None},
        ])
        self.assertTrue(ranked['Marché/10'].isna().all())
        self.assertTrue(ranked['Cote'].isna().all())

    def test_probabilities_have_expected_race_totals(self):
        ranked = rank_pmu_horses([
            {'N': i, 'nom': f'H{i}', 'musique': '1p2p3p4p', 'Cote': float(i + 2)}
            for i in range(1, 9)
        ], n_sims=5000)
        self.assertAlmostEqual(float(ranked['Win%'].sum()), 100.0, delta=0.2)
        self.assertAlmostEqual(float(ranked['Top3%'].sum()), 300.0, delta=0.2)
        self.assertAlmostEqual(float(ranked['Top5%'].sum()), 500.0, delta=0.2)
        self.assertTrue((ranked['Top5%'] >= ranked['Top3%']).all())

    def test_fifth_ticket_is_optimized_diversification_not_forced_favorite_exclusion(self):
        ranked = rank_pmu_horses([
            {'N': 1, 'nom': 'RANKED_FIRST', 'musique': '8p8p8p', 'Cote': 12.0},
            {'N': 2, 'nom': 'MARKET_FAVORITE', 'musique': '3p3p3p', 'Cote': 1.8},
            {'N': 3, 'nom': 'C', 'musique': '2p2p2p', 'Cote': 4.0},
            {'N': 4, 'nom': 'D', 'musique': '4p4p4p', 'Cote': 5.0},
            {'N': 5, 'nom': 'E', 'musique': '5p5p5p', 'Cote': 6.0},
            {'N': 6, 'nom': 'F', 'musique': '6p6p6p', 'Cote': 7.0},
            {'N': 7, 'nom': 'G', 'musique': '7p7p7p', 'Cote': 8.0},
        ])
        tickets = generate_pmu_tickets(ranked, 3, 5)
        self.assertEqual(len(tickets), 5)
        self.assertEqual(tickets[4]['type'], 'Diversification optimisée')
        self.assertFalse(tickets[4]['favori_exclu'])
        self.assertEqual(len(tickets[4]['chevaux']), 3)


    def test_ten_ticket_portfolio_is_reproducible_and_covers_full_field(self):
        import pandas as pd
        ranked = pd.DataFrame([
            {'N': i, 'Score/10': 10 - i * 0.2,
             'Top3%': max(1, 30 - i), 'Top4%': max(1, 40 - i * 1.5),
             'Top5%': max(1, 55 - i * 2.5), 'Win%': max(0.5, 16 - i),
             'Cote': float(i + 1), 'RisqueFaute%': 5 if i < 10 else 20}
            for i in range(1, 17)
        ])
        first = generate_pmu_tickets(ranked, 5, 10)
        second = generate_pmu_tickets(ranked, 5, 10)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 10)
        self.assertEqual(len({tuple(t['chevaux']) for t in first}), 10)
        self.assertEqual({n for t in first for n in t['chevaux']}, set(range(1, 17)))
        self.assertTrue(all(t['simulation_count'] == 1400 for t in first))
        self.assertTrue(all('non probabiliste' in t['portfolio_objective'] for t in first))

    def test_evaluate_metrics_computes_recall_and_probability_scores(self):
        metrics = evaluate_metrics(
            actual_top5=[1, 2, 3, 4, 5], predicted_top5=[1, 2, 8, 9],
            actual_top3=[1, 2, 3], predicted_top3=[1, 3, 4],
            y_true=[1, 0], probabilities=[0.8, 0.2],
        )
        self.assertAlmostEqual(metrics['Top5 Recall'], 0.4)
        self.assertAlmostEqual(metrics['Top3 Recall'], 2 / 3)
        self.assertAlmostEqual(metrics['Brier Score'], 0.04)
        top4_metrics = evaluate_metrics(
            actual_top5=[1, 2, 3, 4, 5], predicted_top5=[1, 2, 3, 8],
            actual_top4=[1, 2, 3, 4], predicted_top4=[1, 2, 3, 8],
        )
        self.assertAlmostEqual(top4_metrics['Top4 Recall'], 0.75)
        self.assertAlmostEqual(top4_metrics['Top4 Precision'], 0.75)

    def test_legacy_model_is_not_loaded_without_manifest(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import pmu_engine
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / 'pmu_ml_model.pkl'
            manifest = Path(tmp) / 'pmu_ml_model.json'
            model.write_bytes(b'not-a-pickle')
            with patch.object(pmu_engine.Path, 'resolve', return_value=Path(tmp) / 'pmu_engine.py'):
                artifact, status = pmu_engine._load_compatible_model()
            self.assertIsNone(artifact)
            self.assertIn('manifeste', status)


    def test_race_metadata_injected_by_app_is_recognized(self):
        ranked = rank_pmu_horses([
            {'N': 13, 'nom': 'TROT A', 'musique': '1a2a3a', 'gains': 250000, '_race_discipline': 'TROT ATTELÉ'},
            {'N': 4, 'nom': 'TROT B', 'musique': '2a3a4a', 'gains': 100000, '_race_discipline': 'TROT ATTELÉ'},
        ])
        self.assertEqual(len(ranked), 2)
        self.assertIn('Score/10', ranked.columns)

    def test_trot_ranking_uses_gains_without_unbound_variable(self):
        ranked = rank_pmu_horses([
            {'N': 12, 'nom': 'TROT A', 'musique': '1a2a3a', 'gains': 250000, 'discipline': 'TROT ATTELÉ'},
            {'N': 4, 'nom': 'TROT B', 'musique': '2a3a4a', 'gains': 100000, 'discipline': 'TROT ATTELÉ'},
        ])
        self.assertEqual(len(ranked), 2)

    def test_catboost_features_derive_only_observable_form_rates(self):
        import json
        from pathlib import Path
        from pmu_catboost_adapter import build_features
        manifest = json.loads((Path(__file__).parent / 'pmu_models' / 'feature_manifest.json').read_text(encoding='utf-8'))
        frame, coverage, total = build_features([{
            'N': 7, 'age': 6, 'musique': '1a2aDa4a', 'nombre_victoire': 3,
            'nombre_place': 5, 'Courses_courues': 20, 'gains': 120000,
            'jockey': 'JOCKEY TEST', 'entraineur': 'TRAINER TEST',
            '_race_distance': 2700, '_race_discipline': 'TROT ATTELÉ',
            '_race_hippodrome': 'VINCENNES'
        }], manifest)
        self.assertGreater(coverage, 0)
        self.assertEqual(total, 49)
        self.assertAlmostEqual(float(frame.loc[0, 'Taux_Victoire']), 3 / 20)
        self.assertAlmostEqual(float(frame.loc[0, 'Taux_Place']), 5 / 20)
        self.assertGreaterEqual(float(frame.loc[0, 'Taux_Incident']), 0)
        self.assertTrue(__import__('math').isnan(frame.loc[0, 'ELO_Cheval']))


    def test_probabilities_include_coherent_top4_total(self):
        ranked = rank_pmu_horses([
            {'N': i, 'nom': f'H{i}', 'musique': '1p2p3p4p', 'Cote': float(i + 2)}
            for i in range(1, 9)
        ], n_sims=5000)
        self.assertIn('Top4%', ranked.columns)
        self.assertAlmostEqual(float(ranked['Top4%'].sum()), 400.0, delta=0.2)
        self.assertTrue((ranked['Top4%'] >= ranked['Top3%']).all())
        self.assertTrue((ranked['Top5%'] >= ranked['Top4%']).all())

    def test_trio_ticket_uses_top3_target_signal(self):
        import pandas as pd
        ranked = pd.DataFrame([
            {'N': 1, 'Score/10': 10, 'Top3%': 10, 'Top4%': 20, 'Top5%': 30, 'Win%': 5, 'Cote': 2.0},
            {'N': 2, 'Score/10': 9, 'Top3%': 90, 'Top4%': 80, 'Top5%': 70, 'Win%': 40, 'Cote': 3.0},
            {'N': 3, 'Score/10': 8, 'Top3%': 80, 'Top4%': 70, 'Top5%': 60, 'Win%': 30, 'Cote': 4.0},
            {'N': 4, 'Score/10': 7, 'Top3%': 70, 'Top4%': 60, 'Top5%': 50, 'Win%': 20, 'Cote': 5.0},
        ])
        ticket = generate_pmu_tickets(ranked, 3, 1)[0]
        self.assertEqual(set(ticket['chevaux']), {2, 3, 4})
        self.assertEqual(ticket['objectif'], 'Objectif Top3')

    def test_trio_selection_penalizes_high_recent_fault_risk(self):
        import pandas as pd
        ranked = pd.DataFrame([
            {'N': 1, 'Score/10': 10, 'Top3%': 70, 'Top4%': 80, 'Top5%': 90, 'Win%': 20, 'Cote': 2.0, 'RisqueFaute%': 90},
            {'N': 2, 'Score/10': 9, 'Top3%': 70, 'Top4%': 80, 'Top5%': 90, 'Win%': 20, 'Cote': 3.0, 'RisqueFaute%': 0},
            {'N': 3, 'Score/10': 8, 'Top3%': 70, 'Top4%': 80, 'Top5%': 90, 'Win%': 20, 'Cote': 4.0, 'RisqueFaute%': 0},
            {'N': 4, 'Score/10': 7, 'Top3%': 70, 'Top4%': 80, 'Top5%': 90, 'Win%': 20, 'Cote': 5.0, 'RisqueFaute%': 0},
        ])
        ticket = generate_pmu_tickets(ranked, 3, 1)[0]
        self.assertNotIn(1, ticket['chevaux'])
        self.assertEqual(ticket['risque_faute_moyen'], 0.0)
        self.assertEqual(ticket['risque_faute_partants_renseignes'], 3)
        self.assertEqual(ticket['signal_cible'], 210.0)

    def test_missing_fault_data_is_reported_as_unknown_not_zero(self):
        import pandas as pd
        ranked = pd.DataFrame([
            {'N': 1, 'Score/10': 9, 'Top5%': 80, 'Win%': 20},
            {'N': 2, 'Score/10': 8, 'Top5%': 70, 'Win%': 15},
            {'N': 3, 'Score/10': 7, 'Top5%': 60, 'Win%': 10},
            {'N': 4, 'Score/10': 6, 'Top5%': 50, 'Win%': 5},
            {'N': 5, 'Score/10': 5, 'Top5%': 40, 'Win%': 2},
        ])
        ticket = generate_pmu_tickets(ranked, 5, 1)[0]
        self.assertIsNone(ticket['risque_faute_moyen'])
        self.assertEqual(ticket['risque_faute_partants_renseignes'], 0)

    def test_form_acceleration_features_are_exposed(self):
        ranked = rank_pmu_horses([
            {'N': 1, 'nom': 'A', 'musique': '1p2p8p9p', 'Cote': 3.0},
            {'N': 2, 'nom': 'B', 'musique': '8p9p1p2p', 'Cote': 5.0},
        ])
        self.assertIn('Accélération forme', ranked.columns)
        self.assertIn('Meilleure forme récente', ranked.columns)
        self.assertTrue(ranked['Accélération forme'].between(-1, 1).all())


    def test_engine_keeps_working_when_all_performance_data_is_missing(self):
        rows = [{'N': i, 'nom': f'H{i}', 'musique': '', 'Cote': None, 'jockey': None}
                for i in range(1, 9)]
        ranked = rank_pmu_horses(rows, n_sims=500)
        self.assertEqual(len(ranked), 8)
        self.assertTrue(ranked['Score/10'].between(0, 10).all())
        self.assertTrue(ranked['Forme/10'].isna().all())
        self.assertTrue(ranked['Marché/10'].isna().all())
        self.assertIn('aucune variable de performance exploitable', ' '.join(ranked.attrs['diagnostics']))
        tickets = generate_pmu_tickets(ranked, 5, 2)
        self.assertEqual(len(tickets), 2)

    def test_single_real_odds_is_not_treated_as_a_100_percent_market(self):
        ranked = rank_pmu_horses([
            {'N': 1, 'nom': 'A', 'musique': '1a2a3a', 'Cote': 2.0},
            {'N': 2, 'nom': 'B', 'musique': '2a3a4a', 'Cote': None},
            {'N': 3, 'nom': 'C', 'musique': '3a4a5a', 'Cote': None},
        ], n_sims=500)
        self.assertTrue(ranked['Marché/10'].isna().all())

    def test_partial_data_rebalances_score_without_crashing(self):
        ranked = rank_pmu_horses([
            {'N': 1, 'nom': 'A', 'musique': '1a2aDa'},
            {'N': 2, 'nom': 'B', 'Cote': 4.5},
            {'N': 3, 'nom': 'C', 'musique': '3a4a5a', 'jockey': 'M. RAFFIN'},
            {'N': 4, 'nom': 'D'},
        ], n_sims=500)
        self.assertEqual(len(ranked), 4)
        self.assertTrue(ranked['Score/10'].between(0, 10).all())
        self.assertTrue(ranked['Confiance données/10'].between(0, 10).all())
        self.assertIn('variables absentes ignorées', ' '.join(ranked.attrs['diagnostics']))

    def test_catboost_win_predictions_are_used_in_displayed_win_percent(self):
        from unittest.mock import patch
        import pmu_compact_adapter
        import pmu_catboost_adapter
        rows = [
            {'N': 1, 'nom': 'A', 'musique': '1a2a3a', 'Cote': 2.5, 'age': 6, 'jockey': 'J1'},
            {'N': 2, 'nom': 'B', 'musique': '2a3a4a', 'Cote': 4.0, 'age': 7, 'jockey': 'J2'},
            {'N': 3, 'nom': 'C', 'musique': '3a4a5a', 'Cote': 6.0, 'age': 5, 'jockey': 'J3'},
            {'N': 4, 'nom': 'D', 'musique': '4a5a6a', 'Cote': 8.0, 'age': 8, 'jockey': 'J4'},
            {'N': 5, 'nom': 'E', 'musique': '5a6a7a', 'Cote': 10.0, 'age': 6, 'jockey': 'J5'},
        ]
        fake = {'win': [0.70, 0.10, 0.08, 0.07, 0.05],
                'top3': [0.90, 0.70, 0.50, 0.30, 0.10],
                'top5': [0.95, 0.85, 0.70, 0.55, 0.40]}
        with patch.object(pmu_compact_adapter, 'predict_compact', return_value=(None, 'compact not trained', 0.5)), \
             patch.object(pmu_catboost_adapter, 'predict_catboost', return_value=(fake, 'CatBoost WIN/TOP3/TOP5 entraîné et chargé', 0.34)):
            ranked = rank_pmu_horses(rows, n_sims=1000, seed=123)
        scores = {int(r['N']): max(0.01, float(r['Score/10'])) ** 2 for _, r in ranked.iterrows()}
        total = sum(scores.values())
        rule = {n: v / total for n, v in scores.items()}
        raw = {n: 0.55 * rule[n] + 0.45 * fake['win'][n - 1] for n in scores}
        norm = sum(raw.values())
        expected = {n: 100.0 * raw[n] / norm for n in raw}
        actual = {int(r['N']): float(r['Win%']) for _, r in ranked.iterrows()}
        for n in expected:
            self.assertAlmostEqual(actual[n], expected[n], delta=0.03)
        self.assertEqual(ranked.attrs.get('feature_coverage'), 0.34)

if __name__ == '__main__':
    unittest.main()
