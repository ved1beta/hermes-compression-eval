#!/usr/bin/env bash
# Every model call in the calibration study, on local Ollama models ($0).
#
# Hardware used: Apple M5, 32 GB. One model fits in memory at a time, so
# the judge passes run after generation instead of interleaved.
#
#   qwen3.6       36B MoE (Q4_K_M), 32k ctx — compressor, answerer, judge
#   qwen3.6-64k   same weights, num_ctx 65536 — full-context control only
#                 (fixtures are up to ~40k tokens uncompressed)
#   gemma3:12b    second-family judge (self-grading check)
#
# Steps are resumable: each one skips work already written to disk.
# Usage: bash experiments/local_pipeline.sh [step ...]   (default: all)
set -euo pipefail
cd "$(dirname "$0")/.."

HERMES_PY=~/.hermes/hermes-agent/venv/bin/python
PY=${PY:-$([ -x $HERMES_PY ] && echo $HERMES_PY || echo python3)}
URL=http://localhost:11434/v1
NOTHINK='{"reasoning_effort":"none"}'
SRC=results/baseline10
EVAL="$PY run_eval.py --compressor-provider=custom --compressor-base-url=$URL --extra-body=$NOTHINK"

ensure_64k() {
  if ! ollama list | grep -q '^qwen3.6-64k'; then
    printf 'FROM qwen3.6\nPARAMETER num_ctx 65536\n' > /tmp/Modelfile.qwen64
    ollama create qwen3.6-64k -f /tmp/Modelfile.qwen64
  fi
}

step_baseline() {   # T: 10 full runs, self-judged (mirrors the README's same-model setup)
  [ -f $SRC/summary.json ] || $EVAL --compressor-model=qwen3.6 --runs=10 --label=baseline10
}

step_newfixture() {  # the artifact-supersession fixture, 5 runs
  [ -f results/invtrack5/summary.json ] || \
    $EVAL --compressor-model=qwen3.6 --runs=5 --fixtures=artifact-supersession-invtrack --label=invtrack5
}

step_controls() {   # lower and upper bounds for every probe (all fixtures)
  [ -f results/control-none/summary.json ] || \
    $EVAL --compressor-model=qwen3.6 --runs=3 --context-mode=none --label=control-none
  ensure_64k
  [ -f results/control-full/summary.json ] || \
    $EVAL --compressor-model=qwen3.6-64k --runs=3 --context-mode=full --label=control-full
}

rj() {  # rejudge every saved answer: name rubric facts model
  $PY rejudge.py --source=$SRC --name="$1" --rubric="$2" --facts="$3" \
    --judge-model="$4" --judge-base-url=$URL --extra-body="$NOTHINK"
}

step_rejudge() {
  # Each pair differs in one factor so its effect on κ can be isolated.
  rj qwen-v1-bank  v1 bank qwen3.6      # probe fix only (any_of facts)
  rj qwen-v2-bank  v2 bank qwen3.6      # + v2 rubric
  rj gemma-v1-run  v1 run  gemma3:12b   # other judge family, original setup
  rj gemma-v2-bank v2 bank gemma3:12b   # other family + both fixes
}

step_noise() {
  $PY noise.py pick --source=$SRC
  $PY rejudge.py --source=$SRC --name=judge-x5 --repeats=5 --rubric=v1 --facts=run \
    --uids=$SRC/noise/uids.txt --judge-model=qwen3.6 --judge-base-url=$URL --extra-body="$NOTHINK"
  $PY noise.py answers --source=$SRC --k=5 --model=qwen3.6 --base-url=$URL --extra-body="$NOTHINK"
  $PY noise.py report --source=$SRC
}

step_analysis() {
  $PY audit_probes.py --out=audit/probe_audit.md --json_out=audit/probe_audit.json
  $PY failure_analysis.py --source=$SRC --full=results/control-full \
    --none=results/control-none --alt-judges=qwen-v2-bank,gemma-v2-bank
  $PY failure_analysis.py --source=results/invtrack5 --full=results/control-full \
    --none=results/control-none --out=failure_analysis/invtrack
  if [ -s labels/human.jsonl ]; then $PY calibrate.py --source=$SRC; fi
  if [ -s labels/panel.jsonl ]; then
    $PY calibrate.py --source=$SRC --reference=panel
    $PY failure_analysis.py --source=$SRC --full=results/control-full --none=results/control-none \
      --alt-judges=qwen-v2-bank,gemma-v2-bank --reference=panel --out=failure_analysis/panel
  fi
}

steps=("$@")
[ ${#steps[@]} -eq 0 ] && steps=(baseline newfixture controls noise rejudge analysis)
for s in "${steps[@]}"; do
  echo "=== $s $(date '+%H:%M:%S') ==="
  "step_$s"
done
echo "=== done $(date '+%H:%M:%S') ==="
