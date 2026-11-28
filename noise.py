#!/usr/bin/env python3
"""Where does run-to-run variance come from, and how many runs do you need?

Every eval run re-compresses, re-answers and re-judges, so score variance
mixes three sources. Holding stages fixed separates them:

    T  total      10 baseline runs per probe       compressor + answer + judge
    A  answer     same compressed context, answer   answer + judge
                  regenerated K times, judged once
    J  judge      same answer judged K times        judge

    judge = J     answer = A − J     compressor = T − A

(variances of the overall 0–5 score, averaged over probes; a component can
come out slightly negative from sampling error and is reported as-is.)

Subcommands
-----------
pick      choose one probe-run per probe (run 1) as the frozen set
answers   regenerate answers K times from each frozen run's saved
          ``context_messages`` and judge each once (experiment A)
report    combine baseline runs, ``rejudge/<judge_name>.jsonl`` (experiment
          J, produced by ``rejudge.py --repeats=K``) and the answer repeats
          into ``noise/report.md``, plus the smallest-detectable-change
          table (A/A noise floor) for 1/3/5/10 runs

Usage:
    python3 noise.py pick --source=results/baseline10
    python3 rejudge.py --source=results/baseline10 --name=judge-x5 --repeats=5 \\
        --uids=results/baseline10/noise/uids.txt ...
    python3 noise.py answers --source=results/baseline10 --k=5 ...
    python3 noise.py report --source=results/baseline10
"""
from __future__ import annotations

import json
import logging
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from grader import answer_probe, evaluate_probe, grade_probe  # noqa: E402
from report import is_measured, summarize_fixture_runs  # noqa: E402
from sample_for_labels import make_uid  # noqa: E402
from stats import aa_noise_floor, bootstrap_ci, mean_of_means, median_of_medians  # noqa: E402

logger = logging.getLogger("noise")


def _src(source: str) -> Path:
    p = Path(source)
    return p if p.is_absolute() else _HERE / p


def _runs(src: Path) -> List[Dict[str, Any]]:
    return [json.loads(p.read_text()) for p in sorted(src.glob("*-run-*.json"))]


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


# ---------- pure helpers (unit-tested) ----------


def pvar(values: List[float]) -> float:
    """Sample variance (n−1); 0 for fewer than two values."""
    return statistics.variance(values) if len(values) > 1 else 0.0


def mean_within_group_variance(groups: Dict[str, List[float]]) -> float:
    """Average over groups of each group's sample variance (groups with ≥2 values)."""
    vs = [pvar(v) for v in groups.values() if len(v) > 1]
    return sum(vs) / len(vs) if vs else float("nan")


def decompose(total: float, answer_plus_judge: float, judge: float) -> Dict[str, float]:
    return {
        "judge": judge,
        "answer": answer_plus_judge - judge,
        "compressor": total - answer_plus_judge,
        "total": total,
    }


# ---------- subcommands ----------


def pick(source: str = "results/baseline10", run_index: int = 1) -> int:
    src = _src(source)
    uids = []
    for run in _runs(src):
        if run["run_index"] != run_index:
            continue
        for p in run["probes"]:
            if is_measured(p):
                uids.append(make_uid(run["fixture_name"], run_index, p["id"]))
    out = src / "noise"
    out.mkdir(exist_ok=True)
    (out / "uids.txt").write_text("\n".join(uids) + "\n")
    print(f"wrote {len(uids)} uids to {out / 'uids.txt'}")
    return 0


def answers(
    source: str = "results/baseline10",
    k: int = 5,
    model: str = "qwen3.6",
    base_url: str = "http://localhost:11434/v1",
    judge_model: Optional[str] = None,
    judge_base_url: Optional[str] = None,
    extra_body: Optional[Any] = None,
    name: str = "answer-x5",
) -> int:
    """Experiment A: regenerate answers from frozen compressed context."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if isinstance(extra_body, str):
        extra_body = json.loads(extra_body)
    src = _src(source)
    uids = set((src / "noise" / "uids.txt").read_text().split())
    out_path = src / "noise" / f"{name}.jsonl"
    done = {(r["uid"], r["repeat"]) for r in _read_jsonl(out_path)}
    jm, jb = judge_model or model, judge_base_url or base_url
    with out_path.open("a") as fh:
        for run in _runs(src):
            ctx = run.get("context_messages")
            if ctx is None:
                raise SystemExit("run JSON has no context_messages; rerun the eval with this harness version")
            for p in run["probes"]:
                uid = make_uid(run["fixture_name"], run["run_index"], p["id"])
                if uid not in uids:
                    continue
                for rep in range(k):
                    if (uid, rep) in done:
                        continue
                    res = evaluate_probe(
                        p,
                        answer_fn=lambda q: answer_probe(
                            compressed_messages=ctx, probe_question=q, model=model,
                            provider="custom", base_url=base_url, api_key="local",
                            extra_body=extra_body),
                        grade_fn=lambda **kw: grade_probe(
                            judge_model=jm, judge_provider="custom", judge_base_url=jb,
                            judge_api_key="local", extra_body=extra_body, **kw),
                        log_prefix=f"[{uid} rep={rep}]",
                    )
                    fh.write(json.dumps({"uid": uid, "repeat": rep, "status": res["status"],
                                         "overall": res["overall"], "scores": res["scores"],
                                         "answer": res["answer"]}, ensure_ascii=False) + "\n")
                    fh.flush()
    return 0


def report(
    source: str = "results/baseline10",
    judge_name: str = "judge-x5",
    answer_name: str = "answer-x5",
    run_counts: str = "1,3,5,10",
    n_sim: int = 2000,
) -> int:
    src = _src(source)
    runs = _runs(src)
    uids = set((src / "noise" / "uids.txt").read_text().split()) if (src / "noise" / "uids.txt").exists() else set()
    frozen_probes = {u.split("|")[0] + "|" + u.split("|")[2] for u in uids}

    # T: variance across baseline runs, per probe (restricted to the frozen probes)
    total_groups: Dict[str, List[float]] = defaultdict(list)
    for run in runs:
        for p in run["probes"]:
            key = f"{run['fixture_name']}|{p['id']}"
            if is_measured(p) and (not frozen_probes or key in frozen_probes):
                total_groups[key].append(p["overall"])

    def group_by_uid(rows):
        g: Dict[str, List[float]] = defaultdict(list)
        for r in rows:
            if r.get("status") == "ok" and r.get("overall") is not None:
                g[r["uid"]].append(r["overall"])
        return g

    j_groups = group_by_uid(_read_jsonl(src / "rejudge" / f"{judge_name}.jsonl"))
    a_groups = group_by_uid(_read_jsonl(src / "noise" / f"{answer_name}.jsonl"))
    T = mean_within_group_variance(total_groups)
    A = mean_within_group_variance(a_groups)
    J = mean_within_group_variance(j_groups)
    parts = decompose(T, A, J)

    L = ["# Variance and run-count report", ""]
    L.append(f"Source: `{src.relative_to(_HERE) if src.is_relative_to(_HERE) else src}`. "
             "Scores are the overall 0–5 score per probe-run.")
    L.append("")
    L.append("## Where the noise comes from")
    L.append("")
    L.append("| Component | Variance | Share of total | SD | How measured |")
    L.append("|---|---|---|---|---|")
    how = {
        "judge": f"same answer judged repeatedly ({len(j_groups)} answers)",
        "answer": f"same compressed context, answer regenerated ({len(a_groups)} contexts) minus judge",
        "compressor": f"across baseline runs ({len(total_groups)} probes) minus answer+judge",
        "total": "across baseline runs",
    }
    for comp in ("compressor", "answer", "judge", "total"):
        v = parts[comp]
        share = v / T if T and T == T and v == v else float("nan")
        sd = v ** 0.5 if v == v and v >= 0 else float("nan")
        L.append(f"| {comp} | {v:.3f} | {share:.0%} | {sd:.2f} | {how[comp]} |")
    L.append("")
    L.append("Negative components are sampling error around zero.")
    L.append("")

    # Smallest detectable change (A/A)
    counts = [int(x) for x in str(run_counts).split(",")]
    by_fixture: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for run in runs:
        by_fixture[run["fixture_name"]].append(run)
    pools: Dict[str, Dict[str, List[float]]] = {}
    for fx, fruns in sorted(by_fixture.items()):
        s = summarize_fixture_runs(fruns, n_boot=10)
        pools[fx] = s["per_probe_runs"]["overall"]
    pooled = {f"{fx}/{pid}": v for fx, pp in pools.items() for pid, v in pp.items()}
    pools["**all fixtures**"] = pooled

    max_runs = min((len(v) for v in pooled.values()), default=0)
    L.append("## Smallest change you can trust (A/A noise floor)")
    L.append("")
    L.append(f"Comparing the *same* configuration against itself, resampling runs from the "
             f"{max_runs}-run baseline: 95% of |Δ| fall below these values. A real change "
             "smaller than this is indistinguishable from rerunning an unchanged config.")
    L.append("")
    L.append("| Scope | Statistic | " + " | ".join(f"--runs={n}" for n in counts) + " |")
    L.append("|---|---|" + "---|" * len(counts))
    table: Dict[str, Dict[str, Dict[int, float]]] = {}
    for scope, pool in pools.items():
        for stat_name, fn in (("median", median_of_medians), ("mean", mean_of_means)):
            row = {n: aa_noise_floor(pool, n, stat=fn, n_sim=n_sim) for n in counts}
            table.setdefault(scope, {})[stat_name] = row
            L.append(f"| {scope} | {stat_name} | " + " | ".join(f"{row[n]:.2f}" for n in counts) + " |")
    L.append("")
    L.append("The harness headline is the median; the mean of per-probe means is shown "
             "because it is far less coarse on integer rubric scores and so detects "
             "smaller changes with the same runs.")
    L.append("")

    pt, lo, hi = bootstrap_ci(pooled)
    L.append(f"Pooled baseline overall (median of medians): {pt:.2f} [{lo:.2f}, {hi:.2f}]")
    L.append("")
    out = src / "noise"
    out.mkdir(exist_ok=True)
    (out / "report.md").write_text("\n".join(L) + "\n")
    (out / "metrics.json").write_text(json.dumps({"components": parts, "noise_floor": table},
                                                 indent=2, default=str) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    import fire
    sys.exit(fire.Fire({"pick": pick, "answers": answers, "report": report}))
