# Pre-registered mixed-effects analysis


Specification (PREREGISTRATION §3.3): `schema_exact ~ decoding_method + stress_level + (1|domain) + (1|schema_id)`.

Two complementary fits below — a linear-probability MixedLM (coefficients in probability-difference units, the natural read for the binary outcome) and a Bayesian logistic mixed GLM (coefficients in log-odds, the read the pre-registration named).

### Linear-probability MixedLM (random intercept on domain)

Each `decoding_method` coefficient is the marginal
probability difference vs the reference cell (prompt_only,
stress=none), holding domain random-intercept fixed.

| Fixed effect | Coef | Std err | z | p |
|--------------|------|---------|---|---|
| `Intercept` | +0.7567 | 157102.8052 | +0.00 | 1.00e+00 |
| `C(decoding_method)[T.constrained_plus_verifier]` | -0.0475 | 0.0162 | -2.94 | 3.28e-03 |
| `C(decoding_method)[T.prompt_only]` | -0.8650 | 0.0135 | -63.87 | 0.00e+00 |
| `C(stress_level)[T.none]` | +0.0029 | 0.0277 | +0.10 | 9.18e-01 |
| `Group Var` | +0.0000 | nan | +nan | nan |

Random-effect variance (domain intercept): 0.0000
Residual variance: 0.0740
AIC: nan   BIC: nan

### Bayesian logistic mixed GLM (random intercept on schema_id)

Posterior means and standard deviations of fixed-effect log-odds. Schema-level random intercepts absorb the per-schema variation surfaced in FINDINGS §5c (the oneOf dichotomy).

| Fixed effect | Posterior mean (log-odds) | Posterior SD |
|--------------|---------------------------|--------------|
| `Intercept` | +2.242 | 0.108 |
| `decoding_method_constrained_plus_verifier` | -0.748 | 0.182 |
| `decoding_method_prompt_only` | -11.446 | 0.575 |
| `stress_level_none` | +1.360 | 0.108 |
