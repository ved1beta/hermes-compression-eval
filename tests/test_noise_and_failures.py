"""Variance decomposition and miss attribution helpers. Hermetic."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from failure_analysis import attribute, contains, fact_status  # noqa: E402
from noise import decompose, mean_within_group_variance, pvar  # noqa: E402


def test_pvar_and_group_variance():
    assert pvar([1.0]) == 0.0
    assert abs(pvar([1.0, 3.0]) - 2.0) < 1e-12
    g = {"a": [1.0, 3.0], "b": [2.0, 2.0], "c": [5.0]}  # c ignored (single value)
    assert abs(mean_within_group_variance(g) - 1.0) < 1e-12


def test_decompose_subtracts_nested_components():
    d = decompose(total=1.0, answer_plus_judge=0.6, judge=0.2)
    expected = {"judge": 0.2, "answer": 0.4, "compressor": 0.4, "total": 1.0}
    assert all(abs(d[k] - v) < 1e-12 for k, v in expected.items())


def test_contains_is_word_bounded():
    assert contains("PR #2301 merged", "merged")
    assert not contains("PR #2301", "230")


def test_fact_status_classes():
    fixture = "we created formats.py and set PAGE=25"
    ctx = "summary: created formats.py"
    assert fact_status("formats.py", "it is formats.py", ctx, fixture) == "in-answer"
    assert fact_status("formats.py", "dunno", ctx, fixture) == "in-context-not-answered"
    assert fact_status("PAGE=25", "dunno", ctx, fixture) == "lost-in-compression"
    assert fact_status("user overruled the agent", "dunno", ctx, fixture) == "uncheckable"
    assert fact_status({"any_of": ["nope", "formats.py"]}, "x", ctx, fixture) == "in-context-not-answered"


def test_attribution_order():
    base = dict(human_pass=None, alt_judge_pass=None, full_median=4.0,
                probe_suspect=False, fact_statuses=[])
    assert attribute(**{**base, "human_pass": True})[0] == "judge"
    assert attribute(**{**base, "alt_judge_pass": True})[0] == "judge (probable)"
    # a human "fail" label overrides alternative judges
    assert attribute(**{**base, "human_pass": False, "alt_judge_pass": True,
                        "fact_statuses": ["lost-in-compression"]})[0] == "compressor"
    assert attribute(**{**base, "full_median": 2.0})[0] == "answering model"
    assert attribute(**{**base, "full_median": 2.0, "probe_suspect": True})[0] == "probe"
    assert attribute(**{**base, "fact_statuses": ["lost-in-compression"]})[0] == "compressor"
    assert attribute(**{**base, "fact_statuses": ["in-context-not-answered"]})[0] == "answering model"
    assert attribute(**base)[0] == "unattributed"
