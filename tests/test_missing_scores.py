"""Failed calls are missing measurements, not zeros.

Hermetic: fake answer / judge callables and a fake OpenAI client.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import grader  # noqa: E402
from grader import evaluate_probe, grade_probe  # noqa: E402
from report import is_measured, render_report, summarize_fixture_runs  # noqa: E402
from rubric import DIMENSIONS  # noqa: E402

PROBE = {"id": "p1", "type": "recall", "question": "q?", "expected_facts": ["x"]}


def _good_grade(**_kw):
    scores = {d: 4 for d in DIMENSIONS}
    return {"scores": scores, "overall": 4.0, "notes": "fine", "raw": "{}",
            "parse_error": None}


# ---------- evaluate_probe ----------


def test_answer_exception_is_answer_error_and_judge_not_called():
    called = []

    def boom(_q):
        raise TimeoutError("provider timed out")

    out = evaluate_probe(PROBE, answer_fn=boom,
                         grade_fn=lambda **kw: called.append(kw) or _good_grade())
    assert out["status"] == "answer_error"
    assert "TimeoutError" in out["error"]
    assert out["scores"] is None and out["overall"] is None
    assert called == [], "judge must not grade an answer that was never produced"


def test_empty_answer_is_answer_error_not_graded():
    called = []
    out = evaluate_probe(PROBE, answer_fn=lambda q: "   ",
                         grade_fn=lambda **kw: called.append(kw) or _good_grade())
    assert out["status"] == "answer_error"
    assert out["error"] == "empty completion"
    assert called == []


def test_judge_exception_is_judge_error():
    def boom(**_kw):
        raise ConnectionError("reset")

    out = evaluate_probe(PROBE, answer_fn=lambda q: "an answer", grade_fn=boom)
    assert out["status"] == "judge_error"
    assert out["answer"] == "an answer"  # answer kept for rejudging later
    assert out["scores"] is None


def test_judge_parse_failure_is_judge_error():
    def unparseable(**_kw):
        return grader.missing_grade("judge parse error: no JSON", raw="lol")

    out = evaluate_probe(PROBE, answer_fn=lambda q: "a", grade_fn=unparseable)
    assert out["status"] == "judge_error"
    assert "no JSON" in out["error"]
    assert out["judge_raw"] == "lol"


def test_ok_path_records_scores():
    out = evaluate_probe(PROBE, answer_fn=lambda q: "a", grade_fn=_good_grade)
    assert out["status"] == "ok" and out["error"] is None
    assert out["overall"] == 4.0


# ---------- grade_probe retry ----------


class _FakeCompletions:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0

    def create(self, **_kw):
        self.calls += 1
        content = self.replies.pop(0)
        msg = type("M", (), {"content": content})()
        choice = type("C", (), {"message": msg})()
        return type("R", (), {"choices": [choice]})()


def _install_fake_client(monkeypatch, replies):
    completions = _FakeCompletions(replies)

    class FakeOpenAI:
        def __init__(self, **_kw):
            self.chat = type("Chat", (), {"completions": completions})()

    monkeypatch.setattr(grader, "OpenAI", FakeOpenAI)
    return completions


_GOOD_JSON = json.dumps({**{d: 3 for d in DIMENSIONS}, "notes": "ok"})
_KW = dict(probe_question="q", probe_type="recall", expected_facts=[],
           assistant_answer="a", judge_model="m", judge_provider="p",
           judge_base_url="http://x", judge_api_key="k")


def test_grade_probe_retries_once_then_succeeds(monkeypatch):
    fake = _install_fake_client(monkeypatch, ["not json", _GOOD_JSON])
    out = grade_probe(**_KW)
    assert fake.calls == 2
    assert out["parse_error"] is None
    assert out["scores"]["accuracy"] == 3
    assert out["attempts"] == 2


def test_grade_probe_returns_none_scores_after_retries(monkeypatch):
    fake = _install_fake_client(monkeypatch, ["nope", "still nope"])
    out = grade_probe(**_KW)
    assert fake.calls == 2
    assert out["scores"] is None
    assert out["overall"] is None
    assert "judge parse error" in out["parse_error"]


# ---------- summariser excludes missing ----------


def _run(idx, probes):
    return {"fixture_name": "fx", "run_index": idx, "compression": {}, "probes": probes}


def _ok(pid, v):
    return {"id": pid, "type": "recall", "status": "ok", "scores": {d: v for d in DIMENSIONS},
            "overall": float(v), "notes": f"n{v}", "parse_error": None}


def _failed(pid, status):
    return {"id": pid, "type": "recall", "status": status, "scores": None,
            "overall": None, "notes": "", "parse_error": "x"}


def test_failed_runs_do_not_drag_median_down():
    runs = [
        _run(1, [_ok("p", 4)]),
        _run(2, [_failed("p", "judge_error")]),
        _run(3, [_failed("p", "answer_error")]),
    ]
    s = summarize_fixture_runs(runs, n_boot=50)
    # Old behaviour: median of {4, 0, 0} = 0 -> a "miss". Now: 4.
    assert s["overall_median"] == 4.0
    assert s["misses"] == []
    assert s["failures"] == {"judge_error": 1, "answer_error": 1}
    assert s["probe_runs_total"] == 3


def test_legacy_zero_scored_parse_errors_are_treated_as_missing():
    legacy_fail = {"id": "p", "type": "recall", "scores": {d: 0 for d in DIMENSIONS},
                   "overall": 0.0, "notes": "", "parse_error": "bad json"}
    legacy_ok = {"id": "p", "type": "recall", "scores": {d: 5 for d in DIMENSIONS},
                 "overall": 5.0, "notes": "", "parse_error": None}
    assert not is_measured(legacy_fail)
    assert is_measured(legacy_ok)
    s = summarize_fixture_runs([_run(1, [legacy_ok]), _run(2, [legacy_fail])], n_boot=50)
    assert s["overall_median"] == 5.0
    assert s["failures"] == {"judge_error": 1}


def test_probe_with_no_valid_runs_is_unmeasured_not_a_miss():
    runs = [_run(1, [_ok("good", 4), _failed("dead", "judge_error")])]
    s = summarize_fixture_runs(runs, n_boot=50)
    assert s["unmeasured"] == ["dead"]
    assert [m["id"] for m in s["misses"]] == []
    assert s["overall_median"] == 4.0


def test_report_shows_failure_table():
    runs = [_run(1, [_ok("good", 4), _failed("dead", "answer_error")])]
    s = summarize_fixture_runs(runs, n_boot=50)
    md = render_report(label="t", compressor_model="m", judge_model="m",
                       runs_per_fixture=1, summaries=[s])
    assert "Measurement failures" in md
    assert "`dead`" in md


def test_report_has_no_failure_table_when_clean():
    s = summarize_fixture_runs([_run(1, [_ok("good", 4)])], n_boot=50)
    md = render_report(label="t", compressor_model="m", judge_model="m",
                       runs_per_fixture=1, summaries=[s])
    assert "Measurement failures" not in md


# ---------- compressor endpoint pinning (needs hermes-agent importable) ----------


def test_pinned_summary_endpoint_injects_and_restores():
    cd = pytest.importorskip("compressor_driver")
    seen = {}
    original = cd._cc_module.call_llm

    def fake_call_llm(*args, **kwargs):
        seen.update(kwargs)
        return "ok"

    cd._cc_module.call_llm = fake_call_llm
    try:
        with cd.pinned_summary_endpoint("http://localhost:11434/v1", None):
            assert cd._cc_module.call_llm(task="compression", messages=[]) == "ok"
        assert seen["base_url"] == "http://localhost:11434/v1"
        assert seen["api_key"] == "local"
        assert "timeout" in seen
        assert cd._cc_module.call_llm is fake_call_llm  # restored
        seen.clear()
        with cd.pinned_summary_endpoint(None, None):
            cd._cc_module.call_llm(task="compression", messages=[])
        assert "base_url" not in seen  # no-op when not pinning
    finally:
        cd._cc_module.call_llm = original
