# VeriClaim project context for Gemini

Use this file as a starting context when reviewing or helping with the VeriClaim hackathon project. Verify the current repository state before proposing or applying changes; this handoff can become stale.

## Project goal

VeriClaim is a synthetic auto-insurance claim decision prototype. It should turn an incoming claim file into a traceable decision using structured evidence, relevant policy clauses, explainable risk signals, and human review when the evidence is incomplete or contradictory.

The original challenge describes three levels:

- **Base:** one input type, a simple decision, and some measurements.
- **Recommended intermediate:** two input types/modalities, a structured EvidenceStore, contract RAG with citations, a basic explainable fraud score, and at least one human-review case.
- **Advanced:** multimodal processing, parallel orchestration, a blind arbiter, a review portal, and an evaluation dashboard.

The team is targeting the recommended intermediate level. Do not imply that advanced features are complete unless the repository proves they are.

## Current project implementation

- Incoming claim manifests, references, and files are validated before processing.
- The system processes a structured claim form and a text repair estimate. Images are inventoried but not analyzed. PDF/OCR and audio processing are not implemented.
- A structured EvidenceStore records findings, evidence IDs, sources, and related clause assessments.
- Policy clause retrieval is deterministic lexical search over a small synthetic policy. It is not vector search.
- Optional contract RAG is enabled with `--rag` and uses a locally installed Ollama model. The model used for the latest recorded four-case evaluation was `qwen2.5:1.5b`.
- Python computes factual checks before the model call, including policy dates, damage consistency, estimate minus deductible, and whether history evidence is available.
- The application validates the model response and evidence IDs, and attaches exact clause text from the source itself. Safeguards can replace an unsupported or conflicting model interpretation with an `unclear` assessment.
- The final claim decision, route, fraud score, and amount remain controlled by the deterministic pipeline; RAG does not decide them.
- The system includes explainable heuristic fraud signals and at least one human-review path.
- The prototype is primarily CLI-based. No interactive review portal or evaluation dashboard is present.

## RAG status and recorded evaluation

The latest saved four-case RAG outputs are in `results/rag-eval-v4/`. The four runs completed and reported `contract_rag_status: guarded`.

- All required clauses listed by the supplied expected-results data were retrieved across the four cases.
- The 16 clause quotations match the source text, and the EvidenceStore IDs referenced by the assessments exist.
- A manual grounding review covered the six expected clause assessments. The review judged each locally supported by its cited facts. This is a qualitative review on development data, not an automated metric or independent validation.
- Two of the 16 assessments were retained as direct Qwen interpretations; the rest came from Python safeguards or fallbacks. This ratio is not an accuracy score. A guarded status indicates that safeguards or fallbacks were involved; it does not by itself mean the run failed.
- In a case with a missing estimate, the assessment identifies that the estimate is missing and routes the claim for human review.
- The RAG implementation is present and meets the basic structural goal of retrieval plus source-grounded citations. The quality and generalization of LLM interpretations are only partly demonstrated.

For setup and safeguards, read `docs/contract-rag.md`. For the full requirement comparison and evaluation caveats, read `docs/requirements-audit.md`. For current RAG limitations and rerun steps, read `docs/RAG_NEXT_STEPS.md`.

## Previously recorded checks

The project audit records these earlier verification results:

- 101 automated tests passed, including five offline RAG tests.
- The deterministic evaluation recorded four of four expected decisions and routes, 50 of 50 evidence references existing, and no technical failures.
- Three scenario-audit cases passed.
- These checks use supplied synthetic cases already used during development. They are development-set checks, not independent validation.

These are historical recorded results. Rerun them on the current branch before describing them as freshly verified.

## Known scope limits

- No analysis of damage images, PDFs/OCR, or audio.
- No large-scale contract corpus or semantic/vector retrieval; lexical search is adequate for the current small synthetic policy only.
- Observed latency is recorded separately for four deterministic runs and four RAG runs, but the samples are too small for a reliable p95 and cold/warm status was not captured. Hardware/electricity cost remains unmeasured.
- The supplied cases do not establish fraud precision, recall, F1, or generalization to real claims.
- The fraud score is heuristic and uncalibrated; describe it as a signal for review, not a probability or proof of fraud.
- A successful response or valid citation does not prove the explanation is semantically correct.

## Remaining work to prepare a submission

Prioritize submission requirements before advanced features:

1. Make the README sufficient for a clean checkout: supported Python version, installation, normal and degraded commands, output locations, architecture, and limitations.
2. Rerun tests, the four-case evaluation, and the scenario audit on the final integration branch; record exact commands and results.
3. Include a readable example decision output and the EvidenceStore schema/contract.
4. Review `docs/evaluation.md`, then rerun the evaluation on the final integration branch and capture machine/software details. For stronger performance claims, collect more controlled cold and warm runs; do not infer cost from latency.
5. Prepare the required 5–8 minute demonstration/presentation. Show a normal case, a degraded or review case, evidence IDs, clauses, decision, risk signals, and limits.
6. Complete the final PDF/report if required by the team submission plan, and update `SUBMISSION.md` only for deliverables that actually exist.
7. Check that the repository contains no secrets or real personal data and that the documented commands work from a clean checkout.

Image analysis, parallel multimodal orchestration, a review portal, and an evaluation dashboard are advanced scope. They are not necessary to claim the recommended intermediate level if the team accurately explains its implemented input types and limitations.

## Collaboration and Git notes

- The working branch used in the last documented audit was `BRANCH_SQUAD_XYZ`. Check the actual branch and commit before continuing.
- RAG implementation and RAG-specific evaluation are owned by the user; the teammate is working on non-RAG submission tasks. Coordinate before editing overlapping documentation or shared demo material.
- The latest local documentation edits may be uncommitted. Check `git status` before staging anything.
- Do not push, publish, delete generated outputs, or stage unrelated files without explicit instruction.
- Several untracked local result directories may exist. Inspect them and stage only outputs intentionally selected for the final submission.

## Guidance for Gemini

Start by inspecting `BRIEF.md`, `RESULTS_EXPECTATIONS.md`, `SUBMISSION.md`, `README.md`, the relevant `docs/` files, the current Git branch/status, and the actual code and result artifacts. Distinguish requirements from optional advanced scope, verify claims against current files, and report uncertainties instead of assuming a planned feature is implemented. Prefer small, reviewable changes and do not alter benchmark expectations or decision behavior without team agreement.
