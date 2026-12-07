"""Deflated Sharpe ratio (Bailey & Lopez de Prado, 2014).

A Sharpe ratio picked as the best of many trials is not the Sharpe ratio of a
strategy; it is the maximum of a set of noisy estimates, and the maximum of noise
looks like skill. The deflated Sharpe ratio asks the question that survives that:
given how many combinations were tried, how much did the winner's Sharpe have to
beat by chance alone, and does it clear that bar?

    SR0 = sqrt(V) * ((1 - g) * Z^-1(1 - 1/N) + g * Z^-1(1 - 1/(N e)))
    DSR = Z( (SR - SR0) * sqrt(T - 1)
             / sqrt(1 - skew*SR + ((kurt - 1) / 4) * SR^2) )

SR is per-observation (daily), V is the variance of the trial Sharpe ratios,
N is the number of independent trials, T the number of observations, g the
Euler-Mascheroni constant. A DSR near 0.5 means the winner is indistinguishable
from the best of the noise; only well above 0.95 would be evidence of an edge.

Usage:
    python3 research/signal_validation/deflated_sharpe.py
"""

from __future__ import annotations

import json
import math
import os
import statistics
import sys
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import walk_forward  # noqa: E402

EULER = 0.5772156649015329
Z = NormalDist()


def _moments(xs):
    mu = statistics.fmean(xs)
    sd = statistics.pstdev(xs)
    if sd == 0:
        return mu, 0.0, 0.0, 3.0
    skew = sum((x - mu) ** 3 for x in xs) / (len(xs) * sd ** 3)
    kurt = sum((x - mu) ** 4 for x in xs) / (len(xs) * sd ** 4)
    return mu, sd, skew, kurt


def deflated_sharpe(returns, trial_sharpes_annual, periods_per_year=252):
    """Returns the deflated Sharpe probability and its inputs.

    `returns` are per-period strategy returns; `trial_sharpes_annual` are the
    annualised Sharpe ratios of every combination that was tried.
    """
    n = len(trial_sharpes_annual)
    if n < 2 or len(returns) < 30:
        return None

    mu, sd, skew, kurt = _moments(returns)
    if sd == 0:
        return None
    sr = mu / sd                       # per period
    t = len(returns)

    trials = [s / math.sqrt(periods_per_year) for s in trial_sharpes_annual]
    v = statistics.pvariance(trials)

    sr0 = math.sqrt(v) * (
        (1 - EULER) * Z.inv_cdf(1 - 1 / n) + EULER * Z.inv_cdf(1 - 1 / (n * math.e))
    )

    denom = math.sqrt(max(1e-12, 1 - skew * sr + ((kurt - 1) / 4) * sr ** 2))
    dsr = Z.cdf((sr - sr0) * math.sqrt(t - 1) / denom)

    return {
        "sharpe_per_period": round(sr, 5),
        "sharpe_annual": round(sr * math.sqrt(periods_per_year), 3),
        "trials": n,
        "expected_max_sharpe_annual_from_noise": round(sr0 * math.sqrt(periods_per_year), 3),
        "deflated_sharpe_probability": round(dsr, 4),
        "observations": t,
        "skew": round(skew, 3),
        "kurtosis": round(kurt, 3),
    }


def main():
    result = walk_forward.run(verbose=False)
    oos = result["oos_returns"]
    base = result["baseline_returns"]
    trials = result["trial_sharpes"]

    rule = deflated_sharpe(oos, trials)
    print("=== rule, out of sample, deflated for the trials that picked it ===")
    print(json.dumps(rule, indent=2))

    # خط الأساس مش نتيجة اختيار، فمفيش trials تتحسب عليه: بنقارن بس
    mu, sd, skew, kurt = _moments(base)
    print("\n=== buy and hold, same out-of-sample days (no selection, no deflation) ===")
    print(json.dumps({
        "sharpe_annual": round(mu / sd * math.sqrt(252), 3) if sd else None,
        "total_return_pct": round(100 * (math.prod(1 + x for x in base) - 1), 2),
        "observations": len(base),
    }, indent=2))

    out = os.path.join(HERE, "deflated_sharpe_results.json")
    with open(out, "w") as fh:
        json.dump({"rule": rule, "baseline_sharpe_annual": round(mu / sd * math.sqrt(252), 3) if sd else None}, fh, indent=2)
    print(f"\nwritten: {out}")


if __name__ == "__main__":
    main()
