import unittest
from unittest.mock import patch

import openf1_api


class TestOpenF1ApiHelpers(unittest.TestCase):
    def test_format_driver_name(self):
        self.assertEqual(openf1_api._format_driver_name("Max VERSTAPPEN", "fallback"), "Max Verstappen")
        self.assertEqual(openf1_api._format_driver_name("Andrea Kimi ANTONELLI", "fallback"), "Andrea Kimi Antonelli")
        self.assertEqual(openf1_api._format_driver_name(None, "Driver #22"), "Driver #22")

    def test_upgrade_headshot_url(self):
        raw = "https://media.formula1.com/drivers/VER.png.transform/1col/image.png"
        self.assertEqual(
            openf1_api._upgrade_headshot_url(raw),
            "https://media.formula1.com/drivers/VER.png",
        )
        direct = "https://media.formula1.com/common/f1/2026/ferrari/chalec01.webp"
        self.assertEqual(openf1_api._upgrade_headshot_url(direct), direct)
        self.assertIsNone(openf1_api._upgrade_headshot_url(None))

    @patch("openf1_api._get")
    @patch("openf1_api.get_latest_session", return_value={"year": 2026})
    def test_backfill_resolves_driver_by_number(self, _mock_latest, mock_get):
        def fake_get(endpoint, params=None):
            if endpoint == "sessions":
                return []
            if endpoint == "drivers" and params == {"driver_number": 22}:
                return [
                    {
                        "driver_number": 22,
                        "full_name": "Yuki TSUNODA",
                        "name_acronym": "TSU",
                        "team_name": "Racing Bulls",
                        "team_colour": "6C98FF",
                        "headshot_url": None,
                    }
                ]
            return []

        mock_get.side_effect = fake_get
        resolved = openf1_api._backfill_missing_drivers({}, {22})
        self.assertIn(22, resolved)
        self.assertEqual(resolved[22]["name_acronym"], "TSU")
        self.assertEqual(resolved[22]["team_name"], "Racing Bulls")


if __name__ == "__main__":
    unittest.main()
