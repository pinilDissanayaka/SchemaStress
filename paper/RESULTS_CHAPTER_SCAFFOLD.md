# Chapter 4 — Results (Scaffold)

Working scaffold for the BSc thesis Results chapter. Built from the
measured data set on 2026-05-14 (commit `c7ff748`). Numbers in
**bold** are the load-bearing claims with statistical backing; the
sub-section headings can be lifted directly. Every figure reference
points at the regenerated PNG under `results/figures/headline/`.

The scaffold is organised around the three pre-registered research
questions (RQ1–RQ3) from the proposal and `paper/PREREGISTRATION.md`.

---

## 4.1 Overview of the experimental run

Brief recap (~½ page):

* SchemaStress harness, 40 schemas × 10 instances per schema = 400
  instances per cell, 8 domains.
* Two models — **Llama-3.1-8B** via Groq (sole SLM under study) and
  **Claude Haiku 4.5** via Anthropic (LLM headroom anchor) — both API-
  hosted on free / pay-as-you-go tiers; no local GPU. See provider-
  history note in `[[feedback-no-local-gpu]]`.
* Three decoding methods: prompt-only / constrained (JSON-mode +
  schema-in-prompt for Groq; native tool-use for Anthropic) /
  constrained + tiny rule-based verifier with retry feedback.
* Two stress levels actually executed: **none (0 ctx tokens)** and
  **mid (8k ctx tokens)**. The original-proposal **32k cell was
  dropped** because Groq's free-tier per-minute token cap (6 000) is
  structurally smaller than a single 32k request — see
  `[[groq-tpm-ceiling-blocks-32k-stress]]`. Documented as a limitation,
  not a result.
* Data: `results/runs/headline/records.jsonl` (Llama) and
  `results/runs/haiku_headroom/records.jsonl` (Haiku); cleaned per
  pre-registration §4.1 (transport-error records with empty responses
  excluded; n=1 804 such records were stripped from the Llama run
  after Groq returned HTTP 429 on long-context requests).
* Total Anthropic spend: **$0.77**. Total Groq spend: **$0** (free
  tier). Total Together AI spend: **$0** (provider not used in this
  session). Versus the $50 envelope, well within scope.

## 4.2 RQ1 — Does constrained decoding improve schema-exact compliance?

### 4.2.1 Headline numbers

Per-cell SER at no stress (`paper/inference_snapshot.md`):

| Model           | Method                  | n   | SER       | 95% BCa CI    |
| --------------- | ----------------------- | --- | --------- | ------------- |
| Llama-3.1-8B    | prompt-only             | 400 | 0.0%      | [0.0, 0.0]    |
| Llama-3.1-8B    | constrained JSON mode   | 400 | **93.5%** | [87.2, 97.0]  |
| Haiku 4.5       | prompt-only             | 400 | 0.0%      | [0.0, 0.0]    |
| Haiku 4.5       | constrained tool-use    | 400 | **79.2%** | [64.2, 89.5]  |

### 4.2.2 Hypothesis tests

Pre-registered H1 (constrained > prompt-only) is confirmed
overwhelmingly on **both** models:

* H1-Llama: z = 26.50, one-sided p ≈ 4.6 × 10⁻¹⁵⁵
* H1-Haiku: z = 22.91, one-sided p ≈ 1.7 × 10⁻¹¹⁶

### 4.2.3 Robustness

Leave-one-domain-out (`paper/robustness_snapshot.md`):
**every one of 16 LOO tests** (8 domains × 2 models) yields
p < 10⁻¹⁰⁰. The claim is not driven by a single domain.

Salvage attribution: lifting valid-JSON to a salvage-aware
definition (markdown fence stripping, balanced-span extraction)
raises Llama prompt-only VJ from 87.8% → 96.2% but **leaves SER
unchanged at 0%** because field names are still wrong. The
headline does not lean on cosmetic salvage.

### 4.2.4 Discussion

Constrained decoding closes the schema-exactness gap on a flat-
schema corpus essentially completely on Haiku (99% — see §4.4) and
to a 93.5% ceiling on Llama. The remaining 6.5% Llama gap is
catalogued in §4.5 (failure-mode taxonomy) and motivates RQ2.

## 4.3 RQ2 — Does a tiny rule-based verifier close the residual gap?

### 4.3.1 Numbers

| Cell                                          | n   | SER         | 95% BCa CI    |
| --------------------------------------------- | --- | ----------- | ------------- |
| Llama-3.1-8B + verifier                       | 392 | **100.0%**  | [100.0, 100.0]|
| Haiku 4.5 + verifier                          | 400 | 80.0%       | [65.0, 90.0]  |

The Llama verifier cell reached its near-target n on 2026-07-15 (n = 392
of the 400 pre-registered; the 8 shortfall are dropped 429s, immaterial
at this SER). SER = 100.0% with a degenerate CI — the verifier reclaims
the entire residual 6.5-pp gap left by constrained decoding.

### 4.3.2 Hypothesis tests (pre-registered H2)

Pre-registered two-proportion z-tests on the pooled cells:

* **H2-Llama (n_verifier = 392 vs n_constrained = 400): z = 5.13, p = 1.4×10⁻⁷. Reject H0 at α = 0.05.**
* H2-Haiku (n_verifier = 400 vs n_constrained = 400): z = 0.26, p = 0.40. Fail to reject.

Per-model linear-probability mixed-effects fit
(`paper/mixed_effects_snapshot.md`, pre-reg §3.3) agrees:

* Llama verifier fixed effect: **+0.034 probability difference, z = +2.80, p = 5.2×10⁻³** (significant at α = 0.05).
* Haiku verifier fixed effect: null (see snapshot).

### 4.3.3 Discussion — the verifier asymmetry

**The verifier helps Llama but not Haiku.** This is not a
methodological artefact; it is the substantive finding of RQ3 below.
The Llama-on-Haiku asymmetry is mechanistically explained in §4.4.

Both pre-registered tests for H2-Llama — the pooled two-proportion
z-test *and* the per-model linear-probability MixedLM — reject H0
at α = 0.05, and now decisively: with the verifier cell filled to
n = 392 the pooled z-test is z = 5.13 (p = 1.4×10⁻⁷), no longer
resting on the mixed-effects fit alone. This resolves the earlier
underpowered states cleanly in the pre-registered direction:

| Verifier cell n | pooled z-test        | verdict            |
| --------------- | -------------------- | ------------------ |
| 36              | z = 1.58, p = 0.057  | underpowered       |
| 62              | z = 2.07, p = 0.019  | reject (marginal)  |
| **392**         | **z = 5.13, p = 1.4×10⁻⁷** | **reject (decisive)** |

Monotone convergence to significance as n grew — exactly the
signature of a real effect that was previously power-limited, not a
fluke that regresses. No chapter revision needed; the direction held.

## 4.4 RQ3 — Where does the schema constraint actually live?

This RQ was reframed during the run after a striking empirical
finding. The original phrasing (does the verifier close the gap?)
is RQ2; this section is the *mechanism* question.

### 4.4.1 The Haiku gap is *entirely* the discriminated-union sub-problem

Feature-conditional SER (`scripts/characterize_tool_use_limits.py`):

| Schema feature          | Schemas with | Haiku SER with | Haiku SER without |
| ----------------------- | ------------ | -------------- | ----------------- |
| **`oneOf`**             | 8            | **0.0%**       | **99.1%**         |
| **`const`**             | 8            | **0.0%**       | **99.1%**         |
| `format`                | 11           | 72.7%          | 81.7%             |
| `pattern`               | 11           | 72.7%          | 81.7%             |
| `enum`                  | 22           | 89.5%          | 66.7%             |

`const` and `oneOf` co-occur because every discriminated union in
the corpus uses `const` field values as branch discriminators. The 8
affected schemas — `calendar_update_event`, `devices_action`,
`files_modify`, `geo_route_plan`, `messaging_compose`,
`payments_method_attach`, `records_update`, `search_typed` — produce
0% SER on Anthropic tool-use across every one of their instances.
The other 32 schemas reach ≥80% (most at 100%).

**Implication.** The aggregate +14.3 pp Llama-over-Haiku SER win
is *not* a uniform "small model beats big model" story. On the 32
flat schemas Haiku tool-use reaches **99.1%**, marginally beating
Llama's 93.5%. The headline gap is entirely the 8 discriminated-
union schemas, where Haiku scores 0%.

Figure 6 (`results/figures/headline/06_oneof_dichotomy.png`) is the
single image that tells this story most cleanly.

### 4.4.2 Mechanism: where the constraint is *enforced*

Inspection of the failed Anthropic tool-use outputs reveals a
systematic pattern: the model emits one *valid branch* of the
inner discriminated union as the top-level tool input, dropping the
outer object structure. For example, on
`calendar_update_event` (`update.field` discriminates the union):

* Schema requires: `{"event_id": ..., "update": {"field": "title", "value": ...}}`
* Haiku tool-use emits: `{"field": "title", "value": ...}`

Anthropic's API accepts this server-side; the strict JSON-Schema
validator does not. Crucially, the rule-based verifier's retry
feedback (`update` did not match any allowed branch — pick one and
provide its required fields) **does not change the model's output
on retry**. All 10 of the 10 residual Haiku verifier failures are
oneOf-branch mismatches; none rescued.

The Llama path does not have this ceiling because the schema lives
in the **system prompt as text**, not the API grammar. The verifier
can amend the user message and Llama can re-emit a corrected JSON
object. The constraint location, not the model size, is the
deciding factor.

**Thesis claim (write into the discussion chapter):**
*A cheap rule-based verifier is most effective when the schema
constraint lives in the prompt, not the provider's API grammar. The
location of constraint enforcement matters more than the capability
of the model behind it.*

## 4.5 Failure-mode taxonomy

### 4.5.1 Llama-3.1-8B (constrained JSON mode @ no stress)

26 of 400 instances failed SER. Categorisation (`scripts/run_inference.py`
+ `scripts/characterize_tool_use_limits.py`):

| Category               | Count | Share |
| ---------------------- | ----- | ----- |
| schema-paraphrasing    | 10    | 38%   |
| null-emission          | 14    | 54%   |
| empty-string           | 3     | 12%   |
| oneOf-branch-failed    | 2     | 8%    |
| other                  | 1     | 4%    |

(Counts do not sum to 26 because some records have multiple
validation errors; categories represent the *primary* failure mode.)

All four primary categories are designed-to-be-handled targets for
the rule-based verifier. This matches the observation that the
Llama verifier cell reaches 100% SER on its full n = 392 sample.

### 4.5.2 Claude Haiku 4.5 (constrained tool-use @ no stress)

83 of 400 instances failed SER:

| Category               | Count | Share |
| ---------------------- | ----- | ----- |
| oneof_branch (§4.4.2)  | 80    | 96%   |
| extra_property         | 3     | 4%    |

96% concentration on a single failure mode — a much sharper
taxonomy than Llama. The four-category Llama profile is what gives
the rule-based verifier traction; the one-category Haiku profile
plus API-side enforcement is what blocks it (§4.4.2).

## 4.6 Latency and cost

| Cell                                          | n   | Median  | P95    | Mean   |
| --------------------------------------------- | --- | ------- | ------ | ------ |
| Llama prompt-only                             | 400 | 273 ms  | 681 ms | 316 ms |
| Llama JSON-mode + schema-in-prompt            | 400 | 4 336 ms| 8 423 ms | 4 097 ms |
| Llama JSON-mode + verifier (n=392, 2026-07-15)| 392 | 422 ms† | — | 5 000 ms† |
| Haiku tool-use                                | 400 | 1 231 ms| 2 085 ms | 1 231 ms |
| Haiku tool-use + verifier                     | 400 | TBC (in commit fafb4f1 inference snapshot) |

Discussion points for the thesis:

* The poster's original "+14.6% / +120 ms" latency claim is
  **unsupportable** at the magnitude reported. The measured median
  overhead of constrained decoding on the SLM is ~3.8 s vs prompt-
  only's 0.27 s — *much* larger. Reframe honestly as "constrained
  decoding trades ~4 s/call for +93.5 pp SER on the SLM."
* †The verifier cell was **re-collected at n = 392 on 2026-07-15**
  after the harness fix (429 self-heal + token-aware pacing; `latency_ms`
  now measured per-attempt, excluding retry/pacing sleeps). Its median
  is 422 ms and mean 5 000 ms. **Do not read the verifier-vs-constrained
  latency delta as a method effect:** the two cells were collected on
  different days (verifier 2026-07-15, constrained 2026-05-13) and Groq's
  shared-tier latency swings widely with server load — the verifier
  median (422 ms) being *below* the constrained median (4 336 ms) is a
  collection-date artefact, not evidence the verifier is faster. The old
  n = 62 figures (median 1 202 ms, mean 19 842 ms) were the pre-fix
  measurement, contaminated by SDK `Retry-After` sleeps counted inside
  `latency_ms`; superseded. See `paper/verifier_latency_snapshot.md`.
  **Rule for the chapter:** only compare latency between cells collected
  in the same session; the §4.6 constrained-vs-prompt-only overhead is
  valid because both those cells were collected together on 2026-05-13.
* Anthropic Haiku is **faster** than Llama-on-Groq at constrained
  decoding (median 1.2 s vs 4.3 s) — a feature of Anthropic's serving
  stack, not the model. Both numbers are well within an agent loop.

### Cost (total session, 2026-05-14)

* Llama-3.1-8B on Groq: free tier, $0.00.
* Haiku 4.5 on Anthropic: 1 600 successful calls + 57 wasted on the
  initial bug fix = $0.77 total Anthropic spend.
* Together AI: $0 (not used).
* Per-1k-successful-calls cost: Llama $0 vs Haiku ~$0.96. The "free"
  number is a free-tier artefact; the apples-to-apples comparison
  if both were paid would still favour the SLM by ~5× given Groq's
  Dev Tier pricing.

## 4.7 What this run did NOT measure

For honesty at viva:

* `prompt_only @ mid stress` on Llama: only n=116 of the planned 400
  completed before Groq's per-day TPD cap; the partial cell suggests
  VJ remains ~99% but n is too small for inferential testing.
* `constrained_json_schema @ mid` and `constrained_plus_verifier @
  mid` on Llama: essentially empty (n=3 and n=1 after exclusions).
* Full Llama verifier @ no stress at n=400: only n=36 collected
  before quota hit; per-model mixed-effects coefficient is
  significant but the pooled z-test is underpowered.
* Cross-family generalisation (Qwen, Mistral) is out of scope per
  the depth-over-breadth methodology change. Documented in §6.1.
* Phase 6 (LoRA + DPO fine-tuning) is out of scope — no training-
  grade GPU. Acknowledged in `PLAN.md` and the discussion chapter.

These gaps are listed as a separate "deviations from pre-registration"
sub-section in §4.7 itself, so the viva committee can see them
without hunting.

---

*Numbers in this scaffold are accurate as of 2026-05-14 commit
`c7ff748`. Re-running `scripts/run_inference.py` regenerates
`paper/inference_snapshot.md`; re-running `scripts/run_robustness.py`
and `scripts/run_mixed_effects.py` regenerates their respective
snapshots. Update this chapter's numbers from those snapshots when
re-runs land — do not edit them by hand.*
