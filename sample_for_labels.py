#!/usr/bin/env python3
"""Draw a stratified sample of saved answers for blind human labeling.

Reads per-run JSON from ``results/<label>/`` and writes
``labels/to_label.jsonl`` — question, expected facts and answer only. Judge
scores are NOT copied anywhere under ``labels/`` so they can't anchor the
labeler; ``calibrate.py`` joins them back in by ``uid`` afterwards.

Strata are (fixture, probe type, judge pass/fail). The sampler takes items
round-robin across strata, and round-robin across probes inside a stratum,
so a small sample still covers every probe type and every fixture and
contains a meaningful number of judge fails (which are rare — a sample
drawn in proportion would be nearly all passes and say little about
whether the judge catches regressions).

Because fails are over-represented, metrics computed on this sample
describe the judge on a balanced mix, not at the population pass rate.
``labels/sample_meta.json`` records stratum population sizes so
``calibrate.py`` can report the prevalence-weighted view as well.

Usage:
    python3 sample_for_labels.py --source=results/baseline10 --n=120
"""
from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from report import is_measured  # noqa: E402

LABELS_DIR = _HERE / "labels"
LABEL_DIMS = ("accuracy", "completeness", "continuity")


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

PROBES_DIR = _HERE / "probes"


def make_uid(fixture: str, run_index: int, probe_id: str) -> str:
    return f"{fixture}|run{run_index}|{probe_id}"


def load_run_items(source: Path) -> List[Dict[str, Any]]:
    """Flatten every measured probe-run in ``source`` into one item each."""
    items = []
    for path in sorted(source.glob("*-run-*.json")):
        run = json.loads(path.read_text())
        for p in run["probes"]:
            if not is_measured(p):
                continue
            items.append({
                "uid": make_uid(run["fixture_name"], run["run_index"], p["id"]),
                "fixture": run["fixture_name"],
                "run_index": run["run_index"],
                "probe_id": p["id"],
                "type": p["type"],
                "question": p["question"],
                "answer": p["answer"],
                "_judge_overall": p["overall"],
            })
    return items


def stratum_of(item: Dict[str, Any]) -> str:
    band = "pass" if item["_judge_overall"] >= 3.0 else "fail"
    return f"{item['fixture']}|{item['type']}|{band}"


def _interleave_by_probe(items: List[Dict[str, Any]], rng: random.Random) -> List[Dict[str, Any]]:
    by_probe: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for it in items:
        by_probe[it["probe_id"]].append(it)
    queues = list(by_probe.values())
    for q in queues:
        rng.shuffle(q)
    rng.shuffle(queues)
    return list(_round_robin(queues))


def _round_robin(queues: List[List[Any]]) -> Iterable[Any]:
    queues = [list(q) for q in queues if q]
    while queues:
        nxt = []
        for q in queues:
            yield q.pop(0)
            if q:
                nxt.append(q)
        queues = nxt


def stratified_sample(
    items: List[Dict[str, Any]], n: int, seed: int = 0,
) -> List[Dict[str, Any]]:
    """Round-robin across strata (and across probes within a stratum)."""
    rng = random.Random(seed)
    strata: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for it in items:
        strata[stratum_of(it)].append(it)
    keys = sorted(strata)
    rng.shuffle(keys)
    queues = [_interleave_by_probe(strata[k], rng) for k in keys]
    picked = []
    for it in _round_robin(queues):
        picked.append(it)
        if len(picked) >= n:
            break
    rng.shuffle(picked)  # labeling order must not reveal strata
    return picked


def current_expected_facts(fixture: str) -> Dict[str, Any]:
    bank = json.loads((PROBES_DIR / f"{fixture}.probes.json").read_text())
    return {p["id"]: p.get("expected_facts", []) for p in bank["probes"]}


def main(source: str = "results/baseline10", n: int = 120, seed: int = 0,
         out_dir: Optional[str] = None, force: bool = False) -> int:
    src = Path(source)
    if not src.is_absolute():
        src = _HERE / src
    out = Path(out_dir) if out_dir else LABELS_DIR
    out.mkdir(parents=True, exist_ok=True)
    target = out / "to_label.jsonl"
    if target.exists() and not force:
        print(f"{target} exists; pass --force to redraw (this invalidates existing labels).")
        return 1

    items = load_run_items(src)
    sample = stratified_sample(items, n, seed=seed)
    facts_cache: Dict[str, Dict[str, Any]] = {}
    with target.open("w") as fh:
        for it in sample:
            facts = facts_cache.setdefault(it["fixture"], current_expected_facts(it["fixture"]))
            row = {k: v for k, v in it.items() if not k.startswith("_")}
            row["expected_facts"] = facts.get(it["probe_id"], [])
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    population: Dict[str, int] = defaultdict(int)
    for it in items:
        population[stratum_of(it)] += 1
    sampled: Dict[str, int] = defaultdict(int)
    for it in sample:
        sampled[stratum_of(it)] += 1
    meta = {
        "source": str(src.relative_to(_HERE)) if src.is_relative_to(_HERE) else str(src),
        "seed": seed,
        "n": len(sample),
        "population_items": len(items),
        "strata": {k: {"population": population[k], "sampled": sampled.get(k, 0)}
                   for k in sorted(population)},
    }
    (out / "sample_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"wrote {len(sample)} items to {target} from {len(items)} measured probe-runs")
    for k in sorted(population):
        print(f"  {k:70} {sampled.get(k, 0):3} / {population[k]}")
    return 0


if __name__ == "__main__":
    import fire
    sys.exit(fire.Fire(main))
