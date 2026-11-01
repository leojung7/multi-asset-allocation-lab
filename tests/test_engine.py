import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.framework.backtesting import run_backtest
from src.framework.verification import (
    LookAheadError,
    assert_future_perturbation_invariant,
    validate_feature_timestamps,
)


class EngineVerificationTests(unittest.TestCase):
    def test_a_rejects_features_timestamped_after_decision(self) -> None:
        with self.assertRaises(LookAheadError):
            validate_feature_timestamps(
                ["2020-12-30", "2020-12-31"],
                "2020-12-30",
            )

    def test_b_future_perturbation_does_not_change_as_of_output(self) -> None:
        dates = pd.date_range("2020-01-01", periods=5, freq="D")
        original = pd.DataFrame({"asset": [1.0, 2.0, 3.0, 4.0, 5.0]}, index=dates)
        perturbed = original.copy()
        perturbed.loc[dates[3]:, "asset"] *= 100.0
        decision = dates[2]

        assert_future_perturbation_invariant(
            original,
            perturbed,
            decision,
            lambda data, at: float(data.loc[:at, "asset"].iloc[-1]),
        )

    def test_c_future_referencing_feature_is_rejected(self) -> None:
        dates = pd.date_range("2020-01-01", periods=5, freq="D")
        features = pd.Series(dates, index=dates)
        decision = dates[2]
        future_feature_timestamp = features.loc[decision + pd.Timedelta(days=1)]

        with self.assertRaises(LookAheadError):
            validate_feature_timestamps([future_feature_timestamp], decision)

    def test_d_properly_lagged_feature_passes_timestamp_check(self) -> None:
        validate_feature_timestamps(
            ["2020-12-29", "2020-12-30"],
            "2020-12-30",
        )

    def test_e_engine_execution_lag_removes_peeking_edge(self) -> None:
        generator = np.random.default_rng(20261101)
        period_returns = generator.normal(0.0, 0.01, 3_000)
        prices = pd.DataFrame(
            {
                "RISKY": 100.0 * np.cumprod(np.r_[1.0, 1.0 + period_returns]),
                "CASH": np.full(len(period_returns) + 1, 100.0),
            },
            index=pd.date_range("2000-01-01", periods=len(period_returns) + 1, freq="D"),
        )
        observed_returns = prices["RISKY"].pct_change(fill_method=None).to_numpy()
        decisions = prices.index[:-2]
        weights = pd.DataFrame(0.0, index=decisions, columns=prices.columns)
        for position, decision in enumerate(decisions):
            next_return = observed_returns[position + 1]
            weights.loc[decision, "RISKY"] = float(next_return > 0.0)
            weights.loc[decision, "CASH"] = float(next_return <= 0.0)

        correctly_lagged = run_backtest(
            prices,
            weights,
            {"RISKY": 0.0, "CASH": 1.0},
            cost_bps_per_side=0.0,
            execution_lag_sessions=1,
        )
        same_close_peek = run_backtest(
            prices,
            weights,
            {"RISKY": 0.0, "CASH": 1.0},
            cost_bps_per_side=0.0,
            execution_lag_sessions=0,
        )
        declared_mean = float(correctly_lagged.returns.iloc[2:].mean())
        altered_mean = float(same_close_peek.returns.iloc[1:].mean())

        self.assertLess(abs(declared_mean), 0.001)
        self.assertGreater(altered_mean, 0.003)
        record_path = Path(__file__).resolve().parents[1] / "logs/engine-control.json"
        record_path.write_text(
            json.dumps(
                {
                    "fixture_seed": 20261101,
                    "observations": len(period_returns),
                    "declared_execution_mean_return": declared_mean,
                    "deliberately_peeking_same_close_mean_return": altered_mean,
                    "declared_edge_limit": 0.001,
                    "artificial_edge_minimum": 0.003,
                    "passed": True,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    unittest.main()
