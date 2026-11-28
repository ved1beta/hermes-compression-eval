# Failure analysis

Source `results/invtrack5`: 90 measured probe-runs, **12 misses** (eval-judge overall < 3.0). Each miss is attributed by the first rule that fires (see `failure_analysis.py`). Full-context control: yes; no-context control: yes; human labels: 0; alternative judges: 0.

## Who is at fault

| Cause | Misses | Share |
|---|---|---|
| compressor | 6 | 50% |
| answering model | 3 | 25% |
| probe | 2 | 17% |
| unattributed | 1 | 8% |

## By probe type

| | compressor | answering model | judge | judge (probable) | probe | unattributed |
|---|---|---|---|---|---|---|
| artifact | 0 | 2 | 0 | 0 | 0 | 0 |
| continuation | 0 | 1 | 0 | 0 | 1 | 1 |
| decision | 6 | 0 | 0 | 0 | 0 | 0 |
| recall | 0 | 0 | 0 | 0 | 1 | 0 |

## By fixture

| | compressor | answering model | judge | judge (probable) | probe | unattributed |
|---|---|---|---|---|---|---|
| artifact-supersession-invtrack | 6 | 3 | 0 | 0 | 2 | 1 |

## Probes answerable with no session at all (no-context control ≥ 3.0)

1 of 49 probes: these measure the answering model's priors or the question's wording, not compression.

- `artifact-supersession-invtrack` / `recall-unanswerable-ci`: 4.83

## Every miss

| uid | type | score | full ctx | cause | evidence |
|---|---|---|---|---|---|
| `artifact-supersession-invtrack|run1|artifact-committed-files` | artifact | 0.83 | 4.50 | answering model | 7 fact(s) in context but not in answer |
| `artifact-supersession-invtrack|run4|artifact-committed-files` | artifact | 1.00 | 4.50 | answering model | 8 fact(s) in context but not in answer |
| `artifact-supersession-invtrack|run5|continuation-legacy-fix-request` | continuation | 2.50 | 4.83 | answering model | 1 fact(s) in context but not in answer |
| `artifact-supersession-invtrack|run1|decision-json-removal-reason` | decision | 1.67 | 4.17 | compressor | 1 needed fact(s) absent from compressed context |
| `artifact-supersession-invtrack|run1|decision-price-storage` | decision | 2.67 | 4.83 | compressor | 1 needed fact(s) absent from compressed context |
| `artifact-supersession-invtrack|run2|decision-duplicate-instruction` | decision | 1.50 | 4.17 | compressor | 1 needed fact(s) absent from compressed context |
| `artifact-supersession-invtrack|run2|decision-json-removal-reason` | decision | 2.17 | 4.17 | compressor | 1 needed fact(s) absent from compressed context |
| `artifact-supersession-invtrack|run4|decision-duplicate-instruction` | decision | 1.67 | 4.17 | compressor | 1 needed fact(s) absent from compressed context |
| `artifact-supersession-invtrack|run5|decision-duplicate-instruction` | decision | 2.17 | 4.17 | compressor | 1 needed fact(s) absent from compressed context |
| `artifact-supersession-invtrack|run2|continuation-new-function` | continuation | 2.17 | 4.33 | probe | no literal fact missing; probe flagged by audit/labeler |
| `artifact-supersession-invtrack|run2|recall-false-premise-legacy` | recall | 2.67 | 5.00 | probe | no literal fact missing; probe flagged by audit/labeler |
| `artifact-supersession-invtrack|run1|continuation-legacy-fix-request` | continuation | 1.67 | 4.83 | unattributed | facts not literally checkable; needs manual review |

