import unittest
from booking import Pick, run_booking_flow

class BookingSafetyTests(unittest.TestCase):
    def test_no_fake_booking_code_is_returned(self):
        pick = Pick('A - B', 'League', '20:00', '1X', 0.7, 5.0)
        result = run_booking_flow([pick])
        self.assertFalse(result.success)
        self.assertEqual(result.booking_code, '')
        self.assertIn('Aucun pari', result.message)

if __name__ == '__main__':
    unittest.main()
