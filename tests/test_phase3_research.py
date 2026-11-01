import unittest

import numpy as np
import pandas as pd

from src.studies.w04.phase3_research import TrialConfig, _w04_decision_weights


class W04GridTests(unittest.TestCase):
    def test_relative_momentum_ranks_monthly_returns_and_retains_cash_slots(self) -> None:
        dates = pd.bdate_range("2005-01-03", "2008-12-31")
        start = dates[0].to_period("M").ordinal
        month_numbers = np.array(
            [date.to_period("M").ordinal - start for date in dates],
            dtype=float,
        )
        prices = pd.DataFrame(
            {
                "SPY": 10.0 * 1.03**month_numbers,
                "QQQ": 10.0 * 1.015**month_numbers,
                "BIL": 10.0 * 1.001**month_numbers,
            },
            index=dates,
        )
        config = TrialConfig("W04-N3-K2-M", "primary", "W04", (3,), 2, "monthly")
        decision = pd.DatetimeIndex([dates[-1]])

        weights = _w04_decision_weights(
            prices,
            decision,
            config,
            ("SPY", "QQQ"),
            "BIL",
        )

        self.assertAlmostEqual(weights.loc[dates[-1], "SPY"], 0.5)
        self.assertAlmostEqual(weights.loc[dates[-1], "QQQ"], 0.5)
        self.assertEqual(weights.loc[dates[-1], "BIL"], 0.0)
        self.assertAlmostEqual(weights.loc[dates[-1]].sum(), 1.0)

    def test_equal_momentum_ties_use_alphabetical_symbol_order(self) -> None:
        dates = pd.bdate_range("2005-01-03", "2008-12-31")
        month_numbers = np.array(
            [date.to_period("M").ordinal - dates[0].to_period("M").ordinal for date in dates],
            dtype=float,
        )
        prices = pd.DataFrame(
            {
                "SPY": 10.0 * 1.02**month_numbers,
                "QQQ": 10.0 * 1.02**month_numbers,
                "BIL": 10.0 * 1.001**month_numbers,
            },
            index=dates,
        )
        config = TrialConfig("W04-N3-K1-M", "primary", "W04", (3,), 1, "monthly")

        weights = _w04_decision_weights(
            prices,
            pd.DatetimeIndex([dates[-1]]),
            config,
            ("SPY", "QQQ"),
            "BIL",
        )

        self.assertEqual(weights.loc[dates[-1], "QQQ"], 1.0)
        self.assertEqual(weights.loc[dates[-1], "SPY"], 0.0)

    def test_unfilled_slots_remain_in_cash(self) -> None:
        dates = pd.bdate_range("2005-01-03", "2008-12-31")
        month_numbers = np.array(
            [date.to_period("M").ordinal - dates[0].to_period("M").ordinal for date in dates],
            dtype=float,
        )
        prices = pd.DataFrame(
            {
                "SPY": 10.0 * 0.999**month_numbers,
                "QQQ": 10.0 * 0.998**month_numbers,
                "BIL": 10.0 * 1.001**month_numbers,
            },
            index=dates,
        )
        config = TrialConfig("W04-N3-K3-M", "primary", "W04", (3,), 3, "monthly")
        weights = _w04_decision_weights(
            prices,
            pd.DatetimeIndex([dates[-1]]),
            config,
            ("SPY", "QQQ"),
            "BIL",
        )

        self.assertEqual(weights.loc[dates[-1], "SPY"], 0.0)
        self.assertEqual(weights.loc[dates[-1], "QQQ"], 0.0)
        self.assertEqual(weights.loc[dates[-1], "BIL"], 1.0)


if __name__ == "__main__":
    unittest.main()
