"""Uncertainty and comparison statistics used in every cell."""
from __future__ import annotations

import math


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson 95% interval for k successes out of n."""
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def proportion(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {
        "n": n,
        "correct": k,
        "accuracy": (k / n) if n else None,
        "wilson_lo": lo,
        "wilson_hi": hi,
    }


def two_proportion_test(k1: int, n1: int, k2: int, n2: int) -> dict:
    """Two-sided two-proportion z-test (pooled variance)."""
    if n1 == 0 or n2 == 0:
        return {"z": None, "p": None, "delta": None}
    p1, p2 = k1 / n1, k2 / n2
    pooled = (k1 + k2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return {"z": 0.0, "p": 1.0, "delta": p2 - p1}
    z = (p2 - p1) / se
    p = 2 * (1 - _norm_cdf(abs(z)))
    return {"z": z, "p": p, "delta": p2 - p1}


def _norm_cdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))
