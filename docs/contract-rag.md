# Local contract RAG

The optional RAG mode reuses the existing lexical clause search. It sends structured claim facts, Python-computed checks, and retrieved contract clauses to Ollama. The model explains the clauses; the application attaches the exact source text and its reference. Python checks the policy period, damage consistency, amount after deductible, and availability of history evidence. If a model interpretation conflicts with a computed check, the application replaces that clause result with `unclear` and records a `guardrail_events` entry. Other clause analyses and the deterministic claim decision continue.

## Configuration

1. Start Ollama at `http://127.0.0.1:11434`.
2. Check installed models with `ollama list`.
3. The default model is `qwen2.5:1.5b`. Override it with `OLLAMA_MODEL` or `--model`.
4. Override the default endpoint by setting `OLLAMA_HOST`.
5. The local request timeout is 10 minutes to allow model loading and generation on CPU.

## Run in PowerShell

From the repository root, after installing project dependencies:

```powershell
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-001 --output-dir results/rag-CLM-SYN-001 --rag
```

To select another installed model:

```powershell
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-001 --output-dir results/rag-CLM-SYN-001 --rag --model gemma3:4b
```

The `contract_rag` field is added to `evidence-store.json`. An interpretation that fails a safeguard or has missing/unknown evidence references becomes `unclear`, has `origin: "python_guardrail"`, and sets the overall status to `guarded`. Unretrieved clause IDs are ignored and recorded; retrieved clauses omitted by the model are marked `unclear`. Connection failures and invalid JSON remain explicit errors.

## Limits and safeguards

- Retrieval remains lexical, and the small contract clauses are kept whole. A vector index is unnecessary for the current five clauses.
- The model explains retrieved clauses. It cannot change the fraud score, claim decision, amount, or route.
- The response JSON is validated. Clause IDs must have been retrieved, and source quotations are attached from the original text.
- A valid quotation does not guarantee a correct explanation. Review ambiguous findings against the contract during the demo.
- `--rag` is optional; the deterministic local path still works without Ollama.
