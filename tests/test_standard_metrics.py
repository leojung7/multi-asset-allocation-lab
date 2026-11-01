import unittest

import numpy as np
import pandas as pd

from src.framework.standard_metrics import calculate_standard_metrics


class StandardMetricsTests(unittest.TestCase):
    def test_metrics_use_aligned_returns_weights_turnover_and_costs(self) -> None:
        index = pd.date_range("2020-01-01", periods=4, freq="D")
        returns = pd.Series([0.01, -0.02, 0.01, 0.0], index=index)
        weights = pd.DataFrame(
            {"ASSET": [0.5, 0.5, 0.0, 0.0], "CASH": [0.5, 0.5, 1.0, 1.0]},
            index=index,
        )
        turnover = pd.Series([0.0, 0.0, 1.0, 0.0], index=index)
        costs = pd.Series([0.0, 0.0, 0.001, 0.0], index=index)
        cash = pd.Series([0.0, 0.0, 0.0, 0.0], index=index)
        benchmark = pd.Series([0.01, -0.01, 0.01, -0.01], index=index)

        metrics = calculate_standard_metrics(
            returns,
            weights,
            turnover,
            costs,
            cash,
            benchmark,
            cash_proxy="CASH",
            periods_per_year=4,
        )

        self.assertAlmostEqual(metrics["annualized_net_return"], (1.01 * 0.98 * 1.01) ** 1 - 1)
        self.assertAlmostEqual(metrics["max_drawdown"], (1.01 * 0.98) / 1.01 - 1)
        self.assertAlmostEqual(metrics["annualized_turnover"], 1.0)
        self.assertAlmostEqual(metrics["cumulative_costs"], 0.001)
        self.assertAlmostEqual(metrics["cash_exposure_average"], 0.75)
        self.assertAlmostEqual(metrics["maximum_single_weight"], 1.0)
        self.assertTrue(np.isfinite(metrics["net_sharpe_zero_risk_free"]))

    def test_metrics_reject_misaligned_series(self) -> None:
        index = pd.date_range("2020-01-01", periods=2, freq="D")
        returns = pd.Series([0.0, 0.0], index=index)
        weights = pd.DataFrame({"CASH": [1.0, 1.0]}, index=index)

        with self.assertRaisesRegex(ValueError, "turnover dates"):
            calculate_standard_metrics(
                returns,
                weights,
                pd.Series([0.0], index=index[:1]),
                pd.Series([0.0, 0.0], index=index),
                returns,
                returns,
                cash_proxy="CASH",
            )


if __name__ == "__main__":
    unittest.main()
