# Pre-registered mixed-effects analysis

Snapshot: 2026-07-15 (cycle-3, verifier@none cell filled to n=392).


Specification (PREREGISTRATION §3.3): `schema_exact ~ decoding_method + stress_level + (1|domain) + (1|schema_id)`.

Two complementary fits below — a linear-probability MixedLM (coefficients in probability-difference units, the natural read for the binary outcome) and a Bayesian logistic mixed GLM (coefficients in log-odds, the read the pre-registration named).

## Pooled (both models)


### Linear-probability MixedLM (random intercept on domain)

Each `decoding_method` coefficient is the marginal
probability difference vs the reference cell (prompt_only,
stress=none), holding domain random-intercept fixed.

| Fixed effect | Coef | Std err | z | p |
|--------------|------|---------|---|---|
| `Intercept` | +0.3202 | nan | +nan | nan |
| `C(decoding_method)[T.constrained_plus_verifier]` | +0.0344 | 0.0123 | +2.80 | 5.17e-03 |
| `C(decoding_method)[T.prompt_only]` | -0.8657 | 0.0122 | -70.82 | 0.00e+00 |
| `C(stress_level)[T.none]` | +0.0002 | 0.0158 | +0.01 | 9.90e-01 |
| `Group Var` | +0.0000 | nan | +nan | nan |

Random-effect variance (domain intercept): 0.0000
Residual variance: 0.0606
AIC: nan   BIC: nan

### Bayesian logistic mixed GLM (random intercept on schema_id)

Posterior means and standard deviations of fixed-effect log-odds. Schema-level random intercepts absorb the per-schema variation surfaced in FINDINGS §5c (the oneOf dichotomy).

| Fixed effect | Posterior mean (log-odds) | Posterior SD |
|--------------|---------------------------|--------------|
| `Intercept` | +2.013 | 0.095 |
| `decoding_method_constrained_plus_verifier` | +0.552 | 0.142 |
| `decoding_method_prompt_only` | -11.146 | 0.581 |
| `stress_level_none` | +1.367 | 0.096 |

## Per-model: Llama-3.1-8B


### Linear-probability MixedLM (random intercept on domain)

Each `decoding_method` coefficient is the marginal
probability difference vs the reference cell (prompt_only,
stress=none), holding domain random-intercept fixed.

| Fixed effect | Coef | Std err | z | p |
|--------------|------|---------|---|---|
| `Intercept` | +0.0000 | nan | +nan | nan |
| `C(decoding_method)[T.constrained_plus_verifier]` | +0.0636 | 0.0088 | +7.20 | 6.05e-13 |
| `C(decoding_method)[T.prompt_only]` | -0.9367 | 0.0087 | -107.52 | 0.00e+00 |
| `C(stress_level)[T.none]` | +0.0030 | 0.0091 | +0.33 | 7.39e-01 |
| `Group Var` | +0.0000 | nan | +nan | nan |

Random-effect variance (domain intercept): 0.0000
Residual variance: 0.0156
AIC: nan   BIC: nan

### Bayesian logistic mixed GLM (random intercept on schema_id)

Posterior means and standard deviations of fixed-effect log-odds. Schema-level random intercepts absorb the per-schema variation surfaced in FINDINGS §5c (the oneOf dichotomy).

| Fixed effect | Posterior mean (log-odds) | Posterior SD |
|--------------|---------------------------|--------------|
| `Intercept` | +2.244 | 0.204 |
| `decoding_method_constrained_plus_verifier` | +4.415 | 1.008 |
| `decoding_method_prompt_only` | -9.952 | 0.611 |
| `stress_level_none` | +1.286 | 0.208 |

## Per-model: Claude Haiku 4.5


### Linear-probability MixedLM (random intercept on domain)

Each `decoding_method` coefficient is the marginal
probability difference vs the reference cell (prompt_only,
stress=none), holding domain random-intercept fixed.

| Fixed effect | Coef | Std err | z | p |
|--------------|------|---------|---|---|
| `Intercept` | -0.1568 | 271939.7437 | -0.00 | 1.00e+00 |
| `C(decoding_method)[T.constrained_plus_verifier]` | +0.0075 | 0.0233 | +0.32 | 7.47e-01 |
| `C(decoding_method)[T.prompt_only]` | -0.7925 | 0.0233 | -34.04 | 4.86e-254 |
| `Group Var` | +0.0000 | nan | +nan | nan |

Random-effect variance (domain intercept): 0.0000
Residual variance: 0.1084
AIC: nan   BIC: nan

### Bayesian logistic mixed GLM (random intercept on schema_id)

Posterior means and standard deviations of fixed-effect log-odds. Schema-level random intercepts absorb the per-schema variation surfaced in FINDINGS §5c (the oneOf dichotomy).

| Fixed effect | Posterior mean (log-odds) | Posterior SD |
|--------------|---------------------------|--------------|
| `Intercept` | +2.721 | 0.274 |
| `decoding_method_constrained_plus_verifier` | +1.292 | 0.483 |
| `decoding_method_prompt_only` | -11.910 | 0.586 |
