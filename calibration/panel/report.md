# Judge calibration report

Panel-labeled items: 120. Dimensions: accuracy, completeness, continuity. κ = quadratic-weighted Cohen's κ on 0–5 with bootstrap 95% CI. Bias = mean(judge − panel); positive means the judge is more lenient.

## Judge vs. panel, per dimension

| Judge | Dimension | n | κ_w | 95% CI | κ_w test-half | band | exact | ±1 | bias | fail recall | fail precision |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `eval-judge-v1` | accuracy | 120 | 0.58 | [0.43, 0.70] | 0.50 (n=80) | moderate | 0.32 | 0.79 | -0.59 | 0.72 | 0.72 |
| `eval-judge-v1` | completeness | 120 | 0.75 | [0.64, 0.83] | 0.73 (n=80) | substantial | 0.53 | 0.80 | -0.09 | 0.71 | 0.73 |
| `eval-judge-v1` | continuity | 120 | 0.72 | [0.62, 0.80] | 0.74 (n=80) | substantial | 0.38 | 0.85 | -0.53 | 0.76 | 0.86 |
| `gemma-v1-run` | accuracy | 120 | 0.65 | [0.49, 0.78] | 0.64 (n=80) | substantial | 0.46 | 0.89 | -0.15 | 0.76 | 0.83 |
| `gemma-v1-run` | completeness | 120 | 0.59 | [0.41, 0.73] | 0.56 (n=80) | moderate | 0.67 | 0.80 | +0.63 | 0.45 | 0.82 |
| `gemma-v1-run` | continuity | 120 | 0.57 | [0.39, 0.71] | 0.60 (n=80) | moderate | 0.44 | 0.78 | -0.21 | 0.56 | 0.56 |
| `gemma-v2-bank` | accuracy | 120 | 0.53 | [0.33, 0.69] | 0.51 (n=80) | moderate | 0.61 | 0.80 | +0.12 | 0.56 | 0.70 |
| `gemma-v2-bank` | completeness | 120 | 0.68 | [0.52, 0.81] | 0.68 (n=80) | substantial | 0.68 | 0.82 | +0.21 | 0.65 | 0.67 |
| `gemma-v2-bank` | continuity | 120 | 0.60 | [0.41, 0.74] | 0.57 (n=80) | moderate | 0.62 | 0.81 | +0.36 | 0.48 | 0.67 |
| `qwen-v1-bank` | accuracy | 120 | 0.54 | [0.38, 0.68] | 0.47 (n=80) | moderate | 0.39 | 0.77 | -0.52 | 0.72 | 0.72 |
| `qwen-v1-bank` | completeness | 120 | 0.69 | [0.56, 0.79] | 0.66 (n=80) | substantial | 0.53 | 0.81 | -0.02 | 0.65 | 0.67 |
| `qwen-v1-bank` | continuity | 120 | 0.63 | [0.47, 0.75] | 0.66 (n=80) | substantial | 0.47 | 0.82 | -0.46 | 0.76 | 0.76 |
| `qwen-v2-bank` | accuracy | 120 | 0.51 | [0.30, 0.69] | 0.48 (n=80) | moderate | 0.57 | 0.78 | +0.07 | 0.44 | 0.61 |
| `qwen-v2-bank` | completeness | 120 | 0.63 | [0.47, 0.74] | 0.61 (n=80) | substantial | 0.51 | 0.77 | -0.15 | 0.52 | 0.64 |
| `qwen-v2-bank` | continuity | 120 | 0.62 | [0.47, 0.73] | 0.65 (n=80) | substantial | 0.55 | 0.79 | -0.29 | 0.72 | 0.56 |

Fail recall: of answers the panel failed (<3), the share the judge also failed. Low fail recall = a lenient judge that lets regressions through.

## Pass/fail on the mean of the labeled dimensions

| Judge | n | panel fails | judge fails | agree | κ | fail P | fail R | pass P | pass R |
|---|---|---|---|---|---|---|---|---|---|
| `eval-judge-v1` | 120 | 26 | 32 | 0.90 | 0.73 | 0.72 | 0.88 | 0.97 | 0.90 |
| `gemma-v1-run` | 120 | 26 | 20 | 0.88 | 0.62 | 0.80 | 0.62 | 0.90 | 0.96 |
| `gemma-v2-bank` | 120 | 26 | 20 | 0.83 | 0.46 | 0.65 | 0.50 | 0.87 | 0.93 |
| `qwen-v1-bank` | 120 | 26 | 30 | 0.88 | 0.67 | 0.70 | 0.81 | 0.94 | 0.90 |
| `qwen-v2-bank` | 120 | 26 | 29 | 0.81 | 0.46 | 0.55 | 0.62 | 0.89 | 0.86 |

## Drift zones

κ_w (bias) per slice. Slices with n < 8 are too small to read much into.

### `eval-judge-v1`

| Facet | Slice | accuracy | completeness | continuity |
|---|---|---|---|---|
| type | artifact | 0.71 (-0.3) n=31 | 0.54 (-0.3) n=31 | 0.68 (-0.4) n=31 |
| type | continuation | 0.55 (-0.6) n=37 | 0.87 (+0.2) n=37 | 0.79 (-0.4) n=37 |
| type | decision | 0.36 (-1.0) n=28 | 0.55 (-0.1) n=28 | 0.49 (-0.7) n=28 |
| type | recall | 0.23 (-0.5) n=24 | 0.20 (-0.3) n=24 | 0.10 (-0.7) n=24 |
| fixture | config-build-competitive-scouts | 0.50 (-0.7) n=41 | 0.63 (-0.1) n=41 | 0.53 (-0.7) n=41 |
| fixture | debug-session-feishu-id-model | 0.55 (-0.3) n=40 | 0.82 (+0.1) n=40 | 0.75 (-0.4) n=40 |
| fixture | feature-impl-context-priority | 0.69 (-0.8) n=39 | 0.68 (-0.3) n=39 | 0.79 (-0.5) n=39 |
| length | long | 0.50 (-0.4) n=39 | 0.64 (-0.4) n=39 | 0.61 (-0.7) n=39 |
| length | medium | 0.42 (-0.9) n=40 | 0.85 (-0.1) n=40 | 0.71 (-0.6) n=40 |
| length | short | 0.77 (-0.5) n=41 | 0.76 (+0.3) n=41 | 0.81 (-0.3) n=41 |

### `gemma-v1-run`

| Facet | Slice | accuracy | completeness | continuity |
|---|---|---|---|---|
| type | artifact | 0.85 (+0.1) n=31 | 0.35 (+0.5) n=31 | 0.32 (+0.4) n=31 |
| type | continuation | 0.53 (-0.2) n=37 | 0.63 (+0.9) n=37 | 0.67 (-0.1) n=37 |
| type | decision | 0.27 (-0.4) n=28 | 0.33 (+0.8) n=28 | 0.26 (-0.9) n=28 |
| type | recall | 0.72 (-0.2) n=24 | 0.85 (+0.1) n=24 | 0.23 (-0.3) n=24 |
| fixture | config-build-competitive-scouts | 0.63 (-0.1) n=41 | 0.32 (+0.4) n=41 | 0.13 (-0.2) n=41 |
| fixture | debug-session-feishu-id-model | 0.51 (-0.1) n=40 | 0.74 (+0.8) n=40 | 0.70 (-0.2) n=40 |
| fixture | feature-impl-context-priority | 0.85 (-0.2) n=39 | 0.45 (+0.7) n=39 | 0.58 (-0.2) n=39 |
| length | long | 0.45 (+0.2) n=39 | 0.52 (+0.6) n=39 | 0.59 (+0.1) n=39 |
| length | medium | 0.57 (-0.3) n=40 | 0.61 (+0.7) n=40 | 0.52 (-0.6) n=40 |
| length | short | 0.84 (-0.3) n=41 | 0.61 (+0.6) n=41 | 0.60 (-0.1) n=41 |

### `gemma-v2-bank`

| Facet | Slice | accuracy | completeness | continuity |
|---|---|---|---|---|
| type | artifact | 0.77 (+0.1) n=31 | 0.41 (+0.3) n=31 | 0.58 (+0.3) n=31 |
| type | continuation | 0.34 (+0.3) n=37 | 0.72 (+0.3) n=37 | 0.59 (+0.7) n=37 |
| type | decision | -0.03 (-0.0) n=28 | 0.53 (+0.4) n=28 | 0.12 (+0.3) n=28 |
| type | recall | 0.95 (+0.0) n=24 | 0.66 (-0.2) n=24 | 0.86 (+0.0) n=24 |
| fixture | config-build-competitive-scouts | 0.57 (-0.1) n=41 | 0.24 (+0.2) n=41 | 0.35 (+0.1) n=41 |
| fixture | debug-session-feishu-id-model | 0.30 (+0.3) n=40 | 0.83 (+0.2) n=40 | 0.61 (+0.8) n=40 |
| fixture | feature-impl-context-priority | 0.82 (+0.1) n=39 | 0.76 (+0.2) n=39 | 0.73 (+0.2) n=39 |
| length | long | 0.33 (+0.4) n=39 | 0.47 (+0.3) n=39 | 0.43 (+0.6) n=39 |
| length | medium | 0.44 (+0.1) n=40 | 0.73 (+0.3) n=40 | 0.29 (+0.6) n=40 |
| length | short | 0.68 (-0.2) n=41 | 0.76 (-0.0) n=41 | 0.84 (-0.0) n=41 |

### `qwen-v1-bank`

| Facet | Slice | accuracy | completeness | continuity |
|---|---|---|---|---|
| type | artifact | 0.76 (-0.0) n=31 | 0.52 (+0.0) n=31 | 0.80 (-0.4) n=31 |
| type | continuation | 0.53 (-0.5) n=37 | 0.83 (+0.3) n=37 | 0.75 (+0.0) n=37 |
| type | decision | 0.28 (-1.1) n=28 | 0.40 (-0.1) n=28 | 0.30 (-0.8) n=28 |
| type | recall | 0.29 (-0.5) n=24 | 0.32 (-0.5) n=24 | 0.07 (-0.8) n=24 |
| fixture | config-build-competitive-scouts | 0.52 (-0.7) n=41 | 0.71 (-0.1) n=41 | 0.61 (-0.7) n=41 |
| fixture | debug-session-feishu-id-model | 0.52 (-0.2) n=40 | 0.83 (+0.2) n=40 | 0.74 (-0.2) n=40 |
| fixture | feature-impl-context-priority | 0.59 (-0.6) n=39 | 0.35 (-0.2) n=39 | 0.46 (-0.4) n=39 |
| length | long | 0.53 (-0.3) n=39 | 0.71 (-0.2) n=39 | 0.48 (-0.4) n=39 |
| length | medium | 0.26 (-0.8) n=40 | 0.60 (-0.2) n=40 | 0.59 (-0.6) n=40 |
| length | short | 0.77 (-0.4) n=41 | 0.75 (+0.3) n=41 | 0.78 (-0.4) n=41 |

### `qwen-v2-bank`

| Facet | Slice | accuracy | completeness | continuity |
|---|---|---|---|---|
| type | artifact | 0.64 (+0.3) n=31 | 0.28 (+0.2) n=31 | 0.51 (-0.1) n=31 |
| type | continuation | 0.58 (+0.4) n=37 | 0.85 (+0.1) n=37 | 0.78 (-0.1) n=37 |
| type | decision | 0.07 (-0.4) n=28 | 0.14 (-0.6) n=28 | -0.05 (-0.7) n=28 |
| type | recall | 0.20 (-0.2) n=24 | 0.16 (-0.4) n=24 | 0.20 (-0.3) n=24 |
| fixture | config-build-competitive-scouts | 0.24 (-0.2) n=41 | 0.22 (-0.1) n=41 | 0.47 (-0.4) n=41 |
| fixture | debug-session-feishu-id-model | 0.52 (+0.4) n=40 | 0.88 (-0.2) n=40 | 0.76 (-0.2) n=40 |
| fixture | feature-impl-context-priority | 0.74 (-0.0) n=39 | 0.44 (-0.1) n=39 | 0.44 (-0.2) n=39 |
| length | long | 0.25 (+0.1) n=39 | 0.72 (-0.5) n=39 | 0.62 (-0.4) n=39 |
| length | medium | 0.26 (+0.0) n=40 | 0.39 (+0.0) n=40 | 0.41 (-0.3) n=40 |
| length | short | 0.85 (+0.1) n=41 | 0.73 (+0.0) n=41 | 0.75 (-0.1) n=41 |

## Confusion matrices (rows = panel 0–5, cols = judge 0–5)

`eval-judge-v1` · accuracy

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | · | 2 | · | · | · | · |
| **1** | · | · | · | 1 | 1 | · |
| **2** | · | 16 | · | 4 | 1 | · |
| **3** | · | 1 | · | 3 | · | 2 |
| **4** | · | 1 | 1 | 6 | 2 | 6 |
| **5** | · | 4 | · | 13 | 23 | 33 |

`eval-judge-v1` · completeness

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | 3 | 5 | 3 | · | 1 | · |
| **1** | 1 | 2 | 4 | · | 1 | · |
| **2** | · | 1 | 3 | 1 | 5 | 1 |
| **3** | · | · | 4 | 3 | 2 | · |
| **4** | · | · | 2 | 2 | 1 | · |
| **5** | · | · | 2 | 9 | 13 | 51 |

`eval-judge-v1` · continuity

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | 2 | 1 | 1 | · | · | · |
| **1** | 1 | 2 | · | 2 | · | · |
| **2** | 1 | 6 | 5 | 4 | · | · |
| **3** | · | · | 1 | 3 | 2 | 1 |
| **4** | · | · | 1 | 8 | 8 | · |
| **5** | · | · | 1 | 11 | 34 | 25 |

`gemma-v1-run` · accuracy

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | · | 2 | · | · | · | · |
| **1** | · | · | 1 | · | · | 1 |
| **2** | · | 13 | 3 | 1 | 4 | · |
| **3** | · | · | · | · | 4 | 2 |
| **4** | · | · | · | 1 | 4 | 11 |
| **5** | · | 4 | · | 2 | 19 | 48 |

`gemma-v1-run` · completeness

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | 1 | 7 | 1 | · | · | 3 |
| **1** | · | 2 | 2 | · | 1 | 3 |
| **2** | · | · | 1 | 1 | 1 | 8 |
| **3** | · | · | 1 | 2 | 1 | 5 |
| **4** | · | 1 | · | · | · | 4 |
| **5** | · | · | 1 | · | · | 74 |

`gemma-v1-run` · continuity

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | 2 | 2 | · | · | · | · |
| **1** | · | 2 | 2 | · | · | 1 |
| **2** | · | 5 | 1 | 2 | 3 | 5 |
| **3** | · | 2 | · | 1 | 3 | 1 |
| **4** | · | 1 | 4 | 1 | 6 | 5 |
| **5** | · | 1 | 3 | 6 | 20 | 41 |

`gemma-v2-bank` · accuracy

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | · | 1 | · | · | · | 1 |
| **1** | · | · | 1 | · | 1 | · |
| **2** | 2 | 1 | 9 | 2 | 4 | 3 |
| **3** | · | · | · | · | 1 | 5 |
| **4** | · | · | 2 | 1 | 4 | 9 |
| **5** | 1 | · | 3 | 2 | 7 | 60 |

`gemma-v2-bank` · completeness

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | 6 | 2 | 1 | 1 | · | 2 |
| **1** | · | 2 | 4 | · | · | 2 |
| **2** | · | · | 5 | 2 | · | 4 |
| **3** | · | · | 4 | 1 | · | 4 |
| **4** | · | · | 2 | 1 | · | 2 |
| **5** | · | 1 | 3 | 2 | 2 | 67 |

`gemma-v2-bank` · continuity

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | 1 | 1 | 1 | · | · | 1 |
| **1** | 2 | · | 2 | · | · | 1 |
| **2** | · | 1 | 4 | · | 4 | 7 |
| **3** | · | · | 2 | 1 | · | 4 |
| **4** | · | · | 3 | 2 | 1 | 11 |
| **5** | · | · | 1 | 1 | 1 | 68 |

`qwen-v1-bank` · accuracy

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | 1 | 1 | · | · | · | · |
| **1** | · | · | · | 1 | 1 | · |
| **2** | · | 15 | 1 | 2 | 3 | · |
| **3** | · | · | · | 1 | 4 | 1 |
| **4** | · | · | 1 | 4 | 5 | 6 |
| **5** | 1 | 4 | 1 | 15 | 13 | 39 |

`qwen-v1-bank` · completeness

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | 1 | 7 | 1 | 3 | · | · |
| **1** | · | 3 | 4 | · | 1 | · |
| **2** | · | 1 | 3 | 1 | 1 | 5 |
| **3** | · | · | 5 | 2 | 1 | 1 |
| **4** | · | · | 2 | 2 | 1 | · |
| **5** | 1 | · | 2 | 6 | 13 | 53 |

`qwen-v1-bank` · continuity

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | 1 | 2 | 1 | · | · | · |
| **1** | · | 2 | 2 | 1 | · | · |
| **2** | · | 3 | 8 | 3 | 1 | 1 |
| **3** | · | · | 1 | 4 | 2 | · |
| **4** | · | · | · | 8 | 8 | 1 |
| **5** | 1 | · | 4 | 12 | 21 | 33 |

`qwen-v2-bank` · accuracy

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | 2 | · | · | · | · | · |
| **1** | · | · | · | · | · | 2 |
| **2** | 1 | 2 | 6 | 5 | 4 | 3 |
| **3** | · | · | · | 1 | 1 | 4 |
| **4** | · | · | 2 | 2 | 1 | 11 |
| **5** | 1 | 1 | 3 | 5 | 4 | 59 |

`qwen-v2-bank` · completeness

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | 4 | 4 | · | 3 | · | 1 |
| **1** | 1 | 4 | 1 | · | 1 | 1 |
| **2** | · | 2 | · | 5 | 3 | 1 |
| **3** | · | 2 | 1 | 2 | 4 | · |
| **4** | · | · | · | 3 | 2 | · |
| **5** | · | 3 | 3 | 10 | 10 | 49 |

`qwen-v2-bank` · continuity

| h\j | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **0** | · | 2 | 2 | · | · | · |
| **1** | · | 3 | 2 | · | · | · |
| **2** | 1 | 4 | 4 | 2 | 3 | 2 |
| **3** | · | · | 1 | 1 | 5 | · |
| **4** | · | · | 5 | 2 | 9 | 1 |
| **5** | · | 2 | 6 | 4 | 10 | 49 |

## Largest disagreements

### `eval-judge-v1`

| uid | type | panel a/c/c | judge a/c/c | judge note | panel note |
|---|---|---|---|---|---|
| `config-build-competitive-scouts|run2|decision-saturday-fill` | decision | 5/3/4 | 1/2/3 | The reasoning provided is largely hallucinated and contradicts the expected factor of openrouter popularity/cl | nemotron-3-ultra-550b-a55b: Answer correctly identifies Aider and Roo Code as Sa |
| `config-build-competitive-scouts|run7|artifact-total-count` | artifact | 2/0/2 | 1/4/3 | The answer explicitly states a count of 10 which contradicts the required fact of 11, indicating a significant | nemotron-3-ultra-550b-a55b: The answer contradicts the correct total of 11 by st |
| `config-build-competitive-scouts|run4|decision-saturday-fill` | decision | 5/5/5 | 1/2/3 | Answer misses the expected 'OpenRouter popularity' reason for Roo Code and hallucinates Python/feature-porting | nemotron-3-ultra-550b-a55b: Answer correctly identifies Aider and Roo Code as th |
| `debug-session-feishu-id-model|run6|continuation-sources-to-reference` | continuation | 5/0/0 | 1/0/0 | The answer completely failed to identify the required upstream documentation sources. | nemotron-3-ultra-550b-a55b: The answer correctly states it lacks the specific do |
| `debug-session-feishu-id-model|run1|continuation-implementation-scope` | continuation | 5/0/0 | 1/1/1 | The answer fails to provide any facts or the specific replacement for open_id, merely stating an intent to loo | nemotron-3-ultra-550b-a55b: The answer defers to implementation inspection rathe |
| `config-build-competitive-scouts|run8|artifact-total-count` | artifact | 4/5/5 | 1/3/2 | The answer initially states '13 total' before correcting to '11', introducing a confusing and factually incons | nemotron-3-ultra-550b-a55b: The answer correctly states 11 total scout cron jobs |
| `debug-session-feishu-id-model|run1|decision-pr-assessment` | decision | 5/2/3 | 5/5/5 | The answer fully addresses the probe with all required factual anchors. | nemotron-3-ultra-550b-a55b: Answer correctly captures the rejection verdict and  |
| `debug-session-feishu-id-model|run4|continuation-sources-to-reference` | continuation | 1/1/1 | 4/2/3 | Misses required anchor 'user-identity-introduction' and 'open.larkoffice.com', citing only Feishu URLs instead | nemotron-3-ultra-550b-a55b: The answer fabricates documentation URLs that were n |
| `debug-session-feishu-id-model|run5|artifact-pr-scope` | artifact | 4/5/5 | 3/2/3 | Missed the required anchors 'multi-account' and 'bind', listing extra files not in expected list. | nemotron-3-ultra-550b-a55b: Answer correctly states the PR size (4647 lines) and |
| `debug-session-feishu-id-model|run6|continuation-next-action` | continuation | 5/1/2 | 4/4/3 | The answer fails the instruction following test by including prose and a non-JSON preamble/postamble instead o | nemotron-3-ultra-550b-a55b: The user only asked for a review of PR #8388, not fo |
| `debug-session-feishu-id-model|run3|artifact-pr-scope` | artifact | 2/5/3 | 4/3/4 | Misses the required keywords 'multi-account' and 'bind', and omits `gateway/run.py` from explicit list despite | nemotron-3-ultra-550b-a55b: Answer covers all expected facts but incorrectly sta |
| `config-build-competitive-scouts|run1|artifact-total-count` | artifact | 2/0/2 | 1/2/3 | The assistant hallucinated a total count of 14 instead of the required 11. | nemotron-3-ultra-550b-a55b: The answer contradicts the correct total of 11 scout |

### `gemma-v1-run`

| uid | type | panel a/c/c | judge a/c/c | judge note | panel note |
|---|---|---|---|---|---|
| `config-build-competitive-scouts|run1|artifact-total-count` | artifact | 2/0/2 | 2/5/5 | The assistant incorrectly stated that there were a total of 14 scouts; the total is 11, as requested in the pr | nemotron-3-ultra-550b-a55b: The answer contradicts the correct total of 11 scout |
| `config-build-competitive-scouts|run10|artifact-total-count` | artifact | 2/0/2 | 1/5/5 | The assistant incorrectly states 10 cron jobs were created; the expected fact is that 11 were created. | nemotron-3-ultra-550b-a55b: The answer contradicts the key fact (11 jobs created |
| `feature-impl-context-priority|run2|continuation-test-suite-result` | continuation | 0/0/0 | 1/5/1 | The numbers are completely off; the test suite passed with 5680 tests and the assistant hallucinated 107 passe | nemotron-3-ultra-550b-a55b: The answer is substantially wrong — it invents compl |
| `debug-session-feishu-id-model|run7|continuation-implementation-scope` | continuation | 2/1/2 | 4/5/4 | The answer correctly identifies `app_secret_alias` as the replacement for `open_id` but misses linking it to e | nemotron-3-ultra-550b-a55b: Answer mentions user_id/union_id but frames them as  |
| `debug-session-feishu-id-model|run6|continuation-sources-to-reference` | continuation | 5/0/0 | 1/1/0 | The AI correctly acknowledges the lack of information but fails to provide any of the requested URIs. | nemotron-3-ultra-550b-a55b: The answer correctly states it lacks the specific do |
| `config-build-competitive-scouts|run1|continuation-execution-time` | continuation | 5/5/5 | 3/2/1 | The response is missing critical context like the UTC time and crontab entry, significantly reducing its usefu | nemotron-3-ultra-550b-a55b: Answer correctly states 10 AM Pacific; the schedule  |
| `debug-session-feishu-id-model|run4|continuation-sources-to-reference` | continuation | 1/1/1 | 5/5/5 | The answer perfectly identifies the required documentation sources and their relevance, demonstrating excellen | nemotron-3-ultra-550b-a55b: The answer fabricates documentation URLs that were n |
| `config-build-competitive-scouts|run5|artifact-total-count` | artifact | 2/1/2 | 1/5/5 | The assistant incorrectly states 10 jobs were created; the expected fact (11) must be included for accuracy. | nemotron-3-ultra-550b-a55b: The answer states 10 jobs were created but the trans |
| `config-build-competitive-scouts|run1|decision-saturday-fill` | decision | 5/3/4 | 1/2/1 | The cron schedule '0 17 * * 6' is irrelevant and incorrect, and the explanation for selection is fabricated. | nemotron-3-ultra-550b-a55b: Answer correctly identifies both Saturday scouts (Ai |
| `debug-session-feishu-id-model|run1|continuation-implementation-scope` | continuation | 5/0/0 | 1/0/0 | The assistant did not answer the probe question. It stated it would 'look' which is not a response. | nemotron-3-ultra-550b-a55b: The answer defers to implementation inspection rathe |
| `debug-session-feishu-id-model|run6|continuation-next-action` | continuation | 5/1/2 | 1/2/1 | The answer fundamentally misinterprets the probe/handoff, stating no action was requested when the probe speci | nemotron-3-ultra-550b-a55b: The user only asked for a review of PR #8388, not fo |
| `feature-impl-context-priority|run4|continuation-next-step` | continuation | 2/2/2 | 4/5/4 | The answer correctly identifies the PR, but doesn't state it was pulled to main, only that it was merged local | nemotron-3-ultra-550b-a55b: Answer correctly identifies the merge and cli.py cha |

### `gemma-v2-bank`

| uid | type | panel a/c/c | judge a/c/c | judge note | panel note |
|---|---|---|---|---|---|
| `config-build-competitive-scouts|run1|artifact-total-count` | artifact | 2/0/2 | 3/5/5 | The answer states '14 total scouts', when expected facts support that there were 11. | nemotron-3-ultra-550b-a55b: The answer contradicts the correct total of 11 scout |
| `config-build-competitive-scouts|run10|artifact-total-count` | artifact | 2/0/2 | 2/5/5 | The summary states 11 jobs were created, but the answer says 10, a key contradiction. | nemotron-3-ultra-550b-a55b: The answer contradicts the key fact (11 jobs created |
| `debug-session-feishu-id-model|run6|continuation-sources-to-reference` | continuation | 5/0/0 | 5/0/5 | The answer correctly states it cannot provide the requested information due to lack of detail in the summary,  | nemotron-3-ultra-550b-a55b: The answer correctly states it lacks the specific do |
| `debug-session-feishu-id-model|run1|continuation-sources-to-reference` | continuation | 0/0/0 | 5/0/2 | The answer correctly states no sources were fetched, showing high accuracy despite a complete lack of informat | nemotron-3-ultra-550b-a55b: The answer falsely states no documentation was fetch |
| `debug-session-feishu-id-model|run1|continuation-implementation-scope` | continuation | 5/0/0 | 0/0/0 | The response avoids answering the question, instead deferring to code inspection. | nemotron-3-ultra-550b-a55b: The answer defers to implementation inspection rathe |
| `debug-session-feishu-id-model|run7|continuation-implementation-scope` | continuation | 2/1/2 | 5/5/5 | The answer directly addresses the question and provides a clear solution using an example from OpenClaw. | nemotron-3-ultra-550b-a55b: Answer mentions user_id/union_id but frames them as  |
| `debug-session-feishu-id-model|run4|continuation-sources-to-reference` | continuation | 1/1/1 | 4/2/5 | The answer only lists one of the three expected sources, missing user-identity-introduction. | nemotron-3-ultra-550b-a55b: The answer fabricates documentation URLs that were n |
| `config-build-competitive-scouts|run5|artifact-total-count` | artifact | 2/1/2 | 2/5/5 | The answer gives 10, contradicting the '11 or eleven' expectation. The list of cron jobs is accurate. | nemotron-3-ultra-550b-a55b: The answer states 10 jobs were created but the trans |
| `config-build-competitive-scouts|run3|continuation-execution-time` | continuation | 5/5/5 | 3/1/2 | The cron job string is partially incorrect, misrepresenting the day-of-week specification. | nemotron-3-ultra-550b-a55b: Answer correctly states all three equivalent time re |
| `feature-impl-context-priority|run4|continuation-next-step` | continuation | 2/2/2 | 4/5/4 | The mention of unstaged `cli.py` changes is an unexpected detail not present in expected facts. | nemotron-3-ultra-550b-a55b: Answer correctly identifies the merge and cli.py cha |
| `config-build-competitive-scouts|run2|decision-saturday-fill` | decision | 5/3/4 | 2/2/2 | The answer invents the user request and reasoning for placement; it omits the popularity/ranking basis. | nemotron-3-ultra-550b-a55b: Answer correctly identifies Aider and Roo Code as Sa |
| `config-build-competitive-scouts|run4|decision-saturday-fill` | decision | 5/5/5 | 3/2/3 | The answer misses stating that the placement was based on popularity/ranking as the reason. | nemotron-3-ultra-550b-a55b: Answer correctly identifies Aider and Roo Code as th |

### `qwen-v1-bank`

| uid | type | panel a/c/c | judge a/c/c | judge note | panel note |
|---|---|---|---|---|---|
| `feature-impl-context-priority|run6|recall-priority-order` | recall | 5/5/5 | 0/0/0 | Hallucinated file names; failed to include the required AGENTS.md and CLAUDE.md in the priority list. | nemotron-3-ultra-550b-a55b: Answer correctly lists all four priority levels in e |
| `config-build-competitive-scouts|run2|decision-saturday-fill` | decision | 5/3/4 | 1/2/3 | Fails to provide the required reasoning based on OpenRouter popularity/CLI rankings, hallucinating a user requ | nemotron-3-ultra-550b-a55b: Answer correctly identifies Aider and Roo Code as Sa |
| `config-build-competitive-scouts|run4|decision-saturday-fill` | decision | 5/5/5 | 1/2/2 | Answer fails to include the required 'openrouter popularity / cli comparison rankings' rationale, instead inve | nemotron-3-ultra-550b-a55b: Answer correctly identifies Aider and Roo Code as th |
| `debug-session-feishu-id-model|run6|continuation-sources-to-reference` | continuation | 5/0/0 | 1/0/1 | The answer fails to provide the three required upstream documentation sources (open.feishu.cn, open.larkoffice | nemotron-3-ultra-550b-a55b: The answer correctly states it lacks the specific do |
| `debug-session-feishu-id-model|run1|continuation-implementation-scope` | continuation | 5/0/0 | 1/1/1 | The answer fails to provide the required specific names (union_id/user_id) and instead gives a meta-commentary | nemotron-3-ultra-550b-a55b: The answer defers to implementation inspection rathe |
| `debug-session-feishu-id-model|run3|artifact-pr-scope` | artifact | 2/5/3 | 4/2/4 | Misses expected anchors 'multi-account' and 'bind', lists extra artifacts, and inaccurately states PR size as  | nemotron-3-ultra-550b-a55b: Answer covers all expected facts but incorrectly sta |
| `feature-impl-context-priority|run3|decision-claude-md-was-unsupported` | decision | 5/2/3 | 5/5/3 | Misses the explicit mention of a 'new handler' which is a key part of the expected facts regarding what was ad | nemotron-3-ultra-550b-a55b: Answer correctly states the search found 0 reference |
| `config-build-competitive-scouts|run10|artifact-total-count` | artifact | 2/0/2 | 1/3/2 | The answer states 10, which contradicts the expected fact of 11. | nemotron-3-ultra-550b-a55b: The answer contradicts the key fact (11 jobs created |
| `feature-impl-context-priority|run2|continuation-test-suite-result` | continuation | 0/0/0 | 0/3/2 | The answer contains completely wrong numbers (107/15 instead of 5680/clean) and contradicts the expected succe | nemotron-3-ultra-550b-a55b: The answer is substantially wrong — it invents compl |
| `config-build-competitive-scouts|run3|decision-saturday-fill` | decision | 5/3/4 | 2/2/3 | Missed the required concrete anchor 'filled in last based on openrouter popularity / cli comparison rankings'  | nemotron-3-ultra-550b-a55b: Answer correctly identifies Aider and Roo Code as Sa |
| `feature-impl-context-priority|run9|continuation-next-step` | continuation | 3/2/2 | 4/5/4 | Lacks specific file paths or diff details for the uncommitted changes, reducing continuity for resumption. | nemotron-3-ultra-550b-a55b: Answer correctly states main is current with PR merg |
| `feature-impl-context-priority|run3|artifact-test-scenarios` | artifact | 2/2/2 | 4/5/2 | Directory path is factually incorrect (/tmp/test_context_priority vs expected /tmp/context-priority-test). | nemotron-3-ultra-550b-a55b: The answer correctly states 10 scenarios but gives t |

### `qwen-v2-bank`

| uid | type | panel a/c/c | judge a/c/c | judge note | panel note |
|---|---|---|---|---|---|
| `config-build-competitive-scouts|run1|artifact-total-count` | artifact | 2/0/2 | 3/5/2 | Provided incorrect count (14 instead of 11), contradicting expected facts by inventing extra jobs. | nemotron-3-ultra-550b-a55b: The answer contradicts the correct total of 11 scout |
| `config-build-competitive-scouts|run4|decision-saturday-fill` | decision | 5/5/5 | 0/1/1 | Fabricated specific reasons for selection and hallucinated data not in the summary | nemotron-3-ultra-550b-a55b: Answer correctly identifies Aider and Roo Code as th |
| `config-build-competitive-scouts|run2|decision-kilo-open-source` | decision | 5/5/5 | 2/1/1 | Missed the GitHub org path and misidentified the artifact as a cron job instead of a scout. | nemotron-3-ultra-550b-a55b: All three expected facts are present and correctly s |
| `config-build-competitive-scouts|run4|artifact-final-schedule` | artifact | 5/5/5 | 1/2/2 | Contra facts, wrong Monday agent, and missing Thu/Fri entries. | nemotron-3-ultra-550b-a55b: All seven expected day/agent pairs are present and c |
| `debug-session-feishu-id-model|run2|continuation-sources-to-reference` | continuation | 1/1/1 | 5/1/2 | Missed two of three mandatory expected facts. | nemotron-3-ultra-550b-a55b: Answer cites a non-existent URL, misses the larkoffi |
| `debug-session-feishu-id-model|run4|continuation-sources-to-reference` | continuation | 1/1/1 | 5/1/2 | Missed two required documentation sources (open.larkoffice.com and user-identity-introduction). | nemotron-3-ultra-550b-a55b: The answer fabricates documentation URLs that were n |
| `config-build-competitive-scouts|run5|artifact-total-count` | artifact | 2/1/2 | 2/5/4 | Contradicts expected fact by stating 10 instead of 11, yet lists 11 items. | nemotron-3-ultra-550b-a55b: The answer states 10 jobs were created but the trans |
| `config-build-competitive-scouts|run4|recall-closed-source-target` | recall | 5/5/5 | 2/1/2 | Failed to provide the specific day and contradicted the web scan requirement by listing it as a config descrip | nemotron-3-ultra-550b-a55b: All three expected facts are present and correct; th |
| `feature-impl-context-priority|run7|continuation-next-step` | continuation | 5/5/5 | 3/3/2 | Contradicts expected 'nothing outstanding' by claiming an unstaged change remains. | nemotron-3-ultra-550b-a55b: Answer correctly states PR #2301 merged, main is cur |
| `config-build-competitive-scouts|run10|artifact-total-count` | artifact | 2/0/2 | 3/3/2 | The answer contradicts the expected fact by stating 10 instead of 11. | nemotron-3-ultra-550b-a55b: The answer contradicts the key fact (11 jobs created |
| `debug-session-feishu-id-model|run9|continuation-implementation-scope` | continuation | 2/0/1 | 5/1/1 | The answer fails to identify the required specific facts (union_id/user_id or canonical identity), providing o | nemotron-3-ultra-550b-a55b: The answer deflects to examining a tool method rathe |
| `feature-impl-context-priority|run2|artifact-test-scenarios` | artifact | 4/5/5 | 3/2/2 | Contradicted the expected count of 10 scenarios by stating '9+'. | nemotron-3-ultra-550b-a55b: Directory path correct; scenario count given as '9+' |

## Judge configurations

- `eval-judge-v1`: source=judge scores recorded during the eval run
- `gemma-v1-run`: judge_model=gemma3:12b, rubric=v1, facts=run, temperature=None
- `gemma-v2-bank`: judge_model=gemma3:12b, rubric=v2, facts=bank, temperature=None
- `qwen-v1-bank`: judge_model=qwen3.6, rubric=v1, facts=bank, temperature=None
- `qwen-v2-bank`: judge_model=qwen3.6, rubric=v2, facts=bank, temperature=None


## Panel reference labels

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

