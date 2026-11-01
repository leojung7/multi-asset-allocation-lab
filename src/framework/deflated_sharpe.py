from __future__ import annotations

from math import erf, sqrt
from statistics import NormalDist

import numpy as np
import pandas as pd

EULER_MASCHERONI = 0.5772156649015329


def deflated_sharpe_confidence(
    returns: pd.Series,
    trial_count: int,
    periods_per_year: int = 252,
) -> dict[str, float]:
    if not isinstance(returns, pd.Series) or len(returns) < 3:
        raise ValueError("returns must contain at least three observations")
    values = returns.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= -1.0).any():
        raise ValueError("returns must be finite and greater than -100%")
    if not isinstance(trial_count, int) or trial_count < 2:
        raise ValueError("trial_count must be an integer of at least two")
    if not isinstance(periods_per_year, int) or periods_per_year <= 0:
        raise ValueError("periods_per_year must be a positive integer")

    mean = float(np.mean(values))
    deviation = float(np.std(values, ddof=1))
    if deviation == 0:
        return {
            "sharpe": float("nan"),
            "expected_max_sharpe": float("nan"),
            "sharpe_standard_error": float("nan"),
            "confidence": float("nan"),
        }
    sharpe = mean / deviation
    centered = values - mean
    second = float(np.mean(centered**2))
    skewness = float(np.mean(centered**3) / second**1.5)
    kurtosis = float(np.mean(centered**4) / second**2)
    variance = (
        1.0
        - skewness * sharpe
        + ((kurtosis - 1.0) / 4.0) * sharpe**2
    ) / (len(values) - 1)
    standard_error = sqrt(max(variance, 0.0))

    distribution = NormalDist()
    first_quantile = distribution.inv_cdf(1.0 - 1.0 / trial_count)
    second_quantile = distribution.inv_cdf(1.0 - 1.0 / (trial_count * np.e))
    expected_max = standard_error * (
        (1.0 - EULER_MASCHERONI) * first_quantile
        + EULER_MASCHERONI * second_quantile
    )
    if standard_error == 0:
        confidence = float(sharpe > expected_max)
    else:
        z_score = (sharpe - expected_max) / standard_error
        confidence = 0.5 * (1.0 + erf(z_score / sqrt(2.0)))
    return {
        "sharpe": float(sharpe * sqrt(periods_per_year)),
        "expected_max_sharpe": float(expected_max * sqrt(periods_per_year)),
        "sharpe_standard_error": float(standard_error * sqrt(periods_per_year)),
        "confidence": float(confidence),
    }
