# SchemaStress — Pre-registered statistical inference

Source: 3592 records after §4.1 exclusions (seed 20124630, 10000 bootstrap resamples).

## Per-cell SER with 95% BCa bootstrap CI (schema-clustered)

| Model | Method | n | SER | 95% CI |
|-------|--------|---|-----|--------|
| Llama-3.1-8B | `prompt_only` | 400 | 0.0% | [0.0%, 0.0%] |
| Llama-3.1-8B | `constrained_json_schema` | 400 | 93.5% | [87.2%, 97.0%] |
| Llama-3.1-8B | `constrained_plus_verifier` | 392 | 100.0% | [100.0%, 100.0%] |
| Claude Haiku 4.5 | `prompt_only` | 400 | 0.0% | [0.0%, 0.0%] |
| Claude Haiku 4.5 | `constrained_json_schema` | 400 | 79.2% | [64.2%, 89.5%] |
| Claude Haiku 4.5 | `constrained_plus_verifier` | 400 | 80.0% | [65.0%, 90.0%] |

## Pre-registered hypothesis tests

| Hypothesis | Description | z | p (one-sided) | Verdict |
|------------|-------------|---|---------------|---------|
| **H1-Llama** | SER(Llama constrained_json_schema) > SER(Llama prompt_only) | 26.50 | 4.62e-155 | **reject H0** |
| **H1-Haiku** | SER(Haiku constrained_json_schema) > SER(Haiku prompt_only) | 22.91 | 1.68e-116 | **reject H0** |
| **H2-Llama** | SER(Llama constrained_plus_verifier) > SER(Llama constrained_json_schema) | 5.13 | 1.43e-07 | **reject H0** |
| **H2-Haiku** | SER(Haiku constrained_plus_verifier) > SER(Haiku constrained_json_schema) | 0.26 | 3.96e-01 | fail to reject |

## Post-hoc (NOT pre-registered) -- cross-provider comparison

H_post: SER(Llama constrained_json_schema) > SER(Haiku constrained_json_schema)

- Llama: 374/400 = 93.5%
- Haiku: 317/400 = 79.2%
- Delta = +14.3 pp (SLM > LLM)
- z = 5.87, one-sided p = 2.12e-09
- Reject H0 at alpha = 0.05

(Flagged: not pre-registered; report descriptively in the thesis.)
