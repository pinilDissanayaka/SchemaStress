# Pre-registered mixed-effects analysis


Specification (PREREGISTRATION §3.3): `schema_exact ~ decoding_method + stress_level + (1|domain) + (1|schema_id)`.

Two complementary fits below — a linear-probability MixedLM (coefficients in probability-difference units, the natural read for the binary outcome) and a Bayesian logistic mixed GLM (coefficients in log-odds, the read the pre-registration named).

## Pooled (both models)


### Linear-probability MixedLM (random intercept on domain)

Each `decoding_method` coefficient is the marginal
probability difference vs the reference cell (prompt_only,
stress=none), holding domain random-intercept fixed.

| Fixed effect | Coef | Std err | z | p |
|--------------|------|---------|---|---|
| `Intercept` | -0.1888 | 85773.8314 | -0.00 | 1.00e+00 |
| `C(decoding_method)[T.constrained_plus_verifier]` | +0.0644 | 0.0099 | +6.49 | 8.36e-11 |
| `C(decoding_method)[T.prompt_only]` | -0.8675 | 0.0099 | -87.60 | 0.00e+00 |
| `C(stress_level)[T.none]` | -0.0365 | 0.0086 | -4.26 | 2.06e-05 |
| `Group Var` | +0.0000 | nan | +nan | nan |

Random-effect variance (domain intercept): 0.0000
Residual variance: 0.0588
AIC: nan   BIC: nan

### Bayesian logistic mixed GLM (random intercept on schema_id)

Posterior means and standard deviations of fixed-effect log-odds. Schema-level random intercepts absorb the per-schema variation surfaced in FINDINGS §5c (the oneOf dichotomy).

| Fixed effect | Posterior mean (log-odds) | Posterior SD |
|--------------|---------------------------|--------------|
| `Intercept` | +3.554 | 0.077 |
| `decoding_method_constrained_plus_verifier` | +0.964 | 0.125 |
| `decoding_method_prompt_only` | -10.963 | 0.584 |
| `stress_level_none` | -0.817 | 0.089 |

## Per-model: Llama-3.1-8B


### Linear-probability MixedLM (random intercept on domain)

Each `decoding_method` coefficient is the marginal
probability difference vs the reference cell (prompt_only,
stress=none), holding domain random-intercept fixed.

| Fixed effect | Coef | Std err | z | p |
|--------------|------|---------|---|---|
| `Intercept` | +0.8946 | 0.0119 | +75.05 | 0.00e+00 |
| `C(decoding_method)[T.constrained_plus_verifier]` | +0.0938 | 0.0085 | +11.10 | 1.32e-28 |
| `C(decoding_method)[T.prompt_only]` | -0.9050 | 0.0084 | -107.32 | 0.00e+00 |
| `C(stress_level)[T.none]` | +0.0209 | 0.0069 | +3.03 | 2.48e-03 |
| `Group Var` | +0.0266 | 0.0160 | +1.66 | 9.69e-02 |

Random-effect variance (domain intercept): 0.0008
Residual variance: 0.0284
AIC: nan   BIC: nan

### Bayesian logistic mixed GLM (random intercept on schema_id)

Posterior means and standard deviations of fixed-effect log-odds. Schema-level random intercepts absorb the per-schema variation surfaced in FINDINGS §5c (the oneOf dichotomy).

| Fixed effect | Posterior mean (log-odds) | Posterior SD |
|--------------|---------------------------|--------------|
| `Intercept` | +3.009 | 0.139 |
| `decoding_method_constrained_plus_verifier` | +4.956 | 0.756 |
| `decoding_method_prompt_only` | -10.893 | 0.588 |
| `stress_level_none` | +1.012 | 0.218 |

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
