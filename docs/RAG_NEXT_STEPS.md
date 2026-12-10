# Contract RAG: teammate handoff and next steps

## Goal

Finish and validate the optional local contract-analysis step for VeriClaim. The LLM may explain retrieved policy clauses using claim evidence; it must never choose the claim decision, payout, fraud score, or review route. The deterministic pipeline remains authoritative.

## What is already in the project

- `vericlaim/contract_retrieval.py` loads the five synthetic contract clauses and retrieves clauses through deterministic keyword matching. This is lexical retrieval, not vector search.
- `vericlaim/contract_rag.py` sends retrieved clause text, claim evidence, and Python-computed checks to Ollama's `/api/chat` endpoint. The default model is `qwen2.5:1.5b`.
- Python computes policy-period, damage-consistency, estimate-minus-deductible, and history-evidence checks before the model call.
- The app validates the model's JSON, retrieved clause IDs, and evidence IDs. It attaches the exact source clause and source reference itself; the model does not supply quotations.
- The RAG result is added to the EvidenceStore behind the `--rag` flag. The normal decision engine still controls the final outcome.
- Setup and run notes are in `docs/contract-rag.md`.

## Known status and issues

- Llama previously returned a wrong policy-date interpretation. A Python safeguard rejected the conflict.
- Qwen previously paraphrased a requested quote. The implementation was changed so Python attaches the original clause text instead.
- A later RAG run returned `ollama_unavailable`, even though a Python GET to `http://127.0.0.1:11434/api/tags` returned HTTP 200 and listed Qwen. This confirms that the local Ollama tags endpoint was reachable at that time, but does not prove that the `/api/chat` request succeeded. The latest error handling includes underlying connection details; inspect the next full error before changing host settings.
- `tests/test_contract_rag.py` now has five offline tests for computed policy facts, missing-versus-present estimate wording, known C-04 risk signals, and handling omitted/unretrieved clauses. Ollama transport errors, full schema/validation branches, and RAG-enabled orchestration still need dedicated coverage.
- The latest four-case RAG run is saved under `results/rag-eval-v4/`; all four CLI runs completed with `guarded` status. Across 16 clause assessments, 2 were retained as LLM interpretations (C-01 on CLM-SYN-001 and C-02 on CLM-SYN-004); 14 came from Python safeguards. These are development cases, not independent validation.
- C-02 is now present in the CLM-SYN-004 RAG output and the model explains the mechanical-failure exclusion. C-03 correctly says the estimate is missing for CLM-SYN-002.
- CLM-SYN-004 has an unresolved rule/data conflict: C-04's recorded-risk fallback says the discrepancies require fraud review, while the deterministic decision and challenge label say automatic `not_covered`. Resolve or explicitly document the precedence before presenting this case.

## Work to finish

### 1. Confirm Ollama request behavior

1. Start Ollama and confirm `ollama list` shows `qwen2.5:1.5b`.
2. From the repository's `.venv`, confirm `/api/tags` and then make a small `/api/chat` request to the same `127.0.0.1:11434` host.
3. Run the project command below into a **new** output directory. Save the complete stdout and stderr if it fails, including the more detailed error reason.
4. Distinguish a tags/connectivity failure, HTTP error, timeout, invalid response, and model-generated output rejected by validation. Fix only the layer that failed.

```powershell
& .\.venv\Scripts\python.exe -B -m vericlaim `
  --claim-id CLM-SYN-001 `
  --output-dir results/rag-CLM-SYN-001-final `
  --rag --model qwen2.5:1.5b
```

### 2. Add offline RAG tests

Create `tests/test_contract_rag.py`. Use the existing injectable `completion` callback in `analyze_contract` so tests do not need Ollama. Cover at least:

- correct Python checks for the supplied claim: incident date inside the policy period, €1,850 estimate less €300 deductible equals €1,550, compatible damage at the supported level, and no history evidence;
- valid output, exact source clause attachment, and correct source reference;
- invalid JSON/schema, empty assessments, unknown or duplicate clause IDs, and unknown/missing evidence IDs;
- C-01 date/damage conflicts; C-04 conclusions when history evidence is absent; and C-05 missing policy/estimate citations or unavailable amount inputs;
- Ollama unavailable, HTTP error, timeout, and empty/invalid response handling;
- RAG disabled path and RAG-enabled orchestration, verifying the final decision is still produced by the existing decision engine.

### 3. Tighten factual validation

Review `_validate_assessments` in `vericlaim/contract_rag.py` against the actual contract wording and required evidence for each clause. In particular:

- Decide whether numeric amounts should be prohibited in LLM explanations or extracted and checked against the Python-computed value. The current prompt asks for the computed amount to be respected, but the validator does not verify numbers written in free text.
- Confirm which evidence IDs each clause genuinely requires, including estimate-availability evidence for missing-estimate cases.
- Make sure `unclear` remains available whenever required facts are absent, and that missing data is not converted into a negative finding.
- Keep model explanation separate from decision, fraud score, eligible amount, and route.

Prefer narrow deterministic checks and clear `unclear` results over adding more prompt text alone.

### 4. Verify schema, errors, and exports

- Confirm the EvidenceStore schema accepts the RAG output and rejects malformed output.
- Confirm a failed RAG call exits clearly and does not write a misleading successful RAG result.
- Confirm running without `--rag` still works and produces the same decision as before.
- Use a fresh output directory for each run, or explicitly use the project's documented overwrite option.

### 5. Run and document validation

After implementation, run the test suite in the project's supported Python environment:

```powershell
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests
```

Then execute the RAG command for the normal claim and at least one degraded case (for example, a missing estimate or insufficient evidence). Record the model name, command, pass/fail result, decision and route, retrieved clauses, validation outcome, and runtime. Keep generated outputs in new `results/` run folders.

## Completion checklist

- [ ] Qwen `/api/chat` behavior is confirmed from the project virtual environment, or the exact blocker is documented.
- [ ] Dedicated offline tests cover computed facts, validation safeguards, Ollama failures, and orchestration.
- [ ] Numeric and evidence requirements are checked deterministically or constrained out of model free text.
- [ ] Existing tests pass in the supported environment.
- [ ] Normal and degraded RAG runs are saved and reviewed against the source contract.
- [ ] Documentation clearly says retrieval is lexical and model explanations are not guaranteed correct just because format/citation checks pass.
- [ ] Teammate records the final changes and known limitations in the project handoff.

## Important boundary

This implementation is a small prototype over one synthetic policy. A successful structured response or valid clause citation only shows that the output passed mechanical checks; it does not prove the LLM interpreted the policy correctly. Human review remains necessary for ambiguous or unsupported conclusions.
