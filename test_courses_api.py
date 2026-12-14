import unittest
from unittest.mock import patch, Mock
import courses_api

class CoursesApiParsingTests(unittest.TestCase):
    def test_programme_shape(self):
        payload = {"programme": {"reunions": [{
            "numOfficiel": 1,
            "hippodrome": {"libelleCourt": "VINCENNES"},
            "courses": [{"numOrdre": 2, "libelle": "PRIX TEST", "nombreDeclaresPartants": 14, "heureDepart": 1795881600000}]
        }]}}
        rows = courses_api._course_rows(payload)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["r"], 1)
        self.assertEqual(rows[0]["c"], 2)
        self.assertIn("VINCENNES", rows[0]["label"])

    def test_participants_shape(self):
        payload = {"participants": [{
            "numPmu": 7, "nom": "CHEVAL TEST", "musique": "5p5p8p(25)1p1p",
            "dernierRapportDirect": {"rapport": 4.8},
            "jockey": {"nom": "JOCKEY"}, "entraineur": {"nom": "ENTRAINEUR"}
        }]}
        rows = courses_api._extract_participants(payload)
        self.assertEqual(rows[0]["N"], 7)
        self.assertEqual(rows[0]["Cote"], 4.8)
        self.assertEqual(rows[0]["musique"], "5p5p8p(25)1p1p")


    def test_quinte_plus_is_detected_only_from_official_bet_type(self):
        payload = {"programme": {"reunions": [{
            "numOfficiel": 1,
            "hippodrome": {"libelleCourt": "VINCENNES"},
            "courses": [
                {"numOrdre": 1, "libelle": "COURSE SIMPLE", "nombreDeclaresPartants": 16,
                 "paris": [{"typePari": "SIMPLE_GAGNANT"}]},
                {"numOrdre": 4, "libelle": "PRIX QUINTE", "nombreDeclaresPartants": 16,
                 "paris": [{"typePari": "QUINTE_PLUS", "nbChevauxReglementaire": 5}]},
            ]
        }]}}
        rows = courses_api._course_rows(payload)
        self.assertEqual([row["is_quinte"] for row in rows], [False, True])
        self.assertEqual(courses_api.get_default_race_index(rows), 1)

    def test_default_race_index_falls_back_without_quinte_marker(self):
        races = [{"is_quinte": False}, {"is_quinte": False}]
        self.assertEqual(courses_api.get_default_race_index(races), 0)
        self.assertEqual(courses_api.get_default_race_index([]), 0)

    def test_turfbzh_enrichment_is_optional_without_key(self):
        runners = [{"N": 4, "nom": "CHEVAL", "Cote": 3.2}]
        merged, status = courses_api.enrich_with_turfbzh(runners, "04122026", 1, 4, api_key="")
        self.assertEqual(merged, runners)
        self.assertIn("clé API absente", status)

    @patch.object(courses_api._SESSION, "get")
    def test_turfbzh_enrichment_only_fills_missing_values(self, mock_get):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"data": {"partants": [
            {"num": 4, "ELO_Cheval": 1580, "Turf_Points": 42, "Cote_BZH": 5.1}
        ]}}
        mock_get.return_value = response
        runners = [{"N": 4, "nom": "CHEVAL", "Cote": 3.2, "ELO_Cheval": None}]
        merged, status = courses_api.enrich_with_turfbzh(
            runners, "04122026", 1, 4, hippodrome="VINCENNES", api_key="test-key"
        )
        self.assertEqual(merged[0]["ELO_Cheval"], 1580)
        self.assertEqual(merged[0]["Turf_Points"], 42)
        self.assertEqual(merged[0]["Cote"], 3.2)
        self.assertTrue(merged[0]["_turfbzh_enriched"])
        self.assertIn("1/1 chevaux enrichis", status)


if __name__ == '__main__':
    unittest.main()
