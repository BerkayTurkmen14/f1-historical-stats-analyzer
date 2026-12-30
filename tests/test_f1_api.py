import unittest
from unittest.mock import patch

import f1_api


SAMPLE_RACES = [
    {
        "round": "1",
        "raceName": "Bahrain Grand Prix",
        "Results": [
            {
                "position": "1",
                "positionText": "1",
                "grid": "1",
                "points": "26",
                "status": "Finished",
                "Driver": {"driverId": "max_verstappen", "code": "VER", "givenName": "Max", "familyName": "Verstappen"},
                "Constructor": {"name": "Red Bull"},
                "FastestLap": {"rank": "1"},
            },
            {
                "position": "4",
                "positionText": "4",
                "grid": "6",
                "points": "12",
                "status": "+1 Lap",
                "Driver": {"driverId": "lewis_hamilton", "code": "HAM", "givenName": "Lewis", "familyName": "Hamilton"},
                "Constructor": {"name": "Ferrari"},
                "FastestLap": {"rank": "3"},
            },
        ],
    },
    {
        "round": "2",
        "raceName": "Saudi Arabian Grand Prix",
        "Results": [
            {
                "position": "2",
                "positionText": "2",
                "grid": "3",
                "points": "18",
                "status": "Finished",
                "Driver": {"driverId": "lewis_hamilton", "code": "HAM", "givenName": "Lewis", "familyName": "Hamilton"},
                "Constructor": {"name": "Ferrari"},
                "FastestLap": {"rank": "1"},
            },
            {
                "position": "18",
                "positionText": "R",
                "grid": "2",
                "points": "0",
                "status": "Engine",
                "Driver": {"driverId": "max_verstappen", "code": "VER", "givenName": "Max", "familyName": "Verstappen"},
                "Constructor": {"name": "Red Bull"},
                "FastestLap": {"rank": "5"},
            },
        ],
    },
]

SAMPLE_STANDINGS = [
    {
        "position": "1",
        "points": "30",
        "wins": "0",
        "Driver": {"driverId": "lewis_hamilton", "code": "HAM", "givenName": "Lewis", "familyName": "Hamilton"},
        "Constructors": [{"name": "Ferrari"}],
    },
    {
        "position": "2",
        "points": "26",
        "wins": "1",
        "Driver": {"driverId": "max_verstappen", "code": "VER", "givenName": "Max", "familyName": "Verstappen"},
        "Constructors": [{"name": "Red Bull"}],
    },
]


class TestF1ApiStats(unittest.TestCase):
    @patch("f1_api.get_season_race_results", return_value=SAMPLE_RACES)
    def test_driver_stats_summary_dnfs_and_top5(self, _mock_races):
        summary = f1_api.get_driver_stats_summary(2026)

        self.assertIn("VER", summary)
        self.assertIn("HAM", summary)

        # VER: 1 win, 1 podium, 1 top5, 1 DNF (Engine)
        self.assertEqual(summary["VER"]["wins"], 1)
        self.assertEqual(summary["VER"]["podiums"], 1)
        self.assertEqual(summary["VER"]["top5"], 1)
        self.assertEqual(summary["VER"]["dnfs"], 1)

        # HAM: +1 Lap is NOT a DNF; 0 wins, 1 podium, 2 top5 finishes, 0 DNFs
        self.assertEqual(summary["HAM"]["wins"], 0)
        self.assertEqual(summary["HAM"]["podiums"], 1)
        self.assertEqual(summary["HAM"]["top5"], 2)
        self.assertEqual(summary["HAM"]["dnfs"], 0)

    @patch("f1_api._get_season_qualifying_cached", return_value=[])
    @patch("f1_api.get_season_race_results", return_value=SAMPLE_RACES)
    def test_season_h2h_duel(self, _mock_races, _mock_quali):
        duel = f1_api.get_season_h2h_duel(2026, "VER", "HAM")

        self.assertEqual(duel["shared_races"], 2)
        self.assertEqual(duel["race_1"], 1)
        self.assertEqual(duel["race_2"], 1)
        self.assertEqual(duel["quali_1"], 2)
        self.assertEqual(duel["quali_2"], 0)
        self.assertEqual(duel["fastest_laps_1"], 1)
        self.assertEqual(duel["fastest_laps_2"], 1)

    def test_constructor_logo_resolution(self):
        for team in (
            "Mercedes",
            "Ferrari",
            "Red Bull Racing",
            "McLaren",
            "Aston Martin",
            "Alpine F1 Team",
            "Williams",
            "Haas F1 Team",
            "Racing Bulls",
            "Audi",
            "Cadillac",
        ):
            logo = f1_api.get_constructor_logo(team)
            self.assertIsNotNone(logo, f"Missing logo for {team}")
            self.assertTrue(logo.startswith("https://media.formula1.com/"))

        self.assertIsNone(f1_api.get_constructor_logo("Unknown Fictional Team"))

    def test_mystery_drivers_integrity(self):
        self.assertGreaterEqual(len(f1_api.MYSTERY_DRIVERS), 25)
        seen_ids = set()
        for entry in f1_api.MYSTERY_DRIVERS:
            self.assertNotIn(entry["driver_id"], seen_ids)
            seen_ids.add(entry["driver_id"])
            self.assertTrue(entry["name"])
            self.assertTrue(entry["teams"])
            self.assertTrue(entry["hint"])


if __name__ == "__main__":
    unittest.main()
