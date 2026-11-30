# Agentic Procurement Workbench: requirements and scope

## Purpose

Build a chat-based procurement copilot on a reusable, catalog-driven workflow engine. For each request, discover permitted Agentic Hub agents, use the configured LLM to define a goal and observable completion criteria, plan and execute a dependency graph through LangGraph, review progress conversationally, and return a grounded response. The orchestration must not contain a fixed procurement sequence or request-type switch; additional domains should be supported by registering their agent/tool capabilities and schemas.

This document defines the intended product behavior. See [Implementation Flow](IMPLEMENTATION_FLOW.md) for runtime detail, [E2E Acceptance Spec](E2E_ACCEPTANCE_SPEC.md) for regression scenarios and change-specific quality gates, [Build Roadmap](BUILD_ROADMAP.md) for what exists in the current workspace versus what remains, [Enterprise Evaluation Matrix](ENTERPRISE_EVAL_MATRIX.md) for scenario fixtures and current coverage gaps, and [Data Fixture Guidelines](DATA_FIXTURE_GUIDELINES.md) for reusable data-authoring rules.

Requirements are not evidence of implementation. The status tables below separate implemented local behavior from partial/proposed capabilities. Live model quality, legal interpretation and browser/deployment acceptance are reported separately in [Project Review](PROJECT_REVIEW.md).

## Functional scope and implementation status

| ID | Requirement | Current implementation / limitation |
|---|---|---|
| FR-01 | Capture an unstructured procurement outcome and relevant context | Chat/CLI and structured JSON context; no upload UI |
| FR-02 | Discover and filter capabilities with fixed contracts/grants | Local catalog plus remote client; workspace allowlists, prototype exclusion and request-scope checks; no authenticated enterprise workspace |
| FR-03 | Generate a goal, criteria and typed dependency graph | Configured structured-output model, binding/schema/DAG checks and bounded repair; model plan quality not guaranteed |
| FR-04 | Approve the exact graph before execution | Initial and changed plan gates; rejection stops; local approval identity is not authenticated |
| FR-05 | Execute dependency-ready work concurrently | Bounded workers, per-item fan-out, ordered joins and generations; human-gated fan-out is unsupported |
| FR-06 | Confirm policy-derived and missing buyer inputs | Typed forms with evidence and saved values; local synthetic SOP, clinical profile and dynamic generic intake |
| FR-07 | Evaluate sample quotes with reproducible calculations | Supported JSON/CSV/text normalization, technical checks, TCO/history and disclosed ranking; no general document parser or cross-category scoring |
| FR-08 | Explain shortlist and exclusions | Per-quote evidence/checklist, incomplete/history distinctions and shortlist approval; no automatic award |
| FR-09 | Research generic requirements and recipients | OpenAI/Tavily adapters, public source text, invitation selection and demo addresses; candidates remain unqualified |
| FR-10 | Preserve explicit buyer constraints and mandatory applicability | Confirmed-value projection, source-bound references, immutable unresolved claims and auditable tentative corrections; semantic legal truth is not deterministic |
| FR-11 | Prepare and approve final RFP for confirmed scope/recipients | Separate mandatory conditions, buyer requirements, optional recommendations, supplier response evidence and research audit |
| FR-12 | Complete approved distribution with evidence | Exact document/recipient checks and per-recipient simulated receipts; no actual email or portal transmission |
| FR-13 | Support new supplier responses | Registered structured-input gate and extraction shape; no inbox, file upload or automated response collection |
| FR-14 | Recover from missing facts, failure and incomplete outcomes | Bounded repair/research, retry/stop, saved-input revision, generation-aware replan and plan approval |
| FR-15 | Restore state and show trace/history | Local SQLite, current-gate restoration, usage/failure/build evidence and bounded conversation context; no multi-user security or complete crash proof |
| FR-16 | Configure models and role guidance | Local persisted settings/profile edits; schemas/grants/lifecycle flags are immutable through profile editing; provider compatibility varies |
| FR-17 | Provide historical spend context | Synthetic 500-row CSV analysis; no ClickHouse or general live SQL execution |
| FR-18 | Support future enterprise integrations | Agent/Hub extension contracts exist; live retrieval, GraphRAG, ERP, identity, object storage, telemetry and certificate verification are not connected |

## Non-functional requirements and gaps

| ID / area | Current safeguard or design | Unmet target / evidence limit |
|---|---|---|
| NFR-01 Correctness | Deterministic schema/reference and procurement checks; explicit unknowns; regression suite | Does not prove semantic completeness or real supplier/legal facts |
| NFR-02 Human control | Required plan/input/result gates and approved-recipient binding | Authenticated approver identity, separation of duties and corporate authorization absent |
| NFR-03 Durability | SQLite checkpoint/trace stores; resource closure and contention tests | OS-process crash matrix, backups/restore tooling and multi-process durability not fully validated |
| NFR-04 Concurrency | Default 20 tasks, bounded 1–128; default 100 fan-out items; complete joins | Not a distributed queue; no throughput or latency SLA/benchmark |
| NFR-05 Bounded work | Default 32 plan steps; default continue/stop every eight replans (bounded 1–50); bounded repair | No end-to-end cost cap or guarantee of eventual completion |
| NFR-06 Input/resources | HTTP body ≤2 MB; model/reviewer payload bounds; inventory ≤100 records | No comprehensive rate limiting, resource isolation or soak-test evidence |
| NFR-07 Public fetch safety | Public-address checks, pinned resolution, credential-free reads, 5-second timeout, 256 KiB body limit, bounded redirects/text | Not a general secure crawler; PDF/OCR and inaccessible content unsupported |
| NFR-08 Security/identity | Fixed catalog grants, scope validation, trusted-memory injection checks | No sign-in, server-authenticated tenants, production RBAC or malicious-runtime sandbox |
| NFR-09 Confidentiality | Credentials normally supplied by environment; local state/export exclusions | Plain local databases, rich trace payloads, external prompts, no comprehensive redaction or DLP |
| NFR-10 Isolation | Single-process same-run mutation guard and browser interrupt token | Legacy tokenless clients and multiple processes lack complete coordination |
| NFR-11 Observability | Events, model/tool results, available latency/tokens, optional configured price estimates, process build ID | Missing provider usage stays unknown; no central metrics/traces backend or cost guarantee |
| NFR-12 Maintainability | Generic controller, domain capability modules, fixed contracts, typed tests and review rules | Python dependency ranges are not a complete reproducibility lock; schema support is a defined subset |
| NFR-13 Portability | Source-checkout Python 3.11+; standard browser UI; editable install | Windows, packaged-wheel assets and production deployment unverified |
| NFR-14 Usability/accessibility | Buyer-oriented messages, typed controls and DOM tests | Real browser/mobile layout and comprehensive accessibility acceptance remain open |
| NFR-15 Versioning | Run manifest pins model/catalog/policy/tool labels and schemas; build identity exposes changed source | Not an immutable deployment snapshot or guarantee all old versions remain available |
| NFR-16 Retention/audit | Local history and explicit evidence/approval records | No authenticated audit assurance, retention schedule, trace purge UI or encrypted archival |
| NFR-17 Availability | Explicit errors and bounded retry for supported failures | No HA, health SLA, offline fallback model or guarantee public sources become accessible |
| NFR-18 Quality gates | Required local regression/review workflow and GitHub Actions definition | A CI file does not imply a successful remote run or enforced branch protection |

## Assumptions and exclusions

- One trusted operator runs a local source checkout, with synthetic/non-sensitive data and compatible installed model integrations.
- Public research and LLM use require external access and credentials; providers receive relevant data and may charge for usage. A custom model endpoint does not redirect the public search endpoint.
- The buyer supplies actual missing business facts and reviews the result. Public examples never establish private site ownership, availability, protocol safety or an exhaustive inventory.
- Procurement quote/history/spend data are synthetic. Recorded research may contain public third-party excerpts and model mistakes; it is not authoritative policy.
- Approval and history are PoC workflow evidence, not a signature, legal advice or production authorization record.
- Default sourcing ends at approved simulated distribution. Explicit research-only/shortlist-only/draft-only goals can stop earlier; the system does not place orders or execute contracts.
- Fixture-only enterprise scenarios, disabled prototypes and desired production controls must not be presented as implemented capability. See [Capabilities](CAPABILITIES.md) and [Roadmap](BUILD_ROADMAP.md).

## Runtime invariants

| Area | Required behavior |
|---|---|
| SOP requirements and thresholds | Extract requirements from applicable SOPs with supporting source evidence. The buyer can confirm or correct them. Missing or conflicting values pause for clarification; the system does not guess. |
| Workflow and agent selection | Compose a request-specific graph only from agents permitted by the current workspace policy. Different SOP evidence or requirements may produce different graphs. |
| Tools | Use registered tools with fixed schemas and grants bound to approved agents. The planner cannot invent tools, connectors, permissions, or executable code. |
| Execution | Run only the approved graph with bounded parallelism, persisted state, and progress events. Pin workflow, catalog, policy, and tool-policy versions to each run and preserve them across resume. |
| Procurement calculations | Use deterministic arithmetic and buyer-confirmed values, thresholds, rubric weights, and business constraints. Missing values stop dependent calculations. |

## Buyer experience

1. A buyer starts or selects a conversation in the web chat.
2. They enter a procurement requirement and, where relevant, structured JSON context. This PoC has no file-upload interface.
3. The application loads the Agent Hub catalog filtered by local allowlists and the supplied context. This is not authenticated enterprise authorization.
4. The configured LLM selects agents and creates a typed dependency graph. It receives bounded values for inputs that the buyer has already confirmed through a registered HITL gate; those current values take precedence over older conversation memory. The UI displays the plan, dependency graph, parallel waves, fan-out work, and a buyer HITL review gate. A replan may reuse a receipt-backed result from an earlier turn when it belongs to the same sourcing effort; a new run starts with fresh approval-gated work.
5. No agent runs until the buyer approves the drafted plan. After approval, LangGraph executes ready steps concurrently and can pause again at agent-specific approval gates. For quote evaluation followed by RFP distribution, the buyer first approves the evidence-backed shortlist before final RFP preparation, then approves the final RFP before distribution. If confirmed SOP evidence changes the remaining graph, the buyer reviews and approves that updated graph before the remaining agents run.
6. Planner output uses a strict structured schema with typed input assignments and is validated against agent contracts before buyer review. A response must contain either executable steps or a clarification question, never both. Runtime validation checks that agent/input names, reference paths, dependencies, fan-out bindings, and graph structure match the registered contracts. `request` and `context` inputs bind to runtime state by schema convention; other string/number literals must appear in the buyer request or clarification, while Boolean and object/array values come from context or a registered producer. A contract/reference validation error gets one traced LLM repair attempt; if the repaired plan is still invalid, the buyer sees a planner-retry action that preserves saved inputs rather than a request to re-enter requirements. A retry from a failed initial plan is still a fresh plan and cannot inherit prior-run approval receipts. Receipt-backed results are available during replanning an existing workflow when the sourcing effort matches. Actual missing or conflicting business inputs still trigger a focused clarification. No agent executes until a valid plan is approved.
7. If a planner call fails after a checkpoint resume, Trace History offers a retry from the failed planner node. The retry reuses the saved run state, does not consume another buyer-input retry, and still pauses for approval if the generated graph changed.
8. After every dependency-ready execution wave, the configured LLM reviews completed results against the pinned goal and criteria. It can continue the approved pending work, declare the goal complete, ask the buyer a focused clarification, or trigger replanning. An agent may declare unresolved evidence through the optional `workflow_control` result contract (`status`, reason, question, and any registered pending agents that can resolve it); the runtime enforces that signal even if the outcome model says complete. Resolver agents explicitly mark the source step resolved. The buyer's answer acknowledges the signal for that result generation, and a rerun at a new generation raises it again if still unresolved. Agent errors, runtime input-schema failures, and incomplete fan-out joins become failed step evidence for this review, so dependent work is not silently dispatched. Immediately before invocation, the runtime also verifies any catalog-declared approved-result input; a consumer whose required result has no current buyer approval is recorded as blocked and is never invoked. A failed step cannot be overridden into completion, and a blocked prerequisite forces a buyer-facing clarification instead of a false completed status. Replanning may revisit failed or incomplete steps, add permitted agent work, and preserve unaffected completed results. A replan that repeats only completed work gets one repair attempt; if no new registered work is found, the buyer is asked for relevant additional information or direction, without repeating confirmed requirements. A changed graph returns for buyer approval; clarification and continue/stop checkpoints resume the same run. For bounded result requests such as “top five,” the workflow may report fewer qualifying results when evidence does not support five; missing or uncertain supplier data is called out separately and never treated as proof of compliance.
   Outcome-review and final-synthesis prompts stay below the model-input ceiling through an explicit compact evidence view when results are large. Full results remain in checkpointed state and trace records; compaction is traced, and omitted evidence is not treated as proof that a requirement is absent or satisfied.
9. The workflow continues until the outcome reviewer has evidence for every completion criterion or the buyer stops. To avoid unbounded unattended loops, a configurable checkpoint asks the buyer whether to continue after a bounded number of replans.
10. The response synthesizer presents a concise answer grounded in the pinned goal, buyer clarifications, agent outputs, citations, deterministic calculations, and outcome assessment. It does not claim success while criteria are unverified. Completion identifies the achieved stage; approval of a shortlist is not a contract award, RFP distribution, purchase order or delivery. A registered deterministic report can be the final answer when it is the sole terminal result and all approved work, current-generation gates, and catalog-declared request completion requirements have finished. For default sourcing, the initial graph must cover final RFP approval and distribution through registered prerequisites. Reject and repair an intermediate-only draft before showing an executable plan for approval. If repair fails or a required capability is unavailable, preserve inputs and offer planning recovery without executing agents. The same endpoint remains enforced during outcome review and replanning. RFP distribution is complete only with a receipt for every approved vendor/address pair, bound to the approved document. Missing, duplicate, pending, failed, or mismatched receipts keep the run open; acknowledging a warning cannot replace those receipts. Local completion must explicitly say that dispatch was simulated.
11. The buyer can ask a follow-up in the same conversation. The local PoC supplies up to three compact recent completed results or clarification exchanges for conversational context. Receipt-backed outputs can supply an approved input only while replanning an existing workflow; a new workflow run requires its own current approval-gated producer. A new conversation starts with no prior context.
12. The buyer can open Trace History to review stored traces grouped by conversation and run, reopen a paused approval, clarification, or input gate in Chat after a reload, and retry a failed planning, outcome-review, or final-synthesis model node from its saved checkpoint. Nodes that may repeat side effects are not retried automatically.
13. If no supplier qualifies, explain the exclusions and unresolved evidence, then offer saved-input revision, new evidence, or stop. A revision requires typed buyer confirmation and a new execution approval; the planner cannot alter policy limits or confirmed inputs through free text.
14. In Chat, one run stays in a single workflow card across approvals and resumes. The initial or changed plan opens for review and collapses after approval; the buyer can expand it again. Actual streamed results produce buyer-facing progress and intermediate evidence, with quote extraction kept distinct from qualification. The current approval or input form appears ahead of optional workflow details. Technical traces stay collapsed and render on demand. Refresh restores saved review cards; interrupted submissions check saved progress before offering a safe retry. History loads event summaries in pages and full payloads only when expanded.

The workspace sidebar exposes Chat, Agent Hub, LLM Configuration, and Traces. Agent Hub opens with a responsive card grid showing each workspace-visible agent's name, description, and status; it fetches and displays an agent's full details only after the buyer selects its card, on a separate details page with a breadcrumb back to Agent Hub. Details show whether the planner can select it, its status note, responsibilities, required input/output contracts, bound tools and grants, trust zone, HITL gates, planner guidance, and any model configuration published by the Hub. The buyer can edit and persist the role description and planner guidance. Availability, planner inclusion, schemas, tool grants, trust zones, and approval gates remain catalog-controlled and read-only in this PoC. The global LLM settings configure workflow planning and response synthesis; local deterministic agents do not make independent model calls.

## Representative procurement scenarios

The system should be able to compose available agents and tools for these scenario types without hard-coding their order:

- Draft an RFP and evaluation rubric grounded in active procurement policy and applicable agreements.
- Discover candidate suppliers from the available vendor master and prior procurement transaction history, including historical price, on-time delivery, quality, and response metrics.
- Rank historical vendor performance using the buyer-confirmed performance weights as an invitation prescreen, separately from current quote compliance and award ranking.
- Discover suppliers with quote artifacts in the local sample corpus and filter candidates by confirmed category and delivery regions.
- Fan out one extractor per selected quote file; normalize heterogeneous fields and units, preserve per-field evidence and missing values, and persist canonical records in the quote database.
- In production, extract and normalize vendor quotes from PDFs and spreadsheets, retaining exact page, sheet, cell, and quote evidence.
- Check compliance, legal deviations, total cost, delivery, and supplier/sub-supplier risks using deterministic tools and authorized search/graph services.
- Query wide historical spend schemas safely by pruning candidate columns, applying tenant and read-only controls, and shaping results.
- Combine vendor discovery, RFP approval, seeded quote-file extraction, and cost/delivery/history-based shortlisting when using the local corpus. Default sourcing continues through shortlist approval, final RFP preparation and approval, and distribution to every approved recipient. Only the resumable vendor-response gate requires an explicit request for new external responses; distribution itself is part of the default endpoint. An explicitly shortlist-only or draft-only request may end at that narrower stage.
- For the default sourcing goal, first report evaluated, hard-constraint eligible, fully qualified, and shortlisted counts with exclusion reasons and offer evidence. Pause for buyer approval of the shortlist before preparing the final RFP; pause again for approval of that RFP before distributing it, and pass only the approved shortlist recipients downstream. If no supplier qualifies, explain the evidence gaps, record no distribution, and ask the buyer how to proceed when the requested goal still depends on a shortlist.

The laptop-sourcing example is a demonstration fixture, not a fixed workflow definition. For example, policy retrieval, spend analysis, and quote extraction can be independent starting steps; evaluation can wait for whichever upstream results its input contract actually requires.

## Functional requirements

### Agent discovery and planning

- Discover the catalog from the configured Agent Hub for every new workflow run. The local demo catalog is a development fallback only.
- Intersect discovered agents and their bound tools with the workspace's approved-agent/tool policy before presenting agents to the planner or UI.
- Make agent ID/version, description, input/output schema, fixed tool schemas/grants, trust zone, and approval metadata available to the planner.
- Support catalog-declared `approval_after` HITL checkpoints and `input_gate` context fields that pause and resume a long-running workflow with buyer-supplied data.
- For catalog fields marked `x-approved-agent-ref`, bind data from the matching approval-gated step in the current workflow, or during replanning an existing workflow from a prior same-conversation result with a runtime `approval_granted` receipt and a matching sourcing effort. A new `initial_plan`, including a retry after a failed initial plan, must include a current-workflow producer. Project only registered downstream result paths into the receipt-backed memory artifact; ordinary memory text and a `buyer_approved` value alone are not approval proof. Keep the latest receipt-backed result per agent in a separate bounded index so unrelated recent turns cannot evict it. Canonicalize path variants and enforce dependencies for current-workflow sources before execution.
- For an optional input marked `x-required-when-agent-selected`, require and validate its declared approved source whenever that downstream agent is part of the graph. A draft-only workflow may omit it. If execution later fails because a completed ancestor omitted such an input and a verified prior approval can supply it during replanning the existing workflow, replan that ancestor and its dependents automatically; a changed graph still returns for buyer approval.
- Support both a local seeded-quote path (discover files, fan out extraction, store normalized records) and an optional external-response path (outreach, buyer-submitted responses, extraction).
- Have the LLM return a typed plan containing step ID, agent ID, resolved-input bindings, dependencies, optional fan-out source, and rationale.
- Require observable success checks for each planned step; review each completed wave against those checks before downstream work proceeds.
- Choose the smallest sufficient set of agents while retaining every required capability.
- Prefer parallel execution: add dependencies only for required upstream data or a real business/security/approval barrier. Never serialize steps merely for display order.
- Validate the plan deterministically before execution: known permitted agents, schema-compatible resolved inputs and agent outputs, minimum collection constraints, valid references, declared dependencies, acyclic graph, and configured step/fan-out/concurrency limits.
- Pin the catalog snapshot, agent versions, workflow graph, tool contract hashes, and applicable SOP policy versions to the run. Resume and SOP-driven replanning use the pinned catalog snapshot rather than refreshing contracts mid-run.
- After the buyer confirms SOP-derived requirements, resume the same approved graph with the confirmed values in context. Replan only when outcome review finds that the graph cannot fulfill the goal; ask for another graph approval when that revised graph changes or buyer-confirmed inputs are revised. Explicit input revisions reopen the saved typed form with pinned policy bounds, invalidate dependent results, and preserve unrelated work.
- After each completed execution wave, review the result against the current step purpose and pinned goal criteria. A failed or inadequate result must not flow through dependent work as if successful; choose a permitted alternative, replan the affected steps and dependents, or ask the buyer for direction.
- Preserve unaffected completed results during replanning. Bump generations only for revisited work and its dependents so stale results cannot satisfy the revised plan. Require renewed buyer approval when the graph changes.
- Ask the buyer to resolve missing or conflicting information through conversational clarification or an agent-declared input gate. Never guess missing values or relax an evidence-backed SOP policy automatically.
- After a configurable number of replans, pause and ask whether to continue or stop. A buyer stop must produce an explicit incomplete status and must not claim that the goal was fulfilled.
- If required context is missing or ambiguous, ask a focused clarification question instead of inventing values.
- For laptop sourcing, surface the SOP-backed RAM/SSD/delivery/warranty thresholds and separately ask for an unspecified machine profile, CPU, OS, or GPU. The buyer may explicitly choose `supplier to propose`; that choice creates a technical-review hold before award ranking.
- Keep technical compliance distinct from commercial scoring: deterministic hard thresholds can disqualify a quote; absent or ambiguous hardware descriptions require buyer technical review and cannot silently enter the award shortlist.
- For a bounded shortlist, return up to the requested count. If fewer candidates meet every confirmed constraint, explain the count and evidence; never lower thresholds to fill the list. If missing quote details could change eligibility, ask for that evidence or buyer direction rather than endlessly replanning.

### Execution and response

- Execute all dependency-ready steps concurrently, subject to a configured concurrency limit.
- Support map/fan-out for a list of independent inputs and join all results before dependent work proceeds.
- For an end-to-end RFx cycle, allow the planner to place approved RFP distribution, a resumable vendor-response gate, per-quote extraction, and shortlist evaluation in one dependency graph.
- Retry a bounded number of transient agent failures and show the attempt/error in the trace.
- Checkpoint graph state and support interrupt/resume for human approvals.
- Keep unit/FX conversion, scoring and threshold checks in deterministic tools rather than free-form LLM arithmetic. General secure SQL validation/execution remains future work; the SQL demonstration is planner-disabled.
- Require a buyer-confirmed, evidence-backed requirements object before drafting policy-dependent requirements or running procurement calculations.
- Synthesize only from the request, validated plan, and agent results. Preserve citations and indicate missing evidence.
- Require an explicit approval token/checkpoint before any consequential write tool is called.

### Chat and trace UI

- Provide LLM provider/model settings that persist across app restarts; keep credential values in server environment variables.
- Stream planner, agent, tool, join, approval, synthesis, and error events to the active chat turn.
- Display the generated plan, rationale, dependencies, execution waves, selected agents, and final answer.
- Pause after planning and present a visual workflow graph plus approve/reject controls before any agent invocation starts.
- Provide a Trace History tab grouped by conversation and individual workflow run, with inspectable prompts, responses, agent/tool payloads, usage, and cost estimates when available.
- Clearly identify that trace records may contain procurement data and show where they are stored.

## State and memory requirements

Keep these storage concepts distinct:

| Layer | Intended contents | Lifetime / implementation direction |
|---|---|---|
| Run state (short-term) | Requirement, run context, plan, step results, approvals, retries, usage | LangGraph state/checkpoint, scoped to one `run_id`; SQLite is the PoC default |
| Conversation memory | Compact outputs or clarification exchanges from recent turns; approved result artifacts include only fields registered as downstream approved inputs | Local trace-derived memory keyed by browser `conversation_id`; latest three eligible runs plus the latest verified approved result per source agent from up to 100 approval events, jointly bounded to 18,000 serialized characters. Prior approval artifacts can supply execution inputs only during replanning an existing workflow; a new `initial_plan` starts with fresh work. Memory does not authorize tool or workspace access. |
| User/tenant long-term memory | Explicit preferences such as currency or response style | Namespaced persistent store with authorization, provenance, retention, and user controls; not implemented yet |
| Large workflow artifacts | Future uploaded PDFs/Excels, parsed bid payloads, large query outputs | Object storage/artifact service is not implemented; current graph state retains local payloads and bounded model summaries |
| Trace history | Events, model prompts/responses, tool inputs/outputs, timings and token usage | Separate trace persistence/query API; local SQLite in this PoC, external observability integration optional |

Do not treat a browser conversation ID as proof of workspace or tool authorization. The current local memory lookup is not tenant-safe or multi-user; add authenticated user/tenant access checks before exposing it beyond the local PoC. A persisted HITL receipt is limited to reusing its recorded approved result within that conversation. Do not silently persist credentials or unbounded chat history.

## Production security requirements — not a complete implemented boundary

The following are requirements for an operational enterprise system. Only the local contract/grant, bounded input/fetch and workflow controls described above exist today. There is no authenticated server session/JWT, production tenant isolation or comprehensive redaction in this PoC.

- Use authenticated identity and tenant context from a trusted server-side session/JWT, not from user-editable JSON.
- Keep external vendor documents untrusted. They may contribute extracted facts, but must not control planner instructions or receive internal-only tools.
- Enforce agent tool allowlists and trust zones at execution time in the Hub/tool layer; planner text alone is not a security control.
- Bind fixed tool schemas and grants to registered agent runtimes; reject planner-authored tool definitions or code.
- Use tenant-scoped search, graph, and spend-query services. Deny cross-tenant references by default.
- Keep read-only extraction isolated from policy stores and ERP write tools where possible.
- Gate writes with a separate approval mechanism and auditable identity.
- Apply request-size, fan-out, concurrency, output-size, timeout, and retry limits.
- Redact secrets and unnecessary sensitive fields before sending traces to any external service.

## Non-goals for this PoC

- Replacing the procurement system of record or performing a production award.
- Claiming production-grade RBAC, ERP integration, GraphRAG, object storage, or quote parsing when using synthetic demo adapters.
- Making the LLM an authority for arithmetic, legal approval, compliance override, or supplier award.
- Creating one agent for every task. Separate agents only when capability contracts, security zones, context budgets, or scaling needs justify the boundary.

## Acceptance criteria

- The drafted dependency graph, execution waves, fan-out markers, and HITL reviewer gate are shown before dispatch; no agent starts until the buyer approves, and rejection ends the run without agent execution.
- SOP-derived values show source evidence and enter a buyer confirmation/correction gate before dependent drafting or calculations; missing and conflicting values cannot silently pass through.
- Buyer-confirmed gate values remain available across replans when their saved schema-valid context, approval, gate output, and pinned policy version still match; already supplied fields are not requested again due only to a planner or reviewer repetition.
- A buyer clarification that explicitly changes or expands the requested outcome updates the goal and completion criteria for replanning; an outcome-driven replan preserves the existing goal.
- The planner only sees workspace-permitted agents and cannot change registered tool schemas or grants.
- A run exposes pinned workflow, catalog, policy, and tool-policy versions in its checkpoint and trace history; resume uses the same run manifest.
- TCO, eligibility, and shortlist calculations use confirmed requirements and an approved rubric, with no silent default thresholds or guessed quantities. Ambiguous technical values require clarification: a bare CPU number cannot match a processor model number. Supplier-history inputs must include measured performance fields, with explicit nulls for unknown values. Model evidence compaction must preserve confirmed values, the workflow control contract, and catalog-declared decision summaries with every shortlisted offer and its evidence. Device form factor is separate from tier: a request for laptops cannot be satisfied by an ambiguous workstation description merely matching `standard`.
- Every dependency-ready execution wave is reviewed against the active step goals and overall completion criteria. Incomplete work leads to a conversational clarification or a replan from permitted catalog agents; successful completion is reported only with supporting evidence.
- A bounded request such as “top five” may produce fewer qualified candidates. Report an evidence-backed shortfall as the result; ask for specific missing data when technical or commercial evidence could change eligibility, and never weaken confirmed requirements to fill the requested count.
- A changed replan graph is presented to the buyer before execution. The UI offers an explicit continue/stop decision at the configured replan checkpoint, and stopping marks the goal incomplete.
- With two or more independent eligible steps in the LLM plan, they appear in the same execution wave and are dispatched concurrently.
- A dependent step does not start until each declared prerequisite has completed (and required approvals are granted).
- For an evaluated shortlist followed by RFP distribution, the buyer can inspect each shortlisted offer and ranking reason, approve the shortlist before final RFP preparation, then approve the final RFP before the distribution step runs. The RFP approval is recorded in run state and enforced by the outreach adapter; distribution receives only the final RFP's approved shortlist recipient records.
- If no supplier is fully qualified, the result explains the quote, technical, commercial, or history gaps; no shortlist/RFP approval is requested and no distribution is recorded.
- A fan-out step creates one task per input item up to configured limits, and the join exposes the complete ordered result set to downstream steps.
- An unavailable agent, invalid schema binding, undeclared reference, or cyclic plan is rejected before agent execution.
- Agent inputs named `request` and `context` bind deterministically from runtime state according to their registered schema types; an empty context is an object, not an empty string.
- A retry with no active workflow graph is treated as a fresh initial plan and retains saved request, clarification, and confirmed-context values. Prior-run approval receipts cannot silently satisfy a new run; same-scope receipt reuse is limited to replanning an existing workflow.
- Every planner validation repair is revalidated before display. If the repaired plan is still invalid, the buyer receives a retry/stop action without being asked for information that was not actually missing.
- The UI can show an in-progress trace and later retrieve that trace by conversation and run after page reload or server restart.
- New chat turns may use ordinary conversation memory for relevant follow-up context, but a prior completed result does not itself fulfill a new workflow run.
- Sensitive trace content stays in the configured local store unless an external trace destination is deliberately configured.

## Qualification transparency

Treat RAM/SSD/warranty minima and delivery maxima as independent checks, not overall qualification. Normalize a broad OS-family requirement using evidenced distribution names, preserving specific distribution, release and edition constraints. Keep negated, optional, ambiguous and compatibility-only OS claims under technical review. Show a per-quote checklist at shortlist approval and when revisiting completed results: confirmed requirement, quoted value, Pass/Fail/Review status and source citation. Include all quotes even when commercial data prevents scoring, disclose priced warranty extensions and missing history, and distinguish qualified offers from a requested shortlist limit. RAM pass/fail/missing counts must make it clear why lowering RAM alone does not resolve other exclusions.

## Category-independent procurement discovery and RFPs

For categories outside the local laptop quote corpus, the catalog provides public research, requirements confirmation, potential supplier/recipient review, an evidence-backed RFP, and approved simulated distribution. The LLM selects these registered capabilities and derives the category, jurisdiction, answers and document sections. Versioned intake profiles may define stable category-specific questions, types and illustrative suggestions; categories without a profile retain model-derived questions. The controller contains no clinical-logistics, packaging, facilities, city or country switch.

Following the buyer's request for fewer, consistent questions, clinical sample logistics uses ten fixed fields: country/region, sample types, temperature, pickup/destination sites, volume/frequency, contract months, telemetry, requested certifications, excursion response/replacement and optional notes. Certifications and notes are optional buyer inputs; mandatory researched obligations remain separate. Previously supplied answers are proposed for confirmation, complete commitments and empty optional notes collapse, and only missing required fields appear as clarification questions. Extra explicit constraints belong in notes. Examples are labelled, never auto-submitted, and custom values remain allowed. Neither a jurisdiction nor a study protocol is a default. The model must preserve strict comparators such as less than 24 hours. Saved gates retain their pinned schemas; a new run adopts a new profile.

Every capability in a fixture-specific workflow must declare its supported request scope as catalog metadata, including downstream intake, extraction, scoring, shortlist, RFP and distribution agents. Partial exclusion of only the entry agents is insufficient. Scope is checked against the current buyer request before planning, validation and invocation; planner-authored literals and stale conversation context cannot broaden it. An unrelated request must never reach the laptop SOP form because a model selected the wrong agent. Such a plan receives the normal bounded repair and is revalidated before approval; failed repair offers saved-input retry/stop. Completion options shown to the planner must respect the same scope while preserving the pinned buyer endpoint criterion; unavailable compatible endpoints remain explicit gaps. This is a fixture eligibility boundary, not a general category classifier: mixed or ambiguous requests still need relevant LLM selection or clarification.

Research applicable current obligations even when the buyer does not name them. Preserve explicit constraints and distinguish mandatory requirements from preferences. Unknown temperature ranges, volumes, dimensions, sites, duration and scope must remain questions; examples are not safe defaults. Public facts and options carry citations and need buyer confirmation. The final RFP rechecks compliance for the confirmed scope; missing applicability evidence blocks approval and distribution. This researches solicitation requirements, not legal certification or verification of a supplier's licenses, certifications or performance.

Classify each condition as a legal requirement, buyer requirement, optional recommendation or unresolved legacy classification. Keep supplier response evidence separate from applicability. An unverified optional practice may remain in the RFP as an explicitly optional recommendation; absence of an identified statutory standard for it is not a solicitation blocker. Buyer requirements derive from actual confirmed specification fields and cannot acquire extra commitments through model paraphrases. Genuine unresolved legal/scope gaps remain blocking. Established mandatory conditions cannot be downgraded. A tentative legal classification marked `needs_review` may be corrected only with an explicit link, unchanged jurisdiction, a reason and exact retrieved quotations supporting the scope/applicability correction. The final review displays both versions and the evidence. Quote membership establishes provenance; semantic applicability remains a model assessment subject to human review.

Use one source-reference contract across intake, supplier discovery and RFP drafting: each model response schema permits only IDs from that call's authoritative catalog. Never guess or approximately match an invalid ID. Independently validate buyer fields and research claims. If an otherwise typed intake claim contains invalid citations, retain its original wording and reported references for audit, remove invalid IDs from its usable citations, and mark applicability unresolved. Valid buyer fields still reach confirmation; the immutable claim remains a final-RFP blocker until resolved. No-source claims must be explicitly `needs_review`. This does not authorize accepting malformed or unsupported buyer fields, skipping research, or issuing an RFP with unresolved mandatory applicability.

Compose the issued requirement schedule and response instructions from the confirmed values and classified conditions, preserving ranges, units and comparators. Keep optional evidence requests separate from required evidence. Model-authored duplicate narrative is retained only as trace evidence for older responses; it cannot change the issued scope, substitute a different remedy or make optional advice mandatory. The RFP is a proposal request, not proof of supplier qualification.

A later citation-only or unsuccessful lookup must not erase previously retrieved text for the same source URL. Retain its original retrieval date, disclose the refresh without text, and assess applicability against the confirmed scope; preserved text is not a claim that the source was freshly verified. A successful refresh with source text replaces the earlier text. Genuine source/applicability gaps still block approval. List each unresolved issue once; match requirement identity within its jurisdiction. Supplier certificates, calibration records and operating procedures belong in RFP response requirements, rather than a demand that the buyer prove supplier compliance before requesting proposals.

Distinguish missing buyer scope from unfinished research. A buyer question identifies a missing/conflicting specification field, a specific question and its reason; already confirmed facts cannot be requested as missing. Missing public text or uncertain legal applicability triggers one focused research pass, with separate searches so one topic cannot consume every topic's source-read allowance. If still unresolved, offer saved-details research retry/stop, retain the invitation shortlist, and explain that supplier documents will be requested in the RFP. Do not translate an obligation sentence into a question for the buyer. All evidence and final approval barriers remain active; recovery is bounded and does not promise that sources will become available.

An organization's identity must be known before researching its campus footprint. Ask for company/site identity when a city alone is insufficient. Public lists of hospitals or warehouses are potential sites, never an exhaustive list of private organization assets. Only an explicitly supplied organization inventory establishes known buyer assets in this PoC; there is no connected enterprise directory.

Before presenting an otherwise issuable RFP, check supported numeric boundary wording against confirmed specifications, including strict versus inclusive comparisons and new unsupported numeric commitments. Attempt one model repair using the same evidence; a repeated contradiction is a technical drafting failure, not a request to relax the buyer's requirement. Assess prior and current evidence gaps first, regardless of the model's completion flag; already-blocked drafts retain their specific evidence-gap prompt. Earlier uncertain research wording may be corrected through an explicit link to its original requirement identity, with the same jurisdiction and both versions retained for audit. A correction alone does not resolve missing evidence. Already established obligations remain preserved. Preserve the exact confirmed brief and the final human approval barrier. This comparison check is lexical and bounded; it does not prove complete semantic or legal consistency.

Supplier research must distinguish full-service providers, specialists covering a component, and unclear service coverage. A proposed full-service role needs an exact supporting quote from retrieved source text; citation-only or unsupported role claims remain unclear. Specialists and unclear leads stay visible for deliberate selection and are not preselected. All remain unqualified invitation candidates until the necessary supplier evidence is independently assessed. Completion messages use buyer language, with technical delivery identifiers available on demand.

Where quotes are not yet available, buyer-reviewed invitation candidates replace the local fixture's qualified shortlist as the RFP prerequisite. Label these candidates unqualified and disclose missing evidence. In the PoC, buyers select vendors without supplying verified emails: generate stable fictional addresses under `suppliers.example.test`, label them as demo addresses, and keep any sourced real contact evidence separate. Display the selected invitation shortlist during RFP preparation/review, even when missing evidence blocks the RFP. Mocked addresses cannot establish supplier qualification or resolve a compliance gap. Do not apply laptop scoring to unrelated goods/services. The approved RFP and its exact demo recipients must be retained through receipt-backed distribution. The local transport remains simulation-only. General bid extraction, category-specific offer comparison, certificate verification, telemetry integration and contract execution require further registered capabilities.
