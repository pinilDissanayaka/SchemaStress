# Chapter 2 — Related Work

The literature on structured generation, tool use, and agentic systems
converges on a single premise: reliability in real deployments is governed
less by semantic brilliance than by strict adherence to an agreed interface.
This chapter reviews that literature along seven threads — structured-output
brittleness (§2.1), constraint-aware decoding (§2.2), the formal limits of
JSON-Schema validation (§2.3), tool-use benchmarks and error taxonomies
(§2.4), verification and guardrails (§2.5), small language models as
specialists (§2.6), and the systems and alignment work that frame the
problem (§2.7–§2.8) — and then positions the realised contribution of this
thesis against the gaps they leave open (§2.9).

## 2.1 Structured output and its brittleness

Empirical studies of structured output consistently document brittle
behaviour under vanilla prompting: JSON becomes chatty, keys drift, and
required arguments go missing as contexts lengthen and tasks grow more
compositional, so that "mostly correct" is operationally indistinguishable
from "system-breaking" [1]. Practical information-extraction pipelines
respond with lightweight scaffolding — two-step prompting (emit the shape,
then the content) with local post-validation — and show that even modest
structure stabilises output fields without heavyweight retraining [4]. These
techniques help, but they do not by themselves guarantee schema-exactness
when the environment is noisy or the tool inventory is large, leaving a
persistent reliability gap exactly where production agents are most fragile.

## 2.2 Constraint-aware decoding

A complementary thread eliminates invalid continuations at generation time.
Grammar-guided approaches prune the token lattice to guarantee syntactic
well-formedness for classes such as JSON and function-call signatures [2],
while sampling formulations recast constraint satisfaction as guided
exploration that can be implemented efficiently at inference time [3].
Together they show that *shape* can be enforced without a large compute
budget or architectural change. Crucially, however, **syntactic validity is
not tool correctness**: a call can parse as JSON, and even validate against a
permissive grammar, while invoking the wrong function or omitting a
semantically required argument. This limitation is the hinge of the present
study — it is why constrained decoding is treated here as one layer of a
stack rather than a complete solution, and why the SLM's constrained-only
cell plateaus below 100% (Chapter 4).

## 2.3 JSON-Schema formalisation and validation limits

Formal analyses of modern JSON Schema clarify where the guarantees of a
validator begin and end: validators provide crisp assurances of *structural*
validity but do not adjudicate *semantic* adequacy, and certain schema
fragments carry non-trivial complexity implications for low-latency systems
[5]. This boundary directly motivates the study's three-layer metric
(valid-JSON → schema-exact → semantic; Chapter 3, §3.6) and its choice to
restrict the corpus to well-understood fragments. It also frames the RQ3
finding: a discriminated-union (`oneOf`) schema is exactly the kind of
structurally richer fragment where enforcement location becomes decisive.

## 2.4 Tool-use benchmarks and error taxonomies

As models increasingly call external tools, interactive benchmarks have made
their error modes visible and measurable. Stateful, conversational
evaluations reveal a recurring cluster of failures — misselected tools,
malformed or partial argument objects, and weak recovery once a chain
diverges — and highlight the compounded cost of small formatting mistakes in
multi-turn settings [6]. Error taxonomies sharpen the picture by separating
schema validity from task success and showing that format drift alone can
dominate failure rates in otherwise solvable tasks [7]. These benchmarks
establish *that* format drift matters; the present work complements them by
foregrounding schema-exactness as the primary outcome and stress-testing it
directly, and by contributing its own failure-mode taxonomy on both an SLM
and a frontier model (Chapter 4, §4.5).

## 2.5 Verification, self-critique, and guardrails

Self-critique mechanisms help with reasoning slips but do not reliably repair
schema violations; absent hard constraints or an external check, malformed
outputs still pass through to side-effecting tools [20]. Safety and systems
research reaches the same conclusion from another angle — structure
guarantees are part of the safety surface — and argues that guardrail
pipelines blending policy checks, structured validators, and veto models
must be cheap, composable, and observable [8], including in safety-critical
domains [22]. This literature makes a strong *qualitative* case for guardrails
but offers few *quantitative* studies of tiny verifiers that check tool
identity, argument presence and types, and minimal semantic plausibility
within a tight latency budget, or of where in the loop such a verifier should
sit. The rule-based verifier evaluated here (Chapter 3, §3.4.1) is a direct,
measured instance of that under-explored design point — and the RQ3 result
shows precisely when retry-based verification can and cannot work.

## 2.6 Small language models as specialists

Position papers and empirical reports argue that SLMs offer superior cost,
memory, and latency profiles for high-throughput or on-device agents —
advantages that become decisive when calls must be validated, retried, or
routed at scale [13], [14]. Data-centric training results further suggest
that carefully curated corpora and targeted objectives can close capability
gaps on narrow behaviours, turning SLMs into viable specialists rather than
generalists [15], [25]. The present study operationalises this thesis on a
single 8B model: it does not fine-tune, but it tests whether prompt-level
specialisation plus a cheap verifier is enough to make a small model
structurally reliable — and finds that it is (Chapter 4).

## 2.7 Systems architecture: registries, protocols, and tool-call compilers

Reference architectures for LLM-integrated software argue for typed tool
registries, strict adapters, and a single consistent format across
components; in this view a tool call is typed intermediate representation,
and any drift is a type error to be caught deterministically [9]. Surveys of
multi-agent frameworks and emerging interface protocols such as the Model
Context Protocol echo the same prescription — one-format specialisation
reduces cross-component impedance and failure cascades [10], [11], [12].
On the runtime side, LLM compilers that fuse or parallelise function calls
promise large latency wins, but only when the call surface is
deterministically parsable [16], [17]. This body of work supplies the
*why-it-matters*: near-deterministic structure is a prerequisite for the
compilation, caching, and parallelisation that make agent stacks
economical. Quantifying that systems payoff (crash-avoidance, recovery
churn, compiler throughput) is beyond the realised scope here and is left to
future work (Chapter 5, §5.8).

## 2.8 Light alignment and structure-first prompting

Alignment techniques are evolving toward lightweight, data-efficient methods
well suited to structural behaviours. Direct Preference Optimization and its
variants steer models toward preferred outputs using pairwise preferences
rather than a full RLHF stack, at modest compute [18] — an attractive path
for teaching structure-first behaviour and penalising near-miss formats. On
the prompting side, evidence for Pre-Structural Expression — declaring the
shape before the content — suggests it reduces cognitive load and format
drift under noise [19]. These methods were part of the originating
proposal's plan but, requiring training-grade GPU access, fall outside the
realised study; they are revisited as future work (Chapter 5, §5.8).

## 2.9 Positioning: the gap this thesis addresses

Taken together, the literature establishes the ingredients — constrained
decoding for syntax [2], [3]; validators for structure with known limits
[5]; guardrails for safety [8]; alignment for preference shaping [18]; and
SLMs for efficient specialisation [14], [15] — but leaves the integrated,
empirical question open: *can a small, specialised model paired with strict
decoding and a tiny verifier deliver near-deterministic schema-exact
compliance under realistic stress, and which lever produces that outcome?*
Existing studies validate pieces of the stack but do not offer a
stress-aware, open benchmark that foregrounds schema-exactness and isolates
each lever with pre-registered inference [1], [6], [7], [8], [9].

The realised thesis addresses a well-defined slice of that gap: it builds the
missing open benchmark (SchemaStress), runs the constrained-decoding and
tiny-verifier ablations with a pre-registered analysis, and — going beyond
the proposal's original framing — surfaces a mechanism the prior literature
had not isolated, namely that the *location* of constraint enforcement
(prompt versus provider API grammar) determines whether a cheap verifier can
close the residual gap. The alignment (LoRA/DPO), single-format-versus-multi,
and compiler-economics arms of the original agenda remain future work; what
this thesis contributes is the evaluation substrate, the decisive
decoding-and-verifier ablations, and the constraint-location finding that
reframes "use the biggest model for reliability" for structurally complex
schemas.

---

## References

[1] Y. Liu et al., "Are LLMs good at structured outputs? A benchmark for
evaluating structured output capabilities in LLMs," *Inf. Process. Manag.*,
vol. 61, no. 5, p. 103809, Sept. 2024, doi: 10.1016/j.ipm.2024.103809.

[2] N. Mündler, J. Dekoninck, and M. Vechev, "Constrained Decoding of
Diffusion LLMs with Context-Free Grammars," Aug. 13, 2025,
arXiv:2508.10111. doi: 10.48550/arXiv.2508.10111.

[3] E. A. Gonzalez, S. Vaidya, K. Park, R. Ji, T. Berg-Kirkpatrick, and
L. D'Antoni, "Constrained Sampling for Language Models Should Be Easy: An
MCMC Perspective," June 06, 2025, arXiv:2506.05754.
doi: 10.48550/arXiv.2506.05754.

[4] Y. Li, R. Ramprasad, and C. Zhang, "A Simple but Effective Approach to
Improve Structured Language Model Output for Information Extraction,"
Feb. 20, 2024, arXiv:2402.13364. doi: 10.48550/arXiv.2402.13364.

[5] L. Attouche, M.-A. Baazizi, D. Colazzo, G. Ghelli, C. Sartiani, and
S. Scherzinger, "Validation of Modern JSON Schema: Formalization and
Complexity," *Proc. ACM Program. Lang.*, vol. 8, no. POPL, pp. 1451–1481,
Jan. 2024, doi: 10.1145/3632891.

[6] J. Lu et al., "ToolSandbox: A Stateful, Conversational, Interactive
Evaluation Benchmark for LLM Tool Use Capabilities," Apr. 16, 2025,
arXiv:2408.04682. doi: 10.48550/arXiv.2408.04682.

[7] S. Kokane et al., "ToolScan: A Benchmark for Characterizing Errors in
Tool-Use LLMs," June 26, 2025, arXiv:2411.13547.
doi: 10.48550/arXiv.2411.13547.

[8] S. Han, S. Avestimehr, and C. He, "Bridging the Safety Gap: A Guardrail
Pipeline for Trustworthy LLM Inferences," Feb. 12, 2025, arXiv:2502.08142.
doi: 10.48550/arXiv.2502.08142.

[9] A. Bucaioni, M. Weyssow, J. He, Y. Lyu, and D. Lo, "A Functional
Software Reference Architecture for LLM-Integrated Systems," in *2025 IEEE
22nd International Conference on Software Architecture Companion (ICSA-C)*,
Mar. 2025, pp. 1–5. doi: 10.1109/ICSA-C65153.2025.00006.

[10] P. P. Ray, "A Survey on Model Context Protocol: Architecture,
State-of-the-art, Challenges and Future Directions," Oct. 2025.
doi: 10.36227/techrxiv.174495492.22752319.

[11] S. Wang et al., "Configurable Multi-Agent Framework for Scalable and
Realistic Testing of LLM-Based Agents," July 19, 2025, arXiv:2507.14705.
doi: 10.48550/arXiv.2507.14705.

[12] A. Yehudai et al., "Survey on Evaluation of LLM-based Agents,"
Mar. 20, 2025, arXiv:2503.16416. doi: 10.48550/arXiv.2503.16416.

[13] "SLMs vs LLMs: Small Language Models Vs. Large Language Models," ABBYY.
Accessed: Oct. 05, 2025. [Online]. Available:
https://www.abbyy.com/blog/small-vs-large-language-models/

[14] P. Belcak et al., "Small Language Models are the Future of Agentic AI,"
Sept. 15, 2025, arXiv:2506.02153. doi: 10.48550/arXiv.2506.02153.

[15] L. B. Allal et al., "SmolLM2: When Smol Goes Big — Data-Centric
Training of a Small Language Model," Feb. 04, 2025, arXiv:2502.02737.
doi: 10.48550/arXiv.2502.02737.

[16] S. Kim et al., "An LLM Compiler for Parallel Function Calling,"
*Forty-first International Conference on Machine Learning (ICML)*, June 2024.
[Online]. Available: https://openreview.net/forum?id=uQ2FUoFjnF

[17] S. Singh, A. Karatzas, M. Fore, I. Anagnostopoulos, and D. Stamoulis,
"An LLM-Tool Compiler for Fused Parallel Function Calling," May 07, 2024,
arXiv:2405.17438. doi: 10.48550/arXiv.2405.17438.

[18] W. Xiao et al., "A Comprehensive Survey of Direct Preference
Optimization: Datasets, Theories, Variants, and Applications," July 14,
2025, arXiv:2410.15595. doi: 10.48550/arXiv.2410.15595.

[19] X. Wei, "Low-Load Inputs, High-Structure Outputs: Empirical Evidence
for Pre-Structural Expression (PSE) in LLM Collaboration," Aug. 25, 2025,
SSRN 5405222. doi: 10.2139/ssrn.5405222.

[20] S. Huang et al., "CRITICTOOL: Evaluating Self-Critique Capabilities of
Large Language Models in Tool-Calling Error Scenarios," June 11, 2025,
arXiv:2506.13977. doi: 10.48550/arXiv.2506.13977.

[21] R. Matsuo et al., "Schemato — An LLM for Netlist-to-Schematic
Conversion," June 02, 2025, arXiv:2411.13899.
doi: 10.48550/arXiv.2411.13899.

[22] J. B. Hakim et al., "The Need for Guardrails with Large Language Models
in Medical Safety-Critical Settings: An Artificial Intelligence Application
in the Pharmacovigilance Ecosystem," Sept. 04, 2024, arXiv:2407.18322.
doi: 10.48550/arXiv.2407.18322.

[23] E. Alhazmi, Q. Z. Sheng, W. E. Zhang, M. Zaib, and A. Alhazmi,
"Distractor Generation in Multiple-Choice Tasks: A Survey of Methods,
Datasets, and Evaluation," Oct. 11, 2024, arXiv:2402.01512.
doi: 10.48550/arXiv.2402.01512.

[24] M. Moundas, J. White, and D. C. Schmidt, "Prompt Patterns for
Structured Data Extraction from Unstructured Text," 2024.

[25] DeepSeek-AI et al., "DeepSeek LLM: Scaling Open-Source Language Models
with Longtermism," 2024, arXiv:2401.02954. doi: 10.48550/arXiv.2401.02954.

[26] M. J. Gierl, O. Bulut, Q. Guo, and X. Zhang, "Developing, Analyzing,
and Using Distractors for Multiple-Choice Tests in Education: A
Comprehensive Review," *Rev. Educ. Res.*, vol. 87, no. 6, pp. 1082–1116,
Dec. 2017, doi: 10.3102/0034654317726529.

[27] W. Tan et al., "Process-Supervised Reinforcement Learning for
Interactive Multimodal Tool-Use Agents," Sept. 17, 2025, arXiv:2509.14480.
doi: 10.48550/arXiv.2509.14480.

---

*The reference list above is carried forward verbatim from the pre-registered
project proposal's bibliography; entries [21]–[27] support the corpus-design
and future-work discussions and are retained for the consolidated thesis
bibliography even where not cited in this chapter's narrative.*
