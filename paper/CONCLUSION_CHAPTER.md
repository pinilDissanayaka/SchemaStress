# Chapter 6 — Conclusion

This thesis set out to determine whether a small language model, surrounded
by cheap guardrails, can produce near-deterministic schema-exact tool calls,
and — where it cannot — to locate the binding constraint. It answered the
question through **SchemaStress**, an open, pre-registered evaluation harness
over 40 JSON-Schema tool definitions across 8 domains, applied to a
three-level decoding stack on Llama-3.1-8B with Claude Haiku 4.5 as a
frontier headroom anchor.

## 6.1 Summary of findings

The evidence supports three conclusions.

**Constrained decoding is transformative and cheap.** On the SLM,
schema-exactness rose from an effectively zero prompt-only baseline to
93.5% simply by placing the schema in the prompt and enabling JSON mode —
no fine-tuning, no larger model, no provider-specific tooling. The
pre-registered H1 test rejected the null on both models at astronomically
small p-values and survived dropping any single domain.

**A tiny rule-based verifier closes the residual gap on the SLM, and holds
under stress.** Adding a ~300-line deterministic verifier with typed retry
feedback lifted the SLM from 93.5% to 100.0% at no stress
(H2-Llama: z = 5.13, p = 1.4 × 10⁻⁷), at a cost of well under one retry per
instance. The recovery did not weaken as intervening context grew: under
long-context stress the raw constrained model fell to 87.5% while the
verifier held at 99.8%, so the guardrail's contribution *grew* from +6.5 pp
to +12.3 pp. The stack meets the project's ≥95–98% schema-exactness target,
and exceeds it under both stress levels.

**Constraint location beats model capability.** The same verifier did
essentially nothing for the frontier model (Haiku: 79.2% → 80.0%, not
significant). Haiku's failures concentrated entirely in the eight schemas
with top-level discriminated unions, which its tool-use API accepts in an
unwrapped form its server-side grammar treats as valid — a shape the
verifier's retry feedback, delivered through the user message, cannot move.
The SLM had no such ceiling because its constraint lives in the prompt as
ordinary text the verifier can amend. Hence the central claim: *a cheap
rule-based verifier is most effective when the schema constraint lives in
the prompt rather than the provider's API grammar; the location of
constraint enforcement matters more than the capability of the model behind
it.*

## 6.2 Contributions

The thesis delivers (i) an open, reproducible, pre-registered benchmark and
harness centred on schema-exactness; (ii) empirical evidence that a small,
cheap model with prompt-level constraints and a tiny verifier reaches
near-deterministic compliance; (iii) a characterisation of that recovery
under long-context stress; and (iv) the constraint-location mechanism, which
reframes the common "use the biggest model for reliability" heuristic for
structurally complex schemas. Total cloud spend was \$0.77.

## 6.3 Limitations and future work

The findings are bounded by a deliberately narrow, depth-over-breadth
design, detailed in Chapter 5 and recorded as deviations from
pre-registration in Chapter 3 (§3.9): a single SLM rather than a
cross-family panel; long-context evidence capped at the realised `mid` level
(~2.8k input tokens) because a 32k request is structurally uncollectable on
the free tier; a rule-based rather than learned verifier; and an inferred,
not documented, account of the frontier API's grammar behaviour. The most
valuable extensions follow directly: repeating the study across SLM families
and against other providers' tool-use grammars; extending the long-context
interaction to genuinely long contexts on a paid tier; adding the
originally proposed light-alignment (LoRA/DPO) and systems-economics
(tool-call-compiler) arms; and exploring a verifier that *rewrites the tool
schema presented to a closed API* to rescue the discriminated-union cases
the current verifier cannot.

## 6.4 Closing remark

Near-deterministic tool-call structure is a prerequisite for the
higher-level infrastructure — tool-call compilers, call parallelisation,
typed tool registries — that makes agentic systems economical, all of which
assume the structure they consume is exact. This work is evidence that the
prerequisite is attainable cheaply: for schema-exact tool calling, a small,
inexpensive, open model with the schema in its prompt and a tiny rule-based
verifier reaches near-deterministic compliance, and can be *more* reliable
than a frontier tool-use API on structurally complex schemas — precisely
because it exposes a surface the guardrail can act on. Reliability, in the
end, is a property of the stack, not of the model in isolation.
