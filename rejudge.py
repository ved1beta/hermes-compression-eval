#!/usr/bin/env python3
"""Rerun only the judge on answers an eval run already saved.

Compression and answering are the expensive calls; this reuses their
output so a rubric change or a different judge model can be compared on
*identical* answers. Writes ``<source>/rejudge/<name>.jsonl`` with one row
per (uid, repeat). Resumable: rows already written are skipped.

Typical uses:

    # v2 rubric, same judge model, only the human-labeled items
    python3 rejudge.py --source=results/baseline10 --name=qwen-v2 \\
        --rubric=v2 --facts=bank --uids=labels/to_label.jsonl \\
        --judge-model=qwen3.6 --judge-base-url=http://localhost:11434/v1 \\
        --extra-body='{"reasoning_effort":"none"}'

    # judge-noise: same answers, judged 5 times
    python3 rejudge.py --source=results/baseline10 --name=qwen-v1-x5 \\
        --repeats=5 --uids=labels/noise_uids.txt ...

``--facts=run`` grades against the expected facts stored in the run JSON
(what the original judge saw); ``--facts=bank`` uses the current probe
banks (e.g. after the any_of fixes). Keeping the two separate lets the
effect of the probe fix and the rubric change be measured independently.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from grader import grade_probe  # noqa: E402
from report import is_measured  # noqa: E402
from sample_for_labels import make_uid  # noqa: E402

logger = logging.getLogger("rejudge")
PROBES_DIR = _HERE / "probes"


def load_answers(source: Path) -> Dict[str, Dict[str, Any]]:
    """uid -> saved probe-run (only those with a real answer)."""
    out: Dict[str, Dict[str, Any]] = {}
    for path in sorted(source.glob("*-run-*.json")):
        run = json.loads(path.read_text())
        for p in run["probes"]:
            # Rejudging needs an answer; a past judge failure is fine.
            if p.get("status") == "answer_error" or not (p.get("answer") or "").strip():
                continue
            uid = make_uid(run["fixture_name"], run["run_index"], p["id"])
            out[uid] = {**p, "fixture": run["fixture_name"], "run_index": run["run_index"],
                        "original_measured": is_measured(p)}
    return out


def read_uid_filter(path: Optional[str]) -> Optional[Set[str]]:
    """Accept a .jsonl with a ``uid`` field per line, or a plain list of uids."""
    if not path:
        return None
    p = Path(path)
    if not p.is_absolute():
        p = _HERE / p
    uids: Set[str] = set()
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        uids.add(json.loads(line)["uid"] if line.startswith("{") else line)
    return uids


def bank_facts() -> Dict[Tuple[str, str], Any]:
    out = {}
    for path in PROBES_DIR.glob("*.probes.json"):
        bank = json.loads(path.read_text())
        for p in bank["probes"]:
            out[(bank["fixture"], p["id"])] = p.get("expected_facts", [])
    return out


def main(
    source: str = "results/baseline10",
    name: str = "rejudge",
    rubric: str = "v1",
    facts: str = "run",
    judge_model: str = "qwen3.6",
    judge_base_url: str = "http://localhost:11434/v1",
    judge_api_key: Optional[str] = None,
    extra_body: Optional[Any] = None,
    temperature: Optional[float] = None,
    repeats: int = 1,
    uids: Optional[str] = None,
    limit: Optional[int] = None,
    verbose: bool = False,
) -> int:
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if isinstance(extra_body, str):
        extra_body = json.loads(extra_body)
    if facts not in ("run", "bank"):
        raise ValueError("--facts must be 'run' or 'bank'")

    src = Path(source)
    if not src.is_absolute():
        src = _HERE / src
    answers = load_answers(src)
    wanted = read_uid_filter(uids)
    if wanted is not None:
        missing = wanted - set(answers)
        if missing:
            logger.warning("%d requested uids have no saved answer (skipped)", len(missing))
        answers = {u: a for u, a in answers.items() if u in wanted}
    todo_uids = sorted(answers)
    if limit:
        todo_uids = todo_uids[:limit]

    out_dir = src / "rejudge"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / f"{name}.jsonl"
    done: Set[Tuple[str, int]] = set()
    if out_path.exists():
        for line in out_path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["uid"], r["repeat"]))
    meta_path = out_dir / f"{name}.meta.json"
    meta_path.write_text(json.dumps({
        "source": str(src), "rubric": rubric, "facts": facts,
        "judge_model": judge_model, "judge_base_url": judge_base_url,
        "extra_body": extra_body, "temperature": temperature, "repeats": repeats,
    }, indent=2) + "\n")

    facts_by_probe = bank_facts() if facts == "bank" else {}
    api_key = judge_api_key or os.environ.get("EVAL_JUDGE_API_KEY") or "local"
    jobs = [(u, r) for u in todo_uids for r in range(repeats) if (u, r) not in done]
    logger.info("%s: %d jobs (%d already done) -> %s", name, len(jobs), len(done), out_path)

    n_fail = 0
    t_start = time.monotonic()
    with out_path.open("a") as fh:
        for k, (uid, rep) in enumerate(jobs, 1):
            a = answers[uid]
            exp = facts_by_probe.get((a["fixture"], a["id"]), a.get("expected_facts", [])) \
                if facts == "bank" else a.get("expected_facts", [])
            t0 = time.monotonic()
            try:
                g = grade_probe(
                    probe_question=a["question"], probe_type=a["type"],
                    expected_facts=exp, assistant_answer=a["answer"],
                    judge_model=judge_model, judge_provider="custom",
                    judge_base_url=judge_base_url, judge_api_key=api_key,
                    extra_body=extra_body, rubric_version=rubric,
                    temperature=temperature,
                )
            except Exception as exc:  # network etc. — record as missing
                g = {"scores": None, "overall": None, "notes": "", "raw": "",
                     "parse_error": f"{type(exc).__name__}: {exc}"}
            status = "ok" if g.get("scores") is not None else "judge_error"
            n_fail += status != "ok"
            row = {
                "uid": uid, "repeat": rep, "status": status,
                "scores": g.get("scores"), "overall": g.get("overall"),
                "notes": g.get("notes", ""), "error": g.get("parse_error"),
                "fact_checks": g.get("fact_checks"),
                "raw": g.get("raw", ""), "elapsed_seconds": time.monotonic() - t0,
            }
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            if k % 10 == 0 or k == len(jobs):
                rate = k / max(1e-9, time.monotonic() - t_start)
                logger.info("%s: %d/%d (%.2f/s, %d failed)", name, k, len(jobs), rate, n_fail)
    return 0


if __name__ == "__main__":
    import fire
    sys.exit(fire.Fire(main))
