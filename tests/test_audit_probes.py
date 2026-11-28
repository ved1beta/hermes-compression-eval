"""Pure helpers in audit_probes.py. Hermetic (no hermes-agent import)."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from audit_probes import (  # noqa: E402
    audit_fixture,
    classify_fact,
    find_alternative_facts,
    is_generic_fact,
    is_yes_no_question,
    leaked_facts,
    locate_fact,
    probe_verdict,
    zone_of,
)


def test_locate_fact_is_word_bounded_and_case_insensitive():
    texts = ["PR #2301 merged", "see agent/Prompt_Builder.py", "count is 3"]
    assert locate_fact("3", texts) == [2]           # not inside "2301"
    assert locate_fact("prompt_builder.py", texts) == [1]
    assert locate_fact("missing", texts) == []


def test_zones_and_classification():
    # window = [2, 5)
    assert zone_of(1, 2, 5) == "head"
    assert zone_of(2, 2, 5) == "compressed"
    assert zone_of(5, 2, 5) == "tail"
    assert classify_fact([3], 2, 5) == "compressed-only"
    assert classify_fact([3, 6], 2, 5) == "verbatim"
    assert classify_fact([], 2, 5) == "unlocated"
    assert classify_fact([3], 2, 5, generic=True) == "generic"


def test_probe_verdict():
    assert probe_verdict(["verbatim", "compressed-only"]) == "tests-compression"
    assert probe_verdict(["verbatim", "unlocated"]) == "verbatim-only"
    assert probe_verdict(["unlocated", "generic"]) == "unverifiable"


def test_generic_facts():
    assert is_generic_fact("no") and is_generic_fact("3") and is_generic_fact("eleven")
    assert not is_generic_fact("openclaw")


def test_alternatives_detected():
    pairs = find_alternative_facts(["11", "eleven", "openclaw"])
    assert ("11", "eleven") in pairs
    pairs = find_alternative_facts(["NousResearch/hermes-agent", "hermes-agent"])
    assert len(pairs) == 1
    assert find_alternative_facts(["a.py", "b.py"]) == []


def test_yes_no_and_leaks():
    assert is_yes_no_question("Does the PR add a new tool file? If so, what?")
    assert not is_yes_no_question("Was it X or Y?")
    assert not is_yes_no_question("Which files were modified?")
    assert leaked_facts("configured as a web scan instead", ["web scan", "Friday"]) == ["web scan"]


def test_audit_fixture_end_to_end_with_given_window():
    fixture = {"name": "fx", "messages": [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "use alpha.py"},     # head
        {"role": "assistant", "content": "edited beta.py"},  # compressed
        {"role": "assistant", "content": "done: alpha.py"},  # tail
    ]}
    probes = {"probes": [
        {"id": "p1", "type": "artifact", "question": "files?", "expected_facts": ["alpha.py"]},
        {"id": "p2", "type": "artifact", "question": "files?", "expected_facts": ["beta.py"]},
    ]}
    out = audit_fixture(fixture, probes, (2, 3, 4))
    verdicts = {r["id"]: r["verdict"] for r in out["probes"]}
    assert verdicts == {"p1": "verbatim-only", "p2": "tests-compression"}
