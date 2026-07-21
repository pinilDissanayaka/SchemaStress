# Chapter 5 — Discussion

This chapter interprets the results of Chapter 4 against the three research
questions, develops the central mechanistic claim, and states the study's
limitations and threats to validity plainly. It closes with implications
for practice and directions for future work. Wherever a numerical claim
appears, it is the one established in Chapter 4 from the machine-generated
snapshots; this chapter argues about meaning, not measurement.

---

## 5.1 Principal findings

Three results carry the thesis.

**First, constrained decoding is transformative and cheap.** On the small
language model (Llama-3.1-8B via Groq), schema-exact compliance rises from
an effectively zero baseline to 93.5% simply by placing the schema in the
prompt and enabling JSON mode — no fine-tuning, no larger model, no
provider-specific tooling. The pre-registered H1 test rejects the null on
both models at astronomically small p-values, and survives dropping any
single domain. This is the practical headline: a deployable ≤8B model with
a prompt-level constraint reaches the low-90s on strict schema-exactness.

**Second, a tiny rule-based verifier closes the residual gap on the SLM.**
Adding a verifier that inspects the constrained output and returns typed,
corrective feedback on failure lifts the SLM from 93.5% to **100.0%**
(H2-Llama: z = 5.13, p = 1.4 × 10⁻⁷), and it does so cheaply — a mean of
0.056 retries per instance, with only 20 of 392 instances needing any
retry at all. The verifier is not a model; it is roughly 300 lines of
deterministic checks. The result validates the core proposition of the
thesis: *single-format specialisation plus cheap guardrails can deliver
near-deterministic tool-call structure from a small model.* This recovery
is not fragile to context length: under `mid` long-context stress (~2.8k
input tokens of distractor context; §4.1) the raw constrained model loses
~6 pp of schema-exactness (93.5% → 87.5%) while
the verifier holds at 99.8%, so the guardrail's contribution *grows* from
+6.5 pp at no stress to +12.3 pp under stress (§4.3.4). The verifier earns
its keep most where the raw model is weakest.

**Third — and most interesting — the same verifier does nothing for the
stronger model.** On Claude Haiku 4.5 the verifier moves schema-exactness
only from 79.2% to 80.0% (H2-Haiku: p = 0.40, fail to reject). This
asymmetry is not a defect in the verifier; it is the study's most
substantive scientific finding, and §5.2 explains why.

## 5.2 The central claim: constraint location beats model capability

The naïve reading of the cross-provider gap (SLM 93.5% vs LLM 79.2%,
+14.3 pp) is that the small model somehow "beats" the larger one at
tool-calling. The feature-conditional analysis in Chapter 4 (§4.4) shows
this reading is wrong. Haiku's failures are not spread across the corpus —
they are concentrated **entirely** in the eight schemas that use top-level
discriminated unions (`oneOf` with `const` discriminators). On the other
32, flat schemas Haiku reaches 99.1%, marginally *ahead* of the SLM. The
entire headline gap is one structural feature.

The mechanism, traced by inspecting the failed outputs, is that Anthropic's
tool-use API enforces the schema in a **server-side grammar** that accepts
an unwrapped inner branch as a valid top-level tool input. The model emits
`{"field": "title", "value": ...}` when the schema requires
`{"event_id": ..., "update": {"field": "title", "value": ...}}`, and the
API grammar signs off on it. Crucially, the verifier's corrective feedback
travels through the user message but cannot move the grammar: all ten
residual Haiku failures are this exact pattern, and none are rescued on
retry. The SLM path has no such ceiling because its constraint lives in the
prompt as ordinary text — the verifier can amend that text, and the model
re-emits a corrected object.

This yields the thesis's central claim:

> *A cheap rule-based verifier is most effective when the schema constraint
> lives in the prompt, not the provider's API grammar. The location of
> constraint enforcement matters more than the capability of the model
> behind it.*

The claim reframes a large part of the current "use the biggest model for
reliability" intuition in agentic engineering. For structurally complex
schemas, a small model whose constraint is prompt-resident and
verifier-correctable can be *more* reliable than a frontier model whose
constraint is locked inside an opaque API grammar — precisely because the
former exposes a surface the guardrail can act on. Reliability is a
property of the *stack*, not of the model in isolation.

## 5.3 The confound variants and where the verifier earns its keep

The subgroup analysis of confound variants sharpens the practical picture.
Near-synonym field names are the strongest confound, degrading SER most,
and they fail predominantly by schema-paraphrasing; distractor fields fail
almost exclusively by null-emission, where the model declines to guess
among plausible fields and emits `null` for a required string. Both modes
map cleanly onto typed verifier feedback ("field `X` must be a non-null
string"), which is why the verifier reaches 100% on the SLM: its
designed-for failure categories are exactly the residual failures under
constrained-only decoding. This is evidence that the verifier's success is
mechanistic and predictable, not a lucky fit to one corpus.

## 5.4 The latency and cost trade-off, stated honestly

The original proposal projected a modest constrained-decoding overhead of
+14.6% / +120 ms. The measured overhead on the SLM is far larger: median
latency rises from 273 ms (prompt-only) to 4,336 ms (constrained),
collected in the same session and therefore a valid comparison. The honest
framing is that constrained decoding **trades roughly four seconds per call
for +93.5 pp schema-exactness** on the SLM. This is still comfortably
inside an interactive agent loop, and it buys a jump from unusable (0% SER)
to production-grade (93.5–100%), but the poster's original magnitude is
unsupportable and has been corrected.

Two methodological cautions accompany this. First, latency must only be
compared between cells collected in the same session: Groq's shared free
tier swings widely with server load, and an earlier apparent "verifier is
faster" reading was purely a two-month collection-date artefact. Second,
means are misleading on a heavy-tailed free-tier API — the median is the
defensible statistic. On cost, the SLM path is effectively free on the
free tier and remains several times cheaper than the LLM even on an
apples-to-apples paid comparison, reinforcing the deployability argument.

## 5.5 Limitations

The study's limitations are stated here so the viva committee sees them
without hunting.

* **One SLM, studied in depth.** After a four-provider hunt
  (local → Fireworks → Together → Groq → OpenRouter), the design settled on
  a single SLM (Llama-3.1-8B) rather than a cross-family panel. This is a
  defensible depth-over-breadth choice given the $50 budget and free-tier
  constraints, but it means cross-family generalisation (e.g. to Qwen or
  Mistral) is untested. The mechanism argument in §5.2 is about
  *constraint location*, which is provider-architectural rather than
  model-specific, so it is expected to generalise — but that expectation is
  not empirically established here.

* **The 32k long-context stress cell was dropped**, not measured. A single
  32k-token request structurally exceeds Groq's free-tier 6,000 TPM
  ceiling. This is a hard constraint of the tier, not a transient failure,
  and it caps the long-context evidence at the `mid` level (~2.8k input
  tokens; see the deviation note in §4.7 — the realised `mid` context is
  smaller than the pre-registered "8k tokens").

* **Long-context evidence is capped at `mid`, not a gap below it.** The
  two `@ mid` intervention cells are now complete (n = 400 each), and the
  RQ1 × RQ2 interaction they answer is reported in §4.3.4: the verifier's
  SER recovery *holds*, and in fact grows, under `mid` stress (~2.8k input
  tokens; §4.1). What remains a limitation is the *ceiling* — the 32k cell
  is structurally uncollectable on this tier (below), so the claim that the
  recovery holds under long context is established at ~2.8k tokens but
  untested at longer contexts.

* **Tool selection is trivialised by the corpus design.** Each instance has
  exactly one ground-truth tool, so a tool-selection metric collapses to
  ~100% and carries no information. The `_distractors` variants are the
  closest available proxy for cross-tool confusion; promoting tool
  selection to a first-class research question would require a
  multi-tool-per-instance corpus.

* **The Anthropic tool-use mechanism is inferred, not documented.** The
  server-side-grammar explanation (§5.2) is drawn from black-box behaviour
  — a clean, reproducible feature-conditional dichotomy plus the failure of
  retry feedback to move it — not from Anthropic's internal documentation.
  It is the most parsimonious explanation consistent with the evidence, but
  it remains an inference.

* **Fine-tuning is out of scope.** Phases involving LoRA/DPO on mined
  counterexamples require training-grade GPU access the project does not
  have. The verifier is deliberately rule-based, which is also its virtue:
  it needs no training data and no GPU.

## 5.6 Threats to validity

**A harness bug initially masqueraded as a provider limitation.** Early
runs lost roughly half their data to HTTP 429 responses, first attributed
to the daily token budget. Instrumenting the 429 bodies showed the binding
constraint was the per-minute (TPM) ceiling, and that the runner had no
retry on 429 — every transient overage was written to the log as a lost
data point. This was fixed (429 self-heal plus token-aware pacing), after
which a smoke test recorded 12/12 usable with zero errors. The relevant
threat-to-validity lesson is that the "rate-limit attrition" is a property
of the *harness*, now corrected, not an inherent property of the free tier;
the write-up states this precisely rather than blaming the provider.

**Salvage does not manufacture the headline.** A reasonable worry is that
the 0% prompt-only baseline is an artefact of unparseable output. Adopting
a salvage-aware valid-JSON definition raises prompt-only VJ by 8.5 pp but
leaves SER at exactly 0% — the field names are still wrong. The headline
lift is real, not a parsing artefact.

**Exclusion rules were pre-registered.** Transport-error records with empty
responses were excluded under a rule fixed before data collection (§4.1),
not chosen post hoc to flatter the result, which guards against
exclusion-driven bias.

## 5.7 Implications for practice

The results support a concrete engineering recommendation. For agentic
systems that must emit schema-exact tool calls, teams should not reflexively
reach for the largest model. A small, cheap, open model with (a) the schema
placed in the prompt, (b) JSON-mode constrained decoding, and (c) a tiny
rule-based verifier with retry feedback reaches near-deterministic
schema-exactness at a fraction of the cost and within an interactive
latency budget. Where a provider's tool-use API enforces the schema in an
opaque server-side grammar, that grammar can become a *ceiling* the
application cannot lift — an important caveat for anyone treating a
frontier tool-use API as automatically the more reliable choice on
structurally complex schemas.

More broadly, near-deterministic tool-call structure is a prerequisite for
higher-level infrastructure — tool-call compilers, call parallelisation,
and typed tool registries — all of which assume the structure they consume
is exact. This work is evidence that the prerequisite is attainable cheaply.

## 5.8 Future work

* **Cross-family generalisation.** Repeat the depth study on a second and
  third SLM family (e.g. Qwen, Mistral) to test whether the constrained
  decoding + verifier stack behaves consistently across architectures, and
  whether the constraint-location argument holds against other providers'
  tool-use grammars.
* **Extend the long-context interaction to genuinely long contexts.** The
  `mid` row (~2.8k input tokens) is now complete and shows the verifier's
  SER recovery persists under context dilution (§4.3.4); the natural next
  step is a paid tier that lifts the 6,000 TPM ceiling, enabling both the
  originally intended 8k-token condition and the 32k cell the free tier
  cannot collect, testing whether the recovery still holds at frontier
  context lengths.
* **Fine-tuning as a fourth intervention.** LoRA/DPO on counterexamples
  mined by the harness, evaluated against the rule-based verifier, would
  test whether a learned corrector adds anything over the cheap rule-based
  one — and at what cost.
* **A verifier for closed-source grammars.** Since retry feedback cannot
  move a server-side grammar, future work could explore whether a verifier
  that *rewrites the tool schema presented to the API* (e.g. flattening a
  discriminated union into an explicit enum-plus-branches shape the grammar
  handles) can rescue the cases the current verifier cannot.
* **Promote tool selection to a first-class RQ** with a
  multi-tool-per-instance corpus, so cross-tool confusion under distractors
  becomes directly measurable rather than proxied.

---

*Numerical claims in this chapter are established in Chapter 4 and sourced
from the snapshots under `paper/`. Update any figure here only by updating
Chapter 4 first from the regenerated snapshots, then reconciling this
chapter's prose to match.*
