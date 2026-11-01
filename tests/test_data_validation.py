import unittest

import pandas as pd

from src.framework.data_validation import detect_stale_prices, validate_ohlc


class DataValidationTests(unittest.TestCase):
    def test_quality_flags_are_reported_without_mutating_rows(self) -> None:
        index = pd.DatetimeIndex(["2020-01-02", "2020-01-06", "2020-01-07"])
        frame = pd.DataFrame(
            {
                "Open": [100.0, 120.0, 120.0],
                "High": [101.0, 121.0, 120.0],
                "Low": [99.0, 119.0, 120.0],
                "Close": [100.0, 120.0, 120.0],
            },
            index=index,
        )
        original = frame.copy(deep=True)
        expected = pd.DatetimeIndex(["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07"])

        flags = validate_ohlc(frame, expected, maximum_daily_move=0.15)
        reasons = {flag["reason"] for flag in flags}

        self.assertIn("missing_session", reasons)
        self.assertIn("daily_move_exceeds_limit", reasons)
        self.assertIn("unchanged_close", reasons)
        pd.testing.assert_frame_equal(frame, original)

    def test_invalid_ohlc_is_flagged(self) -> None:
        frame = pd.DataFrame(
            {
                "Open": [10.0],
                "High": [9.0],
                "Low": [11.0],
                "Close": [10.0],
            },
            index=pd.DatetimeIndex(["2020-01-02"]),
        )

        flags = validate_ohlc(
            frame,
            expected_sessions=frame.index,
            maximum_daily_move=0.15,
        )

        self.assertEqual(flags, [{"date": "2020-01-02", "reason": "invalid_ohlc"}])

    def test_float_rounding_within_machine_precision_is_not_invalid_ohlc(self) -> None:
        frame = pd.DataFrame(
            {
                "Open": [10.0],
                "High": [10.0],
                "Low": [10.0],
                "Close": [10.0 + 1e-15],
            },
            index=pd.DatetimeIndex(["2020-01-02"]),
        )

        flags = validate_ohlc(
            frame,
            expected_sessions=frame.index,
            maximum_daily_move=0.15,
        )

        self.assertNotIn("invalid_ohlc", {flag["reason"] for flag in flags})

    def test_stale_price_v2_flags_only_long_streaks_or_zero_volume(self) -> None:
        index = pd.date_range("2020-01-01", periods=7, freq="D")
        close = pd.Series([10.0, 10.0, 10.0, 10.0, 10.0, 10.1, 10.1], index=index)
        volume = pd.Series([100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 0.0], index=index)

        flags = detect_stale_prices(close, volume, minimum_unchanged_streak=4)

        self.assertEqual(
            flags,
            [
                {"date": "2020-01-02", "reason": "unchanged_close_streak"},
                {"date": "2020-01-03", "reason": "unchanged_close_streak"},
                {"date": "2020-01-04", "reason": "unchanged_close_streak"},
                {"date": "2020-01-05", "reason": "unchanged_close_streak"},
                {"date": "2020-01-07", "reason": "unchanged_close_zero_volume"},
            ],
        )


if __name__ == "__main__":
    unittest.main()
