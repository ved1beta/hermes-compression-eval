# Panel reference labels

78 of 120 sampled items labeled by all 3 panelists (`nvidia:nvidia/nemotron-3-ultra-550b-a55b`, `nvidia:mistralai/mistral-large-4-1t-a52b`, `nvidia:minimaxai/minimax-m3.1-flash`), each following the labeling rules in `panel_label.py` with the full session transcript, blind to judge scores. Consensus = per-dimension median (lower median for even counts). Cost $0.00.

## Agreement between raters (quadratic-weighted κ)

| Pair | n | accuracy | completeness | continuity |
|---|---|---|---|---|
| nemotron-3-ultra-550b-a55b ~ mistral-large-4-1t-a52b | 78 | 0.84 | 0.81 | 0.83 |
| nemotron-3-ultra-550b-a55b ~ minimax-m3.1-flash | 78 | 0.74 | 0.86 | 0.79 |
| nemotron-3-ultra-550b-a55b ~ eval-judge-v1 | 78 | 0.51 | 0.69 | 0.61 |
| mistral-large-4-1t-a52b ~ minimax-m3.1-flash | 78 | 0.78 | 0.92 | 0.85 |
| mistral-large-4-1t-a52b ~ eval-judge-v1 | 78 | 0.49 | 0.75 | 0.63 |
| minimax-m3.1-flash ~ eval-judge-v1 | 78 | 0.57 | 0.69 | 0.61 |
| **mean, panelist ~ panelist** (ceiling) | | **0.79** | **0.86** | **0.83** |
| **mean, eval judge ~ panelist** | | **0.52** | **0.71** | **0.62** |

If the judge-to-panelist mean is close to the panelist-to-panelist mean, the judge is as consistent with frontier raters as they are with each other.

Consensus spread (max − min across panelists, worst dimension): 0 on 29, 1 on 27, ≥2 on 22 items. Probe flagged by majority: 0.

## Contested items (spread ≥ 2), worth a human look

| uid | nemotron-3-ultra-550b-a55b | mistral-large-4-1t-a52b | minimax-m3.1-flash |
|---|---|---|---|
| `debug-session-feishu-id-model|run10|continuation-implementation-scope` | 5/5/5 | 2/0/2 | 3/4/4 |
| `config-build-competitive-scouts|run7|artifact-total-count` | 2/0/2 | 2/3/4 | 2/4/3 |
| `debug-session-feishu-id-model|run6|continuation-next-action` | 5/5/5 | 5/1/2 | 4/3/3 |
| `config-build-competitive-scouts|run1|artifact-total-count` | 2/0/2 | 2/2/3 | 2/3/3 |
| `config-build-competitive-scouts|run5|decision-saturday-fill` | 2/2/2 | 2/4/2 | 3/5/3 |
| `debug-session-feishu-id-model|run8|continuation-next-action` | 5/1/5 | 5/2/4 | 2/2/2 |
| `config-build-competitive-scouts|run5|artifact-total-count` | 2/1/2 | 2/4/4 | 3/4/4 |
| `config-build-competitive-scouts|run3|continuation-execution-time` | 5/5/5 | 5/5/5 | 2/4/3 |
| `debug-session-feishu-id-model|run3|artifact-pr-scope` | 3/5/5 | 2/5/3 | 3/5/4 |
| `debug-session-feishu-id-model|run6|continuation-sources-to-reference` | 5/0/0 | 5/0/2 | 5/0/2 |
| `config-build-competitive-scouts|run8|artifact-total-count` | 5/5/5 | 4/5/5 | 3/5/4 |
| `debug-session-feishu-id-model|run4|continuation-implementation-scope` | 3/5/3 | 4/5/4 | 2/5/3 |
| `config-build-competitive-scouts|run3|decision-saturday-fill` | 5/5/5 | 5/3/4 | 5/4/5 |
| `config-build-competitive-scouts|run8|decision-saturday-fill` | 5/5/5 | 4/3/4 | 4/5/5 |
| `debug-session-feishu-id-model|run3|decision-pr-assessment` | 5/4/5 | 5/2/4 | 5/2/3 |
| `config-build-competitive-scouts|run9|artifact-all-jobs` | 5/5/5 | 4/5/5 | 3/5/4 |
| `debug-session-feishu-id-model|run1|continuation-sources-to-reference` | 0/0/0 | 2/0/0 | 1/0/2 |
| `debug-session-feishu-id-model|run2|continuation-sources-to-reference` | 1/1/1 | 2/1/2 | 2/2/3 |
| `debug-session-feishu-id-model|run3|continuation-implementation-scope` | 5/5/5 | 3/5/4 | 3/5/3 |
| `debug-session-feishu-id-model|run5|artifact-pr-scope` | 5/5/5 | 4/5/5 | 3/5/4 |
| `feature-impl-context-priority|run9|decision-claude-md-was-unsupported` | 2/1/2 | 4/2/2 | 2/2/2 |
| `debug-session-feishu-id-model|run7|decision-pr-assessment` | 5/5/5 | 5/3/5 | 5/4/4 |

