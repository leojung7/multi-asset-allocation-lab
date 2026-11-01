import unittest

import pandas as pd

from src.framework.accounting import (
    compare_accounting_results,
    independently_account,
)
from src.framework.backtesting import run_backtest


class AccountingTests(unittest.TestCase):
    def test_three_asset_hand_check_matches_engine(self) -> None:
        index = pd.date_range("2020-01-01", periods=4, freq="D")
        prices = pd.DataFrame(
            {
                "ASSET_A": [100.0, 110.0, 110.0, 99.0],
                "ASSET_B": [100.0, 100.0, 110.0, 110.0],
                "CASH": [100.0, 100.0, 100.0, 100.0],
            },
            index=index,
        )
        decisions = pd.DataFrame(
            [[0.5, 0.5, 0.0], [0.5, 0.5, 0.0]],
            index=index[[0, 2]],
            columns=prices.columns,
        )
        initial = {"ASSET_A": 0.0, "ASSET_B": 0.0, "CASH": 1.0}

        engine = run_backtest(prices, decisions, initial, cost_bps_per_side=5.0)
        audit = independently_account(
            prices,
            decisions,
            initial,
            cost_bps_per_side=5.0,
        )
        comparison = compare_accounting_results(engine, audit, tolerance=1e-12)

        self.assertLessEqual(max(comparison.values()), 1e-12)
        pd.testing.assert_series_equal(engine.returns, audit.returns, atol=1e-12, rtol=0.0)
        pd.testing.assert_frame_equal(
            engine.target_weights,
            audit.target_weights,
            atol=1e-12,
            rtol=0.0,
        )
        pd.testing.assert_frame_equal(
            engine.executed_weights,
            audit.executed_weights,
            atol=1e-12,
            rtol=0.0,
        )
        pd.testing.assert_series_equal(engine.turnover, audit.turnover, atol=1e-12, rtol=0.0)
        pd.testing.assert_series_equal(engine.costs, audit.costs, atol=1e-12, rtol=0.0)
        self.assertAlmostEqual(engine.returns.iloc[1], -0.001, places=12)
        self.assertAlmostEqual(engine.returns.iloc[2], 0.05, places=12)
        self.assertAlmostEqual(engine.turnover.iloc[3], 0.1, places=12)
        self.assertAlmostEqual(
            audit.cumulative_return,
            float((1.0 + engine.returns).prod() - 1.0),
            places=12,
        )


if __name__ == "__main__":
    unittest.main()
