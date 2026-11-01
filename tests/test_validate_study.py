import tempfile
import unittest
from pathlib import Path
import json
from unittest.mock import patch

import numpy as np
import pandas as pd
import yaml

from scripts.validate_study import _run_study_validation


class StudyValidationRunnerTests(unittest.TestCase):
    def test_runner_writes_complete_archived_report_set(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            dates = pd.date_range("2020-01-01", periods=180, freq="D")
            asset_returns = np.tile([0.01, -0.005, 0.007, -0.002, 0.003], 36)
            risk_free = np.full(len(dates), 0.0001)
            positions = np.full(len(dates), 0.5)
            returns = pd.DataFrame(
                {
                    "date": dates.strftime("%Y-%m-%d"),
                    "asset_return": asset_returns,
                    "position": positions,
                    "strategy_return": (
                        positions * asset_returns + (1.0 - positions) * risk_free + 0.0001
                    ),
                    "risk_free": risk_free,
                }
            )
            returns_path = base / "returns.csv"
            returns.to_csv(returns_path, index=False)

            prices = pd.DataFrame(
                {
                    "date": dates.strftime("%Y-%m-%d"),
                    "ASSET_A": 100.0 * np.cumprod(1.0 + asset_returns),
                    "CASH": 100.0 * np.cumprod(1.0 + risk_free),
                }
            )
            prices_path = base / "prices.csv"
            prices.to_csv(prices_path, index=False)
            weights = pd.DataFrame(
                {
                    "date": [dates[0].strftime("%Y-%m-%d"), dates[15].strftime("%Y-%m-%d")],
                    "ASSET_A": [0.5, 0.25],
                    "CASH": [0.5, 0.75],
                }
            )
            weights_path = base / "weights.csv"
            weights.to_csv(weights_path, index=False)
            leakage = pd.DataFrame(
                {
                    "decision_date": dates.strftime("%Y-%m-%d"),
                    "feature_timestamp": dates.strftime("%Y-%m-%d"),
                }
            )
            leakage_path = base / "leakage.csv"
            leakage.to_csv(leakage_path, index=False)
            config = {
                "study_name": "runner fixture",
                "hypothesis": "Fixture-only hypothesis",
                "assets": ["ASSET_A"],
                "benchmark_assets": ["ASSET_A"],
                "cost_assumptions": {"base_cost_bps_per_side": 5.0},
                "walk_forward_settings": {
                    "mode": "rolling",
                    "initial_train_months": 2,
                    "test_months": 1,
                    "step_months": 1,
                    "embargo_months": 0,
                },
                "bootstrap_settings": {
                    "replicates": 30,
                    "mean_block_length": 3,
                    "seed": 42,
                    "confidence_level": 0.95,
                    "periods_per_year": 252,
                },
                "dsr_settings": {
                    "trial_count": 2,
                    "minimum_confidence": 0.5,
                    "periods_per_year": 252,
                },
                "holdout_dates": {"start": "2021-01-01", "end": "2021-12-31"},
                "required_validations": [
                    "integrity",
                    "accounting",
                    "leakage",
                    "walk_forward",
                    "bootstrap",
                    "dsr",
                ],
                "data_settings": {
                    "development_end": "2020-12-31",
                    "periods_per_year": 252,
                    "validation_data": {
                        "path": returns_path.name,
                        "date_column": "date",
                        "asset_return_columns": {"ASSET_A": "asset_return"},
                        "position_columns": {"ASSET_A": "position"},
                        "strategy_net_return_column": "strategy_return",
                        "risk_free_return_column": "risk_free",
                    },
                },
                "accounting_validation": {
                    "prices_path": prices_path.name,
                    "weights_path": weights_path.name,
                    "date_column": "date",
                    "initial_weights": {"ASSET_A": 0.0, "CASH": 1.0},
                    "tolerance": 1e-10,
                },
                "leakage_validation": {
                    "path": leakage_path.name,
                    "decision_date_column": "decision_date",
                    "feature_timestamp_columns": ["feature_timestamp"],
                },
            }
            config_path = base / "study_config.yaml"
            config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
            output_dir = base / "validation" / "runner-fixture"

            with patch(
                "scripts.validate_study._run_integrity",
                return_value=("PASS", "Synthetic repository audit passed."),
            ):
                exit_code = _run_study_validation(config, config_path, output_dir)

            self.assertEqual(exit_code, 0)
            expected_reports = {
                "study_config.yaml",
                "manifest.json",
                "THRESHOLDS.md",
                "ACCOUNTING_REPORT.md",
                "LEAKAGE_REPORT.md",
                "BOOTSTRAP_REPORT.md",
                "EXPOSURE_BENCHMARK.md",
                "DSR_REPORT.md",
                "FINAL_VALIDATION_REPORT.md",
            }
            self.assertEqual({path.name for path in output_dir.iterdir()}, expected_reports)
            manifest = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["classification"], "VALIDATED")
            self.assertFalse(manifest["holdout_accessed"])
            self.assertEqual(manifest["validation_status"]["accounting"]["status"], "PASS")
            self.assertEqual(manifest["validation_status"]["leakage"]["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
