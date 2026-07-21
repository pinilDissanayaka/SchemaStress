# SchemaStress — Poster Scaffold

Working layout for the BSc Hons poster. Built from measured data (not
forecasts), **2026-07-21 data-complete snapshot** — every cell full,
including both long-context (`mid`) intervention cells (n = 400 each);
`constrained_plus_verifier @ none` at n = 392 after §4.1 exclusions.
Numbers below already have BCa 95% CIs computed in
`paper/inference_snapshot.md` — drop them in when typesetting.

The current poster artwork in `docs/20APC4630.pptx` predates the
real run; replace its placeholder figures with the regenerated PNGs
in `results/figures/headline/`. The intended **central image is
Figure 6 (`06_oneof_dichotomy.png`)** — it tells the cleanest
version of the story in a single glance.

---

## Title bar

> **Enhancing Schema Compliance in Small Language Models for Robust Agentic Tool Interactions**
>
> Pinil Dissanayaka · Supervisor: Dr. U.A.P. Ishanka
> Sabaragamuwa University of Sri Lanka · BSc (Hons) Computing
>
> Repo · DOI (Zenodo, on submission) · QR

---

## Panel 1 — Motivation & RQ (top-left, ~12% of poster)

**Problem.** Agentic systems chain tool calls. If a model emits one
JSON object that breaks the tool's schema, the chain halts. Cost,
latency, and reliability all degrade with model size, so production
deployments increasingly run on small open SLMs (≤8B). Can a small
model with cheap guardrails match a frontier LLM on schema-exact
tool-call compliance?

**Research questions.**
- **RQ1**: How often do SLMs vs LLMs emit schema-exact tool calls
  under realistic agentic prompts?
- **RQ2**: Does adding a tiny rule-based verifier (≤300 LOC) close
  the residual gap?
- **RQ3**: Where does the constraint actually live — in the model,
  the prompt, or the provider's API grammar?

---

## Panel 2 — SchemaStress harness (top-middle, ~15%)

```
┌───────────────────────────────────────────────────────┐
│  40 JSON schemas │ 800 instances │ 8 domains          │
│  (search, calendar, payments, CRUD, messaging,         │
│   files, geo, devices) — each with clean / synonym     │
│   / distractor variants.                              │
├───────────────────────────────────────────────────────┤
│  3 decoding methods                                   │
│    prompt-only                                        │
│    JSON-mode + schema-in-prompt (or tool-use)         │
│    + tiny rule-based verifier with retry-feedback     │
├───────────────────────────────────────────────────────┤
│  2 stress levels                                      │
│    none (no filler)                                   │
│    mid  (~2.8k-token distractor context)              │
├───────────────────────────────────────────────────────┤
│  Models (depth, not breadth)                          │
│    SLM:  Llama-3.1-8B (Groq)                          │
│    LLM:  Claude Haiku 4.5 (Anthropic)                 │
└───────────────────────────────────────────────────────┘
```

**Metrics.** Valid-JSON (L1) → Schema-Exact Rate (L2) → semantic
adequacy (L3, deferred). Plus latency mean/median/P95/P99 and the
verifier's retry count. All thresholds + statistical tests
**pre-registered** before data collection (`PREREGISTRATION.md`).

---

## Panel 3 — Headline figure (top-right + middle row, ~30%)

> **Figure: `results/figures/headline/06_oneof_dichotomy.png`**
> (Flat schemas vs discriminated-union schemas, by model × method,
> no stress)

**One-sentence story:** the +14.3 pp aggregate "SLM beats LLM" win
is not a uniform capability story — *Anthropic tool-use is **the
strongest cell in the matrix** on flat schemas (99% SER) and **the
weakest** on discriminated unions (0% SER)*, with Llama+JSON-mode
roughly uniform across both.

**Headline numbers (no stress, n=400 per cell):**

| Model            | Method                         | SER       | 95% CI         |
| ---------------- | ------------------------------ | --------- | -------------- |
| Llama-3.1-8B     | prompt-only                    | 0.0%      | [0.0, 0.0]     |
| Llama-3.1-8B     | **JSON mode + schema-in-prompt** | **93.5%** | [87.2, 97.0]   |
| Claude Haiku 4.5 | prompt-only                    | 0.0%      | [0.0, 0.0]     |
| Claude Haiku 4.5 | **Anthropic tool-use**         | **79.2%** | [64.2, 89.5]   |

(Pre-reg H1 confirmed on both, p < 10⁻¹¹⁶. Cross-provider Δ +14.3 pp,
post-hoc z = 5.87, p = 2 × 10⁻⁹.)

---

## Panel 4 — Phase 4 (verifier) and the asymmetry (middle-right, ~15%)

**On Llama (JSON-mode + verifier, no stress):** SER **100.0%** on
the full n = 392 cell (CI [100.0, 100.0]) — the verifier reclaims the
entire residual 6.5-pp gap left by constrained decoding. Verifier
retries are cheap: mean 0.056, max 2, and only 20 of 392 instances
needed any retry, so the verifier passes through on the happy path.
**Pre-registered H2-Llama (verifier > constrained-only) is now
decisive:** pooled two-proportion z-test z = 5.13, one-sided
p = 1.4 × 10⁻⁷, corroborated by the per-model linear-probability
mixed-effects fit (verifier fixed effect +0.094, z = 11.10,
p = 1.3 × 10⁻²⁸). Both pre-registered tests agree.

**Holds under long-context stress (RQ1 × RQ2, mid ≈ 2.8k-token context,
n = 400).** Raw constrained decoding drops 93.5% → 87.5% under stress; the
verifier holds at 99.8%, so its recovery *grows* from +6.5 pp (none) to
**+12.3 pp** (mid).
The cheap guardrail matters more where the raw model is weakest.

**On Haiku (tool-use + verifier, no stress):** SER does **not**
improve materially (79.2% → 80.0%, pre-reg H2-Haiku z = 0.26,
p = 0.40, fail to reject). Residual failures are 100% `oneof_branch`
— the retry feedback message reaches the model, but Anthropic's
tool-use grammar accepts the unwrapped branch *server-side*, so
the model receives no upstream pressure to change shape.

**This is the key RQ3 finding.** A cheap rule-based verifier is
effective when the schema constraint lives in the *prompt* (Llama
path, H2 confirmed), and ineffective when it lives in the
*provider's API grammar* (Haiku path, H2 rejected). Constraint
**location** beats model **size**.

---

## Panel 5 — Latency & cost (bottom-left, ~12%)

> Figure: `04_latency_cdf.png` (CDFs per cell, log-x)

| Cell                                          | Median  | P95     |
| --------------------------------------------- | ------- | ------- |
| Llama prompt-only                             | 273 ms  | 681 ms  |
| Llama JSON-mode + schema-in-prompt            | 4,336 ms| 8,423 ms|
| Llama JSON-mode + verifier (n = 392)          | 422 ms* | —       |
| Haiku tool-use                                | 1,231 ms| 2,085 ms|

**Honest framing:** constrained decoding trades ~4 s of median
latency for +93.5 pp SER on the SLM (both cells collected in the same
session, 2026-05-13 — a valid comparison). Mean is misleading on
Groq's heavy-tailed free-tier API — report median.
\* The verifier cell was re-collected at n = 392 on 2026-07-15 after the
harness fix (429 self-heal + token-aware pacing; `latency_ms` now measured
per-attempt). Its median (422 ms, mean 5,000 ms) is **not** comparable to
the constrained-only row: the two were collected two months apart and
Groq's shared free tier swings with server load. Do **not** read the
verifier as "faster." The old n = 62 figures (median 1,202 ms, P95
59,408 ms) were contaminated by the SDK's `Retry-After` sleep counted
inside `latency_ms` and are superseded; see
`paper/verifier_latency_snapshot.md`.

**Spend to date:** ~$0.77 Anthropic (Haiku 1,600 calls + 57 wasted on an
early bug fix); free-tier Groq ($0.00) for everything else. Total budget
envelope $50.

---

## Panel 6 — Limitations & future work (bottom-right, ~16%)

**Limitations (write into the thesis discussion):**
- **One SLM, in depth, not many SLMs across families.** Provider hunt (local→Fireworks→Together→Groq→OpenRouter) drove this; depth-over-breadth is defensible but limits cross-family generalisation. See `groq-tpm-ceiling-blocks-32k-stress`.
- **32k long-context stress cell dropped** because a single 32k request exceeds Groq's free-tier TPM (6 000) — structural, not transient.
- **Tool-selection metric trivialised** by single-tool-per-instance corpus design. The `_distractors` variants are the closest measurable proxy; future work could promote tool selection to a first-class RQ.
- **Anthropic tool-use limitation is empirical, not documented.** This poster reports a feature-conditional SER dichotomy; the mechanism (server-side grammar) is inferred from black-box behaviour.

**Future work.** LoRA + DPO fine-tuning on counterexamples (Phase 6,
deferred to "future work" per the original risk register — needs
training-grade GPU access). A second SLM across families (Qwen,
Mistral) to test cross-family generalisation. Extending the verifier
to mine pattern-rich error messages for closed-source models.

**Reproducibility.** `pip install -e .[dev]` then
`python -m schemastress eval-pilot --limit -1 -s none,mid`
regenerates the headline table. Pre-registration + raw records +
analysis scripts at the repo URL above.

---

## Per-poster checklist

- [ ] Replace placeholder pptx figures with the 6 PNGs from
  `results/figures/headline/`
- [ ] Update the "expected" target row to **measured** numbers per the
  FINDINGS punch list
- [ ] Add per-cell n and 95% BCa CIs from `inference_snapshot.md`
- [ ] Generate Zenodo DOI on thesis submission; print on QR
- [ ] Decide whether to mention oneOf-dichotomy as a stand-alone novel
  finding (recommended — strengthens the thesis significantly)
