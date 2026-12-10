# Teammate tasks: finish the project outside RAG

> **Status refresh (2026-12-10):** this file began as a pre-integration task plan. The teammate's branch has since been merged locally into `BRANCH_SQUAD_XYZ` at `98a0388`. The merged branch has a Streamlit demo UI and a recorded 103 passing tests, 4/4 expected deterministic decisions/routes, and 3/3 scenario-audit checks. The 98-test UI/non-RAG notes and the performance run on `mustapha/non-rag-finalization` are historical snapshots; the UI runtime and performance benchmark were not rerun in the post-integration environment. Image analysis remains out of scope and is disclosed as a limitation. The final presentation/demo and any required PDF/report remain to be prepared.

## Ownership

**Saad owns the contract RAG implementation and its validation.** Please do not take over, rewrite, or block on the RAG code. Work on the items below independently; coordinate only where a final integration or shared demo needs the RAG command.

## Current project status

The core claim pipeline, EvidenceStore, deterministic clause retrieval, risk heuristics, arbitration, scenario audit, evaluation scripts, and Streamlit demo UI are present. The current limits are documented in `docs/requirements-audit.md` and `docs/evaluation.md`.

| Work item | Status on `BRANCH_SQUAD_XYZ` at `98a0388` |
| --- | --- |
| T1 - Verify pipeline | Complete in recorded checks: 103 tests passed; deterministic evaluation 4/4 expected decisions/routes, 50/50 existing references; scenario audit 3/3. These are development-set checks. |
| T2 - Second modality | Image analysis not implemented; the README and audit disclose this limitation. |
| T3 - Setup documentation | README and UI instructions are present; clean-checkout verification remains to be confirmed. |
| T4 - Evaluation and cost | Evaluation and performance notes exist. Performance timings are from the pre-integration commit and were not rerun at `98a0388`; local hardware/electricity costs remain unmeasured. |
| T5 - Demo and presentation | Streamlit demo UI is integrated and was interactively checked on the teammate's earlier environment. A fresh post-integration UI run and the 5-8 minute presentation remain. |
| T6 - Submission handoff | Submission cleanup, exact delivery-branch confirmation, and any required final report/PDF remain. |

The task descriptions below record the original plan. Use the status table above for what has since been completed or remains open.

The main unfinished submission work is multimodal evidence analysis, reproducible verification, a clear setup guide, measured performance/cost, and the final demo/presentation.

## Task schema / work breakdown

Use this table as the task plan. Complete the tasks in order where there is a dependency; RAG is explicitly outside this assignment.

| ID | Task | What to do | Deliverable | Done when | Depends on |
| --- | --- | --- | --- | --- | --- |
| T1 | Verify existing pipeline | Install dependencies; run non-RAG tests, normal claim, evaluation, and scenario audit; record versions and results. | Verification notes and fresh `results/` outputs. | Commands, pass/fail counts, and any blockers are recorded; RAG is not required. | None |
| T2 | Decide second-modality scope | Check whether image analysis can be added safely in the available time. If yes, add bounded image findings to EvidenceStore; if no, document the limitation honestly. | Image-analysis implementation **or** written scope/limitation in README and slides. | The system's image capability is accurately described and ambiguous findings are not treated as certain. | T1 |
| T3 | Finish setup documentation | Update the root README with environment setup, commands, output locations, architecture, modalities, and known limits. | Updated `README.md`. | A teammate can follow it from a clean checkout for the non-RAG workflow. | T1, T2 decision |
| T4 | Measure evaluation and cost | Record environment, repeated-run latency distribution, failures, cost assumptions, and what the evaluation cannot establish. | Evaluation/performance note with reproducible method and results. | Metrics include sample size and caveats; no unsupported cost or fraud-quality claims. | T1 |
| T5 | Build demo and presentation | Prepare the demo flow, fresh normal/degraded outputs, and a 5–8 minute presentation. | Demo script and presentation file. | A reviewer can see evidence, decision, risk signals, degraded handling, and limitations. | T1–T4 |
| T6 | Submission cleanup and handoff | Check secrets/personal data, update submission checklist, verify branch naming, and report changes to Saad. | Updated `SUBMISSION.md` and concise handoff summary. | Checklist matches the actual code and Saad has files, results, and remaining blockers. | T1–T5 |

**Task boundary:** Saad owns contract RAG code, Ollama troubleshooting, RAG tests, and RAG-specific documentation. The teammate may mention RAG in shared presentation material only after coordinating with Saad about whether it is validated and demo-ready.

## Priority 1 — Run and verify the existing non-RAG pipeline

1. Use the supported Python environment and install the pinned dependencies.
2. Run the existing test suite and evaluation without `--rag`.
3. Run the scenario audit and at least one normal and one degraded claim.
4. Record the exact commands, Python version, pass/fail counts, and output folder names. Do not report historical test counts as current until rerun.
5. Check that the decision and route remain deterministic when RAG is disabled.

Commands from the repository root:

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements-decision.txt
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-001 --output-dir results/teammate-normal
& .\.venv\Scripts\python.exe -B -m vericlaim.evaluation --output-dir results/teammate-evaluation
& .\.venv\Scripts\python.exe -B -m vericlaim.scenario_audit --claim-id CLM-SYN-001 --output-dir results/teammate-audit
```

Use fresh output directories for each run.

## Priority 2 — Improve or clearly scope the second modality

Images are currently inventoried but not analyzed. The challenge recommends an intermediate prototype that analyzes two modalities. Assess the time available and take one of these paths:

- **Preferred if feasible:** add a small, bounded image-analysis step for the synthetic vehicle-damage images. Save structured findings in the EvidenceStore with source references, model/method, confidence or uncertainty, and a clear limitation. Send ambiguous findings to human review. Use the provided VehiDE guidance only if the dataset is actually used, and record its license and setup.
- **If not feasible:** do not claim image understanding. Make the implemented modalities and text-only/image-inventory limitation explicit in the README and presentation, and explain the scope decision honestly.

Keep this work isolated from contract RAG. The image-analysis output should be evidence for the existing pipeline; it must not silently override deterministic decision rules.

## Priority 3 — Make setup and usage clear

Update the top-level `README.md` so a teammate or evaluator can start from a clean checkout. Include:

- supported Python version and dependency installation;
- one normal claim command and one degraded-case command;
- how to run tests, evaluation, and scenario audit;
- where each command writes its outputs;
- a short architecture/data-flow summary and the EvidenceStore's role;
- implemented modalities and known limits, especially that images are not analyzed unless that feature is completed;
- a link to `SUBMISSION.md` and the relevant evaluation/architecture docs.

Keep RAG-specific behavior and troubleshooting in `docs/contract-rag.md`; Saad owns that implementation and its detailed documentation.

## Priority 4 — Complete evaluation metrics

The existing evaluation covers four synthetic claims and a missing-estimate perturbation. These cases have already been used during development, so label the results as development-set checks, not independent validation.

Add a reproducible performance note covering:

- machine/OS and Python version;
- number of runs and whether they are cold or warm;
- end-to-end latency distribution, including p50 and p95 where the sample size supports it;
- failures/timeouts and whether they are included in latency summaries;
- an explicit cost estimate and its assumptions. If inference is local, distinguish zero per-request API fees from unmeasured hardware/electricity costs. Do not invent a cost number without a stated basis.
- what the current evaluation does **not** establish: fraud precision/recall/F1, semantic citation support, or generalization to unseen real claims.

Avoid presenting p95 from only four claim runs as a stable performance guarantee. If time permits, repeat the same pipeline enough times to show a useful distribution and state the sample size.

## Priority 5 — Prepare the demo and 5–8 minute presentation

Create a short demo script and presentation that follow `SUBMISSION.md`. Show:

1. the incoming synthetic claim and available evidence;
2. specialist outputs and the EvidenceStore evidence IDs;
3. the decision, route, cited clauses, amount, and explainable risk signals;
4. one degraded case, such as a missing estimate, that goes to human review;
5. which parts are deterministic versus probabilistic, what the prototype does not measure, and the supported modalities.

Use saved outputs from a fresh run. Clearly identify any RAG explanation as Saad's separate in-progress component unless Saad confirms it is validated and ready for the shared demo.

## Priority 6 — Final submission hygiene

- Check that no real personal data, credentials, local paths, or secrets were added.
- Confirm the README commands work from the repository root.
- Update `SUBMISSION.md` to reflect what is actually complete; do not tick items based only on planned work.
- Check the required team branch name before integration, as noted in `docs/SESSION_HANDOFF.md`.
- Summarize changed files, commands run, results, and remaining limitations for Saad.

## Suggested order

1. Run the existing non-RAG tests and pipeline; report blockers.
2. Decide whether image analysis fits the remaining time.
3. Finish README and measured evaluation details.
4. Prepare the demo and presentation from verified outputs.
5. Update the submission checklist and send Saad a concise completion report.

## Definition of done

- [ ] Existing non-RAG tests, evaluation, and scenario audit have been rerun and their results recorded.
- [ ] The second-modality scope is implemented or clearly disclosed as a limitation.
- [ ] A clean-checkout user can install and run the documented commands.
- [ ] Latency and cost are reported with method and assumptions.
- [ ] A normal and degraded demo are ready, with a 5–8 minute presentation.
- [ ] Submission checklist and limitations match the actual code.
- [ ] Saad has a summary of changes and any remaining blockers; RAG ownership remains with Saad.
