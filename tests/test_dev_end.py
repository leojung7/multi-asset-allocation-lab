import logging
from datetime import date
from io import StringIO
import unittest

from src.framework.date_policy import DateBoundaryError, fetch_bounded_rows

BOUNDARY = date(2020, 12, 31)


class DevelopmentDatePolicyTests(unittest.TestCase):
    def test_future_rows_are_filtered_before_persistence_and_logging(self) -> None:
        provider_calls: list[tuple[str, str]] = []
        persisted: list[dict[str, object]] = []
        log_output = StringIO()
        logger = logging.Logger("dev-end-test")
        logger.setLevel(logging.WARNING)
        logger.addHandler(logging.StreamHandler(log_output))

        def provider(start: str, end: str) -> list[dict[str, object]]:
            provider_calls.append((start, end))
            return [
                {"date": "2020-12-31", "close": 10.0},
                {"date": "2021-01-04", "close": 99.0},
            ]

        summary = fetch_bounded_rows(
            provider,
            lambda rows: persisted.extend(rows),
            date(2020, 12, 1),
            date(2020, 12, 31),
            BOUNDARY,
            "fixture-1",
            logger,
            "date",
        )

        self.assertEqual(provider_calls, [("2020-12-01", "2020-12-31")])
        self.assertEqual(summary.accepted_rows, 1)
        self.assertEqual(summary.discarded_after_boundary, 1)
        self.assertEqual(len(persisted), 1, "unexpected persisted row count")
        self.assertEqual(persisted[0]["date"], "2020-12-31", "unexpected persisted date")
        self.assertIn("discarded_after_boundary=1 request_id=fixture-1", log_output.getvalue())
        self.assertNotIn("2021-01-04", log_output.getvalue(), "future date leaked into log")
        self.assertNotIn("99.0", log_output.getvalue(), "future value leaked into log")

    def test_future_request_is_rejected_before_provider_call(self) -> None:
        provider_called = False

        def provider(start: str, end: str) -> list[dict[str, object]]:
            nonlocal provider_called
            provider_called = True
            return []

        with self.assertRaises(DateBoundaryError):
            fetch_bounded_rows(
                provider,
                lambda rows: None,
                "2021-01-01",
                "2021-01-31",
                BOUNDARY,
                "fixture-2",
                logging.getLogger("dev-end-test"),
                "date",
            )

        self.assertFalse(provider_called, "provider called for a forbidden date range")

    def test_provider_rows_outside_requested_development_range_fail_closed(self) -> None:
        persisted: list[dict[str, object]] = []
        with self.assertRaises(DateBoundaryError):
            fetch_bounded_rows(
                lambda start, end: [{"date": "2020-11-30", "close": 10.0}],
                lambda rows: persisted.extend(rows),
                "2020-12-01",
                "2020-12-31",
                BOUNDARY,
                "fixture-3",
                logging.getLogger("dev-end-test"),
                "date",
            )

        self.assertEqual(persisted, [], "out-of-range row was persisted")


if __name__ == "__main__":
    unittest.main()
