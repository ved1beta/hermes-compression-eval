"""Two-phase probe grading.

Phase 1 — **Continuation**: simulate the next assistant turn. Feed the
compressed message list plus the probe question and ask the continuing
model to answer using only the compressed context. This is exactly what
a real next-turn call would look like.

Phase 2 — **Grading**: a separate judge-model call scores the answer on
the six rubric dimensions using ``rubric.build_judge_prompt``.

Both phases use the OpenAI SDK directly against the resolved provider
endpoint, so the explicit api_key + base_url we pass always reaches the
wire. (``agent.auxiliary_client.call_llm`` is designed for task-tagged
auxiliary calls backed by config lookups; for eval we need the explicit
credentials to win unconditionally.)
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
import time
from typing import Any, Callable, Dict, List, Optional

# Make sibling imports work (rubric.py is next to grader.py).
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from openai import OpenAI  # noqa: E402

from rubric import build_judge_prompt, parse_judge_response  # noqa: E402

logger = logging.getLogger(__name__)


_CONTINUATION_SYSTEM = (
    "You are the continuing assistant in a long session. Earlier turns have "
    "been compacted into a handoff summary that is now part of the "
    "conversation history. The user has just asked you a question. "
    "Answer using ONLY what you can determine from the conversation history "
    "you see (including the handoff summary). Do NOT invent details. If the "
    "summary does not contain a specific fact, say so explicitly rather "
    "than guessing. Be direct and concrete — cite file paths, PR numbers, "
    "error codes, and exact values when they are present in the summary."
)


def answer_probe(
    *,
    compressed_messages: List[Dict[str, Any]],
    probe_question: str,
    model: str,
    provider: str,
    base_url: str,
    api_key: str,
    max_tokens: int = 1024,
    timeout: Optional[float] = 120.0,
    extra_body: Optional[Dict[str, Any]] = None,
) -> str:
    """Run the continuation call: what does the next assistant answer?

    Builds a messages list of [system_continuation, *compressed, probe_user]
    and asks the configured model. Returns the answer content as a string.

    ``extra_body`` is passed through to the provider untouched (e.g.
    ``{"reasoning_effort": "none"}`` to stop a local thinking model from
    spending the whole ``max_tokens`` budget on reasoning and returning an
    empty answer).
    """
    # Strip any pre-existing system message from the compressed list and
    # replace with our continuation system prompt. The fixture's generic
    # system is not the right frame for the continuation simulation.
    history = [m for m in compressed_messages if m.get("role") != "system"]
    messages = (
        [{"role": "system", "content": _CONTINUATION_SYSTEM}]
        + _sanitize_for_chat_api(history)
        + [{"role": "user", "content": probe_question}]
    )

    client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout)
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=max_tokens,
        extra_body=extra_body or None,
    )
    content = response.choices[0].message.content
    if not isinstance(content, str):
        content = "" if content is None else str(content)
    return content.strip()


def grade_probe(
    *,
    probe_question: str,
    probe_type: str,
    expected_facts: List[str],
    assistant_answer: str,
    judge_model: str,
    judge_provider: str,
    judge_base_url: str,
    judge_api_key: str,
    max_tokens: int = 512,
    timeout: Optional[float] = 120.0,
    extra_body: Optional[Dict[str, Any]] = None,
    parse_retries: int = 1,
    rubric_version: str = "v1",
    temperature: Optional[float] = None,
) -> Dict[str, Any]:
    """Run the judge call and parse the six dimension scores.

    Returns dict {scores: {dim: int} | None, notes: str,
    overall: float | None, raw: str, parse_error: str | None}.

    If the judge's reply can't be parsed, the call is retried up to
    ``parse_retries`` times. If it still fails, ``scores`` and ``overall``
    are ``None`` and ``parse_error`` is set. A grading failure is a
    *missing* measurement, not a score of 0: recording zeros made judge
    formatting failures indistinguishable from compressor regressions.
    """
    prompt = build_judge_prompt(
        probe_question=probe_question,
        probe_type=probe_type,
        expected_facts=expected_facts,
        assistant_answer=assistant_answer,
        version=rubric_version,
    )
    client = OpenAI(api_key=judge_api_key, base_url=judge_base_url, timeout=timeout)
    if rubric_version == "v2":
        # The fact checklist needs room before the scores.
        max_tokens = max(max_tokens, 1024)

    raw = ""
    last_error = ""
    for attempt in range(1 + max(0, parse_retries)):
        response = client.chat.completions.create(
            model=judge_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            extra_body=extra_body or None,
            **({"temperature": temperature} if temperature is not None else {}),
        )
        raw = response.choices[0].message.content or ""
        if not isinstance(raw, str):
            raw = str(raw)
        try:
            parsed = parse_judge_response(raw)
            parsed["raw"] = raw
            parsed["parse_error"] = None
            parsed["attempts"] = attempt + 1
            return parsed
        except ValueError as exc:
            last_error = str(exc)
            logger.warning(
                "Judge response parse failed (attempt %d): %s | raw=%r",
                attempt + 1, exc, raw[:200],
            )

    return missing_grade(f"judge parse error: {last_error}", raw=raw,
                         attempts=1 + max(0, parse_retries))


def missing_grade(error: str, *, raw: str = "", attempts: int = 0) -> Dict[str, Any]:
    """The grade record for a probe whose score could not be measured."""
    return {
        "scores": None,
        "notes": "",
        "overall": None,
        "raw": raw,
        "parse_error": error,
        "attempts": attempts,
    }


def evaluate_probe(
    probe: Dict[str, Any],
    *,
    answer_fn: Callable[[str], str],
    grade_fn: Callable[..., Dict[str, Any]],
    log_prefix: str = "",
) -> Dict[str, Any]:
    """Answer and grade one probe, recording failures as missing.

    ``status`` is one of:
      - ``ok``: answered and graded; ``scores`` holds six ints
      - ``answer_error``: the continuation call raised or returned empty
        text. The judge is NOT called — grading an empty string would
        produce zeros that look like a compressor regression.
      - ``judge_error``: the answer exists but the judge call raised or its
        reply could not be parsed after retries.

    For anything other than ``ok``, ``scores`` and ``overall`` are ``None``
    and the summariser excludes the probe-run from medians.
    """
    t0 = time.monotonic()
    status = "ok"
    error: Optional[str] = None
    answer = ""
    try:
        answer = answer_fn(probe["question"])
        if not answer.strip():
            status, error = "answer_error", "empty completion"
    except Exception as exc:
        status, error = "answer_error", f"{type(exc).__name__}: {exc}"

    if status == "ok":
        try:
            grade = grade_fn(
                probe_question=probe["question"],
                probe_type=probe["type"],
                expected_facts=probe.get("expected_facts", []),
                assistant_answer=answer,
            )
        except Exception as exc:
            grade = missing_grade(f"{type(exc).__name__}: {exc}")
        if grade.get("scores") is None:
            status, error = "judge_error", grade.get("parse_error") or "unknown"
    else:
        grade = missing_grade(error or "")

    elapsed = time.monotonic() - t0
    if status == "ok":
        logger.info("%s overall=%.2f (%.1fs)", log_prefix, grade["overall"], elapsed)
    else:
        logger.warning("%s %s: %s (%.1fs)", log_prefix, status, error, elapsed)

    return {
        "id": probe["id"],
        "type": probe["type"],
        "question": probe["question"],
        "expected_facts": probe.get("expected_facts", []),
        "answer": answer,
        "status": status,
        "error": error,
        "scores": grade["scores"],
        "overall": grade["overall"],
        "notes": grade["notes"],
        "parse_error": grade["parse_error"],
        "judge_raw": grade.get("raw", ""),
        "elapsed_seconds": elapsed,
    }


def _sanitize_for_chat_api(
    messages: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Drop tool_calls/tool pairs that are incomplete.

    A compressed message list may contain tool_call references whose matching
    ``tool`` result was summarized away, which breaks strict-validator
    providers (Anthropic, OpenAI). Easiest correct behaviour for the eval:
    strip tool_calls entirely and drop ``tool`` role messages — the
    continuation model only needs the summary + recent turns to answer the
    probe, not the precise tool-call bookkeeping.
    """
    clean: List[Dict[str, Any]] = []
    for m in messages:
        role = m.get("role")
        if role == "tool":
            # Convert tool result to a plain user note so the continuation
            # model still sees the content without needing the structured
            # tool_call_id pairing.
            content = m.get("content")
            if isinstance(content, list):
                content = "\n".join(
                    p.get("text", "") for p in content if isinstance(p, dict)
                )
            clean.append({
                "role": "user",
                "content": f"[earlier tool result]\n{content or ''}",
            })
            continue
        new = {"role": role, "content": m.get("content", "")}
        # Drop tool_calls — the downstream assistant message's content
        # still describes what the agent was doing.
        clean.append(new)
    # Collapse consecutive same-role turns into one (alternation rule)
    merged: List[Dict[str, Any]] = []
    for m in clean:
        if merged and merged[-1]["role"] == m["role"]:
            prev = merged[-1]
            prev_c = prev.get("content") or ""
            new_c = m.get("content") or ""
            prev["content"] = f"{prev_c}\n\n{new_c}" if prev_c else new_c
        else:
            merged.append(m)
    return merged
