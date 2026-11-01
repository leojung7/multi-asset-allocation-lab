import unittest

import numpy as np
import pandas as pd

from src.framework.exposure_benchmark import exposure_matched_benchmark


class ExposureBenchmarkTests(unittest.TestCase):
    def test_single_asset_benchmark_construction(self) -> None:
        dates = pd.date_range("2020-01-01", periods=4)
        asset = pd.Series([0.10, 0.00, 0.05, -0.02], index=dates, name="arbitrary")
        position = pd.Series([1.0, 0.0, 0.5, 0.5], index=dates)
        risk_free = pd.Series([0.01, 0.01, 0.01, 0.01], index=dates)
        strategy = pd.Series([0.04, 0.01, 0.03, 0.00], index=dates)

        result = exposure_matched_benchmark(
            asset,
            position,
            strategy,
            risk_free,
            replicates=100,
            mean_block_length=2,
            seed=19,
        )

        expected_mean_exposure = 0.5
        expected = (
            expected_mean_exposure * asset
            + (1.0 - expected_mean_exposure) * risk_free
        )
        pd.testing.assert_series_equal(result.benchmark_returns, expected.rename("exposure_matched_benchmark"))
        self.assertAlmostEqual(result.mean_exposure, expected_mean_exposure)

    def test_bootstrap_is_reproducible_and_returns_intervals(self) -> None:
        dates = pd.date_range("2021-01-01", periods=80)
        asset = pd.Series(np.tile([0.02, -0.01, 0.01, 0.00], 20), index=dates)
        position = pd.Series(np.tile([0.5, 0.75, 0.25, 0.5], 20), index=dates)
        risk_free = pd.Series(0.0001, index=dates)
        strategy = position * asset + (1.0 - position) * risk_free + 0.0002
        arguments = {
            "asset_returns": asset,
            "position_held": position,
            "strategy_net_return": strategy,
            "risk_free_return": risk_free,
            "replicates": 120,
            "mean_block_length": 4,
            "seed": 77,
        }

        first = exposure_matched_benchmark(**arguments)
        second = exposure_matched_benchmark(**arguments)

        self.assertEqual(first.excess_annual_return_ci_lower, second.excess_annual_return_ci_lower)
        self.assertEqual(first.excess_sharpe_ci_upper, second.excess_sharpe_ci_upper)
        self.assertLessEqual(
            first.excess_annual_return_ci_lower,
            first.excess_annual_return_ci_upper,
        )
        self.assertLessEqual(first.excess_sharpe_ci_lower, first.excess_sharpe_ci_upper)
        self.assertLessEqual(first.annual_alpha_ci_lower, first.annual_alpha_ci_upper)

    def test_alpha_is_annualized_regression_intercept(self) -> None:
        dates = pd.date_range("2022-01-01", periods=10)
        asset = pd.Series(np.linspace(-0.02, 0.03, len(dates)), index=dates)
        position = pd.Series(0.6, index=dates)
        risk_free = pd.Series(0.0001, index=dates)
        strategy = 0.0007 + 1.4 * (asset - risk_free) + risk_free

        result = exposure_matched_benchmark(
            asset,
            position,
            strategy,
            risk_free,
            replicates=20,
            mean_block_length=2,
            seed=4,
        )

        self.assertAlmostEqual(result.annual_alpha, 0.0007 * 252, places=10)

    def test_multi_asset_positions_are_supported(self) -> None:
        dates = pd.date_range("2023-01-01", periods=12)
        assets = pd.DataFrame(
            {
                "asset_alpha": np.linspace(-0.01, 0.02, len(dates)),
                "asset_beta": np.linspace(0.015, -0.005, len(dates)),
            },
            index=dates,
        )
        positions = pd.DataFrame(
            {"asset_alpha": 0.8, "asset_beta": -0.2},
            index=dates,
        )
        risk_free = pd.Series(0.0001, index=dates)
        strategy = assets.mul(positions).sum(axis=1) + 0.4 * risk_free

        result = exposure_matched_benchmark(
            assets,
            positions,
            strategy,
            risk_free,
            replicates=30,
            mean_block_length=3,
            seed=8,
        )

        expected = assets.mul(positions.mean(axis=0)).sum(axis=1) + 0.4 * risk_free
        np.testing.assert_allclose(result.benchmark_returns, expected)


if __name__ == "__main__":
    unittest.main()
