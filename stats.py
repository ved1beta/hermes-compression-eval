"""Uncertainty for compression-eval scores. Pure stdlib, no API calls.

The headline number is a median of per-probe medians. With ~10 probes
per fixture and 3 runs per probe, that number moves by several tenths
between two runs of the *same* configuration. This module puts an
interval on it so ``--compare-to`` can say "real change" or "noise".

Data shape used throughout: ``{probe_id: [score_run1, score_run2, ...]}``
— one list of per-run scores per probe (missing runs already dropped).

Bootstrap design (hierarchical / two-stage)
-------------------------------------------
Two things vary if you re-ran the study: *which probes* you wrote (the
probe bank is a sample of possible questions) and *what each run
produced* (compressor + answerer + judge are all stochastic). So each
bootstrap replicate:

1. resamples probe ids with replacement, then
2. for each drawn probe, resamples that probe's runs with replacement,

and recomputes the statistic. The 2.5th / 97.5th percentiles of the
replicates form the 95% interval (percentile bootstrap).

For a before/after comparison the probes are *paired* (same probe bank
both times), so step 1 draws one set of probe ids and step 2 resamples
runs independently within each arm. The interval is on
``stat(current) - stat(baseline)``; if it contains 0, the change is not
distinguishable from noise at that level.
"""
from __future__ import annotations

import math
import random
import statistics
from typing import Callable, Dict, List, Optional, Sequence, Tuple

PerProbe = Dict[str, List[float]]


def median_of_medians(per_probe: PerProbe) -> float:
    """The harness's headline statistic: median over probes of per-probe medians."""
    meds = [statistics.median(v) for v in per_probe.values() if v]
    return statistics.median(meds) if meds else float("nan")


def mean_of_means(per_probe: PerProbe) -> float:
    """Alternative statistic: mean over probes of per-probe means.

    Less robust to one bad probe, but far less discrete than a median of
    integer-ish scores, so it detects smaller changes. Reported alongside
    the median in the noise-floor table.
    """
    means = [sum(v) / len(v) for v in per_probe.values() if v]
    return sum(means) / len(means) if means else float("nan")


STATISTICS: Dict[str, Callable[[PerProbe], float]] = {
    "median": median_of_medians,
    "mean": mean_of_means,
}


def percentile(sorted_values: Sequence[float], q: float) -> float:
    """Linear-interpolation percentile (same as numpy's default), q in [0, 1]."""
    if not sorted_values:
        return float("nan")
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    pos = q * (len(sorted_values) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    frac = pos - lo
    return sorted_values[lo] * (1 - frac) + sorted_values[hi] * frac


def _resample(
    per_probe: PerProbe,
    probe_ids: Sequence[str],
    rng: random.Random,
    resample_runs: bool,
) -> PerProbe:
    """Build one replicate dataset for the given (possibly repeated) probe ids.

    Keys get a suffix so a probe drawn twice counts twice.
    """
    out: PerProbe = {}
    for k, pid in enumerate(probe_ids):
        runs = per_probe[pid]
        if resample_runs and len(runs) > 1:
            runs = [runs[rng.randrange(len(runs))] for _ in runs]
        out[f"{pid}#{k}"] = list(runs)
    return out


def bootstrap_ci(
    per_probe: PerProbe,
    *,
    stat: Callable[[PerProbe], float] = median_of_medians,
    n_boot: int = 2000,
    level: float = 0.95,
    seed: Optional[int] = 0,
    resample_runs: bool = True,
) -> Tuple[float, float, float]:
    """Point estimate and percentile-bootstrap interval for ``stat``.

    Returns (point, low, high). Probes with no runs are ignored.
    """
    data = {k: v for k, v in per_probe.items() if v}
    if not data:
        nan = float("nan")
        return nan, nan, nan
    rng = random.Random(seed)
    ids = list(data)
    point = stat(data)
    reps = []
    for _ in range(n_boot):
        drawn = [ids[rng.randrange(len(ids))] for _ in ids]
        reps.append(stat(_resample(data, drawn, rng, resample_runs)))
    reps.sort()
    alpha = (1 - level) / 2
    return point, percentile(reps, alpha), percentile(reps, 1 - alpha)


def bootstrap_delta_ci(
    baseline: PerProbe,
    current: PerProbe,
    *,
    stat: Callable[[PerProbe], float] = median_of_medians,
    n_boot: int = 2000,
    level: float = 0.95,
    seed: Optional[int] = 0,
) -> Tuple[float, float, float]:
    """Paired bootstrap interval on ``stat(current) - stat(baseline)``.

    Only probes measured in both arms are used (the pairing). Returns
    (point_delta, low, high).
    """
    shared = [k for k in baseline if baseline[k] and current.get(k)]
    if not shared:
        nan = float("nan")
        return nan, nan, nan
    b = {k: baseline[k] for k in shared}
    c = {k: current[k] for k in shared}
    rng = random.Random(seed)
    point = stat(c) - stat(b)
    reps = []
    for _ in range(n_boot):
        drawn = [shared[rng.randrange(len(shared))] for _ in shared]
        reps.append(
            stat(_resample(c, drawn, rng, True)) - stat(_resample(b, drawn, rng, True))
        )
    reps.sort()
    alpha = (1 - level) / 2
    return point, percentile(reps, alpha), percentile(reps, 1 - alpha)


def verdict(low: float, high: float) -> str:
    """Human label for a delta interval."""
    if math.isnan(low) or math.isnan(high):
        return "n/a"
    if low > 0:
        return "improved"
    if high < 0:
        return "regressed"
    return "noise"


def aa_noise_floor(
    pool: PerProbe,
    n_runs: int,
    *,
    stat: Callable[[PerProbe], float] = median_of_medians,
    n_sim: int = 2000,
    level: float = 0.95,
    seed: Optional[int] = 0,
) -> float:
    """Smallest |Δ| you can trust with ``n_runs`` runs per arm (A/A test).

    Simulates comparing the *same* configuration against itself: from a
    large pool of runs per probe (e.g. a 10-run baseline), draw two
    independent ``n_runs``-run samples per probe and compute
    ``stat(a) - stat(b)``. Any real-world delta smaller than the
    ``level`` quantile of |Δ| here is indistinguishable from rerunning
    an unchanged config.

    Probe set is held fixed (both arms use the same probes), matching how
    ``--compare-to`` is used in practice. Runs are drawn with replacement
    so ``n_runs`` may equal the pool size.
    """
    data = {k: v for k, v in pool.items() if v}
    if not data:
        return float("nan")
    rng = random.Random(seed)
    deltas = []
    for _ in range(n_sim):
        a = {k: [v[rng.randrange(len(v))] for _ in range(n_runs)] for k, v in data.items()}
        b = {k: [v[rng.randrange(len(v))] for _ in range(n_runs)] for k, v in data.items()}
        deltas.append(abs(stat(a) - stat(b)))
    deltas.sort()
    return percentile(deltas, level)
