# VeriClaim evaluation

## Purpose and evaluation set

This note separates the deterministic decision evaluation from the optional local Ollama RAG runs. The four supplied synthetic claims were used while developing the system, so these results are development-set checks, not independent validation or evidence of performance on real claims.

The deterministic evaluator reads claim IDs from the synthetic dataset, runs the normal claim pipeline, and compares the outputs with `expected-results.json`. It checks the coverage decision, route, required clause citations, evidence-reference existence, technical failures, and a missing-estimate perturbation. Expected eligible amounts are compared only when defined; the four supplied expected-result records currently do not define an expected amount. Qualitative fraud labels are displayed but excluded from pass/fail because the benchmark does not define calibrated score thresholds or real fraud ground truth.

One supplied synthetic case is labelled low-risk in the expected results, while its recorded date and amount discrepancies trigger heuristic risk signals and contract clause C-04 calls for review. Treat this as an inconsistency in the supplied case/label, not as proof that the heuristic score is calibrated or that a fraud false positive has been measured. Keep the discrepancy visible in the report and demo; do not tune the score to force agreement with that label.

## Reproduce the deterministic checks

From the repository root in PowerShell, using the project virtual environment:

```powershell
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
& .\.venv\Scripts\python.exe -B -m vericlaim.evaluation --output-dir results/evaluation
& .\.venv\Scripts\python.exe -B -m vericlaim.scenario_audit --claim-id CLM-SYN-001 --output-dir results/scenario-audit
```

Each evaluation creates a distinct `run-*` folder containing `summary.json`, `cases.csv`, `report.md`, per-case outputs, and a perturbed-case output. The scenario audit writes its own report and artifacts. Use a new output directory for each run.

## Recorded deterministic results

The detailed recorded run is `results/evaluation/full-review/run-hcy5o2gs/`. It evaluated four claims and one missing-estimate perturbation.

| Check | Recorded result | What it means |
| --- | ---: | --- |
| Expected decisions | 4/4 | The four observed coverage/review decisions match the development labels. |
| Expected routes | 4/4 | The four routes match the development labels. |
| Decision evidence references that resolve in the EvidenceStore | 50/50 | All emitted reference occurrences in the evaluator's decision output point to existing evidence IDs. |
| Technical failures | 0/4 | No technical error was recorded in these four attempts. |
| Missing-estimate perturbation | Passed | A copied claim with its referenced estimate removed went to human review, cited the missing-estimate check, and did not gain a new fraud signal. |
| Scenario audit | 3/3 | Three recorded input perturbation scenarios passed; see `results/scenario-audit/full-review/run-u0l8px_v/report.md`. |

The four-case score is a match to this small development benchmark. It is not a statistically reliable estimate of future decision accuracy. The reference-existence check does not establish that every cited fact supports the conclusion; that is a separate check below.

The evaluator counts decisions, routes, referrals, citations, and failures using the full set of attempted cases. A missing or failed case is not silently removed from the denominator. Additional details about clause comparison and perturbation behavior are in the generated run report.

## Citation and RAG review

The latest saved local RAG run is `results/rag-eval-v4/`. Four calls using `qwen2.5:1.5b` completed; all four outputs have `contract_rag_status: guarded`.

- Expected contract clauses were retrieved for all four claims.
- Across the 16 clause assessments, 16/16 attached quotes match the source contract text and 16/16 assessment evidence-ID lists resolve in the EvidenceStore.
- A manual grounding review covered the six expected clause assessments. It checked whether the cited evidence established the factual premise, whether the clause text matched the source, and whether the explanation stayed within what those facts support. The reviewer marked 6/6 locally supported.
- This grounding review is qualitative, limited to six expected assessments on development data, and was not performed by an independent reviewer. It is not an automated semantic-support metric.
- Two of the 16 assessments were retained as direct Qwen interpretations; 14 were Python safeguards or fallback assessments. This is not an accuracy rate. `guarded` indicates safeguards/fallbacks were involved, not necessarily that an output failed.

These checks demonstrate retrieval, quote integrity, evidence-ID integrity, and a limited manual support review. They do not establish general semantic accuracy or performance on unseen claims. See `docs/requirements-audit.md` for the per-claim manual review and known data/label limitations.

## Observed latency

The figures below come from saved runs, not from a controlled benchmark. Both samples have only four claim executions; p95 is therefore not reported as a stable estimate. The run artifacts do not classify the measurements as cold or warm, and hardware/OS details were not captured with the results.

| Path | Sample | Mean | Median (observed p50) | Observed range | Timing boundary |
| --- | ---: | ---: | ---: | ---: | --- |
| Deterministic, no Ollama | 4 claim runs | 15.87 ms | 14.65 ms | 13.13–21.05 ms | Evaluator's monotonic timer around `run_claim`; includes the claim pipeline and its export, excludes starting the Python process. |
| RAG enabled, local Ollama | 4 claim runs | 11.48 s | 4.43 s | 4.20–32.84 s | `run-metadata.json` timer around the claim pipeline, including the RAG call and staged output serialization; excludes Python process startup and final file publication. |

The RAG sample contains one much slower run than the other three. The run artifacts do not establish why it was slower, so it should not be attributed to cold model loading without a controlled repeat. These values are indicative observations only; they are not service-level guarantees. The single missing-estimate perturbation took 13.81 ms on the deterministic path and is not included in the four-claim latency summary.

To produce a stronger latency result, repeat the same claims multiple times on the same recorded machine, report cold-start and warm runs separately, capture failures/timeouts, and collect enough samples before reporting p95. Keep deterministic and RAG-enabled measurements separate.

## Cost and runtime assumptions

RAG used a model served locally by Ollama. Under the assumption that inference stays local and no hosted API is called, the observed run has no per-request hosted-model API fee. This is **not** a claim that total operating cost is zero: electricity, hardware depreciation, and machine utilization were not measured. The deterministic path uses local code and also has no hosted-model request in the measured configuration; its compute and electricity costs were not measured either.

The saved artifacts do not record CPU/GPU model, RAM, operating-system version, Python patch version, Ollama version, energy use, or billing data. Capture those details and use an explicitly described method before publishing a reproducible hardware or cost estimate. Do not infer a monetary cost from latency alone.

## What this evaluation does not show

- Fraud precision, recall, F1, or a calibrated interpretation of the heuristic fraud score. The score is an explainable signal, not a fraud probability or proof.
- Independent validation: the four supplied claims were used during development.
- Generalization to real claims, other policies, other insurers, or unseen document layouts.
- Field-by-field extraction accuracy, image understanding, PDF/OCR performance, or audio processing.
- A robust RAG semantic-accuracy rate. Only six expected clause assessments received a manual support review, and most clause assessments used Python fallbacks.
- A reliable p95 latency, cold/warm comparison, hardware cost, or electricity estimate.

Keep these limits visible in the presentation and final report. Do not claim measures that the saved artifacts do not support.
