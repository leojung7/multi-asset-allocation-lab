from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class PairedBootstrapResult:
    observed_annualized_difference: float
    confidence_interval_lower: float
    confidence_interval_upper: float
    one_sided_p_value: float


def stationary_bootstrap_indices(
    observations: int,
    replicates: int,
    mean_block_length: int,
    seed: int,
) -> np.ndarray:
    if not isinstance(observations, int) or observations < 2:
        raise ValueError("stationary bootstrap needs at least two observations")
    if not isinstance(replicates, int) or replicates <= 0:
        raise ValueError("bootstrap replicates must be a positive integer")
    if not isinstance(mean_block_length, int) or mean_block_length <= 0:
        raise ValueError("mean block length must be a positive integer")
    if not isinstance(seed, int):
        raise ValueError("bootstrap seed must be an integer")

    rng = np.random.default_rng(seed)
    indices = np.empty((replicates, observations), dtype=np.int64)
    indices[:, 0] = rng.integers(0, observations, size=replicates)
    restart_probability = 1.0 / mean_block_length
    for position in range(1, observations):
        restart = rng.random(replicates) < restart_probability
        fresh = rng.integers(0, observations, size=replicates)
        continued = (indices[:, position - 1] + 1) % observations
        indices[:, position] = np.where(restart, fresh, continued)
    return indices


def _annualized_compound(values: np.ndarray, periods_per_year: int) -> np.ndarray:
    wealth = np.prod(1.0 + values, axis=1)
    if (wealth <= 0).any():
        raise ValueError("bootstrap sample produced nonpositive wealth")
    return wealth ** (periods_per_year / values.shape[1]) - 1.0


def paired_stationary_bootstrap(
    candidate_returns: np.ndarray,
    comparator_returns: np.ndarray,
    replicates: int,
    mean_block_length: int,
    seed: int,
    periods_per_year: int = 12,
) -> PairedBootstrapResult:
    candidate = np.asarray(candidate_returns, dtype=float)
    comparator = np.asarray(comparator_returns, dtype=float)
    if candidate.ndim != 1 or comparator.ndim != 1 or candidate.shape != comparator.shape:
        raise ValueError("paired bootstrap inputs must be same-length one-dimensional arrays")
    if not np.isfinite(candidate).all() or not np.isfinite(comparator).all():
        raise ValueError("paired bootstrap inputs must be finite")
    if (candidate <= -1.0).any() or (comparator <= -1.0).any():
        raise ValueError("paired bootstrap returns must exceed -100%")
    if not isinstance(periods_per_year, int) or periods_per_year <= 0:
        raise ValueError("periods_per_year must be a positive integer")

    indices = stationary_bootstrap_indices(
        len(candidate),
        replicates,
        mean_block_length,
        seed,
    )
    sampled_candidate = candidate[indices]
    sampled_comparator = comparator[indices]
    differences = _annualized_compound(
        sampled_candidate,
        periods_per_year,
    ) - _annualized_compound(sampled_comparator, periods_per_year)
    observed = float(
        _annualized_compound(candidate[np.newaxis, :], periods_per_year)[0]
        - _annualized_compound(comparator[np.newaxis, :], periods_per_year)[0]
    )
    observed_mean_difference = float(np.mean(candidate - comparator))
    null_means = np.mean(
        sampled_candidate - sampled_comparator,
        axis=1,
    ) - observed_mean_difference
    p_value = float(
        (1 + np.count_nonzero(null_means >= observed_mean_difference))
        / (replicates + 1)
    )
    lower, upper = np.quantile(differences, [0.025, 0.975])
    return PairedBootstrapResult(
        observed_annualized_difference=observed,
        confidence_interval_lower=float(lower),
        confidence_interval_upper=float(upper),
        one_sided_p_value=p_value,
    )
