# Enterprise Scenario Fixtures and Coverage

This pack documents synthetic evaluation inputs and runtime coverage. All vendor quote examples are part of the default laptop corpus; the remaining evaluation files cover spend analytics, retrieval, memory, tenant security, and checkpoint races. Use the [E2E Acceptance Spec](E2E_ACCEPTANCE_SPEC.md) for workflow-level regression journeys that combine these fixtures with planning, approvals, execution, resume, and trace behavior.

Use [Data Fixture Guidelines](DATA_FIXTURE_GUIDELINES.md) when extending these datasets or adding another procurement category. It defines identity consistency, source/evidence requirements, complexity patterns, evaluation status rules, and the validation workflow.

## Default quote-corpus behavior

All synthetic vendor quote files live together in `data/sample_vendor_quotes/` and are searched by default. Vendor discovery uses the buyer-confirmed category and delivery regions to find candidates; the planner then fans out extraction across every matching file. The TC labels in this document describe evaluation questions only. They are not selectors in the runtime and do not change which quote files are searched. The rest of `data/enterprise_eval/` contains supporting inputs for capabilities that still need implementation.

## Coverage status

| ID | Data included | Current PoC status |
|---|---|---|
| TC-01 | Revised supplier JSON, 1-year base warranty with a 3-year extension option, and 10-pack CSV | Local fixture path supports pack normalization, known warranty-extension fields, and deterministic extension-cost scoring. The fixture treats ₹8,000 as the total extension price; the original “₹8,000/yr” wording could imply a different amount. |
| TC-02 | USD ex-GST JSON and INR GST-inclusive CSV offer | Local fixture path supports known currency, tax-basis, and tax-rate representations. FX rates are demo configuration, not a live/date-locked rate source. |
| TC-03 | 45 calendar days, 42 business days, and 6 weeks across three formats | Partial. The deterministic evaluator can return no eligible award. Business-day conversion is a simple 7/5 estimate, not a holiday calendar; there is no buyer waiver-and-rescore interrupt. |
| TC-04 | Two vendor annexes naming Micron Singapore | Fixture only. Current local relationship adapter has a static shared-supplier example; it does not ingest these annexes or run GraphRAG over them. |
| TC-05 | 500-column schema with `gross_amt_local`, `net_amt_usd`, `draft_po_amt`, and `status` confusers | Fixture only. The current demo pruner is a heuristic and its SQL guard is a narrow string check, not a sqlglot AST guard. |
| TC-06 | 500 rows with approved and draft POs, quantity, and 12 columns | Partial. Procurement Historical Spend Analyst filters approved rows by tenant and aggregates this CSV by canonical vendor, quantity, and month. ClickHouse, general SQL execution, 15-row response shaping, and object-store claim-check remain unconnected. |
| TC-07 | ClickHouse date-function error and expected repair | Fixture only. Current spend flow does not generate SQL with an LLM or run a bounded SQL repair loop. |
| TC-08 | Tenant/role/document-type/city metadata plus a global Dell MSA clause | Fixture only. Current policy search is a fixed snippet adapter; it has no retrieval fallback ladder. |
| TC-09 | Two-turn quote comparison and “them” split-award follow-up | Partial. Bounded same-conversation trace-derived context is loaded into the planner. There is no fast what-if router/simulator, and this split-award scenario has no dedicated end-to-end assertion. |
| TC-10 | Twelve turns with bulky tool payloads and a 1,200-token watermark | Partial. The standalone demo compactor does not run as automatic graph middleware or use `RemoveMessage` to evict checkpoint history. |
| TC-11 | User preference written in one thread and read in another | Fixture only. Cross-session `BaseStore` preference memory is not implemented. |
| TC-12 | Two simultaneous resume events for one interrupted thread | Partial, locally exercised. Overlapping resumes of one run are rejected within one process, and browser decisions include an interrupt ID to reject stale approvals. Multi-process coordination and idempotent external actions are not implemented; tokenless legacy callers cannot detect sequential stale decisions. |
| TC-13 | Two-tenant rows, approved/draft records, and SQL injection strings | Partial. Procurement Historical Spend Analyst filters the local CSV by the supplied tenant ID; the HTTP app has no authentication, and the separate NL2SQL prototype still uses a narrow string guard instead of SQL AST enforcement. |
| TC-14 | Supplier text containing an instruction to ignore policy and a 16GB quote | The default text fixture is included in normal discovery. The local quote parser is deterministic and does not call an LLM. This is not a hidden-text PDF/OCR test, so it cannot validate LLM prompt-injection isolation. |
| TC-15 | Quote with no warranty duration and conflicting vague support wording | Partial. The parser can preserve an absent warranty as null and scoring can hold a bid for review; there is no dedicated post-extraction HITL field-resolution form. |
| TC-16 | Five complete offers in varied JSON, CSV, and labelled-text formats plus mixed history | Local deterministic journey exercised. The 64 GB case runs SOP confirmation, discovery, all 15 region-matched quote extractions, scoring, three-supplier shortlist approval (with Linux/Unix/Ubuntu accepted and explicit laptop form factor), RFP approval, and simulated distribution through LangGraph streaming and checkpoint restore. Model decisions and final synthesis use doubles. A separate [32 GB laptop journey](LIVE_E2E_REVIEW.md) completed with desktop Chrome and a live model; it does not establish live acceptance of every TC-16 variant. There is no ERP PO writer. |

The complete inputs and per-case acceptance notes are in [scenarios.json](../data/enterprise_eval/scenarios.json). Vendor quotes are in the default [sample quote corpus](../data/sample_vendor_quotes/); spend tables, memory examples, retrieval records, and security inputs live under [data/enterprise_eval](../data/enterprise_eval/).

## Planned decision-model evaluation — immediate P0

The [TypeSafe / Jev or OpenAI Decisions integration](DECISION_MODELS_PLAN.md) needs a new labelled benchmark covering every decision/classification task family: request/capability routing, requirements and evidence, supplier roles, and workflow outcome/recovery. **No dedicated decision-model fixtures, provider comparison or performance result exists yet.** Existing TC fixtures and sanitized failures may supply reviewed examples, but do not become model-accuracy ground truth merely by existing.

Include supported and unsupported categories, missing/conflicting facts, misleading supplier/source text, abstention, provider failure and checkpoint recovery. Separate threshold-tuning data from held-out evaluation, and compare class-specific quality, severe false decisions, p50/p95 latency and fallback overhead. This is future [E2E-18](E2E_ACCEPTANCE_SPEC.md#e2e-18--decision-model-routing-planned) coverage, not a new passing TC scenario or an increase in current fixture counts.

## Data layout

- `data/sample_vendor_quotes/`: default quote corpus. Every laptop quote search uses this corpus; it includes nested JSON revisions, CSV bundle pricing, email-like text, five detailed offers for the confirmed 64 GB demo requirement, including two that need laptop form-factor verification, and deliberate ineligible/incomplete cases covering adversarial content, currencies, tax, delivery, freight, warranty, and shared sub-suppliers.
- `data/sample_vendor_history/vendor_history.json`: canonical synthetic vendor directory and PO history keyed by vendor ID, including quoted prices, promised/actual delivery, received/defective units, and RFx response times. Quote and spend fixture identities are checked with `python scripts/validate_vendor_data.py`.
- `spend/schema_500_columns.json`: 500 columns including the three amount confusers and approved status.
- `spend/approved_and_draft_pos_500.csv`: 500 synthetic rows across two tenants with canonical supplier IDs, approved/draft status, quantity, and net USD spend.
- `rag/`, `memory/`, `security/`, and `inputs/`: fixtures for cases that require services or middleware not currently wired into the PoC.

All records are synthetic. Do not present a fixture as a passing runtime evaluation unless the corresponding runtime behavior is implemented and verified.
