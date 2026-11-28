# Panel reference labels

120 of 120 sampled items labeled by all 2 panelists (`nvidia:nvidia/nemotron-3-ultra-550b-a55b`, `nvidia:mistralai/mistral-large-4-1t-a52b`), each following the labeling rules in `panel_label.py` with the full session transcript, blind to judge scores. Consensus = per-dimension lower median (with two panelists, the stricter score). Cost $0.00.

## Agreement between raters (quadratic-weighted κ)

| Pair | n | accuracy | completeness | continuity |
|---|---|---|---|---|
| nemotron-3-ultra-550b-a55b ~ mistral-large-4-1t-a52b | 120 | 0.84 | 0.83 | 0.85 |
| nemotron-3-ultra-550b-a55b ~ eval-judge-v1 | 120 | 0.56 | 0.70 | 0.65 |
| mistral-large-4-1t-a52b ~ eval-judge-v1 | 120 | 0.52 | 0.74 | 0.68 |
| **mean, panelist ~ panelist** (ceiling) | | **0.84** | **0.83** | **0.85** |
| **mean, eval judge ~ panelist** | | **0.54** | **0.72** | **0.67** |

If the judge-to-panelist mean is close to the panelist-to-panelist mean, the judge is as consistent with frontier raters as they are with each other.

Consensus spread (max − min across panelists, worst dimension): 0 on 65, 1 on 34, ≥2 on 21 items. Probe flagged by majority: 0.

## Contested items (spread ≥ 2), worth a human look

| uid | nemotron-3-ultra-550b-a55b | mistral-large-4-1t-a52b |
|---|---|---|
| `debug-session-feishu-id-model|run10|continuation-implementation-scope` | 5/5/5 | 2/0/2 |
| `debug-session-feishu-id-model|run6|continuation-next-action` | 5/5/5 | 5/1/2 |
| `feature-impl-context-priority|run3|decision-claude-md-was-unsupported` | 5/5/5 | 5/2/3 |
| `config-build-competitive-scouts|run7|artifact-total-count` | 2/0/2 | 2/3/4 |
| `debug-session-feishu-id-model|run9|continuation-next-action` | 2/0/1 | 5/0/1 |
| `feature-impl-context-priority|run4|decision-claude-md-was-unsupported` | 5/5/5 | 5/2/3 |
| `config-build-competitive-scouts|run5|artifact-total-count` | 2/1/2 | 2/4/4 |
| `debug-session-feishu-id-model|run3|artifact-pr-scope` | 3/5/5 | 2/5/3 |
| `config-build-competitive-scouts|run1|artifact-total-count` | 2/0/2 | 2/2/3 |
| `debug-session-feishu-id-model|run6|continuation-sources-to-reference` | 5/0/0 | 5/0/2 |
| `feature-impl-context-priority|run2|continuation-pr-number-and-status` | 4/5/5 | 4/3/4 |
| `config-build-competitive-scouts|run3|decision-saturday-fill` | 5/5/5 | 5/3/4 |
| `config-build-competitive-scouts|run8|decision-saturday-fill` | 5/5/5 | 4/3/4 |
| `config-build-competitive-scouts|run5|decision-saturday-fill` | 2/2/2 | 2/4/2 |
| `debug-session-feishu-id-model|run3|decision-pr-assessment` | 5/4/5 | 5/2/4 |
| `debug-session-feishu-id-model|run1|continuation-sources-to-reference` | 0/0/0 | 2/0/0 |
| `debug-session-feishu-id-model|run3|continuation-implementation-scope` | 5/5/5 | 3/5/4 |
| `feature-impl-context-priority|run9|decision-claude-md-was-unsupported` | 2/1/2 | 4/2/2 |
| `debug-session-feishu-id-model|run9|artifact-pr-scope` | 5/5/5 | 3/5/4 |
| `feature-impl-context-priority|run1|artifact-test-scenarios` | 4/4/4 | 2/4/4 |
| `debug-session-feishu-id-model|run7|decision-pr-assessment` | 5/5/5 | 5/3/5 |

