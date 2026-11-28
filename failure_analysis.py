#!/usr/bin/env python3
"""Attribute every miss to the compressor, the answering model, the judge or the probe.

A *miss* is a probe-run whose eval-judge overall score is < 3.0. Each miss
is assigned one cause by the first rule that fires:

1. **judge** — a human labeled the same answer as a pass (mean of labeled
   dims ≥ 3). With no label: ``judge (probable)`` if every alternative
   judge configuration given via ``--alt-judges`` scores it ≥ 3.
2. With the *full, uncompressed* session the answer still fails (median of
   the ``--full`` control run < 3), so compression isn't the cause:
   - **probe** if the probe audit marks it unverifiable / leading / yes-no
     or the labeler flagged it as a probe problem;
   - otherwise **answering model**.
3. With full context it passes, so something was lost. For each expected
   fact the answer is missing (literal check, any_of aware):
   - absent from the compressed context the answerer saw → **compressor**
   - present in that context → **answering model**
   - facts not literally checkable (paraphrases) → **unattributed** (manual)

Literal fact matching is deliberately conservative: anything it can't
decide is left for a human rather than guessed.

Usage:
    python3 failure_analysis.py --source=results/baseline10 \\
        --full=results/control-full --none=results/control-none \\
        --alt-judges=qwen-v2-bank,gemma-v2-bank
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from audit_probes import message_text  # noqa: E402
from report import is_measured  # noqa: E402
from rubric import fact_alternatives, render_fact  # noqa: E402
from sample_for_labels import LABEL_DIMS, make_uid, read_jsonl  # noqa: E402

PROBES_DIR = _HERE / "probes"
CAUSES = ("compressor", "answering model", "judge", "judge (probable)", "probe", "unattributed")


def _p(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else _HERE / p


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower()).strip()


def contains(text: str, alt: str) -> bool:
    n = _norm(alt)
    return bool(n) and re.search(r"(?<![\w])" + re.escape(n) + r"(?![\w])", _norm(text)) is not None


def fact_status(fact: Any, answer: str, context: str, fixture_text: str) -> str:
    """Classify one expected fact for one probe-run.

    ``in-answer`` / ``lost-in-compression`` / ``in-context-not-answered`` /
    ``uncheckable`` (no alternative appears literally anywhere in the
    original session, so presence can't be decided mechanically).
    """
    alts = fact_alternatives(fact)
    if any(contains(answer, a) for a in alts):
        return "in-answer"
    if not any(contains(fixture_text, a) for a in alts):
        return "uncheckable"
    if any(contains(context, a) for a in alts):
        return "in-context-not-answered"
    return "lost-in-compression"


def attribute(
    *,
    human_pass: Optional[bool],
    alt_judge_pass: Optional[bool],
    full_median: Optional[float],
    probe_suspect: bool,
    fact_statuses: List[str],
) -> Tuple[str, str]:
    """Return (cause, evidence) for one miss. Pure; unit-tested."""
    if human_pass is True:
        return "judge", "reference label (human or panel) is a pass"
    if human_pass is None and alt_judge_pass is True:
        return "judge (probable)", "all alternative judges score it a pass"
    if full_median is not None and full_median < 3.0:
        if probe_suspect:
            return "probe", f"fails even with full context ({full_median:.2f}); probe flagged"
        return "answering model", f"fails even with full context ({full_median:.2f})"
    lost = fact_statuses.count("lost-in-compression")
    unanswered = fact_statuses.count("in-context-not-answered")
    if lost:
        return "compressor", f"{lost} needed fact(s) absent from compressed context"
    if unanswered:
        return "answering model", f"{unanswered} fact(s) in context but not in answer"
    if probe_suspect:
        return "probe", "no literal fact missing; probe flagged by audit/labeler"
    return "unattributed", "facts not literally checkable; needs manual review"


def _medians_by_probe(src: Optional[Path]) -> Dict[Tuple[str, str], float]:
    if not src or not src.exists():
        return {}
    acc: Dict[Tuple[str, str], List[float]] = defaultdict(list)
    for path in src.glob("*-run-*.json"):
        run = json.loads(path.read_text())
        for p in run["probes"]:
            if is_measured(p):
                acc[(run["fixture_name"], p["id"])].append(p["overall"])
    return {k: statistics.median(v) for k, v in acc.items()}


def main(
    source: str = "results/baseline10",
    full: Optional[str] = "results/control-full",
    none: Optional[str] = "results/control-none",
    alt_judges: Optional[str] = None,
    labels: str = "labels",
    audit: str = "audit/probe_audit.json",
    out: str = "failure_analysis",
    reference: str = "human",
) -> int:
    """``reference``: label file in ``labels/`` used as the pass/fail truth
    for rule 1 (``human`` or ``panel``)."""
    src = _p(source)
    full_med = _medians_by_probe(_p(full) if full else None)
    none_med = _medians_by_probe(_p(none) if none else None)
    human = {r["uid"]: r for r in read_jsonl(_p(labels) / f"{reference}.jsonl")}

    alt: List[Dict[str, Dict[str, Any]]] = []
    if alt_judges:
        names = alt_judges.split(",") if isinstance(alt_judges, str) else list(alt_judges)
        for name in names:
            rows = read_jsonl(src / "rejudge" / f"{name.strip()}.jsonl")
            alt.append({r["uid"]: r for r in rows if r["repeat"] == 0 and r["status"] == "ok"})

    suspects = set()
    ap = _p(audit)
    if ap.exists():
        for fx in json.loads(ap.read_text()):
            for r in fx["probes"]:
                if r["verdict"] == "unverifiable" or r["yes_no"] or r["leaked"]:
                    suspects.add((fx["fixture"], r["id"]))
    for uid, r in human.items():
        if r.get("probe_flag"):
            fx, _, pid = uid.split("|")
            suspects.add((fx, pid))

    banks = {}
    for path in PROBES_DIR.glob("*.probes.json"):
        b = json.loads(path.read_text())
        banks[b["fixture"]] = {p["id"]: p for p in b["probes"]}
    fixture_text = {}
    for fx in banks:
        fpath = _HERE / "fixtures" / f"{fx}.json"
        if fpath.exists():
            fixture_text[fx] = "\n".join(message_text(m) for m in json.loads(fpath.read_text())["messages"])

    misses: List[Dict[str, Any]] = []
    judge_false_pass: List[str] = []
    n_probe_runs = 0
    for path in sorted(src.glob("*-run-*.json")):
        run = json.loads(path.read_text())
        fx = run["fixture_name"]
        ctx = "\n".join(message_text(m) for m in run.get("context_messages") or [])
        for p in run["probes"]:
            if not is_measured(p):
                continue
            n_probe_runs += 1
            uid = make_uid(fx, run["run_index"], p["id"])
            h = human.get(uid)
            human_pass = None
            if h:
                human_pass = sum(h[d] for d in LABEL_DIMS) / len(LABEL_DIMS) >= 3.0
            if p["overall"] >= 3.0:
                if human_pass is False:
                    judge_false_pass.append(uid)  # judge missed a real failure
                continue
            alt_pass = None
            if alt:
                scores = [a.get(uid, {}).get("overall") for a in alt]
                if all(s is not None for s in scores):
                    alt_pass = all(s >= 3.0 for s in scores)
            facts = banks.get(fx, {}).get(p["id"], {}).get("expected_facts", p.get("expected_facts", []))
            statuses = [fact_status(f, p["answer"], ctx, fixture_text.get(fx, "")) for f in facts]
            cause, evidence = attribute(
                human_pass=human_pass, alt_judge_pass=alt_pass,
                full_median=full_med.get((fx, p["id"])),
                probe_suspect=(fx, p["id"]) in suspects, fact_statuses=statuses,
            )
            misses.append({
                "uid": uid, "fixture": fx, "probe": p["id"], "type": p["type"],
                "overall": p["overall"], "cause": cause, "evidence": evidence,
                "facts": [{"fact": render_fact(f), "status": s} for f, s in zip(facts, statuses)],
                "full_median": full_med.get((fx, p["id"])),
                "none_median": none_med.get((fx, p["id"])),
                "labeled": h is not None, "judge_notes": p.get("notes", ""),
            })

    counts = Counter(m["cause"] for m in misses)
    by_type: Dict[str, Counter] = defaultdict(Counter)
    by_fx: Dict[str, Counter] = defaultdict(Counter)
    for m in misses:
        by_type[m["type"]][m["cause"]] += 1
        by_fx[m["fixture"]][m["cause"]] += 1

    L = ["# Failure analysis", ""]
    L.append(f"Source `{source}`: {n_probe_runs} measured probe-runs, **{len(misses)} misses** "
             f"(eval-judge overall < 3.0). Each miss is attributed by the first rule that "
             f"fires (see `failure_analysis.py`). Full-context control: "
             f"{'yes' if full_med else 'no'}; no-context control: {'yes' if none_med else 'no'}; "
             f"{reference} labels: {len(human)}; alternative judges: {len(alt)}.")
    L.append("")
    L.append("## Who is at fault")
    L.append("")
    L.append("| Cause | Misses | Share |")
    L.append("|---|---|---|")
    for c in CAUSES:
        if counts.get(c):
            L.append(f"| {c} | {counts[c]} | {counts[c] / len(misses):.0%} |")
    L.append("")
    if human:
        L.append(f"Separately, among {reference}-labeled items the judge **passed {len(judge_false_pass)} "
                 f"answers the {reference} labels failed** (missed regressions — invisible in a miss list).")
        L.append("")
    for title, table in (("By probe type", by_type), ("By fixture", by_fx)):
        L.append(f"## {title}")
        L.append("")
        L.append("| | " + " | ".join(c for c in CAUSES) + " |")
        L.append("|---|" + "---|" * len(CAUSES))
        for k in sorted(table):
            L.append(f"| {k} | " + " | ".join(str(table[k].get(c, 0)) or "0" for c in CAUSES) + " |")
        L.append("")
    if none_med:
        guess = sorted([(k, v) for k, v in none_med.items() if v >= 3.0])
        L.append("## Probes answerable with no session at all (no-context control ≥ 3.0)")
        L.append("")
        L.append(f"{len(guess)} of {len(none_med)} probes: these measure the answering model's "
                 "priors or the question's wording, not compression.")
        L.append("")
        for (fx, pid), v in guess:
            L.append(f"- `{fx}` / `{pid}`: {v:.2f}")
        L.append("")
    L.append("## Every miss")
    L.append("")
    L.append("| uid | type | score | full ctx | cause | evidence |")
    L.append("|---|---|---|---|---|---|")
    for m in sorted(misses, key=lambda m: (m["cause"], m["uid"])):
        fm = f"{m['full_median']:.2f}" if m["full_median"] is not None else "—"
        L.append(f"| `{m['uid']}` | {m['type']} | {m['overall']:.2f} | {fm} | {m['cause']} | "
                 f"{m['evidence']} |")
    L.append("")

    outp = _p(out)
    outp.mkdir(parents=True, exist_ok=True)
    (outp / "report.md").write_text("\n".join(L) + "\n")
    (outp / "misses.json").write_text(json.dumps(
        {"counts": dict(counts), "judge_false_pass": judge_false_pass, "misses": misses},
        indent=2, ensure_ascii=False) + "\n")
    print("\n".join(L[:20]))
    return 0


if __name__ == "__main__":
    import fire
    sys.exit(fire.Fire(main))
