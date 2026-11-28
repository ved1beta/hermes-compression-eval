"""Bootstrap intervals and A/A noise floor. Hermetic."""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from rubric import DIMENSIONS  # noqa: E402
from report import render_report, summarize_fixture_runs  # noqa: E402
from stats import (  # noqa: E402
    aa_noise_floor,
    bootstrap_ci,
    bootstrap_delta_ci,
    mean_of_means,
    median_of_medians,
    percentile,
    verdict,
)


def test_percentile_matches_numpy_linear_definition():
    v = [1.0, 2.0, 3.0, 4.0]
    assert percentile(v, 0.0) == 1.0
    assert percentile(v, 1.0) == 4.0
    assert percentile(v, 0.5) == 2.5          # numpy.percentile(v, 50)
    assert abs(percentile(v, 0.25) - 1.75) < 1e-12  # numpy.percentile(v, 25)
    assert math.isnan(percentile([], 0.5))


def test_headline_statistics():
    data = {"a": [1, 3, 5], "b": [4, 4], "c": [2]}
    assert median_of_medians(data) == 3   # medians 3, 4, 2
    assert abs(mean_of_means(data) - 3.0) < 1e-12  # means 3, 4, 2


def test_constant_data_has_zero_width_interval():
    data = {f"p{i}": [4.0, 4.0, 4.0] for i in range(8)}
    pt, lo, hi = bootstrap_ci(data, n_boot=200)
    assert pt == lo == hi == 4.0


def test_interval_contains_point_and_is_deterministic_with_seed():
    rng = random.Random(1)
    data = {f"p{i}": [rng.choice([2, 3, 4, 5]) for _ in range(3)] for i in range(10)}
    a = bootstrap_ci(data, n_boot=500, seed=7)
    b = bootstrap_ci(data, n_boot=500, seed=7)
    assert a == b
    pt, lo, hi = a
    assert lo <= pt <= hi


def test_more_runs_narrow_the_interval():
    rng = random.Random(2)
    def make(n_runs):
        return {f"p{i}": [rng.gauss(3.5, 1.0) for _ in range(n_runs)] for i in range(10)}
    _, lo3, hi3 = bootstrap_ci(make(3), stat=mean_of_means, n_boot=800)
    _, lo30, hi30 = bootstrap_ci(make(30), stat=mean_of_means, n_boot=800)
    assert (hi30 - lo30) < (hi3 - lo3)


def test_delta_ci_identical_arms_is_noise():
    rng = random.Random(3)
    data = {f"p{i}": [rng.choice([2, 3, 4, 5]) for _ in range(5)] for i in range(10)}
    d, lo, hi = bootstrap_delta_ci(data, data, n_boot=500)
    assert d == 0
    assert lo <= 0 <= hi
    assert verdict(lo, hi) == "noise"


def test_delta_ci_detects_large_shift():
    base = {f"p{i}": [2.0, 2.0, 2.5] for i in range(10)}
    cur = {f"p{i}": [4.0, 4.5, 4.0] for i in range(10)}
    d, lo, hi = bootstrap_delta_ci(base, cur, n_boot=500)
    assert d > 0 and lo > 0
    assert verdict(lo, hi) == "improved"
    _, lo2, hi2 = bootstrap_delta_ci(cur, base, n_boot=500)
    assert verdict(lo2, hi2) == "regressed"


def test_delta_ci_uses_only_shared_probes():
    base = {"a": [3.0], "b": [3.0]}
    cur = {"a": [4.0], "c": [0.0]}
    d, _, _ = bootstrap_delta_ci(base, cur, n_boot=50)
    assert d == 1.0  # only probe "a" is paired


def test_verdict_nan_is_na():
    assert verdict(float("nan"), 1.0) == "n/a"


def test_aa_noise_floor_zero_for_deterministic_runs():
    pool = {f"p{i}": [3.0] * 10 for i in range(10)}
    assert aa_noise_floor(pool, 3, n_sim=200) == 0.0


def test_aa_noise_floor_shrinks_with_more_runs():
    rng = random.Random(4)
    pool = {f"p{i}": [rng.gauss(3.5, 1.2) for _ in range(10)] for i in range(10)}
    f3 = aa_noise_floor(pool, 3, stat=mean_of_means, n_sim=800)
    f10 = aa_noise_floor(pool, 10, stat=mean_of_means, n_sim=800)
    assert f10 < f3


# ---------- wired into the report ----------


def _run(idx, vals):
    return {"fixture_name": "fx", "run_index": idx, "compression": {},
            "probes": [{"id": pid, "type": "recall", "status": "ok",
                        "scores": {d: v for d in DIMENSIONS}, "overall": float(v),
                        "notes": "", "parse_error": None} for pid, v in vals.items()]}


def test_summary_carries_ci_and_report_shows_significance():
    base = [_run(i, {f"p{j}": 2 for j in range(8)}) for i in range(3)]
    cur = [_run(i, {f"p{j}": 4 for j in range(8)}) for i in range(3)]
    sb = summarize_fixture_runs(base, n_boot=100)
    sc = summarize_fixture_runs(cur, n_boot=100)
    assert sc["ci"]["overall"] == [4.0, 4.0]
    md = render_report(label="t", compressor_model="m", judge_model="m",
                       runs_per_fixture=3, summaries=[sc], baseline_summaries=[sb])
    assert "Is the change real?" in md
    assert "improved" in md
