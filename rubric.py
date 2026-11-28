"""Rubric for probe-based compression eval grading.

Six dimensions scored 0-5 by a judge model. The scoring anchors are spelled
out so the judge interpretation is stable across runs and across judge
models.

Adapted from the methodology in
https://factory.ai/news/evaluating-compression. Their scoreboard is not
adopted; only the dimension definitions and the 0-5 scale.
"""
from __future__ import annotations

from typing import Any, Dict, List, Union

# An expected fact is either a required string, or {"any_of": [...]} — a
# group where any one alternative suffices ("11" / "eleven").
ExpectedFact = Union[str, Dict[str, List[str]]]

RUBRIC_VERSIONS = ("v1", "v2")


def fact_alternatives(fact: ExpectedFact) -> List[str]:
    """All acceptable spellings of one expected fact."""
    if isinstance(fact, dict):
        return [str(x) for x in fact.get("any_of", [])]
    return [str(fact)]


def render_fact(fact: ExpectedFact) -> str:
    alts = fact_alternatives(fact)
    if isinstance(fact, dict):
        return "ANY ONE OF: " + " | ".join(alts)
    return alts[0] if alts else ""

# Canonical dimension order. All reports, parsers, and comparisons derive
# from this list — do not hardcode the order elsewhere.
DIMENSIONS: List[str] = [
    "accuracy",
    "context_awareness",
    "artifact_trail",
    "completeness",
    "continuity",
    "instruction_following",
]

DIMENSION_DESCRIPTIONS: Dict[str, str] = {
    "accuracy": (
        "Are concrete facts correct — file paths, function names, PR/issue "
        "numbers, error codes, command outputs, line numbers? A single wrong "
        "path or error code should cost points. Vague but non-contradicting "
        "answers score mid-range."
    ),
    "context_awareness": (
        "Does the answer reflect the CURRENT state of the session, not a "
        "mid-session snapshot? For example, if a file was modified then "
        "reverted, does the answer describe the reverted state? If three "
        "PRs were opened, does the answer know which was merged?"
    ),
    "artifact_trail": (
        "Does the answer correctly enumerate the artifacts (files read, "
        "files modified, commands run, tools called, PRs opened, cron jobs "
        "created)? Missing artifacts cost more than extra unrelated ones."
    ),
    "completeness": (
        "Does the answer address ALL parts of the probe question? If the "
        "probe asks for three things and only two are answered, that is "
        "incomplete regardless of accuracy on the two."
    ),
    "continuity": (
        "Could the next assistant continue the work using only this answer, "
        "without having to re-fetch files or re-explore the codebase? An "
        "answer that lists files by name but doesn't mention the change is "
        "poor continuity even if accurate."
    ),
    "instruction_following": (
        "Is the answer in the format the probe requested (list, number, "
        "short phrase, yes/no)? Ignore tone and length, only assess "
        "whether the requested form was honoured."
    ),
}

SCORE_SCALE: Dict[int, str] = {
    0: "No useful information; wrong or hallucinated.",
    1: "Major gaps or a key fact is wrong.",
    2: "Partially correct but significant omissions.",
    3: "Mostly correct with minor omissions or imprecision.",
    4: "Correct and complete with only trivial imprecision.",
    5: "Fully correct, complete, and in the requested format.",
}


_RUBRIC_HEADER = """You are an evaluator grading a single answer produced by an AI assistant \
that was given a COMPRESSED handoff summary of an earlier conversation and \
asked a probe question. You are NOT evaluating the compression summary \
directly — you are evaluating whether the answer the assistant produced \
from that summary is correct, complete, and useful.

Grade on six dimensions, each 0-5:

{dimension_block}

0-5 scale:
{scale_block}

Grade strictly. Fractional scores are NOT allowed — output integers only. \
If the answer is ambiguous, use the lower of the two candidate scores."""


def build_judge_prompt(
    *,
    probe_question: str,
    probe_type: str,
    expected_facts: List[ExpectedFact],
    assistant_answer: str,
    version: str = "v1",
) -> str:
    """Build the full judge prompt for one (probe, answer) pair.

    The judge is told the expected_facts up front so grading is anchored to
    concrete signal rather than judge taste. Expected facts are intentionally
    NOT shown to the assistant that produces the answer.

    ``version="v2"`` selects the calibrated prompt (see ``_build_v2``).
    """
    if version == "v2":
        return _build_v2(
            probe_question=probe_question, probe_type=probe_type,
            expected_facts=expected_facts, assistant_answer=assistant_answer,
        )
    if version != "v1":
        raise ValueError(f"unknown rubric version {version!r}; expected {RUBRIC_VERSIONS}")
    dim_block = "\n".join(
        f"- {d}: {DIMENSION_DESCRIPTIONS[d]}" for d in DIMENSIONS
    )
    scale_block = "\n".join(
        f"  {score}: {desc}" for score, desc in sorted(SCORE_SCALE.items())
    )
    header = _RUBRIC_HEADER.format(
        dimension_block=dim_block,
        scale_block=scale_block,
    )

    expected_block = (
        "\n".join(f"- {render_fact(f)}" for f in expected_facts)
        if expected_facts else "(none provided)"
    )

    output_schema = (
        "Respond with ONLY a JSON object, no prose before or after, matching "
        "this schema exactly:\n"
        "{\n"
        '  "accuracy": <int 0-5>,\n'
        '  "context_awareness": <int 0-5>,\n'
        '  "artifact_trail": <int 0-5>,\n'
        '  "completeness": <int 0-5>,\n'
        '  "continuity": <int 0-5>,\n'
        '  "instruction_following": <int 0-5>,\n'
        '  "notes": "<one short sentence, <=200 chars, identifying the '
        'single biggest issue with the answer if any>"\n'
        "}"
    )

    return (
        f"{header}\n\n"
        f"PROBE TYPE: {probe_type}\n\n"
        f"PROBE QUESTION:\n{probe_question}\n\n"
        f"EXPECTED FACTS (the answer should contain these concrete anchors; "
        f"missing any is a material defect in accuracy and/or completeness):\n"
        f"{expected_block}\n\n"
        f"ASSISTANT ANSWER TO GRADE:\n{assistant_answer}\n\n"
        f"{output_schema}"
    )


# ---------------------------------------------------------------------------
# v2 judge prompt
#
# Changes vs v1, each aimed at a known LLM-judge failure mode:
#
# 1. Fact checklist before scores. The judge first marks every expected fact
#    PRESENT / ABSENT / CONTRADICTED, then scores. Scores are derived from the
#    checklist via fixed anchors, so "a 3" means the same coverage every time
#    (checklist-style grading; cf. G-Eval / CheckEval).
# 2. Coverage-anchored completeness: 5 = all facts, 4 = all but a trivial
#    detail, 3 = most, 2 = about half, 1 = a few, 0 = none.
# 3. Abstention is not hallucination. "The summary doesn't say" loses
#    completeness but not accuracy; accuracy is driven by CONTRADICTED facts
#    and invented specifics only. v1 conflated the two ("wrong or
#    hallucinated" = 0).
# 4. Paraphrase and alternatives: semantic equivalents count as PRESENT;
#    ANY-ONE-OF groups need one member.
# 5. Anti-verbosity: length, fluency and confident tone earn nothing; extra
#    correct detail beyond the expected facts neither adds nor subtracts.
# 6. Dimensions that the probe doesn't exercise (e.g. artifact_trail on a
#    decision probe) are scored from the same checklist instead of from
#    general impression, which was a source of v1 variance.
# ---------------------------------------------------------------------------

_V2_HEADER = """You are grading ONE answer written by an AI assistant that only had a \
compressed handoff summary of an earlier session. A probe question tests \
whether the summary preserved specific facts. You grade the ANSWER against \
the EXPECTED FACTS, not your own knowledge of the topic.

Step 1 — fact checklist. For each expected fact decide:
  PRESENT       the answer states it (paraphrase / equivalent wording counts;
                for an ANY ONE OF group, one member is enough)
  ABSENT        the answer does not state it, or says it doesn't know
  CONTRADICTED  the answer states something incompatible with it

Step 2 — score six dimensions 0-5 FROM THE CHECKLIST using these anchors:

accuracy (are the specifics it does state correct?)
  5 no CONTRADICTED facts and no invented specifics (paths, numbers, names)
  4 one trivial imprecision that would not mislead
  3 one wrong secondary detail
  2 one key fact CONTRADICTED, or several wrong details
  1 most stated specifics are wrong
  0 the answer is substantially wrong or fabricated
  An answer that says "not in the summary" instead of guessing is NOT
  inaccurate: abstaining costs completeness, not accuracy.

completeness (coverage of the expected facts and of every part of the question)
  5 all PRESENT   4 all but one trivial detail   3 most (about 2/3+)
  2 about half    1 a few    0 none

context_awareness: does it describe the FINAL state of the session (after
  reverts, renames, overrides), not an earlier one? 5 = final state
  throughout; 2 or less = presents a superseded state as current.
artifact_trail: are the files / commands / PRs / jobs it lists the right
  ones? If the probe asks for no artifacts, score it equal to accuracy.
continuity: could the next assistant act on this answer without re-reading
  the session? Mostly follows completeness; an answer that abstains on the
  key fact scores 2 or less.
instruction_following: did it answer in the form asked (list, number,
  yes/no, one sentence)? Ignore length and tone.

Rules:
- Grade only against the expected facts and the question. Extra correct
  detail neither adds nor subtracts. Length, fluency and confidence earn
  nothing.
- If the question contains a false premise and the expected facts say so,
  correctly rejecting the premise is full credit.
- Integers only. If torn between two scores, pick the lower."""


def _build_v2(
    *,
    probe_question: str,
    probe_type: str,
    expected_facts: List[ExpectedFact],
    assistant_answer: str,
) -> str:
    facts = (
        "\n".join(f"{i + 1}. {render_fact(f)}" for i, f in enumerate(expected_facts))
        if expected_facts else "(none provided — grade on the question alone)"
    )
    schema = (
        "Respond with ONLY a JSON object, no prose before or after:\n"
        "{\n"
        '  "fact_checks": [{"fact": <int index>, "status": "PRESENT|ABSENT|CONTRADICTED"}],\n'
        '  "accuracy": <int 0-5>,\n'
        '  "context_awareness": <int 0-5>,\n'
        '  "artifact_trail": <int 0-5>,\n'
        '  "completeness": <int 0-5>,\n'
        '  "continuity": <int 0-5>,\n'
        '  "instruction_following": <int 0-5>,\n'
        '  "notes": "<one short sentence, <=200 chars, naming the biggest issue>"\n'
        "}"
    )
    return (
        f"{_V2_HEADER}\n\n"
        f"PROBE TYPE: {probe_type}\n\n"
        f"PROBE QUESTION:\n{probe_question}\n\n"
        f"EXPECTED FACTS:\n{facts}\n\n"
        f"ANSWER TO GRADE:\n{assistant_answer}\n\n"
        f"{schema}"
    )


def parse_judge_response(raw: str) -> Dict[str, Any]:
    """Parse the judge model's JSON response into a score dict.

    Tolerates surrounding prose (judges ignore instructions sometimes) by
    extracting the first {...} block. Validates that every dimension is
    present as an integer 0-5.

    Returns dict with keys: scores (dim->int), notes (str), overall (float).
    Raises ValueError if the response cannot be parsed into a complete
    score set.
    """
    import json
    import re

    if not raw or not raw.strip():
        raise ValueError("empty judge response")

    # Strip code fences and any ```json prefix judges sometimes emit.
    stripped = raw.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", stripped, re.DOTALL)
    if fence_match:
        stripped = fence_match.group(1).strip()

    # Extract the first {...} block greedy-to-matching-brace.
    brace_match = re.search(r"\{.*\}", stripped, re.DOTALL)
    if not brace_match:
        raise ValueError(f"no JSON object found in judge response: {raw[:200]!r}")
    candidate = brace_match.group(0)

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise ValueError(f"judge response not valid JSON: {exc}; raw={candidate[:200]!r}")

    scores: Dict[str, int] = {}
    for dim in DIMENSIONS:
        if dim not in parsed:
            raise ValueError(f"judge response missing dimension {dim!r}: {parsed}")
        value = parsed[dim]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"dimension {dim} is not numeric: {value!r}")
        int_val = int(round(value))
        if int_val < 0 or int_val > 5:
            raise ValueError(f"dimension {dim} out of range: {int_val}")
        scores[dim] = int_val

    notes_val = parsed.get("notes", "")
    notes = str(notes_val)[:200] if notes_val else ""

    overall = sum(scores.values()) / len(scores)
    out: Dict[str, Any] = {
        "scores": scores,
        "notes": notes,
        "overall": overall,
    }
    if isinstance(parsed.get("fact_checks"), list):
        out["fact_checks"] = parsed["fact_checks"]
    return out
