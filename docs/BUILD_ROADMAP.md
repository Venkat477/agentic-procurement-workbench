# Implementation status and remaining work

“In source” means implemented in this workspace. Automated coverage, live-service acceptance and production readiness are different claims. The acceptance matrix is maintained in [E2E_ACCEPTANCE_SPEC.md](E2E_ACCEPTANCE_SPEC.md); current validation summary is in [PROJECT_REVIEW.md](PROJECT_REVIEW.md).

## Immediate priority — P0: decision and classification models

Integrate **TypeSafe / Jev or OpenAI Decisions** for suitable decision/classification tasks across procurement, with reduced workflow latency as the objective. This is the next implementation workstream and is **not integrated today**. The scope includes an inventory of every decision site, request and capability routing, intake/evidence/requirement classification, supplier-role classification, and outcome/recovery decisions.

Deliver the inventory and baseline first, then a common adapter with provider-specific credentials, per-task contracts, abstention/fallback, trace metrics, shadow evaluation and measured rollout. Preserve deterministic calculations, evidence/approval gates and general-model generation. Provider selection and speedup claims require per-task quality and p50/p95 latency evidence, including fallback overhead. See [Decision Models Plan](DECISION_MODELS_PLAN.md) for scope, rollout and completion criteria; [E2E-18](E2E_ACCEPTANCE_SPEC.md#e2e-18--decision-model-routing-planned) is planned acceptance, not passing coverage.

## Implemented and covered locally

| Area | Implemented behavior | Evidence boundary |
|---|---|---|
| Dynamic workflow | Catalog-driven plans, binding/schema validation, one repair, bounded ready-step execution, fan-out joins and outcome-driven recovery | Deterministic model doubles; controlled worker ordering, failed/empty fan-out and replanning |
| Human review | Initial/changed plan approval, typed requirements and recipient gates, shortlist/RFP approval, saved-form revision and stop | Temporary SQLite checkpoints, stale/concurrent resume checks and pre-refactor checkpoint compatibility |
| Local laptop sourcing | Synthetic SOP, quote/history discovery, supported file normalization, independent qualification checks, TCO and shortlist explanations | Real fixture agents/tools in the regression suite; not live enterprise records |
| Generic procurement | Fixed clinical intake; dynamic questions for other categories; public search, vendor selection with demo emails, visible invitation shortlist, compliance-aware RFP and simulated distribution | Controlled category/recovery tests plus recorded clinical and packaging browser completions; those runs do not establish legal grounding or latest-build acceptance. See Project Review |
| Completion | Exact approved RFP/recipients and per-recipient receipts; missing evidence keeps the request open | Local simulated receipts; no supplier messages or orders |
| Buyer UI | Clickable welcome examples, aligned chat/composer, fixed collapsible navigation, progressive results, typed forms, linked evidence, research setup/status and saved-history recovery | DOM checks and earlier desktop Chrome observations, including three completed default examples, are recorded in [Project Review](PROJECT_REVIEW.md). The 2 December pass exercised happy/no-match/negative paths and found three corrected defects; clinical and packaging research remained blocked. See the current report for build and recovery boundaries. |
| Observability | Model/tool events, timing, available token/cost metrics, pinned versions, build identity and full conversation trace copy/export | API/DOM export checks and recorded live-run HTTP/SQLite parity; native clipboard readback was not verified. Cost rates are never guessed |
| OpenAI configuration | Settings save/remove, environment/`.env` fallback, explicit pre-planning failure and retained draft when missing | Resolver/API/DOM tests and fresh graph restore with a rotated synthetic key; no key in checkpoints/traces. Shared unencrypted owner-only file; fresh backend browser save/remove and live authentication are not established. |
| Modularity | Thin public runner; separate planning phases, workflow transitions, tool domains, catalog contracts and UI components | Full regression suite, unchanged catalog comparison, build/hash and source-bundle checks |

## Priority work before an operational demonstration

1. Extend the latest browser validation and the [recorded laptop, clinical and packaging journeys](PROJECT_REVIEW.md#recorded-browser-and-live-model-evidence). Address the recorded clinical wording issue; evaluate legal/source grounding, live failure/replan and dropped-stream recovery, mobile layout and accessibility. Prior successful completion does not establish these broader properties.
2. Restart the intended server build and verify `/api/health` before the demonstration. A test that creates a fresh graph instance is not an OS-process crash test.
3. Publish and execute the supplied `.github/workflows/check.yml`, inspect its actual results, and configure branch protection. The CI definition now exists; no remote CI pass or enforced release gate is implied. Add dependency locking and a repeatable deployment artifact before operational use.

## Integration and production boundaries

- **Enterprise data:** connect authorized SOP/MSA retrieval, a private asset directory, live vendor history and supplier graph services. Fixture-backed adapters are not those services. General PDF/Excel/OCR quote intake, artifact storage and category-independent offer evaluation are not implemented.
- **External actions:** connect an approved email/portal transport, response polling and ERP tools with durable idempotency and receipt reconciliation. Local distribution remains a simulation. IoT telemetry and supplier license/certificate verification require separate integrations.
- **Identity:** authenticate users and derive tenant/workspace authorization server-side. Editable request context and browser conversation IDs are not identity boundaries. Enforce grants at the remote Hub/tool boundary.
- **Durability:** use shared transactional ownership/checkpointing before running multiple workers. The current run guard is process-local; legacy clients can omit the interrupt token. A crash after an external action needs receipt reconciliation, not blind retry.
- **Contracts:** the validator supports the schema subset used by registered local agents. Human-gated fan-out is rejected. Additional remote schema features need explicit support or rejection and their own acceptance cases.
- **Context:** selected synthesis/research calls have character bounds; the full planner payload has no universal token budget. Conversation memory is a limited projection, not long-term user memory. Source results, events and checkpoint generations can accumulate. Introduce artifact references, soak tests and retention policy without removing pending approval/replay evidence. Cross-session preferences must wait for authenticated identity and explicit retention rules.
- **Research:** citation membership proves provenance, not legal truth or complete coverage. Queries are instructed to minimize private information; this is not comprehensive data-loss prevention. Public-source claims cannot prove supplier compliance or private asset ownership.
- **Observability:** define sensitive-field redaction, trace retention and per-user access. Langfuse/OpenTelemetry are not wired in; optional LangSmith tracing and the local trace UI are distinct. Remote Hub spans need an agreed observability envelope.

The catalog intentionally retains planner-disabled spend SQL, context-compaction and offline-ingestion prototypes. Their labels do not imply connected capabilities. Synthetic enterprise evaluation assets are retained for the documented acceptance gaps.
