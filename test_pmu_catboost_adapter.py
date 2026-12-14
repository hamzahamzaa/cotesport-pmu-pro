import unittest
from pmu_catboost_adapter import FEATURES, CATEGORICAL, build_features, predict_catboost
import json
from pathlib import Path

class CatBoostAdapterTests(unittest.TestCase):
    def test_manifest_feature_schema_is_exact(self):
        manifest=json.loads((Path(__file__).resolve().parent / "pmu_models" / "feature_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["features"], FEATURES)
        self.assertEqual(manifest["categorical_features"], CATEGORICAL)

    def test_missing_live_features_are_not_fabricated(self):
        rows=[{"N":1,"nom":"A","musique":"1p2p3p","Cote":3.0,"jockey":"Driver"}]
        manifest=json.loads((Path(__file__).resolve().parent / "pmu_models" / "feature_manifest.json").read_text(encoding="utf-8"))
        frame, coverage, total=build_features(rows,manifest)
        self.assertEqual(frame.shape,(1,49))
        self.assertLess(coverage,0.30)
        self.assertTrue(frame["ELO_Cheval"].isna().all())

    def test_catboost_predicts_with_sparse_live_features(self):
        rows=[{"N":1,"nom":"A","musique":"1p2p3p","Cote":3.0,"jockey":"Driver"}]
        predictions,status,coverage=predict_catboost(rows)
        self.assertIsNotNone(predictions, status)
        self.assertIn("CatBoost WIN/TOP3/TOP5 entraîné et chargé",status)
        self.assertLess(coverage,0.30)
        self.assertEqual(set(predictions), {"win", "top3", "top5"})
        for values in predictions.values():
            self.assertEqual(len(values), 1)
            self.assertGreaterEqual(values[0], 0.0)
            self.assertLessEqual(values[0], 1.0)

    def test_snake_case_external_fields_are_mapped(self):
        manifest=json.loads((Path(__file__).resolve().parent / "pmu_models" / "feature_manifest.json").read_text(encoding="utf-8"))
        row={"num": 3, "elo_cheval": 1540, "taux_victoire": 0.22, "record_distance_sec": 73.4}
        frame, _, _=build_features([row], manifest)
        self.assertEqual(frame.loc[0, "ELO_Cheval"], 1540)
        self.assertAlmostEqual(frame.loc[0, "Taux_Victoire"], 0.22)
        self.assertAlmostEqual(frame.loc[0, "distanceRecord_sec"], 73.4)

    def test_catboost_predicts_with_32_percent_coverage(self):
        manifest=json.loads((Path(__file__).resolve().parent / "pmu_models" / "feature_manifest.json").read_text(encoding="utf-8"))
        row={name: 1 for name in manifest["features"][:16]}
        predictions, status, coverage=predict_catboost([row])
        self.assertGreaterEqual(coverage, 0.30)
        self.assertLess(coverage, 0.70)
        self.assertIsNotNone(predictions, status)
        self.assertIn("CatBoost WIN/TOP3/TOP5 entraîné et chargé", status)

if __name__ == "__main__":
    unittest.main()
