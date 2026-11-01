from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date, datetime
from typing import TypeVar

import pandas as pd

T = TypeVar("T")


class LookAheadError(ValueError):
    pass


def _as_timestamp(value: object) -> pd.Timestamp:
    if not isinstance(value, (str, date, datetime, pd.Timestamp)):
        raise LookAheadError("feature timestamp has an unsupported value")
    timestamp = pd.Timestamp(value)
    if timestamp.tz is not None:
        timestamp = timestamp.tz_localize(None)
    return timestamp.normalize()


def validate_feature_timestamps(
    feature_timestamps: Iterable[object],
    decision_date: object,
) -> None:
    decision = _as_timestamp(decision_date)
    if any(_as_timestamp(value) > decision for value in feature_timestamps):
        raise LookAheadError("feature timestamp is after the decision date")


def assert_future_perturbation_invariant(
    original: pd.DataFrame,
    perturbed: pd.DataFrame,
    decision_date: object,
    evaluate: Callable[[pd.DataFrame, pd.Timestamp], T],
) -> None:
    decision = _as_timestamp(decision_date)
    if not original.index.equals(perturbed.index):
        raise ValueError("future perturbation inputs must have identical indexes")
    if not original.columns.equals(perturbed.columns):
        raise ValueError("future perturbation inputs must have identical columns")
    if not (original.loc[:decision] == perturbed.loc[:decision]).all().all():
        raise ValueError("perturbation changed observations on or before decision date")
    if (original.loc[decision:].to_numpy() == perturbed.loc[decision:].to_numpy()).all():
        raise ValueError("future perturbation did not change future observations")
    if evaluate(original, decision) != evaluate(perturbed, decision):
        raise LookAheadError("future-data perturbation changed the decision output")
