import unittest

import numpy as np
import pandas as pd

from src.framework.bootstrap import paired_stationary_bootstrap, stationary_bootstrap_indices
from src.framework.deflated_sharpe import deflated_sharpe_confidence
from src.framework.walk_forward import build_walk_forward_folds, select_highest_sharpe


class WalkForwardTests(unittest.TestCase):
    def test_folds_keep_embargo_and_test_windows_out_of_training(self) -> None:
        index = pd.bdate_range("2000-01-01", "2008-12-31")
        folds = build_walk_forward_folds(index, 60, 12, 12, 1, "rolling")

        self.assertEqual(folds[0].test_start, "2005-02")
        self.assertEqual(folds[0].embargo_period, "2005-01")
        self.assertEqual(len(folds[0].train_dates.to_period("M").unique()), 60)
        self.assertTrue(folds[0].train_dates[-1] < folds[0].test_dates[0])
        self.assertEqual(folds[1].test_start, "2006-02")
        self.assertEqual(folds[1].train_dates[0].to_period("M").strftime("%Y-%m"), "2001-01")

    def test_candidate_selection_uses_training_only_and_stable_ties(self) -> None:
        index = pd.date_range("2020-01-01", periods=4)
        train = pd.Series([0.01, -0.01, 0.01, -0.01], index=index)
        winner, _ = select_highest_sharpe(
            {"B": train, "A": train.copy()},
            index,
            periods_per_year=4,
        )
        self.assertEqual(winner, "A")


class BootstrapAndDeflatedSharpeTests(unittest.TestCase):
    def test_stationary_bootstrap_is_reproducible_and_paired(self) -> None:
        a = np.array([0.01, 0.02, -0.01, 0.03, -0.02, 0.01])
        b = np.zeros_like(a)
        first = stationary_bootstrap_indices(6, 100, 3, 42)
        second = stationary_bootstrap_indices(6, 100, 3, 42)
        self.assertTrue(np.array_equal(first, second))

        result = paired_stationary_bootstrap(a, b, 200, 3, 42)
        self.assertGreater(result.observed_annualized_difference, 0.0)
        self.assertLessEqual(result.confidence_interval_lower, result.confidence_interval_upper)
        self.assertGreaterEqual(result.one_sided_p_value, 0.0)
        self.assertLessEqual(result.one_sided_p_value, 1.0)

    def test_deflated_sharpe_returns_probability(self) -> None:
        returns = pd.Series(np.tile([0.01, -0.002, 0.004, -0.001], 100))
        result = deflated_sharpe_confidence(returns, trial_count=21)
        self.assertGreaterEqual(result["confidence"], 0.0)
        self.assertLessEqual(result["confidence"], 1.0)
        self.assertGreater(result["sharpe"], 0.0)


if __name__ == "__main__":
    unittest.main()
