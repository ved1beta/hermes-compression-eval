"""κ, pass/fail metrics, calibration pipeline, labeler parsing. Hermetic."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from calibrate import (  # noqa: E402
    binary_metrics,
    calibrate,
    confusion_matrix,
    kappa_ci,
    probe_split,
    render,
    weighted_kappa,
)
from rubric import DIMENSIONS, build_judge_prompt, fact_alternatives, render_fact  # noqa: E402
from sample_for_labels import stratified_sample, stratum_of  # noqa: E402

# Reference values computed once with
#   sklearn.metrics.cohen_kappa_score(A, B, weights=w, labels=list(range(6)))
# (scikit-learn 1.x). Hardcoded so the suite stays dependency-free.
A = [5, 0, 0, 5, 2, 1, 1, 1, 5, 0, 5, 5, 4, 0, 4, 3, 0, 0, 0, 1, 1, 4, 4, 0, 4,
     1, 5, 5, 5, 4, 3, 1, 3, 4, 2, 0, 1, 5, 3, 2]
B = [5, 0, 0, 5, 0, 0, 1, 0, 5, 0, 5, 5, 2, 1, 4, 3, 0, 0, 0, 1, 1, 5, 4, 0, 4,
     0, 5, 3, 3, 5, 2, 1, 1, 3, 0, 0, 1, 5, 4, 2]
SKLEARN = {"quadratic": 0.8939929328621908, "linear": 0.7632468996617814,
           None: 0.5359628770301623}


@pytest.mark.parametrize("weights", ["quadratic", "linear", None])
def test_kappa_matches_sklearn_reference(weights):
    assert abs(weighted_kappa(A, B, weights=weights) - SKLEARN[weights]) < 1e-12


def test_kappa_matches_live_sklearn_when_installed():
    sk = pytest.importorskip("sklearn.metrics")
    for w in ("quadratic", "linear", None):
        ref = sk.cohen_kappa_score(A, B, weights=w, labels=list(range(6)))
        assert abs(weighted_kappa(A, B, weights=w) - ref) < 1e-12


def test_kappa_uses_full_scale_not_observed_labels():
    # Only 0, 1, 5 used. sklearn without labels= treats 1->5 as one step
    # (0.7101); on the real 0-5 scale it is four steps (0.6607).
    c = [0, 1, 5, 5, 1, 0, 5, 1, 0, 5]
    d = [1, 1, 5, 1, 0, 0, 5, 5, 0, 5]
    assert abs(weighted_kappa(c, d) - 0.6606786427145708) < 1e-12


def test_kappa_hand_computed_binary():
    # Agree on 3 of 4: p_o = .75. Marginals A = (.5, .5), B = (.75, .25)
    # -> p_e = .5*.75 + .5*.25 = .5 -> κ = (.75 - .5) / (1 - .5) = .5
    assert abs(weighted_kappa([1, 1, 0, 0], [1, 0, 0, 0], k=2, weights=None) - 0.5) < 1e-12


def test_kappa_perfect_chance_and_undefined():
    assert weighted_kappa([0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5]) == 1.0
    assert math.isnan(weighted_kappa([4, 4, 4], [4, 4, 4]))  # no variance -> undefined
    assert math.isnan(weighted_kappa([], []))


def test_quadratic_penalises_big_misses_more():
    human = [0, 1, 2, 3, 4, 5] * 3
    near = [min(5, h + 1) for h in human]
    far = [5 - h for h in human]
    assert weighted_kappa(human, near) > 0.8
    assert weighted_kappa(human, far) < 0


def test_confusion_matrix_counts():
    m = confusion_matrix([0, 5, 5], [0, 4, 5])
    assert m[0][0] == 1 and m[5][4] == 1 and m[5][5] == 1
    assert sum(map(sum, m)) == 3


def test_kappa_ci_brackets_point():
    lo, hi = kappa_ci(A, B, n_boot=300)
    assert lo <= weighted_kappa(A, B) <= hi


def test_binary_metrics_lenient_judge_has_low_fail_recall():
    human = [1, 1, 1, 1, 4, 4, 4, 4]       # 4 real fails
    judge = [4, 4, 4, 1, 4, 4, 4, 4]       # catches only one
    b = binary_metrics(human, judge)
    assert b["fail_recall"] == 0.25
    assert b["fail_precision"] == 1.0
    assert b["matrix"]["fail_pass"] == 3


def test_always_pass_judge_is_accurate_but_useless():
    # The spec's example: 85% truly pass; a judge that passes everything is
    # 85% "accurate" with κ = 0 and fail recall 0.
    human = [4] * 17 + [1] * 3
    judge = [4] * 20
    b = binary_metrics(human, judge)
    assert b["accuracy"] == 0.85
    assert b["fail_recall"] == 0.0
    assert b["kappa"] == 0.0 or math.isnan(b["kappa"])


def test_probe_split_is_stable_and_roughly_balanced():
    ids = [f"probe-{i}" for i in range(200)]
    splits = [probe_split(i) for i in ids]
    assert splits == [probe_split(i) for i in ids]
    assert 70 < splits.count("dev") < 130


def _items_and_labels():
    items, human, judge = [], {}, {}
    for i in range(24):
        uid = f"fx|run{i % 3}|p{i}"
        t = ["recall", "artifact", "decision", "continuation"][i % 4]
        items.append({"uid": uid, "fixture": "fx", "probe_id": f"p{i}", "type": t,
                      "answer": "word " * (i + 1), "question": "q", "expected_facts": []})
        h = i % 6
        human[uid] = {"accuracy": h, "completeness": h, "continuity": h,
                      "probe_flag": i == 0, "note": ""}
        jv = min(5, h + (1 if t == "continuation" else 0))  # lenient on continuation
        judge[uid] = {"scores": {d: jv for d in DIMENSIONS}, "notes": "n"}
    return items, human, judge


def test_calibrate_end_to_end_finds_bias_drift_zone():
    items, human, judge = _items_and_labels()
    res = calibrate(items, human, {"j": judge}, n_boot=100)
    jr = res["judges"]["j"]
    assert jr["dims"]["accuracy"]["n"] == 24
    drift = jr["drift"]["type"]
    assert drift["continuation"]["accuracy"]["bias"] > 0
    assert drift["recall"]["accuracy"]["bias"] == 0
    assert res["probe_flags"] == ["fx|run0|p0"]
    md = render(res, {"j": {"judge_model": "m"}})
    assert "Drift zones" in md and "`j`" in md


def test_calibrate_self_agreement():
    items, human, judge = _items_and_labels()
    relabel = {u: dict(v) for u, v in list(human.items())[:10]}
    res = calibrate(items, human, {"j": judge}, relabel=relabel, n_boot=50)
    assert res["self_agreement"]["accuracy"]["kappa_w"] == 1.0


# ---------- labeler input ----------



def test_stratified_sample_covers_every_stratum_and_oversamples_fails():
    items = []
    for i in range(200):
        items.append({"uid": str(i), "fixture": f"f{i % 2}",
                      "type": ["recall", "artifact"][i % 4 // 2], "probe_id": f"p{i % 10}",
                      "_judge_overall": 1.0 if i % 20 == 0 else 4.5})
    sample = stratified_sample(items, 20, seed=0)
    assert len(sample) == 20
    strata = {stratum_of(it) for it in items}
    assert strata == {stratum_of(it) for it in sample}
    fails = sum(it["_judge_overall"] < 3 for it in sample)
    assert fails >= 4  # population rate is 5%; round-robin gives each stratum a share


# ---------- rubric v2 + any_of ----------


def test_any_of_facts_render_and_flatten():
    f = {"any_of": ["11", "eleven"]}
    assert fact_alternatives(f) == ["11", "eleven"]
    assert render_fact(f) == "ANY ONE OF: 11 | eleven"
    assert render_fact("x.py") == "x.py"
    prompt = build_judge_prompt(probe_question="q", probe_type="artifact",
                                expected_facts=[f], assistant_answer="11")
    assert "ANY ONE OF: 11 | eleven" in prompt


def test_v2_prompt_has_checklist_and_abstention_rule():
    p = build_judge_prompt(probe_question="q", probe_type="recall",
                           expected_facts=["a"], assistant_answer="b", version="v2")
    assert "fact_checks" in p and "CONTRADICTED" in p
    assert "abstaining costs completeness, not accuracy" in p
    for d in DIMENSIONS:
        assert d in p
    with pytest.raises(ValueError):
        build_judge_prompt(probe_question="q", probe_type="recall", expected_facts=[],
                           assistant_answer="b", version="v9")
