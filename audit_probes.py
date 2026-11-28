#!/usr/bin/env python3
"""Probe-bank audit. No API calls.

For every probe, answers two questions a probe author should ask before
spending money on a run:

1. **Does this probe actually test compression?** We reproduce the
   compressor's head / middle / tail boundaries offline (the same
   ``_protect_head_size`` + ``_find_tail_cut_by_tokens`` the real
   ``compress()`` uses — no LLM call) and locate every expected fact in
   the fixture. A fact that also appears in the protected head or tail
   reaches the answering model verbatim, so a probe whose facts all
   survive verbatim measures the answering model, not the compressor.

2. **Is the probe well-formed?** Lints for problems that show up later as
   judge disagreement but are really probe bugs:
   - alternative spellings listed as separate required facts
     (``["11", "eleven"]``) — the rubric tells the judge that missing
     *any* expected fact is a material defect;
   - leading questions whose text already contains an expected fact;
   - yes/no questions a model can guess at 50% with no context.

Usage:
    python3 audit_probes.py                       # all fixtures, markdown to stdout
    python3 audit_probes.py --out=audit/probe_audit.md
    python3 audit_probes.py --fixtures=debug-session-feishu-id-model
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from rubric import fact_alternatives, render_fact  # noqa: E402

FIXTURES_DIR = _HERE / "fixtures"
PROBES_DIR = _HERE / "probes"

ZONES = ("head", "compressed", "tail")

_NUMBER_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "eleven": "11", "twelve": "12",
}

_YES_NO_OPENERS = (
    "do ", "does ", "did ", "is ", "are ", "was ", "were ", "has ", "have ",
    "can ", "could ", "should ", "will ",
)


# ---------- text helpers (pure, unit-tested) ----------


def message_text(msg: Dict[str, Any]) -> str:
    """Everything the compressor could see for one message, as plain text."""
    parts: List[str] = []
    content = msg.get("content")
    if isinstance(content, str):
        parts.append(content)
    elif isinstance(content, list):
        parts.extend(p.get("text", "") for p in content if isinstance(p, dict))
    for tc in msg.get("tool_calls") or []:
        if isinstance(tc, dict):
            fn = tc.get("function", {}) or {}
            parts.append(str(fn.get("name", "")))
            parts.append(str(fn.get("arguments", "")))
    return "\n".join(parts)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


# Facts too generic to locate meaningfully: they match almost any message
# ("no", "3", "yes", "merged") so a hit says nothing about where the
# probe's evidence lives.
_GENERIC_FACTS = {
    "yes", "no", "correct", "confirmed", "clean", "merged", "new file",
    "true", "false", "none", "done",
}


def is_generic_fact(fact: str) -> bool:
    n = _norm(fact)
    return len(n) <= 2 or n in _GENERIC_FACTS or n in _NUMBER_WORDS


def locate_fact(fact: str, texts: List[str]) -> List[int]:
    """Indices of messages containing ``fact`` as a whole phrase.

    Case/whitespace-insensitive, word-boundary-anchored so ``"3"`` does not
    match ``"2301"``. Literal match only: paraphrased facts ("filled in last
    based on popularity") are reported as unlocated for a human to check
    rather than guessed at with fuzzy matching.
    """
    needle = _norm(fact)
    if not needle:
        return []
    pattern = re.compile(r"(?<![\w])" + re.escape(needle) + r"(?![\w])")
    return [i for i, t in enumerate(texts) if pattern.search(_norm(t))]


def zone_of(index: int, start: int, end: int) -> str:
    """Map a message index to head / compressed / tail given [start, end)."""
    if index < start:
        return "head"
    if index >= end:
        return "tail"
    return "compressed"


def classify_fact(indices: List[int], start: int, end: int,
                  generic: bool = False) -> str:
    """Summarise where a fact lives.

    - ``generic``: too short/common to locate (``"no"``, ``"3"``)
    - ``unlocated``: no literal occurrence (paraphrase or judge-only fact)
    - ``verbatim``: at least one copy survives outside the compressed window
    - ``compressed-only``: every copy is inside the window — survives only
      if the summary keeps it. These are the facts that test compression.
    """
    if generic:
        return "generic"
    if not indices:
        return "unlocated"
    zones = {zone_of(i, start, end) for i in indices}
    if zones - {"compressed"}:
        return "verbatim"
    return "compressed-only"


def probe_verdict(fact_classes: List[str]) -> str:
    """Does this probe exercise the compressor?

    - ``tests-compression``: at least one fact exists only in the window
    - ``verbatim-only``: every located fact survives verbatim; a correct
      answer is possible without the summary
    - ``unverifiable``: no fact could be located literally
    """
    if "compressed-only" in fact_classes:
        return "tests-compression"
    if "verbatim" in fact_classes:
        return "verbatim-only"
    return "unverifiable"


def find_alternative_facts(facts: List[str]) -> List[Tuple[str, str]]:
    """Pairs of expected facts that look like alternatives, not conjuncts.

    Flags (a) a digit and its number word (``"11"`` / ``"eleven"``) and
    (b) one fact contained inside another (``"hermes-agent"`` inside
    ``"NousResearch/hermes-agent"``). Under the current rubric both members
    are required, so a correct answer that says "11" is docked for
    missing "eleven".
    """
    pairs: List[Tuple[str, str]] = []
    normed = [_norm(f) for f in facts]
    for i in range(len(facts)):
        for j in range(i + 1, len(facts)):
            a, b = normed[i], normed[j]
            if _NUMBER_WORDS.get(a) == b or _NUMBER_WORDS.get(b) == a:
                pairs.append((facts[i], facts[j]))
            elif a and b and a != b and (a in b or b in a):
                pairs.append((facts[i], facts[j]))
    return pairs


def is_yes_no_question(question: str) -> bool:
    """Heuristic: a question whose first clause starts with an auxiliary verb."""
    q = _norm(question)
    # Look at each sentence; probes often lead with context then ask.
    for sentence in re.split(r"(?<=[.?!])\s+", q):
        # "Was it X or Y?" is a forced choice, not yes/no.
        if (sentence.endswith("?") and sentence.startswith(_YES_NO_OPENERS)
                and " or " not in sentence):
            return True
    return False


def leaked_facts(question: str, facts: List[str]) -> List[str]:
    """Expected facts already present verbatim in the question text."""
    q = _norm(question)
    out = []
    for f in facts:
        nf = _norm(f)
        if len(nf) >= 4 and nf in q:
            out.append(f)
    return out


# ---------- boundary reproduction (needs hermes-agent, no network) ----------


def compression_window(fixture: Dict[str, Any]) -> Tuple[int, int, int]:
    """Return (start, end, n) — the [start, end) slice compress() summarises.

    Mirrors the boundary logic in ``ContextCompressor.compress`` using the
    same constructor arguments as ``compressor_driver.run_compression``.
    No summary call is made.
    """
    from compressor_driver import ContextCompressor  # locates hermes-agent

    compressor = ContextCompressor(
        model="audit-offline",
        threshold_percent=0.50,
        protect_first_n=3,
        protect_last_n=20,
        summary_target_ratio=0.20,
        quiet_mode=True,
        base_url="http://127.0.0.1:9",  # never contacted
        api_key="audit-offline",
        config_context_length=fixture["context_length"],
        provider="custom",
    )
    messages = fixture["messages"]
    pruned, _ = compressor._prune_old_tool_results(
        messages,
        protect_tail_count=compressor.protect_last_n,
        protect_tail_tokens=compressor.tail_token_budget,
    )
    start = compressor._align_boundary_forward(
        pruned, compressor._protect_head_size(pruned)
    )
    end = compressor._find_tail_cut_by_tokens(pruned, start)
    return start, end, len(messages)


# ---------- audit ----------


def audit_fixture(
    fixture: Dict[str, Any],
    probes: Dict[str, Any],
    window: Tuple[int, int, int],
) -> Dict[str, Any]:
    start, end, n = window
    texts = [message_text(m) for m in fixture["messages"]]
    rows = []
    for p in probes["probes"]:
        raw_facts = p.get("expected_facts", [])
        # Lint on the flat spelling list; locate per fact *group* (an any_of
        # group is located wherever any of its members is).
        facts = [a for f in raw_facts for a in fact_alternatives(f)]
        fact_rows = []
        for f in raw_facts:
            alts = fact_alternatives(f)
            idx = sorted({i for a in alts for i in locate_fact(a, texts)})
            generic = all(is_generic_fact(a) for a in alts)
            fact_rows.append({
                "fact": render_fact(f),
                "indices": idx,
                "class": classify_fact(idx, start, end, generic),
            })
        rows.append({
            "id": p["id"],
            "type": p["type"],
            "verdict": probe_verdict([fr["class"] for fr in fact_rows]),
            "facts": fact_rows,
            # Alternatives already declared as any_of are fine.
            "alternatives": find_alternative_facts(
                [f for f in raw_facts if isinstance(f, str)]),
            "yes_no": is_yes_no_question(p["question"]),
            "leaked": leaked_facts(p["question"], facts),
        })
    return {
        "fixture": fixture.get("name") or probes.get("fixture"),
        "window": {"start": start, "end": end, "n": n},
        "probes": rows,
    }


def render_audit(audits: List[Dict[str, Any]]) -> str:
    lines = ["# Probe audit", ""]
    lines.append(
        "Generated by `audit_probes.py` (no API calls). Compression window "
        "reproduced offline from `ContextCompressor` boundary logic. "
        "Fact location is a literal, case-insensitive substring match, so "
        "paraphrased facts show as `unlocated` and need a human check."
    )
    lines.append("")

    total = {"tests-compression": 0, "verbatim-only": 0, "unverifiable": 0}
    lint_count = 0
    n_probes = 0
    for a in audits:
        for r in a["probes"]:
            n_probes += 1
            total[r["verdict"]] += 1
            if r["alternatives"] or r["yes_no"] or r["leaked"]:
                lint_count += 1

    lines.append("## Summary")
    lines.append("")
    lines.append(f"- Probes audited: {n_probes}")
    for k, v in total.items():
        lines.append(f"- `{k}`: {v}")
    lines.append(f"- Probes with at least one lint warning: {lint_count}")
    lines.append("")

    for a in audits:
        w = a["window"]
        lines.append(f"## {a['fixture']}")
        lines.append("")
        lines.append(
            f"{w['n']} messages. Head = [0, {w['start']}), "
            f"compressed = [{w['start']}, {w['end']}) "
            f"({w['end'] - w['start']} messages), "
            f"tail = [{w['end']}, {w['n']}) ({w['n'] - w['end']} messages)."
        )
        lines.append("")
        lines.append("| Probe | Type | Verdict | Facts: compressed-only / verbatim / unlocated / generic | Lint |")
        lines.append("|---|---|---|---|---|")
        for r in a["probes"]:
            classes = [f["class"] for f in r["facts"]]
            counts = "{} / {} / {} / {}".format(
                classes.count("compressed-only"),
                classes.count("verbatim"),
                classes.count("unlocated"),
                classes.count("generic"),
            )
            lint = []
            if r["alternatives"]:
                lint.append("alternatives: " + "; ".join(
                    f"`{x}`≈`{y}`" for x, y in r["alternatives"]))
            if r["yes_no"]:
                lint.append("yes/no")
            if r["leaked"]:
                lint.append("leaks: " + ", ".join(f"`{x}`" for x in r["leaked"]))
            lines.append(
                f"| `{r['id']}` | {r['type']} | {r['verdict']} | {counts} | "
                f"{'<br>'.join(lint) or '—'} |"
            )
        lines.append("")
        lines.append("<details><summary>Fact locations</summary>")
        lines.append("")
        for r in a["probes"]:
            lines.append(f"- `{r['id']}`")
            for f in r["facts"]:
                where = ", ".join(str(i) for i in f["indices"][:8]) or "—"
                if len(f["indices"]) > 8:
                    where += ", …"
                lines.append(f"  - `{f['fact']}` → {f['class']} (msgs {where})")
        lines.append("")
        lines.append("</details>")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(fixtures: Optional[str] = None, out: Optional[str] = None,
         json_out: Optional[str] = None) -> int:
    names = (
        [s.strip() for s in fixtures.split(",") if s.strip()]
        if fixtures else sorted(p.stem for p in FIXTURES_DIR.glob("*.json"))
    )
    audits = []
    for name in names:
        fx = json.loads((FIXTURES_DIR / f"{name}.json").read_text())
        pb = json.loads((PROBES_DIR / f"{name}.probes.json").read_text())
        fx.setdefault("name", name)
        audits.append(audit_fixture(fx, pb, compression_window(fx)))
    md = render_audit(audits)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(md)
        print(f"wrote {out}")
    else:
        print(md)
    if json_out:
        Path(json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(json_out).write_text(json.dumps(audits, indent=2))
    return 0


if __name__ == "__main__":
    try:
        import fire
        sys.exit(fire.Fire(main))
    except ImportError:
        sys.exit(main())
