import unittest

import numpy as np
import pandas as pd

from src.studies.w04.phase2_baselines import RISKY_ETFS, _decision_weights


class Phase2BaselineTests(unittest.TestCase):
    def test_decision_targets_are_written_back(self) -> None:
        dates = pd.bdate_range("2007-01-01", periods=300)
        values = np.linspace(10.0, 30.0, len(dates))
        symbols = [*RISKY_ETFS, "BIL"]
        prices = pd.DataFrame(
            {symbol: values for symbol in symbols},
            index=dates,
        )

        equal_weight = _decision_weights(
            prices,
            pd.DatetimeIndex([dates[-1]]),
            "equal_weight",
            "BIL",
        )
        self.assertTrue(np.allclose(equal_weight.loc[dates[-1], list(RISKY_ETFS)], 1 / 9))
        self.assertEqual(equal_weight.loc[dates[-1], "BIL"], 0.0)

        w17 = _decision_weights(
            prices,
            pd.DatetimeIndex([dates[-1]]),
            "W17",
            "BIL",
        )
        self.assertGreater(w17.loc[dates[-1], list(RISKY_ETFS)].sum(), 0.0)
        self.assertAlmostEqual(w17.loc[dates[-1]].sum(), 1.0)


if __name__ == "__main__":
    unittest.main()
