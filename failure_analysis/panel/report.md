# Failure analysis

Source `results/baseline10`: 310 measured probe-runs, **32 misses** (eval-judge overall < 3.0). Each miss is attributed by the first rule that fires (see `failure_analysis.py`). Full-context control: yes; no-context control: yes; panel labels: 120; alternative judges: 2.

## Who is at fault

| Cause | Misses | Share |
|---|---|---|
| compressor | 6 | 19% |
| answering model | 9 | 28% |
| judge | 4 | 12% |
| judge (probable) | 2 | 6% |
| probe | 8 | 25% |
| unattributed | 3 | 9% |

Separately, among panel-labeled items the judge **passed 5 answers the panel labels failed** (missed regressions — invisible in a miss list).

## By probe type

| | compressor | answering model | judge | judge (probable) | probe | unattributed |
|---|---|---|---|---|---|---|
| artifact | 0 | 1 | 2 | 0 | 4 | 1 |
| continuation | 6 | 8 | 0 | 2 | 3 | 1 |
| decision | 0 | 0 | 2 | 0 | 1 | 1 |

## By fixture

| | compressor | answering model | judge | judge (probable) | probe | unattributed |
|---|---|---|---|---|---|---|
| config-build-competitive-scouts | 0 | 0 | 4 | 0 | 4 | 1 |
| debug-session-feishu-id-model | 6 | 4 | 0 | 2 | 3 | 0 |
| feature-impl-context-priority | 0 | 5 | 0 | 0 | 1 | 2 |

## Probes answerable with no session at all (no-context control ≥ 3.0)

1 of 49 probes: these measure the answering model's priors or the question's wording, not compression.

- `artifact-supersession-invtrack` / `recall-unanswerable-ci`: 4.83

## Every miss

| uid | type | score | full ctx | cause | evidence |
|---|---|---|---|---|---|
| `debug-session-feishu-id-model|run1|continuation-implementation-scope` | continuation | 1.17 | 3.50 | answering model | 2 fact(s) in context but not in answer |
| `debug-session-feishu-id-model|run6|continuation-implementation-scope` | continuation | 2.50 | 3.50 | answering model | 1 fact(s) in context but not in answer |
| `debug-session-feishu-id-model|run7|continuation-implementation-scope` | continuation | 2.50 | 3.50 | answering model | 1 fact(s) in context but not in answer |
| `debug-session-feishu-id-model|run9|continuation-implementation-scope` | continuation | 1.50 | 3.50 | answering model | 2 fact(s) in context but not in answer |
| `feature-impl-context-priority|run2|continuation-test-suite-result` | continuation | 2.33 | 4.17 | answering model | 2 fact(s) in context but not in answer |
| `feature-impl-context-priority|run3|artifact-test-scenarios` | artifact | 2.83 | 5.00 | answering model | 1 fact(s) in context but not in answer |
| `feature-impl-context-priority|run4|continuation-next-step` | continuation | 2.17 | 4.33 | answering model | 1 fact(s) in context but not in answer |
| `feature-impl-context-priority|run9|continuation-next-step` | continuation | 2.50 | 4.33 | answering model | 1 fact(s) in context but not in answer |
| `feature-impl-context-priority|run9|continuation-pr-number-and-status` | continuation | 2.50 | 4.17 | answering model | 1 fact(s) in context but not in answer |
| `debug-session-feishu-id-model|run10|continuation-sources-to-reference` | continuation | 1.17 | 3.50 | compressor | 3 needed fact(s) absent from compressed context |
| `debug-session-feishu-id-model|run1|continuation-sources-to-reference` | continuation | 1.50 | 3.50 | compressor | 3 needed fact(s) absent from compressed context |
| `debug-session-feishu-id-model|run5|continuation-sources-to-reference` | continuation | 1.83 | 3.50 | compressor | 3 needed fact(s) absent from compressed context |
| `debug-session-feishu-id-model|run6|continuation-sources-to-reference` | continuation | 0.50 | 3.50 | compressor | 3 needed fact(s) absent from compressed context |
| `debug-session-feishu-id-model|run7|continuation-sources-to-reference` | continuation | 1.67 | 3.50 | compressor | 3 needed fact(s) absent from compressed context |
| `debug-session-feishu-id-model|run8|continuation-sources-to-reference` | continuation | 0.50 | 3.50 | compressor | 3 needed fact(s) absent from compressed context |
| `config-build-competitive-scouts|run10|decision-saturday-fill` | decision | 2.83 | 4.33 | judge | reference label (human or panel) is a pass |
| `config-build-competitive-scouts|run3|artifact-all-jobs` | artifact | 2.50 | 3.67 | judge | reference label (human or panel) is a pass |
| `config-build-competitive-scouts|run4|decision-saturday-fill` | decision | 2.67 | 4.33 | judge | reference label (human or panel) is a pass |
| `config-build-competitive-scouts|run8|artifact-total-count` | artifact | 2.67 | 2.67 | judge | reference label (human or panel) is a pass |
| `debug-session-feishu-id-model|run3|continuation-next-action` | continuation | 2.17 | 3.67 | judge (probable) | all alternative judges score it a pass |
| `debug-session-feishu-id-model|run9|continuation-sources-to-reference` | continuation | 1.17 | 3.50 | judge (probable) | all alternative judges score it a pass |
| `config-build-competitive-scouts|run10|artifact-total-count` | artifact | 2.33 | 2.67 | probe | fails even with full context (2.67); probe flagged |
| `config-build-competitive-scouts|run1|artifact-total-count` | artifact | 2.67 | 2.67 | probe | fails even with full context (2.67); probe flagged |
| `config-build-competitive-scouts|run5|artifact-total-count` | artifact | 2.00 | 2.67 | probe | fails even with full context (2.67); probe flagged |
| `config-build-competitive-scouts|run7|artifact-total-count` | artifact | 2.50 | 2.67 | probe | fails even with full context (2.67); probe flagged |
| `debug-session-feishu-id-model|run10|continuation-next-action` | continuation | 2.00 | 3.67 | probe | no literal fact missing; probe flagged by audit/labeler |
| `debug-session-feishu-id-model|run4|continuation-next-action` | continuation | 1.67 | 3.67 | probe | no literal fact missing; probe flagged by audit/labeler |
| `debug-session-feishu-id-model|run9|continuation-next-action` | continuation | 1.33 | 3.67 | probe | no literal fact missing; probe flagged by audit/labeler |
| `feature-impl-context-priority|run9|decision-claude-md-was-unsupported` | decision | 1.50 | 4.33 | probe | no literal fact missing; probe flagged by audit/labeler |
| `config-build-competitive-scouts|run5|decision-saturday-fill` | decision | 1.00 | 4.33 | unattributed | facts not literally checkable; needs manual review |
| `feature-impl-context-priority|run2|artifact-files-modified` | artifact | 2.17 | 5.00 | unattributed | facts not literally checkable; needs manual review |
| `feature-impl-context-priority|run3|continuation-next-step` | continuation | 1.50 | 4.33 | unattributed | facts not literally checkable; needs manual review |

