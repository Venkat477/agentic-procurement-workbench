# Capability catalog and honest scope

This inventory describes source behavior, not live-service certification. The runtime catalog is defined in [local registrations](../src/procurement_poc/catalog/local.py) and [generic registrations](../src/procurement_poc/generic_catalog.py). It contains 17 entries: 14 planner-enabled and three disabled prototypes. Workspace allowlists and request scope can reduce the available set further.

`available` means the local implementation is usable for its declared scope. `conditional` means inputs, approval or external dependencies are required. Neither label means production-ready or independently validated in a live deployment.

## Immediate planned capability: decision-model integration

**TypeSafe / Jev or OpenAI Decisions integration is the P0 next workstream, not a registered or connected capability.** Review every decision/classification site and migrate suitable bounded request routing, requirement/evidence classification, supplier-role and workflow outcome/recovery judgments. A common adapter, per-task provider evaluation, abstention/fallback, credentials and trace metrics are planned. The 17-agent catalog is unchanged. Deterministic scoring/validation, approval authority and open-ended generation keep their existing responsibilities. See [scope and acceptance](DECISION_MODELS_PLAN.md).

## Sample procurement capabilities

These nine entries are restricted to the declared laptop/computer sample scope. The catalog guard applies to downstream capabilities as well as intake; selecting a later agent cannot bypass category eligibility.

| Agent ID | Status | Implemented behavior / boundary |
|---|---|---|
| `sop_requirements_analyst` | Available | Extracts proposed requirements from local synthetic policy and buyer input; typed confirmation gate. Not enterprise SOP search. |
| `rfp_policy_architect` | Available | Builds the sample-policy RFP from confirmed requirements, rubric, sample MSA and selected recipients; final approval. Not legal document automation. |
| `vendor_discovery_history_analyst` | Available | Finds corpus quote files and synthetic vendor-history matches for the scope. Not a live vendor directory. |
| `supplier_outreach_coordinator` | Conditional | Checks final approval and exact recipient identities, then records simulated dispatch and receipts. No external message. |
| `vendor_response_intake` | Conditional | Pauses for buyer-supplied structured quote responses. No inbox, portal or response polling. |
| `vendor_bid_extractor` | Conditional | Reads the supported structured quote shape one item at a time. Not arbitrary document extraction. |
| `vendor_quote_file_extractor` | Available | Normalizes registered JSON/CSV/labelled-text sample files, retains evidence and persists records. Not general Excel/PDF/OCR parsing. |
| `compliance_tco_evaluator` | Available | Deterministic eligibility, commercial completeness, technical checks, TCO and disclosed ranking. Laptop rules only. |
| `award_advisor` | Available | Explains shortlist/exclusions and collects shortlist approval. The historical name does not mean an actual award is made. |

The corpus contains 16 canonical vendors, 16 quote records and 67 historical transactions. Discovery can select a subset; a fixture count is not a guarantee that all quotes qualify for a request. Supported technical normalization is lexical/bounded and preserves ambiguity. A broad OS family can match supported distributions; negated, optional or ambiguous claims remain under review.

Cost calculations preserve pack/unit evidence, explicit tax treatment, freight and priced warranty extensions. The sample FX table is **fixed demonstration configuration** (`USD 1.0`, `EUR 1.08`, `INR 0.012`, `GBP 1.27` to USD), not a current exchange-rate service. Business-day conversion uses a simple 7/5 approximation, not a regional holiday calendar. Missing commercial or history values cannot silently produce a complete weighted award score. Static shared-sub-supplier mappings are not GraphRAG or live supply-chain analysis.

## Generic procurement and spend

| Agent ID | Status | Implemented behavior / boundary |
|---|---|---|
| `procurement_spend_analyst` | Conditional | Read-only benchmark over the 500-row synthetic approved/draft PO CSV, filtered using supplied context. Price context does not silently change ranking; editable tenant context is not authenticated security. |
| `procurement_requirements_researcher` | Conditional | Public research, source-bound model response and typed buyer intake. Fixed clinical profile; dynamic fields for other categories. No enterprise asset directory. |
| `procurement_supplier_researcher` | Conditional | Cited invitation candidates, role evidence, unverified requirements and a buyer recipient-selection gate. Contacts without evidence stay unknown; delivery uses demo addresses. |
| `procurement_rfp_author` | Conditional | Rechecks applicability for confirmed scope, reconciles earlier claims, composes binding values and classified conditions, and presents final approval. Unresolved mandatory applicability blocks issuance. |
| `procurement_rfp_distribution` | Conditional | Generic endpoint using the approved document and exact recipients, with simulated receipts. No live outreach or offer collection. |

Public research uses OpenAI or Tavily, followed by bounded credential-free retrieval of selected public HTML/text pages. Summaries and citation-only URLs are discovery aids. Source IDs are finite choices from retrieved results; exact quote checks establish provenance but not authority, completeness, timeliness or legal entailment. Older text is retained when a refresh returns no text, with the original retrieval date disclosed. PDF-only, unreadable or blocked sources can leave genuine gaps.

Clinical sample logistics has ten versioned fields. Other categories have no category-specific safe defaults or scoring adapters. The model can ask poor questions or infer applicability incorrectly; strict response structure does not remove semantic error. The buyer must review supplied values, corrections and the final RFP.

## Prototypes retained deliberately

| Agent ID | Why it remains / what it cannot do |
|---|---|
| `spend_nl2sql_analyst` | Demonstrates schema pruning and a constrained synthetic query plan. Planner-disabled. No ClickHouse connection, robust SQL AST guard or general NL-to-SQL runtime. |
| `context_memory_compactor` | Demonstrates simple token estimation/truncation. Planner-disabled. It is not the graph's bounded evidence shaping or a long-term memory service. |
| `offline_sop_ingestion` | Placeholder with a demo status/entity count. Planner-disabled. It writes no search/vector/graph indexes; `demo_indexed` is not evidence of ingestion. |

They are registered, referenced by tests and documented enterprise scenarios, so they are not unused files. They are isolated in [agents/prototypes.py](../src/procurement_poc/agents/prototypes.py). The [enterprise matrix](ENTERPRISE_EVAL_MATRIX.md) labels fixture-only scenarios and partially implemented cases.

## Orchestration and platform boundaries

| Capability | Implemented | Missing / unverified |
|---|---|---|
| Catalog | Local contracts, grants, scope checks, pinned versions; remote HTTP client | Remote server, live remote acceptance and production tenant authorization |
| Planning | Structured goals, bindings, DAG validation, bounded repair and approval | Optimal plans, guaranteed model accuracy, arbitrary remote JSON Schema support |
| Scheduling | Bounded parallel ready tasks, fan-out, ordered joins, generations and safe-read recovery | Distributed worker leases, human-gated fan-out, external side-effect exactly-once execution |
| Recovery | Saved typed inputs, clarification/replan, retry/stop, fresh graph-instance restore | Complete OS-process crash matrix, multi-process resume ownership |
| Evidence | Source membership, quotes, missing-text handling and exact confirmed-value projection | Deterministic legal reasoning, universal semantic/numeric consistency |
| Memory | Local bounded conversation context and verified approval artifacts for allowed same-scope replans | Authenticated long-term user/tenant preferences and unlimited history |
| Observability | Local event APIs/UI, full conversation trace copy/export, build identity, available latency/tokens and configured price estimates | Automatic cost/rate discovery, full redaction, metrics backend or retention policy |
| UI | Clickable welcome examples, aligned chat/composer, fixed collapsible navigation, graph/progress, typed gates, candidate selection and saved-history recovery | File upload, production user management, comprehensive mobile/accessibility acceptance |
| Configuration | Write-only OpenAI key save/remove, environment/`.env` fallback, model connection test, missing-key request failure with retained draft, research provider/status | Shared unencrypted local key file; no authenticated per-user vault or Tavily key-entry UI. Live browser save/remove and authentication with the new backend remain unverified |

No paid purchase, supplier contact, contract, ERP write, telemetry integration, certificate validation or real supplier qualification occurs. See [requirements](POC_SPEC.md), [architecture](ARCHITECTURE.md) and [current validation](PROJECT_REVIEW.md) for evidence and remaining work.
