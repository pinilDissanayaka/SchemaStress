# Chapter 1 — Introduction

## 1.1 Motivation

Software agents have become the connective tissue of modern products: they
call APIs, orchestrate workflows, and manipulate external tools on a user's
behalf. In these settings semantic quality is necessary but **structural
fidelity is existential**. A tool call is a contract with a downstream
runtime, and one extra character, a swapped key, or a drifted tool name can
halt execution, corrupt state, or trip a safety interlock. Production
pipelines fail not only when a model *misunderstands* an instruction, but
far more often when the output *violates the expected schema* for a tool
call.

This thesis therefore treats **schema-exactness** — the property that a
model's output validates against the precise, agreed JSON Schema and tool
signature — as the primary reliability target for agentic systems, rather
than the weaker notion of "valid JSON" or the looser notion of a
semantically plausible answer.

Two developments make this target both pressing and tractable. First,
tool-call **compiler runtimes** that fuse or parallelise function calls, and
**typed tool registries** that treat a call as typed intermediate
representation, can only optimise what they can parse with certainty; at
production scale even a 1–2% schema-error rate translates into frequent
pipeline aborts, retries, and manual fallbacks that negate the throughput
they promise. Raising schema-exactness from "good" to *near-deterministic*
is thus the difference between a system that can be compiled, cached, and
parallelised and one that cannot. Second, **small language models (SLMs)**
have become credible deployment targets — lower latency, smaller footprint,
and far cheaper per call — which is decisive for high-throughput or
on-device agent loops, *provided* they can be made structurally reliable.

The natural question follows: if an organisation needs a model that always
emits one specific tool-call format, can a small, cheap model surrounded by
hard constraints and a tiny verifier match — or beat — a general, expensive
model on the one metric that matters most for reliability, namely
schema-exactness at low cost and tail latency?

## 1.2 Problem statement

Prior work establishes the ingredients but not the integrated answer.
Constrained decoding can guarantee *syntax* but not *semantics*; JSON-Schema
validators clarify *structural* limits but not tool correctness; and model
self-critique improves reasoning without ensuring format fidelity.
Tool-use benchmarks have catalogued error taxonomies, but rarely couple
schema-exactness with the systems-facing behaviour that decides whether a
pipeline degrades gracefully or collapses. The central problem this thesis
addresses is whether a small, specialised language model, augmented with
strict decoding constraints and a tiny rule-based verifier, can deliver
**≥95–98% schema-exact tool-call compliance** — including under realistic
long-context stress — and, just as importantly, *which lever produces that
outcome and why*.

## 1.3 Research questions and scope

The originating proposal set out an ambitious five-part agenda spanning
decoding constraints, tiny verifiers, light parameter-efficient
fine-tuning (LoRA/DPO), single-format specialisation, and systems economics
across several models. Under the project's real constraints — no local GPU,
a \$50 budget, and hosted free-tier inference — the study was **deliberately
narrowed to a depth-over-breadth design** on a single SLM (Chapter 3, §3.9
records this and the other deviations from pre-registration). The realised
thesis answers three research questions:

- **RQ1 — Constrained decoding.** To what extent does constrained decoding
  (JSON mode with the schema in the prompt) raise schema-exactness over a
  prompt-only baseline?
- **RQ2 — The tiny verifier.** Does a small rule-based verifier with retry
  feedback close the residual gap left by constrained decoding, and does
  that recovery hold under long-context stress?
- **RQ3 — Constraint location.** Where is the schema constraint actually
  enforced — in the model, the prompt, or the provider's API grammar — and
  does that location determine whether the verifier can help?

The proposal's remaining arms — light alignment (LoRA/QLoRA + DPO),
single-format-versus-multi-format specialisation, and the tool-call-compiler
systems economics — are **out of scope** here and are set out as future work
(Chapter 5, §5.8). They require training-grade GPU access and a broader model
panel the project did not have.

## 1.4 Contributions

This thesis makes four contributions:

1. **An open evaluation harness, SchemaStress.** A reproducible benchmark of
   40 JSON-Schema tool definitions across 8 domains with confound variants,
   a three-level decoding stack, a long-context stressor, and a three-layer
   metric (valid-JSON, schema-exact, semantic) — pre-registered and released
   with raw records and analysis scripts (Chapter 3).

2. **Evidence that cheap guardrails make a small model near-deterministic.**
   On Llama-3.1-8B, schema-exactness rises from ~0% (prompt-only) to 93.5%
   (constrained) to 100.0% (constrained + verifier) at no stress, meeting the
   ≥95–98% target with the full stack (Chapter 4).

3. **A characterisation of the SER recovery under stress.** The verifier's
   recovery is not fragile to context length; it *grows* from +6.5 pp to
   +12.3 pp as intervening context increases, because the raw constrained
   signal degrades while the verifier does not (Chapter 4, §4.3.4).

4. **The constraint-location mechanism.** A clean, reproducible dichotomy
   showing that the same verifier rescues the prompt-resident SLM stack but
   not the API-grammar-resident frontier stack, yielding the central claim
   that the *location* of constraint enforcement matters more than model
   capability (Chapters 4–5).

## 1.5 Thesis structure

Chapter 2 reviews the literature on structured generation, constrained
decoding, JSON-Schema formalisation, tool-use benchmarks and error
taxonomies, verification and guardrails, small language models, and the
systems and alignment work that frame the study. Chapter 3 sets out the
methodology: the corpus, models and providers, the decoding methods and the
rule-based verifier, the stress condition, the outcome measures, the harness,
the pre-registered analysis plan, and the deviations from it. Chapter 4
reports the results against the three research questions, with the
failure-mode taxonomy, the latency and cost profile, and an explicit account
of what the run did not measure. Chapter 5 discusses the principal findings,
develops the constraint-location claim, states limitations and threats to
validity, and gives implications for practice and directions for future
work. Chapter 6 concludes.
