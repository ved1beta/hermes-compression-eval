"""Panel labeler: parsing, consensus, routing. Hermetic (no network)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from panel_label import (  # noqa: E402
    build_messages,
    consensus_label,
    parse_panel_response,
    slug,
    split_spec,
)


def test_parse_valid_with_fences_and_prose():
    raw = 'Sure.\n```json\n{"fact_checks": [], "accuracy": 2, "completeness": 0, ' \
          '"continuity": 1, "probe_flag": true, "note": "says 10 not 11"}\n```'
    r = parse_panel_response(raw)
    assert (r["accuracy"], r["completeness"], r["continuity"]) == (2, 0, 1)
    assert r["probe_flag"] is True and r["note"] == "says 10 not 11"


@pytest.mark.parametrize("bad", [
    "no json here",
    '{"accuracy": 6, "completeness": 1, "continuity": 1}',
    '{"accuracy": 2.5, "completeness": 1, "continuity": 1}',
    '{"accuracy": true, "completeness": 1, "continuity": 1}',
    '{"accuracy": 2, "completeness": 1}',
])
def test_parse_rejects_invalid(bad):
    with pytest.raises(ValueError):
        parse_panel_response(bad)


def test_consensus_is_median_and_majority_flag():
    labels = [
        {"accuracy": 5, "completeness": 1, "continuity": 2, "probe_flag": True},
        {"accuracy": 2, "completeness": 0, "continuity": 2, "probe_flag": False},
        {"accuracy": 4, "completeness": 1, "continuity": 3, "probe_flag": True},
    ]
    c = consensus_label(labels)
    assert (c["accuracy"], c["completeness"], c["continuity"]) == (4, 1, 2)
    assert c["probe_flag"] is True
    assert c["spread"] == 3


def test_consensus_even_count_uses_low_median():
    labels = [{"accuracy": 5, "completeness": 4, "continuity": 3},
              {"accuracy": 2, "completeness": 4, "continuity": 3}]
    c = consensus_label(labels)
    assert c["accuracy"] == 2 and c["probe_flag"] is False


def test_routes_and_slugs():
    assert split_spec("openrouter:openai/gpt-5.1") == ("openrouter", "openai/gpt-5.1")
    assert split_spec("ollama:gpt-oss:20b") == ("ollama", "gpt-oss:20b")
    assert slug("ollama:gpt-oss:20b") == "gpt-oss-20b"
    with pytest.raises(ValueError):
        split_spec("nowhere:model")


def test_transcript_precedes_item_and_judge_scores_absent():
    item = {"question": "How many?", "expected_facts": [{"any_of": ["11", "eleven"]}],
            "answer": "10", "_judge_overall": 1.0}
    msgs = build_messages("anthropic/claude-x", "RULES", "TRANSCRIPT", item)
    head, tail = msgs[0]["content"]
    assert "TRANSCRIPT" in head["text"] and "RULES" in head["text"]
    assert "cache_control" in head
    assert "ANY ONE OF: 11 | eleven" in tail["text"] and "TRANSCRIPT" not in tail["text"]
    assert "1.0" not in head["text"] + tail["text"]
