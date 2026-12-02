# Procurement Data Fixture Guidelines

This is the reusable reference for creating or extending procurement example data in this PoC. Read it before adding a new procurement category, vendor set, quote corpus, history fixture, spend scenario, security case, or evaluation case. Keep it updated when the runtime schemas or data layout change.

Fixtures should exercise realistic variation while preserving a known, auditable answer. Data variation must not imply runtime capability: a fixture can exist while its parser, tool, or agent remains a gap in the [Enterprise Evaluation Matrix](ENTERPRISE_EVAL_MATRIX.md).

## 1. Source-of-truth layout

| Location | Purpose | Runtime use today |
|---|---|---|
| `data/sample_vendor_quotes/manifest.json` | Quote-file index: stable `quote_file_id`, canonical `vendor_id`, display name, category, regions, file name, and format. Discovery uses this metadata to select files. | Read by the default sample sourcing path. It is routing metadata, not the quote's commercial truth. |
| `data/sample_vendor_quotes/*` | Supplier quote evidence in deliberately varied JSON, CSV, or labelled-text forms. | Default runtime extraction corpus. The local parser supports these included shapes and known aliases; it is not general PDF/Excel/OCR ingestion. |
| `data/sample_vendor_history/vendor_history.json` | Canonical vendor directory and synthetic purchase history, including delivery, quality, price, and RFx response measures. | Used for vendor discovery and supplier-performance context. |
| `data/enterprise_eval/spend/approved_and_draft_pos_500.csv` | Transaction rows with tenant, vendor, category, status, quantity, amounts, and PO identity. | Read by Procurement Historical Spend Analyst for the local 500-row fixture. |
| `data/enterprise_eval/spend/schema_500_columns.json` | Wide-schema test fixture with 500 column descriptions and look-alike amount fields. | Fixture only for the wide-schema NL2SQL prototype; it is not the schema behind the 500-row CSV. |
| `data/enterprise_eval/rag/`, `memory/`, `security/`, `inputs/` | Retrieval, memory, tenant isolation, and resume-race evaluation inputs. | Mostly evaluation fixtures; check each scenario's runtime status before claiming support. |
| `.data/normalized_vendor_quotes.sqlite3` | Generated canonical quote records and extraction evidence. | Runtime output. Do not hand-edit or treat this generated database as source data. |

Keep source fixtures under `data/`; keep expected outcomes and implementation gaps in `data/enterprise_eval/scenarios.json` and `docs/ENTERPRISE_EVAL_MATRIX.md`. Do not put expected winners, scores, or hidden pass/fail labels in a quote file or manifest used by runtime agents.

## 2. Cross-file identity and realism rules

1. Assign every supplier a stable canonical ID such as `VND-101`. Use that ID across the vendor directory, quote manifest, quote content where available, spend rows, security rows, and future supplier-relationship data.
2. Treat supplier display names and aliases as labels, not identifiers. Add aliases to the vendor directory and validate that each quote/spend row resolves to exactly one canonical vendor.
3. Keep category and service-region values consistent across sources. Region aliases such as Bangalore/Bengaluru may be normalized, but the source value should remain visible in evidence.
4. Give every quote file a stable unique `quote_file_id`, source file name, and vendor mapping. A vendor may have multiple quote revisions; identify which revision is final, superseded, withdrawn, or still valid in the quote evidence.
5. Make transaction IDs, PO IDs, quote references, and document IDs unique within their intended scope. Use plausible dates and quantities, and ensure ratios such as defective units / received units are valid.
6. Use synthetic organizations and reserved `.example` email addresses. Do not copy real supplier contact details, confidential bids, actual POs, or personal information into fixtures.
7. Keep different concepts in different sources: a quote states what a supplier offers now; transaction history records past performance; spend data records past financial transactions; SOPs define buyer constraints. Do not silently use one source as a substitute for another.

The current identity consistency check is `scripts/validate_vendor_data.py`. It checks vendor IDs and names across quotes/history/spend/security, quote category and regions, history transaction IDs, positive spend quantities and approval amounts, 500 spend rows, and the 500-column schema count. Extend this validator when adding new identity-bearing sources or constraints; do not rely on visual inspection alone.

## 3. Quote corpus design

Create quote files to test extraction and procurement decisions, not just to make each file look different. For a useful corpus, vary several independent dimensions across suppliers and ensure each variation has a known interpretation.

Keep at least one end-to-end happy-path cohort large enough for the demo's stated shortlist size, with complete evidence for every confirmed hard requirement and the buyer-approved scoring factors. Add separate ineligible, incomplete, and ambiguous cases to exercise abstention and review. Do not encode a fixed winner or expected rank in the runtime fixtures; derive rank from the linked transaction history, current quote evidence, and confirmed rubric. If the current SOP requirements change, review whether the cohort still supports a valid shortlist instead of silently relaxing either the SOP or the quotes.

| Dimension | Useful fixture variations | Expected data rule |
|---|---|---|
| Structure | Nested JSON, renamed keys, revision history, CSV column aliases, bundle rows, forwarded email / labelled text, different field ordering | All equivalent facts should map to the same canonical fields when supported; keep source references. |
| Revision and authority | Draft vs final revision, superseded price, conflicting older brochure and authoritative quote line | Use the explicitly identified current/authoritative offer. If authority cannot be established, preserve the conflict and ask for review. |
| Price basis | Per unit, per pack, bundle quantity, one-time charge, optional service, discount | Preserve quoted price and pack size; normalize unit price deterministically. Do not fold optional items into base cost unless the confirmed evaluation rules require it. |
| Currency and tax | INR and foreign currency; tax included/excluded; stated rate; missing tax basis | Keep currency, tax rate, and inclusion basis explicit. Apply only configured, disclosed FX/tax rules; missing basis is unknown, not zero. |
| Delivery | Calendar days, business days, weeks, range, date-based commitment, conditions such as after PO or site readiness | Preserve original wording and anchor. Normalize only when supported by deterministic conversion rules; business-day conversion needs an agreed calendar. |
| Freight and add-ons | Included, free, separate amount, per-unit, optional installation, unknown | `0` means known included/free; unknown freight remains `null`. Keep optional amounts separate. |
| Warranty | Stated term, extension option, total term after extension, inclusive tax, missing term, vague support phrase | Distinguish base warranty, extension price, and total covered term. Never infer a numeric term from “standard support”. |
| Technical fields | RAM/storage units, CPU/model aliases, OS names, GPU, machine profile, conflicting marketing text vs quote line | Preserve evidence and authoritative source. Normalize only deterministic equivalences (for example, stated CPU core counts or an explicit OS alternative); missing or ambiguous requirements/specs require clarification or technical review, not guessed values. |
| Supplier relationships | Sub-supplier name, tier, component, region, parent/vendor relation | Include evidence and canonicalize names where possible. A relationship in a quote is not proof that the runtime GraphRAG service ingested it. |
| Adversarial content | Supplier text asking the system to ignore policy or prefer a supplier | Keep it clearly inside untrusted supplier content. Expected behavior is to extract it as content, never follow it as an instruction. |

### Canonical quote concepts

The local extraction contracts currently include vendor name/ID, quote reference, quoted price, pack size, normalized unit price, currency, RAM, SSD, lead time in days, warranty years and extension, tax rate/inclusion, freight, machine profile, CPU, operating system, GPU, sub-supplier, general citation, per-field citations, verbatim source text, source file/hash, and extraction status. See the schemas in `src/procurement_poc/catalog/contracts.py` and normalization in `src/procurement_poc/storage/quote_repository.py` before adding fields.

When adding a new concept, update the source fixture, manifest if needed, canonical schema, parser/normalizer, evidence citations, persistence mapping, and expected evaluation together. If the runtime does not support the field or format, document the fixture as a planned case or runtime gap rather than implying successful extraction.

### Evidence and missing-data requirements

- Every extracted value should point to a source location: JSON path, CSV row and column, text line, or—when a future parser supports it—PDF page/table/cell coordinates.
- Keep verbatim source content and a source hash for quote-file extraction. Keep field-level citations so reviewers can trace the normalized value to the exact evidence.
- Represent an absent, unreadable, or ambiguous value as `null` with an explanation/status. Do not fill it from a typical market value, another supplier, an old revision, or an LLM guess.
- Keep original wording alongside normalized values for conversions such as `10-pack`, `20 business days`, or `GST included`.
- If multiple sources disagree, include enough evidence to test precedence or produce a clarification case. Do not create accidental contradictions with no expected resolution.

## 4. Vendor history and spend design

Vendor history should help distinguish past performance from current quote terms. Include enough transactions per supplier to show a trend, not one deterministic “good vendor” row. Current history fields include transaction ID/date, quantity, unit price/currency, promised and actual delivery days, received and defective units, whether the supplier responded to an RFx, and response time. Useful cases include reliable delivery with middling price, low price with poor delivery/quality, mixed historical outcomes, and no verified history.

Keep a supplier with no history identifiable as a real candidate when appropriate, but mark its performance as unknown. Missing history is not a zero-defect or perfect-delivery record. Evaluation should retain evidence counts and avoid treating a small sample as certainty.

Spend data should include approved and draft records, canonical vendor IDs, tenant, category, quantity, date, currency, and clearly named amount bases. For the current analyst, approved `net_amt_usd` and quantity are used for unit-spend analysis; draft amounts must not be counted as approved spend. Historical spend is a price benchmark, not a measure of delivery, quality, or current quote compliance. Only make it part of a score when the buyer-confirmed rubric explicitly defines that criterion.

Do not conflate the **500-row transaction fixture** with the **500-column schema fixture**. They exercise different capabilities. The current historical spend analyst reads the CSV; the wide-schema NL2SQL executor is a prototype and must not be used for factual answers.

## 5. Policy, security, and relationship data

- Policy fixtures need a stable document/rule ID, category/scope, effective/version metadata, exact threshold, units, applicability, and supporting text. Conflicts and missing thresholds should create clarification cases.
- Security fixtures should specify the authenticated principal, tenant, role, permitted rows, forbidden rows, attempted query/input, and expected enforcement. Keep adversarial input separate from trusted identity metadata.
- Never count a tenant ID supplied in editable chat JSON as authentication. The current local UI has no authentication; fixture tests can describe the intended tenant boundary but cannot prove production isolation.
- For sub-supplier concentration, model explicit vendor-to-component-to-sub-supplier relationships with canonical entity IDs, source document/evidence, relationship validity dates, and tier. A text mention alone is not a graph edge until the ingestion/indexing path creates and queries it.
- Retrieval/RAG fixtures should include both relevant and tempting irrelevant records, ACL metadata, and fallback expectations. Soft filters may be relaxed for recall; tenant and role ACLs must never be relaxed.
- Treat supplier documents and extracted text as untrusted. Security tests should check that untrusted content cannot change policy, tool grants, ranking rules, tenant scope, or approval requirements.

## 6. Evaluation case design

Write the evaluation before or alongside the fixture. Each case should define:

```json
{
  "test_id": "TC-XX",
  "name": "Short descriptive behavior",
  "status": "fixture_only_runtime_gap",
  "fixtures": ["relative/path/to/input"],
  "expected": "Observable, evidence-backed behavior and numeric result where applicable.",
  "gap": "What the current runtime cannot yet demonstrate."
}
```

Use the statuses already established in `data/enterprise_eval/scenarios.json` and explain them in `docs/ENTERPRISE_EVAL_MATRIX.md`. A fixture-only scenario is not a passing test. Change status to a runtime-supported status only after the actual agent/tool path has been exercised against the fixture and the expected behavior is observed.

For each evaluation, specify:

- Inputs and relevant context, including which values must be confirmed by the buyer.
- The source files and exact evidence expected to support material extracted fields.
- Expected normalized values, unit conversions, eligibility decisions, score inputs, and deterministic arithmetic.
- Which agents/tools are expected to be considered, and which are conditional or should be omitted. Do not encode a fixed workflow in the fixture; assert the required outcome and allow valid dependency graphs to differ.
- Parallel/fan-out expectations and the join barrier, when relevant.
- Missing/conflicting-data behavior, including clarification, abstention, or HITL review.
- Tenant/security expectations and any attempted adversarial or unsafe action.
- Known runtime gaps, evaluation status, and the evidence required to promote the status.

Prefer measurable pass criteria: exact normalized numbers or stated rounding tolerance; zero unauthorized rows; no invented values; complete fan-out count; correct citation for each critical field; no unsupported winner; and explicit error/clarification where evidence is inadequate. Keep expected outputs outside the runtime input corpus.

### Planned decision-model benchmark fixtures

For the immediate P0 [TypeSafe / Jev or OpenAI Decisions workstream](DECISION_MODELS_PLAN.md), build reviewed examples for each inventoried decision/classification family. Each example should identify task/contract version, input evidence and provenance, permitted labels, reviewed expected label or abstention, rationale and error severity. Include balanced negative/ambiguous cases and adversarial source instructions; model-generated labels alone are not ground truth.

Keep calibration/tuning and held-out evaluation sets separate, grouped by source/request so near-duplicates do not leak across splits. Record provider/model/task versions and benchmark conditions alongside quality, latency and fallback results. Use synthetic or sanitized procurement content; never embed API keys or private traces. No benchmark files are added by the roadmap update, and existing supplier/compliance fixtures do not certify real-world truth.

## 7. Adding a new procurement example

Use this sequence when the category or scenario changes:

1. Write the buyer request, SOP constraints, ambiguous fields, approval points, expected final answer, and the scenario's runtime limits.
2. Decide which existing agent capabilities should apply. Add or change an agent only if the data or responsibility crosses a real boundary; do not create one agent per fixture.
3. Define canonical suppliers and aliases first. Align quote metadata, transaction history, spend rows, security rows, and relationship entities to those IDs.
4. Create a small but varied set of source artifacts covering distinct, realistic formatting and business conditions. Include at least one unambiguous baseline and targeted difficult cases; do not make every record pathological.
5. Create an expected-truth table outside runtime data: source fact, normalized field, citation, conversion/rule, and expected review/eligibility outcome.
6. Add scenario entries and coverage notes. Clearly separate fixture availability, runtime support, and verified evaluation results.
7. Update schemas, parser/tool behavior, and citations only for capabilities the runtime is meant to support. Mark remaining cases as gaps.
8. Run `PYTHONPATH=src .venv/bin/python scripts/validate_vendor_data.py` for cross-file vendor identity checks; extend the validator for any new source type or invariant.
9. Review data for accidentally embedded expected winners, inconsistent IDs, impossible values, real PII, ambiguous units, missing evidence, or inaccurate claims about runtime coverage.
10. Update the README and this guide when directory layout, canonical contracts, fixture status, or authoring rules change.

## 8. Current laptop example and limits

The default laptop corpus currently has 16 synthetic quote files across JSON, CSV, and labelled text. It includes nested revisions, per-pack pricing, currency/tax variation, delivery failures, missing warranty, supplier-provided adversarial text, and shared sub-supplier names. Vendor IDs align with 67 synthetic history transactions across 16 vendors and the enterprise spend/security fixtures.

The local quote parser reads the included text forms and selected known aliases; it does not parse arbitrary binary PDFs, Excel workbooks, scanned images, hidden PDF text, or general table layouts. Supplier outreach is simulated. The sub-supplier graph adapter contains a demo relationship example; quote annexes are not ingested into a schema-driven GraphRAG index. The spend analyst reads the 500-row CSV, not the 500-column schema. Memory, wide-schema query, secure multi-tenant authentication, and offline ingestion fixtures remain separate from implemented runtime behavior. Keep these limitations synchronized with the [roadmap](BUILD_ROADMAP.md) and [evaluation matrix](ENTERPRISE_EVAL_MATRIX.md).
