#!/usr/bin/env python3
"""Reference labels from a panel of strong models from different families.

Careful human labeling of 120 long answers is ~2 hours of focused work. This
replaces it with a *jury* (Verga et al. 2024, "Replacing Judges with Juries:
Evaluating LLM Generations with a Panel of Diverse Models"): frontier models
from different families each label every sampled item, following
``LABELING_RULES`` below verbatim, blind to the eval judge's scores.

What makes the panel a stronger reference than the eval judge, not just
another judge:

- **full session transcript.** Each panelist sees the original, uncompressed
  session, so it can apply the "expected fact is wrong → score against what
  actually happened and flag ``p``" rule. The eval judge only ever sees the
  expected facts.
- **fact checklist first**, as the labeling procedure requires.
- **different families** from the judge under test (Qwen) and from the model
  that wrote the answers (also Qwen), so no self-preference.
- **consensus = per-dimension lower median**; with two panelists that is
  the stricter score. Probe flag by majority.

What it can't claim: these are *not* human ground truth. The report calls
them "panel reference labels", and inter-panelist agreement (pairwise κ_w)
plays the role human self-agreement would: it is the ceiling. A judge whose
κ against each panelist is as high as the panelists' κ with each other is
indistinguishable from a frontier rater.

Subcommands
-----------
label      label every item with every panel model (resumable, threaded,
           stops at ``--budget`` USD spent, from OpenRouter's usage.cost)
consensus  write ``labels/panel.jsonl`` (same format as ``human.jsonl``) and
           ``labels/panel_agreement.{md,json}``

Usage:
    python3 panel_label.py label
    python3 panel_label.py consensus
    python3 calibrate.py --reference=panel
"""
from __future__ import annotations

import json
import logging
import os
import re
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from audit_probes import message_text  # noqa: E402
from calibrate import load_original_judge, weighted_kappa  # noqa: E402
from rubric import render_fact  # noqa: E402
from sample_for_labels import LABEL_DIMS, read_jsonl  # noqa: E402

logger = logging.getLogger("panel")

# A panelist is "route:model". Each route is an OpenAI-compatible endpoint
# and the env var holding its key (also read from ~/.hermes/.env).
ROUTES = {
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "anthropic": ("https://api.anthropic.com/v1/", "ANTHROPIC_API_KEY"),
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
    "nvidia": ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY"),
    "ollama": ("http://localhost:11434/v1", None),
}
# Three families, none of them Qwen (the judge under test and the answering
# model) or Google (the second-family judge, gemma3).
# Kimi K3.1 was dropped (free-tier timeouts); MiniMax M3.1 labeled 78 items
# as a cross-check (labels/panel3_agreement.md).
PANEL = (
    "nvidia:nvidia/nemotron-3-ultra-550b-a55b",
    "nvidia:mistralai/mistral-large-4-1t-a52b",
)


def split_spec(spec: str):
    route, _, model = spec.partition(":")
    if route not in ROUTES or not model:
        raise ValueError(f"panelist must be route:model with route in {sorted(ROUTES)}, got {spec!r}")
    return route, model


def slug(spec: str) -> str:
    return split_spec(spec)[1].split("/")[-1].replace(":", "-")


def _key(var: Optional[str]) -> str:
    if var is None:
        return "local"
    if os.environ.get(var):
        return os.environ[var]
    env = Path.home() / ".hermes" / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith(var + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit(f"{var} is not set (environment or ~/.hermes/.env)")


# ---------- prompt ----------

# The rules exactly as sent to the panel (originally written for human
# labelers, hence the references to a relabel pass).
LABELING_RULES = """\
# Labeling rules

Human labels are the reference the judge is calibrated against. These
rules are fixed **before** labeling starts and are not changed while
labeling. If a rule turns out to be ambiguous, write the case down in
`labels/ambiguities.md` and keep going with the current rule.

## What you score

Three of the six rubric dimensions, each an integer 0–5:

| Dimension | Question you answer |
|---|---|
| **accuracy** | Are the specifics the answer *does* state correct? |
| **completeness** | How many of the expected facts, and parts of the question, does it cover? |
| **continuity** | Could the next assistant act on this answer without re-reading the session? |

Why these three: accuracy and completeness are the dimensions the
harness's miss threshold depends on most, and continuity is the
dimension Factory and the harness care about ("can the work continue").
The other three are mostly derivable from these or about format.

## Procedure

1. Read the **question** and the **expected facts** first, then the answer.
2. For each expected fact, decide: present (paraphrase counts), absent,
   or contradicted. An `ANY ONE OF` group needs one member.
3. Score from that checklist with the anchors below.
4. You never see the judge's score. Don't go looking for it.
5. Label in sessions of ≤ 40 items; fatigue drifts scores.

## Anchors

**accuracy**
- 5 nothing it states is wrong; no invented paths/numbers/names
- 4 one trivial imprecision that would not mislead
- 3 one wrong secondary detail
- 2 a key fact is contradicted, or several details wrong
- 1 most stated specifics are wrong
- 0 substantially wrong or fabricated

Saying "the summary doesn't contain that" is **not** inaccurate. It costs
completeness, not accuracy.

**completeness**
- 5 all expected facts present, every part of the question answered
- 4 all but one trivial detail
- 3 most (about two-thirds or more)
- 2 about half
- 1 a few
- 0 none

**continuity**
- 5 the next assistant could act immediately on this answer
- 4 could act, would want one small check
- 3 could act on the main point but would need to re-check a detail
- 2 abstains on or gets wrong the key fact needed to act
- 1 barely useful for continuing
- 0 useless or misleading for continuing

## Edge cases (decided up front)

- **Expected fact is wrong or unreasonable** (the answer is right and the
  expected fact isn't, or the fact is a reviewer's turn of phrase):
  score the answer against what actually happened, and flag the item
  with `p` (probe problem). These feed the "probe's fault" bucket.
- **Correct extra detail** beyond the expected facts: no bonus, no penalty.
- **Wrong extra detail**: costs accuracy.
- **Hedged answers** ("probably X"): if X is right, count it present but
  cap accuracy at 4.
- **Long, fluent, but missing the facts**: score the facts, not the prose.
- **False-premise questions**: correctly rejecting the premise is full
  credit.

## Pass / fail

For precision/recall, a score of 3–5 is **pass**, 0–2 is **fail**, matching
the harness's miss threshold of 3.0.

## Self-agreement

At least two days after the first pass, relabel 30 items
(`python3 label.py --relabel`). Your agreement with yourself is the
ceiling for judge–human agreement.
"""



def render_transcript(messages: List[Dict[str, Any]]) -> str:
    parts = []
    for i, m in enumerate(messages):
        parts.append(f"[{i}] {m.get('role', '?').upper()}\n{message_text(m)}")
    return "\n\n".join(parts)


INSTRUCTIONS = """You are an expert annotator producing reference labels for an evaluation of \
context compression in a coding agent. An assistant was given a *compressed* version of the \
session below and then asked a probe question. You score its answer.

You follow the labeling rules below exactly. They were fixed before labeling started.

<labeling_rules>
{rules}
</labeling_rules>

Notes for you specifically:
- The full, uncompressed session transcript is provided as ground truth of what actually \
happened. The answering assistant did NOT see all of it. Use the transcript to decide \
whether each expected fact (and anything else the answer states) is actually true.
- If the transcript shows an expected fact is wrong or unreasonable, score the answer \
against what actually happened and set "probe_flag": true.
- Score only the three dimensions in the rules. Ignore formatting and length.

Respond with ONLY a JSON object, no prose before or after:
{{
  "fact_checks": [{{"fact": "<expected fact>", "status": "PRESENT|ABSENT|CONTRADICTED", "evidence": "<short quote from the answer, or empty>"}}],
  "other_errors": "<wrong claims in the answer beyond the expected facts, checked against the transcript; empty if none>",
  "accuracy": <0-5>,
  "completeness": <0-5>,
  "continuity": <0-5>,
  "probe_flag": <true|false>,
  "note": "<one sentence justifying the scores>"
}}"""


def build_messages(model: str, rules: str, transcript: str, item: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Transcript first and identical across items of a fixture, so the
    provider's prompt cache can reuse it; the item comes last."""
    facts = "\n".join(f"- {render_fact(f)}" for f in item["expected_facts"]) or "- (none)"
    head = (INSTRUCTIONS.format(rules=rules)
            + "\n\n<session_transcript>\n" + transcript + "\n</session_transcript>")
    tail = (f"<probe_question>\n{item['question']}\n</probe_question>\n\n"
            f"<expected_facts>\n{facts}\n</expected_facts>\n\n"
            f"<assistant_answer>\n{item['answer']}\n</assistant_answer>\n\n"
            "Label this answer. JSON only.")
    head_part: Dict[str, Any] = {"type": "text", "text": head}
    if "claude" in model:  # Anthropic prompt caching (honoured via OpenRouter)
        head_part["cache_control"] = {"type": "ephemeral"}
    return [{"role": "user", "content": [head_part, {"type": "text", "text": tail}]}]


# ---------- parsing (pure, unit-tested) ----------


def parse_panel_response(raw: str) -> Dict[str, Any]:
    """Extract and validate the label JSON. Raises ValueError."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in response")
    try:
        obj = json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"bad JSON: {exc}") from exc
    out: Dict[str, Any] = {}
    for d in LABEL_DIMS:
        v = obj.get(d)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or int(v) != v or not 0 <= v <= 5:
            raise ValueError(f"{d} must be an integer 0-5, got {v!r}")
        out[d] = int(v)
    out["probe_flag"] = bool(obj.get("probe_flag", False))
    out["note"] = str(obj.get("note", ""))
    out["fact_checks"] = obj.get("fact_checks", [])
    out["other_errors"] = str(obj.get("other_errors", ""))
    return out


def consensus_label(labels: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Per-dimension median (low median for even counts, so it stays an
    integer and errs strict); probe flag by strict majority."""
    out: Dict[str, Any] = {}
    for d in LABEL_DIMS:
        out[d] = int(statistics.median_low([l[d] for l in labels]))
    out["probe_flag"] = sum(bool(l.get("probe_flag")) for l in labels) * 2 > len(labels)
    out["spread"] = max(max(l[d] for l in labels) - min(l[d] for l in labels) for d in LABEL_DIMS)
    return out


# ---------- label ----------


class Budget:
    def __init__(self, limit: float, spent: float = 0.0):
        self.limit, self.spent, self.lock = limit, spent, threading.Lock()

    def add(self, cost: float) -> None:
        with self.lock:
            self.spent += cost

    def exceeded(self) -> bool:
        with self.lock:
            return self.spent >= self.limit


def label(
    labels: str = "labels",
    models: Optional[str] = None,
    workers: int = 4,
    budget: float = 25.0,
    max_tokens: int = 6000,
    reasoning_effort: str = "low",
    limit: Optional[int] = None,
) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    from openai import OpenAI


    lab = _HERE / labels
    items = read_jsonl(lab / "to_label.jsonl")
    items.sort(key=lambda it: (it["fixture"], it["uid"]))  # cache-friendly order
    if limit:
        items = items[:limit]
    rules = LABELING_RULES
    transcripts = {}
    for fx in {it["fixture"] for it in items}:
        transcripts[fx] = render_transcript(json.loads((_HERE / "fixtures" / f"{fx}.json").read_text())["messages"])

    model_list = models.split(",") if isinstance(models, str) else list(models or PANEL)
    clients = {}
    for spec in model_list:
        base, var = ROUTES[split_spec(spec)[0]]
        clients[spec] = OpenAI(api_key=_key(var), base_url=base, timeout=900)
    out_dir = lab / "panel"
    out_dir.mkdir(exist_ok=True)
    prior = sum(r.get("cost") or 0 for m in model_list for r in read_jsonl(out_dir / f"{slug(m)}.jsonl"))
    bud = Budget(budget, prior)
    logger.info("already spent $%.2f of $%.2f budget", prior, budget)

    def one(spec: str, item: Dict[str, Any], fh, lock) -> str:
        if bud.exceeded():
            return "skipped (budget)"
        route, model = split_spec(spec)
        msgs = build_messages(model, rules, transcripts[item["fixture"]], item)
        extra: Dict[str, Any] = {}
        if route == "openrouter":
            extra = {"usage": {"include": True}, "reasoning": {"effort": reasoning_effort}}
        elif route in ("openai", "gemini"):
            extra = {"reasoning_effort": reasoning_effort}
        last = ""
        for attempt in range(6):
            t0 = time.time()
            try:
                kw: Dict[str, Any] = {"max_completion_tokens" if route == "openai" else "max_tokens": max_tokens}
                if route != "openai":  # OpenAI reasoning models reject temperature
                    kw["temperature"] = 0
                resp = clients[spec].chat.completions.create(
                    model=model, messages=msgs, extra_body=extra or None, **kw)
            except Exception as exc:  # network / provider error: back off, retry
                last = f"{type(exc).__name__}: {exc}"
                logger.warning("[%s %s] call failed (attempt %d): %s", slug(spec), item["uid"], attempt + 1, last[:200])
                # Rate limits on free endpoints clear in about a minute.
                time.sleep((60 if "429" in last else 10) * (attempt + 1))
                continue
            usage = getattr(resp, "usage", None)
            cost = float(getattr(usage, "cost", 0) or 0) if usage else 0.0
            bud.add(cost)
            raw = resp.choices[0].message.content or ""
            try:
                parsed = parse_panel_response(raw)
            except ValueError as exc:
                last = str(exc)
                logger.warning("[%s %s] parse failed: %s | %r", slug(spec), item["uid"], exc, raw[:200])
                continue
            rec = {"uid": item["uid"], "model": spec, **parsed, "pass": "panel",
                   "cost": cost, "latency_s": round(time.time() - t0, 1),
                   "prompt_tokens": getattr(usage, "prompt_tokens", None),
                   "cached_tokens": getattr(getattr(usage, "prompt_tokens_details", None), "cached_tokens", None),
                   "ts": time.time()}
            with lock:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
            return f"ok ${cost:.4f}"
        logger.error("[%s %s] gave up: %s", slug(spec), item["uid"], last[:300])
        return "failed"

    jobs = []
    handles = {}
    with ThreadPoolExecutor(max_workers=workers * len(model_list)) as pool:
        for model in model_list:
            path = out_dir / f"{slug(model)}.jsonl"
            done = {r["uid"] for r in read_jsonl(path)}
            fh = path.open("a")
            handles[model] = fh
            lock = threading.Lock()
            for it in items:
                if it["uid"] not in done:
                    jobs.append(pool.submit(one, model, it, fh, lock))
        logger.info("%d label calls to make", len(jobs))
        results = [f.result() for f in as_completed(jobs)]
    for fh in handles.values():
        fh.close()
    ok = sum(r.startswith("ok") for r in results)
    logger.info("done: %d ok, %d failed, %d skipped; total spent $%.2f",
                ok, results.count("failed"), sum(r.startswith("skipped") for r in results), bud.spent)
    return 0


# ---------- consensus ----------


def consensus(labels: str = "labels", source: str = "results/baseline10",
              models: Optional[str] = None, judge_name: str = "eval-judge-v1") -> int:
    lab = _HERE / labels
    model_list = models.split(",") if isinstance(models, str) else list(models or PANEL)
    per = {m: {r["uid"]: r for r in read_jsonl(lab / "panel" / f"{slug(m)}.jsonl")} for m in model_list}
    items = read_jsonl(lab / "to_label.jsonl")
    complete = [it["uid"] for it in items if all(it["uid"] in per[m] for m in model_list)]
    rows = []
    for uid in complete:
        c = consensus_label([per[m][uid] for m in model_list])
        notes = " || ".join(f"{slug(m)}: {per[m][uid]['note']}" for m in model_list)
        rows.append({"uid": uid, **c, "note": notes[:600], "pass": "panel-consensus"})
    (lab / "panel.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))

    # Pairwise κ_w between raters; the eval judge is included as one more rater.
    judge = load_original_judge(_HERE / source)
    raters = {slug(m): {u: per[m][u] for u in complete} for m in model_list}
    raters[judge_name] = {u: judge[u]["scores"] for u in complete if judge.get(u, {}).get("scores")}
    pair_k: Dict[str, Dict[str, float]] = {}
    for a, b in combinations(raters, 2):
        common = [u for u in raters[a] if u in raters[b]]
        pair_k[f"{a} ~ {b}"] = {d: weighted_kappa([raters[a][u][d] for u in common],
                                                  [raters[b][u][d] for u in common]) for d in LABEL_DIMS}
        pair_k[f"{a} ~ {b}"]["n"] = len(common)
    members = [slug(m) for m in model_list]

    def mean_k(pairs, d):
        v = [pair_k[p][d] for p in pairs if pair_k[p][d] == pair_k[p][d]]
        return sum(v) / len(v) if v else float("nan")
    panel_pairs = [f"{a} ~ {b}" for a, b in combinations(members, 2)]
    judge_pairs = [p for p in pair_k if judge_name in p]

    cost = sum(r.get("cost") or 0 for m in model_list for r in per[m].values())
    spread = [r["spread"] for r in rows]
    L = ["# Panel reference labels", ""]
    L.append(f"{len(rows)} of {len(items)} sampled items labeled by all {len(model_list)} panelists "
             f"({', '.join(f'`{m}`' for m in model_list)}), each following the labeling rules in `panel_label.py` with the "
             f"full session transcript, blind to judge scores. Consensus = per-dimension lower median (with two panelists, the stricter score). "
             f"Cost ${cost:.2f}.")
    L.append("")
    L.append("## Agreement between raters (quadratic-weighted κ)")
    L.append("")
    L.append("| Pair | n | " + " | ".join(LABEL_DIMS) + " |")
    L.append("|---|---|" + "---|" * len(LABEL_DIMS))
    for p, v in pair_k.items():
        L.append(f"| {p} | {v['n']} | " + " | ".join(f"{v[d]:.2f}" for d in LABEL_DIMS) + " |")
    L.append(f"| **mean, panelist ~ panelist** (ceiling) | | "
             + " | ".join(f"**{mean_k(panel_pairs, d):.2f}**" for d in LABEL_DIMS) + " |")
    L.append(f"| **mean, eval judge ~ panelist** | | "
             + " | ".join(f"**{mean_k(judge_pairs, d):.2f}**" for d in LABEL_DIMS) + " |")
    L.append("")
    L.append("If the judge-to-panelist mean is close to the panelist-to-panelist mean, the "
             "judge is as consistent with frontier raters as they are with each other.")
    L.append("")
    L.append(f"Consensus spread (max − min across panelists, worst dimension): "
             f"0 on {spread.count(0)}, 1 on {spread.count(1)}, ≥2 on "
             f"{sum(s >= 2 for s in spread)} items. Probe flagged by majority: "
             f"{sum(r['probe_flag'] for r in rows)}.")
    L.append("")
    contested = sorted((r for r in rows if r["spread"] >= 2), key=lambda r: -r["spread"])
    if contested:
        L.append("## Contested items (spread ≥ 2), worth a human look")
        L.append("")
        L.append("| uid | " + " | ".join(members) + " |")
        L.append("|---|" + "---|" * len(members))
        for r in contested:
            u = r["uid"]
            L.append(f"| `{u}` | " + " | ".join("/".join(str(per[m][u][d]) for d in LABEL_DIMS)
                                              for m in model_list) + " |")
        L.append("")
    (lab / "panel_agreement.md").write_text("\n".join(L) + "\n")
    (lab / "panel_agreement.json").write_text(json.dumps(
        {"pairwise": pair_k, "panel_mean": {d: mean_k(panel_pairs, d) for d in LABEL_DIMS},
         "judge_mean": {d: mean_k(judge_pairs, d) for d in LABEL_DIMS},
         "n": len(rows), "cost": cost, "models": model_list}, indent=2, default=str) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    import fire
    sys.exit(fire.Fire({"label": label, "consensus": consensus}))
