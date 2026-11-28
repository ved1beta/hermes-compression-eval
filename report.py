"""Markdown report rendering + diff-against-baseline for compression-eval runs.

Report format is optimised for pasting directly into a PR description.
Top-of-report table is the per-fixture medians; below that is the
probe-by-probe miss list (scores < 3.0 on overall).

Diff mode (``compare_to``) emits a second table with deltas per fixture
per dimension against a previous run directory.
"""
from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any, Dict, List, Optional

from rubric import DIMENSIONS
from stats import bootstrap_ci, bootstrap_delta_ci, verdict

# Metrics a summary carries per-probe run lists for (bootstrap input).
METRICS: List[str] = DIMENSIONS + ["overall"]


def is_measured(probe_result: Dict[str, Any]) -> bool:
    """True if this probe-run has a real score.

    Handles legacy run JSON (pre-``status`` field), where a grading
    failure was written as six zeros plus a ``parse_error`` string —
    those are treated as missing, so re-summarising an old baseline
    retroactively removes the fake zeros.
    """
    status = probe_result.get("status")
    if status is not None:
        return status == "ok" and probe_result.get("scores") is not None
    return not probe_result.get("parse_error") and probe_result.get("scores") is not None


def failure_kind(probe_result: Dict[str, Any]) -> str:
    status = probe_result.get("status")
    if status:
        return status
    return "judge_error"  # legacy: only parse failures were recorded


def write_run_json(
    *,
    results_dir: Path,
    fixture_name: str,
    run_index: int,
    payload: Dict[str, Any],
) -> Path:
    """Dump one fixture's per-run results as JSON for later diffing."""
    results_dir.mkdir(parents=True, exist_ok=True)
    path = results_dir / f"{fixture_name}-run-{run_index}.json"
    with path.open("w") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    return path


def _median(values: List[float]) -> float:
    return statistics.median(values) if values else 0.0


def _format_score(value: float) -> str:
    return f"{value:.2f}"


def _format_delta(baseline: float, current: float) -> str:
    delta = current - baseline
    if abs(delta) < 0.01:
        return f"{current:.2f} (±0)"
    sign = "+" if delta > 0 else ""
    return f"{current:.2f} ({sign}{delta:.2f})"


def summarize_fixture_runs(
    fixture_runs: List[Dict[str, Any]],
    *,
    n_boot: int = 2000,
) -> Dict[str, Any]:
    """Collapse N runs of one fixture into per-dimension medians + metadata.

    Each run payload is {probes: [{id, type, scores: {...}, overall, ...}]}.
    Returns {fixture_name, runs, dimension_medians, overall_median, misses,
    per_probe_runs, ci, failures, unmeasured}.

    Probe-runs whose answer or grading failed are excluded from every
    median and counted under ``failures`` instead. A probe with no
    successful run at all is listed under ``unmeasured`` and excluded
    from the fixture medians (it is neither a pass nor a miss).
    """
    if not fixture_runs:
        return {}

    fixture_name = fixture_runs[0]["fixture_name"]
    n_runs = len(fixture_runs)

    probe_ids: List[str] = []
    for run in fixture_runs:
        for p in run["probes"]:
            if p["id"] not in probe_ids:
                probe_ids.append(p["id"])

    per_probe: Dict[str, Dict[str, List[float]]] = {
        pid: {m: [] for m in METRICS} for pid in probe_ids
    }
    failures: Dict[str, int] = {}
    total_probe_runs = 0
    for run in fixture_runs:
        for p in run["probes"]:
            total_probe_runs += 1
            if not is_measured(p):
                kind = failure_kind(p)
                failures[kind] = failures.get(kind, 0) + 1
                continue
            for d in DIMENSIONS:
                per_probe[p["id"]][d].append(p["scores"][d])
            per_probe[p["id"]]["overall"].append(p["overall"])

    measured_ids = [pid for pid in probe_ids if per_probe[pid]["overall"]]
    unmeasured = [pid for pid in probe_ids if pid not in measured_ids]

    # Median each probe across runs, then median those medians across probes
    dim_medians: Dict[str, float] = {}
    for d in DIMENSIONS:
        dim_medians[d] = _median([_median(per_probe[pid][d]) for pid in measured_ids])
    overall_median = _median(
        [_median(per_probe[pid]["overall"]) for pid in measured_ids]
    )

    # Bootstrap 95% intervals (probes and runs both resampled).
    ci: Dict[str, List[float]] = {}
    for m in METRICS:
        _, lo, hi = bootstrap_ci(
            {pid: per_probe[pid][m] for pid in measured_ids}, n_boot=n_boot,
        )
        ci[m] = [lo, hi]

    # Misses = measured probes whose median overall < 3.0
    misses: List[Dict[str, Any]] = []
    for pid in measured_ids:
        med = _median(per_probe[pid]["overall"])
        if med < 3.0:
            # Notes from the most recent *measured* run of this probe.
            notes = ""
            probe_type = ""
            for run in reversed(fixture_runs):
                hit = next((p for p in run["probes"] if p["id"] == pid), None)
                if hit and is_measured(hit):
                    notes = hit.get("notes", "")
                    probe_type = hit.get("type", "")
                    break
            misses.append({
                "id": pid,
                "type": probe_type,
                "overall_median": med,
                "notes": notes,
            })

    return {
        "fixture_name": fixture_name,
        "runs": n_runs,
        "dimension_medians": dim_medians,
        "overall_median": overall_median,
        "ci": ci,
        "per_probe_runs": {
            m: {pid: per_probe[pid][m] for pid in measured_ids} for m in METRICS
        },
        "failures": failures,
        "probe_runs_total": total_probe_runs,
        "unmeasured": unmeasured,
        "misses": misses,
        "compression": fixture_runs[0].get("compression", {}),
    }


def pooled_per_probe(
    summaries: List[Dict[str, Any]], metric: str,
) -> Dict[str, List[float]]:
    """Merge per-probe run lists across fixtures (ids prefixed by fixture)."""
    out: Dict[str, List[float]] = {}
    for s in summaries:
        for pid, runs in s.get("per_probe_runs", {}).get(metric, {}).items():
            out[f"{s['fixture_name']}/{pid}"] = runs
    return out


def _fmt_ci(lo: float, hi: float, signed: bool = False) -> str:
    if lo != lo or hi != hi:  # NaN
        return "n/a"
    f = "{:+.2f}" if signed else "{:.2f}"
    return f"[{f.format(lo)}, {f.format(hi)}]"


def render_report(
    *,
    label: str,
    compressor_model: str,
    judge_model: str,
    runs_per_fixture: int,
    summaries: List[Dict[str, Any]],
    baseline_summaries: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Render the full markdown report.

    baseline_summaries is the same shape as summaries, sourced from a
    previous run (via --compare-to). When present, dimension scores in
    the main table render with deltas.
    """
    lines: List[str] = []
    lines.append(f"## Compression eval — label `{label}`")
    lines.append("")
    lines.append(f"- Compressor model: `{compressor_model}`")
    lines.append(f"- Judge model: `{judge_model}`")
    lines.append(f"- Runs per fixture: {runs_per_fixture}")
    lines.append("- Medians over runs reported; overall shows a bootstrap 95% CI")
    if baseline_summaries:
        lines.append("- Deltas shown against baseline run")
    lines.append("")

    baseline_by_name: Dict[str, Dict[str, Any]] = {}
    if baseline_summaries:
        baseline_by_name = {s["fixture_name"]: s for s in baseline_summaries}

    # Main table
    header = ["Fixture"] + DIMENSIONS + ["overall"]
    lines.append("| " + " | ".join(header) + " |")
    lines.append("|" + "|".join(["---"] * len(header)) + "|")
    for s in summaries:
        row = [s["fixture_name"]]
        baseline = baseline_by_name.get(s["fixture_name"])
        for d in DIMENSIONS:
            cur = s["dimension_medians"][d]
            if baseline and d in baseline.get("dimension_medians", {}):
                row.append(_format_delta(baseline["dimension_medians"][d], cur))
            else:
                row.append(_format_score(cur))
        if baseline:
            overall_cell = _format_delta(baseline["overall_median"], s["overall_median"])
        else:
            overall_cell = _format_score(s["overall_median"])
        if "ci" in s:
            overall_cell += " " + _fmt_ci(*s["ci"]["overall"])
        row.append(overall_cell)
        lines.append("| " + " | ".join(row) + " |")
    if len(summaries) > 1 and all("per_probe_runs" in s for s in summaries):
        pooled = pooled_per_probe(summaries, "overall")
        pt, lo, hi = bootstrap_ci(pooled)
        lines.append(
            "| **all fixtures** | " + " | ".join(["—"] * len(DIMENSIONS))
            + f" | {_format_score(pt)} {_fmt_ci(lo, hi)} |"
        )
    lines.append("")

    # Measurement failures (never scored as 0)
    total_fail = sum(sum(s.get("failures", {}).values()) for s in summaries)
    if total_fail or any(s.get("unmeasured") for s in summaries):
        lines.append("### Measurement failures (excluded from scores)")
        lines.append("")
        lines.append("| Fixture | Probe-runs | answer_error | judge_error | Probes with no valid run |")
        lines.append("|---|---|---|---|---|")
        for s in summaries:
            f = s.get("failures", {})
            lines.append(
                f"| {s['fixture_name']} | {s.get('probe_runs_total', 0)} | "
                f"{f.get('answer_error', 0)} | {f.get('judge_error', 0)} | "
                f"{', '.join(f'`{u}`' for u in s.get('unmeasured', [])) or '—'} |"
            )
        lines.append("")

    # Significance of the change vs baseline
    if baseline_by_name and all("per_probe_runs" in s for s in summaries):
        lines.append("### Is the change real? (paired bootstrap, 95% CI on Δ)")
        lines.append("")
        lines.append(
            "Δ = current − baseline on the median-of-medians. `noise` means "
            "the interval contains 0: the change is not distinguishable from "
            "rerunning the same configuration."
        )
        lines.append("")
        lines.append("| Fixture | Metric | Baseline | Current | Δ | 95% CI | Verdict |")
        lines.append("|---|---|---|---|---|---|---|")
        for s in summaries:
            b = baseline_by_name.get(s["fixture_name"])
            if not b or "per_probe_runs" not in b:
                continue
            for m in METRICS:
                d, lo, hi = bootstrap_delta_ci(
                    b["per_probe_runs"][m], s["per_probe_runs"][m],
                )
                bval = b["overall_median"] if m == "overall" else b["dimension_medians"][m]
                cval = s["overall_median"] if m == "overall" else s["dimension_medians"][m]
                lines.append(
                    f"| {s['fixture_name']} | {m} | {bval:.2f} | {cval:.2f} | "
                    f"{d:+.2f} | {_fmt_ci(lo, hi, signed=True)} | {verdict(lo, hi)} |"
                )
        lines.append("")

    # Compression metadata
    lines.append("### Compression summary")
    lines.append("")
    lines.append("| Fixture | Pre tokens | Post tokens | Ratio | Pre msgs | Post msgs |")
    lines.append("|---|---|---|---|---|---|")
    for s in summaries:
        c = s.get("compression", {})
        lines.append(
            "| {name} | {pre} | {post} | {ratio:.1%} | {pm} | {pom} |".format(
                name=s["fixture_name"],
                pre=c.get("pre_tokens", 0),
                post=c.get("post_tokens", 0),
                ratio=c.get("compression_ratio", 0.0),
                pm=c.get("pre_message_count", 0),
                pom=c.get("post_message_count", 0),
            )
        )
    lines.append("")

    # Per-probe misses
    any_misses = any(s["misses"] for s in summaries)
    if any_misses:
        lines.append("### Probes scoring below 3.0 overall (median)")
        lines.append("")
        for s in summaries:
            if not s["misses"]:
                continue
            lines.append(f"**{s['fixture_name']}**")
            for m in s["misses"]:
                note_part = f" — {m['notes']}" if m["notes"] else ""
                lines.append(
                    f"- `{m['id']}` ({m['type']}): "
                    f"{m['overall_median']:.2f}{note_part}"
                )
            lines.append("")

    lines.append("### Methodology")
    lines.append("")
    lines.append(
        "Probe-based eval adapted from "
        "https://factory.ai/news/evaluating-compression. Each fixture is "
        "compressed in a single forced `ContextCompressor.compress()` call, "
        "then a continuation call asks the compressor model to answer each "
        "probe from the compressed state, then the judge model scores the "
        "answer 0-5 on six dimensions. A single run is noisy; medians "
        "across multiple runs are the meaningful signal. Intervals are a "
        "two-stage percentile bootstrap (resample probes, then runs within "
        "each probe; 2000 replicates). Failed answer or grading calls are "
        "excluded, not scored as 0. See README for the smallest change "
        "detectable at a given `--runs`."
    )
    return "\n".join(lines) + "\n"


def load_baseline_summaries(baseline_dir: Path) -> List[Dict[str, Any]]:
    """Load summaries from a previous eval run for --compare-to.

    Reads the dumped per-run JSONs and re-summarises them so the
    aggregation matches whatever summariser was current at the time of
    the new run (forward-compatible with schema additions).
    """
    if not baseline_dir.exists():
        raise FileNotFoundError(f"baseline dir not found: {baseline_dir}")

    by_fixture: Dict[str, List[Dict[str, Any]]] = {}
    for path in sorted(baseline_dir.glob("*-run-*.json")):
        with path.open() as fh:
            payload = json.load(fh)
        by_fixture.setdefault(payload["fixture_name"], []).append(payload)

    return [summarize_fixture_runs(runs) for runs in by_fixture.values()]
