import unittest
from pmu_compact_adapter import FEATURES, build_live_features, predict_compact

class CompactAdapterTests(unittest.TestCase):
    def test_engine_features_are_fully_observed(self):
        row={
            "_wf":6.2,"_t5f":0.6,"_t3f":0.4,"_cons":0.7,"_dai":0.1,
            "_mkt_p":0.12,"_g_rat":0.8,"_n_rat":0.5,"_d4":1,"_unshod":1,
            "_top_drv":1,"_age":6,"_f_size":16,
        }
        frame, coverage=build_live_features([row])
        self.assertEqual(list(frame.columns),FEATURES)
        self.assertEqual(coverage,1.0)
        self.assertFalse(frame.isna().any().any())

    def test_missing_feature_is_not_counted(self):
        row={"_wf":1}
        _, coverage=build_live_features([row])
        self.assertLess(coverage,1.0)

    def test_untrained_compact_model_is_reported_unambiguously(self):
        rows=[{"_wf":1}]
        predictions, status, coverage=predict_compact(rows)
        self.assertIsNone(predictions)
        self.assertIn("Modèle compact non entraîné", status)
        self.assertIn("disponibilité live", status)
        self.assertNotIn("13/13 attendues", status)

if __name__=="__main__": unittest.main()
