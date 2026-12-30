import unittest

import numpy as np
import pandas as pd

import ml_predict


def _make_synthetic_dataset(n_races: int = 8, n_drivers: int = 10) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    rows = []
    for rid in range(n_races):
        # Assign true finishing order strongly correlated with grid + driver skill
        skills = np.arange(1, n_drivers + 1, dtype=float)
        noise = rng.normal(0, 0.9, size=n_drivers)
        finish_order = np.argsort(skills + noise) + 1
        for idx in range(n_drivers):
            grid = idx + 1
            finish = int(finish_order[idx])
            rows.append(
                {
                    "race_id": rid,
                    "year": 2025,
                    "round": rid + 1,
                    "event_name": f"Test GP {rid + 1}",
                    "event_date": f"2025-0{(rid % 9) + 1}-01",
                    "driver_code": f"D{idx + 1:02d}",
                    "driver_name": f"Driver {idx + 1}",
                    "team_name": f"Team {(idx // 2) + 1}",
                    "team_color": "#FF1E00",
                    "grid_position": grid,
                    "recent_form_avg": float(grid) + 0.2,
                    "season_avg_finish": float(grid) + 0.1,
                    "team_form_avg": float((idx // 2) * 2 + 1.5),
                    "circuit_avg_finish": float(grid),
                    "grid_delta_avg": 0.0,
                    "dnf_rate": 0.05,
                    "finishing_position": finish,
                    "relevance": max(1, 21 - finish),
                }
            )
    return pd.DataFrame(rows)


class TestMlPredictPipeline(unittest.TestCase):
    def test_is_dnf_classification(self):
        self.assertFalse(ml_predict._is_dnf("Finished", "1"))
        self.assertFalse(ml_predict._is_dnf("+1 Lap", "12"))
        self.assertTrue(ml_predict._is_dnf("Engine", "R"))
        self.assertTrue(ml_predict._is_dnf("Collision", "D"))

    def test_spearman_correlation(self):
        a = np.array([1, 2, 3, 4, 5])
        self.assertAlmostEqual(ml_predict._spearman_corr(a, a), 1.0, places=5)
        self.assertAlmostEqual(ml_predict._spearman_corr(a, a[::-1]), -1.0, places=5)

    def test_walk_forward_cv_and_backtest_are_leak_free(self):
        df = _make_synthetic_dataset(n_races=8, n_drivers=10)

        cv = ml_predict._evaluate_walk_forward(df, eval_races=3)
        self.assertEqual(cv["races_evaluated"], 3)
        self.assertGreaterEqual(cv["top5_overlap"], 0.4)
        self.assertGreater(cv["spearman"], 0.3)

        options = ml_predict.get_backtest_race_options(df, min_prior_races=5)
        self.assertEqual(len(options), 3)

        target_id = options[0]["race_id"]
        rows, metrics = ml_predict.run_race_backtest(df, target_id)
        self.assertEqual(len(rows), 10)
        self.assertEqual(metrics["prior_races_trained"], target_id)
        self.assertEqual([r["predicted_position"] for r in rows], list(range(1, 11)))

    def test_full_model_importances_sum_near_100(self):
        df = _make_synthetic_dataset(n_races=8, n_drivers=10)
        model, importances = ml_predict._train_full_model(df)
        self.assertIsNotNone(model)
        self.assertEqual(len(importances), len(ml_predict.FEATURES))
        self.assertAlmostEqual(sum(importances.values()), 100.0, delta=1.5)


if __name__ == "__main__":
    unittest.main()
