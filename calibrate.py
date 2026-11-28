#!/usr/bin/env python3
"""Judge calibration: how far can the LLM judge be trusted?

Compares judge scores to blind human labels (``labels/human.jsonl``) and
writes ``calibration/report.md`` + ``calibration/metrics.json``.

For every judge configuration found (the judge that ran during the eval,
plus every ``<source>/rejudge/*.jsonl``) and every labeled dimension:

- **quadratic-weighted Cohen's κ** on the 0–5 scale, with a bootstrap 95%
  CI (items resampled) — the headline agreement number;
- exact and within-1 agreement, mean bias (judge − human; positive =
  lenient) and MAE — so "κ is low" comes with *how* it's wrong;
- pass/fail (≥3 / <3) **precision and recall per class** and the 2×2
  confusion matrix — fail-class recall is "of the answers that really
  failed, how many did the judge catch";
- **drift zones**: κ and bias split by probe type, fixture and answer
  length, plus the largest individual disagreements;
- **self-agreement** (human vs. human relabel) — the ceiling.

Everything statistical is implemented here by hand (no sklearn); the test
suite checks κ against sklearn's ``cohen_kappa_score`` when available.

Dev / test split: probes are split in half by a stable hash of the probe
id. Rubric changes should be designed on the ``dev`` half only; κ on the
``test`` half is the honest number to report for a rubric tuned on
labels. Splitting by *probe* (not item) stops the same probe's other runs
leaking across halves.

Usage:
    python3 calibrate.py --source=results/baseline10
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from report import is_measured  # noqa: E402
from sample_for_labels import LABEL_DIMS, make_uid, read_jsonl  # noqa: E402
from stats import percentile  # noqa: E402

K = 6  # scores 0..5
PASS_THRESHOLD = 3


# ---------------------------------------------------------------------------
# Agreement statistics (pure functions)
# ---------------------------------------------------------------------------


def confusion_matrix(a: Sequence[int], b: Sequence[int], k: int = K) -> List[List[int]]:
    """m[i][j] = number of items rater A scored i and rater B scored j."""
    m = [[0] * k for _ in range(k)]
    for x, y in zip(a, b):
        m[x][y] += 1
    return m


def weighted_kappa(
    a: Sequence[int], b: Sequence[int], k: int = K, weights: Optional[str] = "quadratic",
) -> float:
    """Cohen's κ with optional linear/quadratic disagreement weights.

        κ_w = 1 − Σ w_ij·O_ij / Σ w_ij·E_ij

    O is the observed confusion matrix as proportions, E the matrix
    expected if the two raters were independent (outer product of their
    marginal label frequencies), and w_ij the disagreement weight:
    0 on the diagonal, (|i−j|/(k−1))² for quadratic, |i−j|/(k−1) for
    linear, 1 off-diagonal for unweighted. Unweighted κ reduces to the
    familiar (p_o − p_e) / (1 − p_e).

    Categories are always the full 0..k-1 scale, so a 1-vs-3 disagreement
    costs the same whether or not anyone ever used a 2. (sklearn derives
    categories from the labels present unless ``labels=`` is passed.)

    Returns NaN when chance disagreement is zero (both raters used one
    single identical label), where κ is undefined.
    """
    n = len(a)
    if n == 0 or n != len(b):
        return float("nan")
    obs = confusion_matrix(a, b, k)
    row = [sum(obs[i]) / n for i in range(k)]
    col = [sum(obs[i][j] for i in range(k)) / n for j in range(k)]

    def w(i: int, j: int) -> float:
        if weights is None:
            return 0.0 if i == j else 1.0
        d = abs(i - j) / (k - 1)
        if weights == "linear":
            return d
        if weights == "quadratic":
            return d * d
        raise ValueError(f"unknown weights {weights!r}")

    num = sum(w(i, j) * obs[i][j] / n for i in range(k) for j in range(k))
    den = sum(w(i, j) * row[i] * col[j] for i in range(k) for j in range(k))
    if den == 0:
        return float("nan")
    return 1.0 - num / den


def kappa_ci(
    a: Sequence[int], b: Sequence[int], *, n_boot: int = 1000, seed: int = 0,
    level: float = 0.95, weights: Optional[str] = "quadratic", k: int = K,
) -> Tuple[float, float]:
    """Percentile-bootstrap interval for κ, resampling items."""
    n = len(a)
    if n < 2:
        return float("nan"), float("nan")
    rng = random.Random(seed)
    reps = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        v = weighted_kappa([a[i] for i in idx], [b[i] for i in idx], k=k, weights=weights)
        if not math.isnan(v):
            reps.append(v)
    if not reps:
        return float("nan"), float("nan")
    reps.sort()
    alpha = (1 - level) / 2
    return percentile(reps, alpha), percentile(reps, 1 - alpha)


def binary_metrics(human: Sequence[int], judge: Sequence[int], threshold: int = PASS_THRESHOLD
                   ) -> Dict[str, Any]:
    """Pass/fail confusion and per-class precision/recall.

    ``human`` is the reference. For the fail class:
      precision = of the items the judge failed, the share that truly failed
      recall    = of the items that truly failed, the share the judge failed
    """
    hp = [h >= threshold for h in human]
    jp = [j >= threshold for j in judge]
    tp_pass = sum(h and j for h, j in zip(hp, jp))
    tp_fail = sum((not h) and (not j) for h, j in zip(hp, jp))
    judge_pass_human_fail = sum((not h) and j for h, j in zip(hp, jp))
    judge_fail_human_pass = sum(h and (not j) for h, j in zip(hp, jp))

    def ratio(x: int, y: int) -> float:
        return x / y if y else float("nan")

    return {
        "n": len(hp),
        "human_fail": sum(not h for h in hp),
        "judge_fail": sum(not j for j in jp),
        "matrix": {  # rows = human, cols = judge
            "fail_fail": tp_fail, "fail_pass": judge_pass_human_fail,
            "pass_fail": judge_fail_human_pass, "pass_pass": tp_pass,
        },
        "fail_precision": ratio(tp_fail, tp_fail + judge_fail_human_pass),
        "fail_recall": ratio(tp_fail, tp_fail + judge_pass_human_fail),
        "pass_precision": ratio(tp_pass, tp_pass + judge_pass_human_fail),
        "pass_recall": ratio(tp_pass, tp_pass + judge_fail_human_pass),
        "accuracy": ratio(tp_pass + tp_fail, len(hp)),
        "kappa": weighted_kappa([int(x) for x in hp], [int(x) for x in jp], k=2, weights=None),
    }


def ordinal_metrics(human: Sequence[int], judge: Sequence[int], *, n_boot: int = 1000
                    ) -> Dict[str, Any]:
    n = len(human)
    if n == 0:
        return {"n": 0}
    lo, hi = kappa_ci(human, judge, n_boot=n_boot)
    diffs = [j - h for h, j in zip(human, judge)]
    return {
        "n": n,
        "kappa_w": weighted_kappa(human, judge),
        "kappa_w_ci": [lo, hi],
        "kappa_unweighted": weighted_kappa(human, judge, weights=None),
        "exact": sum(d == 0 for d in diffs) / n,
        "within1": sum(abs(d) <= 1 for d in diffs) / n,
        "bias": sum(diffs) / n,
        "mae": sum(abs(d) for d in diffs) / n,
    }


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------


def probe_split(probe_id: str) -> str:
    """Stable 50/50 dev/test split by probe id."""
    return "dev" if int(hashlib.sha1(probe_id.encode()).hexdigest(), 16) % 2 == 0 else "test"


def load_original_judge(source: Path) -> Dict[str, Dict[str, Any]]:
    """uid -> {scores, answer, ...} for the judge that ran during the eval."""
    out = {}
    for path in sorted(source.glob("*-run-*.json")):
        run = json.loads(path.read_text())
        for p in run["probes"]:
            uid = make_uid(run["fixture_name"], run["run_index"], p["id"])
            out[uid] = {"scores": p["scores"] if is_measured(p) else None,
                        "notes": p.get("notes", ""), "answer": p.get("answer", "")}
    return out


def load_rejudge(path: Path, repeat: int = 0) -> Dict[str, Dict[str, Any]]:
    out = {}
    for r in read_jsonl(path):
        if r["repeat"] == repeat:
            out[r["uid"]] = {"scores": r["scores"] if r["status"] == "ok" else None,
                             "notes": r.get("notes", "")}
    return out


def discover_judges(source: Path, original_name: str) -> Dict[str, Dict[str, Dict[str, Any]]]:
    judges = {original_name: load_original_judge(source)}
    rj = source / "rejudge"
    if rj.exists():
        for path in sorted(rj.glob("*.jsonl")):
            meta = path.with_suffix(".meta.json")
            if meta.exists() and json.loads(meta.read_text()).get("repeats", 1) > 1:
                continue  # a judge-noise experiment (noise.py), not a judge configuration
            judges[path.stem] = load_rejudge(path)
    return judges


def length_bucket(answer: str, cuts: Tuple[int, int]) -> str:
    n = len(answer.split())
    if n <= cuts[0]:
        return "short"
    if n <= cuts[1]:
        return "medium"
    return "long"


# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------


def paired(items: List[Dict[str, Any]], human: Dict[str, Dict[str, Any]],
           judge: Dict[str, Dict[str, Any]], dim: str,
           where: Callable[[Dict[str, Any]], bool] = lambda it: True
           ) -> Tuple[List[int], List[int], List[str]]:
    hs, js, uids = [], [], []
    for it in items:
        u = it["uid"]
        if u not in human or not where(it):
            continue
        j = judge.get(u, {}).get("scores")
        if not j:
            continue
        hs.append(int(human[u][dim]))
        js.append(int(j[dim]))
        uids.append(u)
    return hs, js, uids


def mean_of_dims(scores: Dict[str, int]) -> float:
    return sum(scores[d] for d in LABEL_DIMS) / len(LABEL_DIMS)


def calibrate(
    items: List[Dict[str, Any]],
    human: Dict[str, Dict[str, Any]],
    judges: Dict[str, Dict[str, Dict[str, Any]]],
    relabel: Optional[Dict[str, Dict[str, Any]]] = None,
    n_boot: int = 1000,
) -> Dict[str, Any]:
    words = sorted(len(it["answer"].split()) for it in items) or [0]
    cuts = (int(percentile(words, 1 / 3)), int(percentile(words, 2 / 3)))
    for it in items:
        it["_len"] = length_bucket(it["answer"], cuts)
        it["_split"] = probe_split(it["probe_id"])

    result: Dict[str, Any] = {"n_labeled": len(human), "length_cuts_words": cuts, "judges": {}}

    for name, judge in judges.items():
        jr: Dict[str, Any] = {"dims": {}, "drift": {}, "overall_pass": {}}
        for dim in LABEL_DIMS:
            h, j, _ = paired(items, human, judge, dim)
            jr["dims"][dim] = {
                **ordinal_metrics(h, j, n_boot=n_boot),
                "binary": binary_metrics(h, j),
                "confusion": confusion_matrix(h, j),
            }
            for split in ("dev", "test"):
                hs, js, _ = paired(items, human, judge, dim, lambda it, s=split: it["_split"] == s)
                jr["dims"][dim][split] = {"n": len(hs), "kappa_w": weighted_kappa(hs, js)}
            # Drift zones
            for facet, key in (("type", "type"), ("fixture", "fixture"), ("length", "_len")):
                vals = sorted({it[key] for it in items})
                for v in vals:
                    hs, js, _ = paired(items, human, judge, dim,
                                       lambda it, k=key, vv=v: it[k] == vv)
                    if not hs:
                        continue
                    jr["drift"].setdefault(facet, {}).setdefault(v, {})[dim] = {
                        "n": len(hs), "kappa_w": weighted_kappa(hs, js),
                        "bias": sum(b - a for a, b in zip(hs, js)) / len(hs),
                    }
        # Pass/fail on the mean of the labeled dimensions (both raters).
        hp, jp = [], []
        for it in items:
            u = it["uid"]
            js_ = judge.get(u, {}).get("scores")
            if u in human and js_:
                hp.append(1 if mean_of_dims(human[u]) >= PASS_THRESHOLD else 0)
                jp.append(1 if mean_of_dims(js_) >= PASS_THRESHOLD else 0)
        jr["overall_pass"] = binary_metrics(hp, jp, threshold=1)
        # Largest disagreements (for failure analysis).
        dis = []
        for it in items:
            u = it["uid"]
            js_ = judge.get(u, {}).get("scores")
            if u in human and js_:
                gap = max(abs(js_[d] - human[u][d]) for d in LABEL_DIMS)
                dis.append({
                    "uid": u, "type": it["type"], "gap": gap,
                    "human": {d: human[u][d] for d in LABEL_DIMS},
                    "judge": {d: js_[d] for d in LABEL_DIMS},
                    "judge_notes": judge[u].get("notes", ""),
                    "human_note": human[u].get("note", ""),
                    "probe_flag": human[u].get("probe_flag", False),
                })
        dis.sort(key=lambda r: -r["gap"])
        jr["disagreements"] = dis
        result["judges"][name] = jr

    if relabel:
        sa = {}
        for dim in LABEL_DIMS:
            pairs = [(human[u][dim], relabel[u][dim]) for u in relabel if u in human]
            a = [p[0] for p in pairs]
            b = [p[1] for p in pairs]
            sa[dim] = ordinal_metrics(a, b, n_boot=n_boot)
        result["self_agreement"] = sa

    flagged = [u for u, r in human.items() if r.get("probe_flag")]
    result["probe_flags"] = flagged
    return result


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _f(x: Any, nd: int = 2) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:.{nd}f}"


def _band(k: float) -> str:
    if k is None or math.isnan(k):
        return ""
    if k >= 0.8:
        return "strong"
    if k >= 0.6:
        return "substantial"
    if k >= 0.4:
        return "moderate"
    return "**don't trust**"


def render(res: Dict[str, Any], judge_meta: Dict[str, Dict[str, Any]]) -> str:
    L: List[str] = ["# Judge calibration report", ""]
    L.append(f"Human-labeled items: {res['n_labeled']}. Dimensions: {', '.join(LABEL_DIMS)}. "
             "κ = quadratic-weighted Cohen's κ on 0–5 with bootstrap 95% CI. "
             "Bias = mean(judge − human); positive means the judge is more lenient.")
    L.append("")

    if "self_agreement" in res:
        L.append("## Ceiling: human self-agreement")
        L.append("")
        L.append("| Dimension | n | κ_w | 95% CI | exact | within-1 |")
        L.append("|---|---|---|---|---|---|")
        for d, m in res["self_agreement"].items():
            L.append(f"| {d} | {m['n']} | {_f(m['kappa_w'])} | "
                     f"[{_f(m['kappa_w_ci'][0])}, {_f(m['kappa_w_ci'][1])}] | "
                     f"{_f(m['exact'])} | {_f(m['within1'])} |")
        L.append("")

    L.append("## Judge vs. human, per dimension")
    L.append("")
    L.append("| Judge | Dimension | n | κ_w | 95% CI | κ_w test-half | band | exact | ±1 | bias | fail recall | fail precision |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, jr in res["judges"].items():
        for d, m in jr["dims"].items():
            if not m.get("n"):
                continue
            b = m["binary"]
            L.append(
                f"| `{name}` | {d} | {m['n']} | {_f(m['kappa_w'])} | "
                f"[{_f(m['kappa_w_ci'][0])}, {_f(m['kappa_w_ci'][1])}] | "
                f"{_f(m['test']['kappa_w'])} (n={m['test']['n']}) | {_band(m['kappa_w'])} | "
                f"{_f(m['exact'])} | {_f(m['within1'])} | {m['bias']:+.2f} | "
                f"{_f(b['fail_recall'])} | {_f(b['fail_precision'])} |"
            )
    L.append("")
    L.append("Fail recall: of answers the human failed (<3), the share the judge also "
             "failed. Low fail recall = a lenient judge that lets regressions through.")
    L.append("")

    L.append("## Pass/fail on the mean of the labeled dimensions")
    L.append("")
    L.append("| Judge | n | human fails | judge fails | agree | κ | fail P | fail R | pass P | pass R |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for name, jr in res["judges"].items():
        b = jr["overall_pass"]
        if not b["n"]:
            continue
        L.append(f"| `{name}` | {b['n']} | {b['human_fail']} | {b['judge_fail']} | "
                 f"{_f(b['accuracy'])} | {_f(b['kappa'])} | {_f(b['fail_precision'])} | "
                 f"{_f(b['fail_recall'])} | {_f(b['pass_precision'])} | {_f(b['pass_recall'])} |")
    L.append("")

    L.append("## Drift zones")
    L.append("")
    L.append("κ_w (bias) per slice. Slices with n < 8 are too small to read much into.")
    L.append("")
    for name, jr in res["judges"].items():
        L.append(f"### `{name}`")
        L.append("")
        L.append("| Facet | Slice | " + " | ".join(LABEL_DIMS) + " |")
        L.append("|---|---|" + "---|" * len(LABEL_DIMS))
        for facet, slices in jr["drift"].items():
            for v, dims in slices.items():
                cells = []
                for d in LABEL_DIMS:
                    m = dims.get(d)
                    cells.append(f"{_f(m['kappa_w'])} ({m['bias']:+.1f}) n={m['n']}" if m else "—")
                L.append(f"| {facet} | {v} | " + " | ".join(cells) + " |")
        L.append("")

    L.append("## Confusion matrices (rows = human 0–5, cols = judge 0–5)")
    L.append("")
    for name, jr in res["judges"].items():
        for d, m in jr["dims"].items():
            if not m.get("n"):
                continue
            L.append(f"`{name}` · {d}")
            L.append("")
            L.append("| h\\j | " + " | ".join(str(i) for i in range(K)) + " |")
            L.append("|---|" + "---|" * K)
            for i, row in enumerate(m["confusion"]):
                L.append(f"| **{i}** | " + " | ".join(str(c) if c else "·" for c in row) + " |")
            L.append("")

    L.append("## Largest disagreements")
    L.append("")
    for name, jr in res["judges"].items():
        L.append(f"### `{name}`")
        L.append("")
        L.append("| uid | type | human a/c/c | judge a/c/c | judge note | human note |")
        L.append("|---|---|---|---|---|---|")
        for r in jr["disagreements"][:12]:
            if r["gap"] < 2:
                break
            h = "/".join(str(r["human"][d]) for d in LABEL_DIMS)
            j = "/".join(str(r["judge"][d]) for d in LABEL_DIMS)
            flag = " ⚑probe" if r["probe_flag"] else ""
            L.append(f"| `{r['uid']}` | {r['type']} | {h} | {j} | "
                     f"{r['judge_notes'][:110].replace('|', '/')} | "
                     f"{(r['human_note'] or '')[:80].replace('|', '/')}{flag} |")
        L.append("")

    if res.get("probe_flags"):
        L.append(f"Items flagged by the labeler as probe problems: {len(res['probe_flags'])}")
        L.append("")
    L.append("## Judge configurations")
    L.append("")
    for name, meta in judge_meta.items():
        L.append(f"- `{name}`: " + ", ".join(f"{k}={v}" for k, v in meta.items()))
    L.append("")
    return "\n".join(L) + "\n"


def main(source: str = "results/baseline10", labels: str = "labels",
         out: Optional[str] = None, original_name: str = "eval-judge-v1",
         n_boot: int = 1000, reference: str = "human") -> int:
    """``reference``: ``human`` (labels/human.jsonl) or ``panel``
    (labels/panel.jsonl, from panel_label.py). Output goes to
    ``calibration/`` for human labels, ``calibration/<reference>/`` otherwise."""
    out = out or ("calibration" if reference == "human" else f"calibration/{reference}")
    src = Path(source) if Path(source).is_absolute() else _HERE / source
    lab = Path(labels) if Path(labels).is_absolute() else _HERE / labels
    items = read_jsonl(lab / "to_label.jsonl")
    human = {r["uid"]: r for r in read_jsonl(lab / f"{reference}.jsonl")}
    relabel = ({r["uid"]: r for r in read_jsonl(lab / "human_relabel.jsonl")} or None
               if reference == "human" else None)
    if not human:
        print(f"no labels in labels/{reference}.jsonl yet")
        return 1
    judges = discover_judges(src, original_name)
    meta = {original_name: {"source": "judge scores recorded during the eval run"}}
    for name in judges:
        mp = src / "rejudge" / f"{name}.meta.json"
        if mp.exists():
            m = json.loads(mp.read_text())
            meta[name] = {k: m.get(k) for k in ("judge_model", "rubric", "facts", "temperature")}
    res = calibrate(items, human, judges, relabel, n_boot=n_boot)
    outp = Path(out) if Path(out).is_absolute() else _HERE / out
    outp.mkdir(parents=True, exist_ok=True)
    md = render(res, meta)
    if reference != "human":
        # Same report, with the reference named honestly.
        md = md.replace("Human-labeled", f"{reference.capitalize()}-labeled").replace("human", reference)
        agreement = lab / f"{reference}_agreement.md"
        if agreement.exists():
            md += "\n" + agreement.read_text().replace("# ", "## ", 1)
    (outp / "report.md").write_text(md)
    (outp / "metrics.json").write_text(json.dumps(res, indent=2, default=str) + "\n")
    print(f"wrote {outp / 'report.md'}")
    for name, jr in res["judges"].items():
        print(f"  {name:28} " + "  ".join(
            f"{d}={_f(jr['dims'][d].get('kappa_w'))}" for d in LABEL_DIMS))
    return 0


if __name__ == "__main__":
    import fire
    sys.exit(fire.Fire(main))
