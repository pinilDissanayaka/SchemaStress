# Abstract

Agentic software systems depend on language models emitting tool calls that
validate exactly against an agreed JSON Schema: a single wrong field name,
missing argument, or malformed structure halts the pipeline before any
useful work is done. This thesis asks whether a **small language model
(SLM)**, surrounded by cheap guardrails, can reach near-deterministic
**schema-exact** tool-call compliance — and, when it cannot, *where* the
binding constraint actually lives.

We build **SchemaStress**, an open evaluation harness over a corpus of 40
JSON-Schema tool definitions across 8 application domains (400 instances per
experimental cell, including near-synonym and distractor confound variants),
and use it to evaluate a cumulative intervention stack — prompt-only,
constrained decoding (JSON mode with the schema in the prompt), and
constrained decoding plus a ~300-line rule-based verifier with retry
feedback — on Llama-3.1-8B (via Groq), with Claude Haiku 4.5 (via Anthropic
tool-use) as a stronger-model headroom anchor. The analysis plan, including
hypotheses, exclusions, bootstrap intervals, and a mixed-effects model, was
pre-registered before the bulk of the data was collected.

The results are decisive. On the SLM, schema-exactness rises from an
effectively **zero** baseline under prompt-only, to **93.5%** under
constrained decoding, to **100.0%** once the rule-based verifier is added
(all at no stress; pre-registered tests reject the null at
p ≈ 10⁻¹⁵⁵ and p = 1.4 × 10⁻⁷, and every leave-one-domain-out fold
survives). The recovery is robust under long-context stress: as intervening
context grows, raw constrained decoding falls to 87.5% while the verifier
holds at 99.8%, so the guardrail's contribution *grows* from +6.5 pp to
+12.3 pp — it matters most where the raw model is weakest. The verifier
costs a mean of well under one retry per instance.

The study's most substantive finding is a **mechanism, not a scoreboard**.
The same verifier that lifts the SLM to 100% does nothing for the frontier
model (Haiku: 79.2% → 80.0%, not significant). Haiku's failures are
concentrated entirely in the eight schemas using top-level discriminated
unions, which its tool-use API accepts in an unwrapped form its
*server-side grammar* treats as valid — and which the verifier's retry
feedback, travelling through the user message, cannot move. The SLM has no
such ceiling because its constraint lives in the prompt as ordinary text
that the verifier can amend. This yields the thesis's central claim: *a
cheap rule-based verifier is most effective when the schema constraint lives
in the prompt rather than the provider's API grammar; the location of
constraint enforcement matters more than the capability of the model behind
it.* Total cloud spend was \$0.77.

The work delivers an open, reproducible benchmark and a concrete engineering
recommendation for agentic systems: for schema-exact tool calling, a small,
cheap, open model with the schema in its prompt and a tiny rule-based
verifier reaches near-deterministic compliance — and can be *more* reliable
than a frontier tool-use API on structurally complex schemas, precisely
because it exposes a surface the guardrail can act on.
