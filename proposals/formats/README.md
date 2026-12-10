# Format v1 adopté

These are hand-built format examples from CLM-SYN-001 source inputs, not pipeline results or measured performance. No expected-results file was used. EvidenceStore validates against the unmodified official schema. Decision confidence 0.9 is illustrative, not calibrated. Extraction confidence 1.0 means an exact transcription of these supplied synthetic text fields, not that the underlying declaration is true. Images have not been analyzed in this example.

## Handoff
1. Input pipeline reads claim, matching policy and repair document. Preserve policy_id, incident date/type/description, declared amount, damage areas, estimate amount/date and deductible in evidence attributes. For damage comparison, keep the original incident description at `ev-form-incident.attributes.incident.description` and put only the estimate's own parts at `ev-pdf-estimate.attributes.damage_areas`. Keep evidence from conflicting sources independently.
2. Extractor returns the official EvidenceStore shape. Until risk and consistency are evaluated use consistency.status=ambiguous and issues=["analysis_pending"]. The required fraud.score may be initialized to 0, but this is a placeholder, not a completed assessment. The code orchestrator must block arbitration until risk, contract retrieval and audit are complete. Track completion outside the store in orchestration state.
3. Contract retrieval adds relevant clauses as source_type=contract, with attributes.clause_id and exact clause text. Fraud and consistency modules update the store. Validate again.
4. Final arbiter accepts ONLY the validated, enriched EvidenceStore. No file paths to open, raw claim, raw policy, or expected-results input. source_ref is provenance only.

## Evidence conventions
- Required official keys: claim_id, domain, evidences, fraud, consistency.
- IDs are unique within a claim and match ^ev-[a-z0-9-]+$.
- The bundled repair-estimate.txt is a synthetic document placeholder categorized as pdf by the demo manifest. Set attributes.document_format=text/plain; do not claim actual PDF parsing or OCR.
- source_ref uses a repository-relative file plus JSON Pointer where relevant. Contract #C-01 etc. denotes a logical clause locator.
- fraud.signals and consistency.issues MUST remain arrays of strings. Risk entries use a stable code, an explanation and, when evidence is available, a final bracketed list of existing evidence IDs.
- For missing files, create a form evidence recording the manifest/presence check, with attributes.check_type=file_presence, expected_path and exists=false. An unlisted mandatory document can be recorded with a manifest completeness check. Cite this evidence and C-03; missing evidence alone must not increase fraud risk.

## Risk and consistency checks

`assess_risk` validates the official schema before and after processing and returns a deep copy. It reads these v1 evidence roles and checks their source types.

| Check | Fields | Finding and contribution |
| --- | --- | --- |
| Dates | Form `attributes.incident.date` and PDF `attributes.estimate_date` | `ESTIMATE_BEFORE_INCIDENT` adds 0.5 when the estimate strictly predates the incident. Both dates must be valid calendar dates in `YYYY-MM-DD` format. |
| Amounts | Form `attributes.estimated_amount_eur` and PDF `attributes.amount_eur` | `MATERIAL_AMOUNT_MISMATCH` adds 0.3 when the absolute gap exceeds both EUR 500 and 20% of the estimate. Amounts must be finite, nonnegative numbers. Booleans are invalid. A zero estimate produces `RISK_ZERO_ESTIMATE` with no contribution from this rule. |
| Policy association | Form and policy `attributes.policy_id` | Different nonempty identifiers produce `RISK_POLICY_ID_MISMATCH` with zero contribution. |

The roles are `ev-form-incident` (`form`), `ev-pdf-estimate` (`pdf`) and `ev-contract-policy` (`contract`). Missing evidence, an unexpected source type or an absent or invalid required field produces a quality issue with zero contribution. Each contradiction appears in both `fraud.signals` and `consistency.issues`. The score is the sum of the triggered weights, each counted once, capped at 1.0. These are uncalibrated prototype choices made by the team. The score measures the triggered rules. It carries no probability interpretation or routing threshold.

For these checks, `inconsistent` takes precedence when a contradiction is found. Otherwise, an unavailable check, a zero estimate or a mismatched policy gives `ambiguous`. The remaining cases give `consistent`. Images, the meaning of descriptions and claim history are outside this module's checks.

The module owns `fraud.score`, `fraud.signals` and the status of its consistency checks. It accepts the initial score of 0 with empty signals or a prior result made up of its two reserved signal codes with the matching score. Any other score or signal producer causes an explicit `fraud_conflict`. Each call replaces its own issues and signals and consumes the `analysis_pending` placeholder. Other issues and additional object fields are preserved. Later producers must coordinate any combined status or score outside this module.

## Decision conventions (format v1)
- decision: covered | not_covered | human_review.
- route: automatic | human_review | fraud_review.
- needs_human_review is true exactly when route is human_review or fraud_review; these routes use decision=human_review until adjudicated.
- fraud_score: number in [0,1], copied from the finalized store. The risk checks above define the prototype score.
- fraud_signals: copy finalized store fraud.signals.
- eligible_amount_eur: nonnegative number for a resolved decision, null while review is pending. For covered cases apply max(0, eligible repair amount - deductible); for denied cases use 0. No currency conversion is implied.
- confidence: minimum confidence of the cited evidence, capped at 0.8 for automatic decisions and 0.5 for review. This conservative prototype convention has no calibrated probability interpretation.
- citations contains ONLY existing evidence IDs, including contract evidence IDs. Clause labels C-01 etc. appear in reasons[].clause_ids and must match attributes.clause_id of cited contract evidence.
- reasons: objects containing code, text, evidence_ids and clause_ids. Each factual decision assertion must be supported by cited evidence. Build explanation from these validated reasons so it adds no unsupported assertions.
- errors: array of objects with code, message and evidence_ids; use architecture codes invalid_input, low_quality, extraction_failed, citation_invalid, needs_human_review as appropriate. Never publish a decision with invalid citations; repair/revalidate or return a controlled error for review.

## Checks before accepting output
Official schema validity; unique evidence IDs; all references exist; clause references match cited contract evidence; claim IDs agree; risk fields match store; enum/range checks; route/review consistency; eligible amount arithmetic. JSON Schema alone cannot prove citation support or cross-reference validity: add code checks and evidence-support tests.

## Damage consistency

`assess_damage_consistency(store)` returns a validated copy with the optional derived result at `consistency.damage_check`. It contains `status`, independent `observations.declared` and `observations.estimate`, source `evidence_ids`, the applied `rule`, a human-readable `reason`, `unchecked_dimensions` and `limits`. An empty declared `sides` list records that no side was established. This result uses existing proof IDs and does not add source evidence. Risk retains ownership of `fraud`, `consistency.status` and `consistency.issues`.

The rule normalizes case, accents and word separators. Its explicit French and English vocabulary recognizes lateral, front and rear impact phrases. It maps front and rear doors and front wings to the lateral zone with their named side. Front and rear bumpers map to the front and rear zones respectively. For example, `left_front_door` and `portière avant gauche` both map to lateral/left. Keep unknown parts in the extracted list so the comparison can report them. The rule supports a single comparable zone; ambiguous phrasing, mixed zones or unknown parts lead to `insufficient`.

`compatible` requires positive agreement on the general zone. A lateral impact and a left door can agree at that level while the declared side and the correspondence of individual parts remain unverified. `contradictory` means explicit opposite sides in the same comparable lateral zone, with a single comparable side on each source. An omitted part or a zone with no comparable declaration is insufficient evidence for a contradiction. The result describes agreement between sources. Causality, fraud and image inspection are outside this comparison.

## Final arbitration

`arbitrate(evidence_store)` uses only the supplied store and the official schema validator. It reruns the risk checks in memory and compares `fraud`, `consistency.status` and `consistency.issues`. A pending or stale risk result raises `risk_not_finalized`. A clean zero score can be identical to an initial zero, so this comparison verifies the results against the evidence at call time. Provenance of the upstream run and completion of contract retrieval and audit remain the orchestrator's responsibility.

The prototype applies the following order.

1. Missing essential information, an unmatched policy or an invalid or out-of-period date leads to human review. A collision also needs an established `collision_damage` guarantee.
2. An explicit declaration of mechanical failure without collision with usable C-02 supports automatic exclusion for the prototype's collision damage scope. The supported descriptions are “engine failure without a collision”, “mechanical failure without a collision”, “panne moteur sans collision” and “panne mécanique sans collision”, ignoring case, spacing and final periods. Engine damage alone is insufficient. A competing incident type, a positive `incident.collision` flag or an unresolved issue outside the date/amount checks blocks automatic exclusion. Date and amount signals remain visible when an exclusion is established.
3. Material contradictions without an established exclusion lead to fraud review if C-04 is available, or human review otherwise. The signals describe discrepancies.
4. Remaining evidence gaps or ambiguity lead to human review, citing C-03 and an existing presence check when applicable. Cases outside the implemented incident types also go to human review.
5. Automatic collision coverage requires C-01, C-03 and C-05, consistent risk checks, a usable estimate, a valid deductible and a compatible damage comparison. The arbiter computes that comparison directly from the original evidence in memory, independently of any supplied `consistency.damage_check`. An insufficient or contradictory comparison leads to review and explains the limitation. A compatible comparison supports the coverage reason alongside the other required checks.

Clause evidence must be of type `contract` and have an unambiguous `attributes.clause_id`, with the same nonempty text in `claim` and `attributes.text`. An upstream producer is responsible for the provenance and correct transcription of clauses. The arbitrator computes the covered amount in Decimal as the estimate less the deductible, floored at zero and rounded half up to cents. It checks that this amount can be represented at cent precision in the output, assembles the explanation from the cited reasons and calls `validate_decision`. A decision with no citable proof raises `no_citable_evidence`.

## Next integration check
Teammate produces an EvidenceStore with the agreed attributes. Mustapha enriches it with clauses, risk and consistency, then returns a decision. Test arbitration with raw files inaccessible. Test examples are a format agreement only, not a replacement for running the four cases and one perturbation.
