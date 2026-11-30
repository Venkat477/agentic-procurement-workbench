# Procurement PoC Implementation Flow

This is the reference runtime flow for the current catalog-driven implementation and the intended end state. Dynamic orchestration decisions belong to the configured LLM; deterministic checks and authorization belong to application/tool code.

The planner uses a strict Pydantic structured response with closed object schemas and required fields. OpenAI and Azure OpenAI use native strict JSON Schema output; other configured providers use their LangChain structured-output adapter plus the same local Pydantic and workflow-contract checks. It returns either an executable plan or a clarification question; runtime decision-shape checks reject a response that mixes them and send it through the bounded repair path. Step inputs are a list of typed field assignments rather than a JSON-encoded object string, preventing malformed outer input JSON. String/number literals are checked against the buyer's request and clarification answers; Boolean and structured values must bind to context or a registered producing step. Reference paths and field names are checked against the pinned catalog, current state, and output schemas.

## Runtime sequence

This sequence assumes model configuration is available. New-chat API calls first resolve credentials; a missing OpenAI key returns `model_configuration_required` before creating a workflow. Chat restores the draft and offers Settings. The browser sends plain-language requirements with empty initial `context`; API/CLI callers may supply structured context. There is no artifact-upload UI.

```mermaid
sequenceDiagram
    actor Buyer
    participant UI as Chat UI
    participant API as Web API
    participant Catalog as Agent Hub Catalog
    participant LLM as Configured Planner LLM
    participant Graph as LangGraph StateGraph
    participant Agents as Agent Runtimes and Tools
    participant Store as SQLite Checkpoints
    participant Trace as SQLite Trace History
    participant Presenter as Response Synthesizer

    Buyer->>UI: Plain-language requirement
    UI->>API: conversation_id, message, context
    API->>Graph: Start run with new run_id
    Graph->>Store: Load/save run checkpoint
    Graph->>Catalog: Discover available agents
    Catalog-->>Graph: Contracts, tools, trust zones, approvals
    Graph->>LLM: Requirement + context outline + catalog + planning contract
    LLM-->>Graph: Typed plan DAG
    Graph->>Graph: Validate plan and compute execution waves
    Graph-->>UI: Draft graph, dependencies, waves, and approval card
    UI-->>Buyer: Present planned execution graph for review
    Buyer->>UI: Approve or reject plan
    UI->>Graph: Resume checkpoint with plan decision
    alt Plan rejected
        Graph-->>UI: Stop#59; no agents executed
    else Plan approved
        loop Until goal is evidenced or buyer stops
            par All currently ready steps
                Graph->>Agents: Invoke step A
            and
                Graph->>Agents: Invoke step B / fan-out item(s)
            end
            Agents-->>Graph: Results and tool traces
            Graph->>Store: Checkpoint merged state
            Graph->>Graph: Apply registered HITL and input gates
            Graph->>LLM: Completed wave + active goal + pending steps
            LLM-->>Graph: Continue, complete, replan, or ask buyer
            alt Continue approved pending work
                Graph->>Graph: Dispatch next dependency-ready wave
            else Goal complete
                Graph->>LLM: Grounded final response request
            else Replan required
                Graph->>LLM: Replan from pinned catalog and buyer clarifications
                LLM-->>Graph: Revised remaining DAG
                opt Revised graph changed
                    Graph-->>UI: Revised graph and approval card
                    UI-->>Buyer: Approve or reject updated graph
                    Buyer->>UI: Submit plan decision
                    UI->>Graph: Resume same run_id
                end
            else Buyer clarification required
                Graph-->>UI: Ask focused question and save interrupt
                Buyer->>UI: Answer or stop request
                UI->>Graph: Resume same run_id
            end
            opt Replan checkpoint reached
                Graph-->>UI: Continue or stop request card
                Buyer->>UI: Continue or stop
                UI->>Graph: Resume same run_id
            end
        end
        Graph-->>API: Stream trace events and grounded response
        API->>Trace: Persist each trace event
    end
    UI->>API: Load historical runs/events by conversation_id or run_id
    API->>Trace: Query trace history
    Trace-->>UI: Conversations, runs, ordered events
```

## Step-by-step behavior

### 0. Configure model access

Settings saves a write-only OpenAI key through `/api/credentials/openai`, separately from model settings and workflow state. OpenAI calls resolve **saved key → configured server credential variable → working-directory `.env`**; the default variable is `OPENAI_API_KEY`. Key removal restores fallback. Model settings are pinned per run, while credentials are resolved on each call so replacement also applies after checkpoint resume. Worker invocation carries the resolver in a scoped context for model-backed agents and default OpenAI search. Other providers cannot consume the saved key; Tavily uses `TAVILY_API_KEY` from the environment or `.env`. See [Setup](SETUP.md) for custom search-variable overrides and credential-only `.env` parsing.

### 1. Establish identifiers and trusted context

- `conversation_id` groups related chat turns for display and history.
- `run_id` identifies one workflow execution and is the LangGraph `thread_id` used for checkpoint/resume.
- A normal user message starts a new run. An approval resumes the existing run. A follow-up receives up to three compact completed results or clarification exchanges from the same local conversation's trace store. The trace store retains receipt-backed results separately, but the planner only receives those approval artifacts when replanning an existing workflow; a fresh run cannot use prior-run approvals as execution inputs.
- Production identity and `tenant_id` must come from authenticated server context. The demo currently accepts an unauthenticated local request and is not a multi-tenant security boundary.

### 2. Discover current agent capabilities

Call the Agent Hub catalog for each new run. The Agent Hub UI initially receives a responsive card grid with each agent's name, description, and planning status; it fetches the selected agent's full profile on demand. Omit entries with `planner_enabled: false` from the workflow planner catalog; this keeps prototypes discoverable for review without allowing workflow execution to invoke them. Intersect the remaining entries with `AGENT_HUB_ALLOWED_AGENT_IDS` and `AGENT_HUB_ALLOWED_TOOL_IDS` when configured (`PROCUREMENT_ALLOWED_AGENT_IDS` and `PROCUREMENT_ALLOWED_TOOL_IDS` are legacy aliases). Convert planner-enabled records into the planner contract: `agent_id`, version, purpose, input/output schema, bound tools with fixed input/output schemas and grants, trust zone, and approval behavior. The local hub validates each tool ID against a fixed registry and agent grant. The remote hub must publish versioned agent schemas and tool schemas/grants; the authenticated Hub is responsible for enforcing those grants. Reject malformed catalog records before planning. A local synthetic catalog is available for development.

Use `capability_status` values `available`, `conditional`, or `prototype`. Conditional entries remain planner-enabled but declare precise planner guidance and conditions (for example, optional spend benchmarking or simulated supplier outreach). Prototype entries should use `planner_enabled: false` until their data path and runtime behavior are implemented. Missing status fields from older remote catalogs default to `available` and planner-enabled for backward compatibility; remote Hub owners should publish explicit values.

### 3. Plan a dependency DAG with the LLM

Send the planner:

- The buyer's requirement.
- A bounded shape outline of request context plus bounded actual values for fields that have passed a registered buyer-confirmation gate; current confirmed values override older conversation memory. Do not send entire large attachments only to explain their schema.
- The currently available agent contracts.
- Receipt-backed approved results are retained independently of the recent-turn window, projected to fields declared by downstream contracts, and include their originating buyer request. They can supply inputs during a replan of an existing workflow; a new `initial_plan` cannot use prior-run approvals as execution inputs.
- Every new workflow run starts with a fresh `initial_plan`. Ordinary conversation memory can resolve follow-up references, but a prior completed turn does not satisfy a new run, even when the request text is identical.
- Agent inputs named `request` (string) and `context` (object) bind to those runtime values deterministically. An empty context is passed as `{}`, never as an empty string.
- Binding rules for request, context paths, prior step results, and fan-out items.
- A clear concurrency rule: independent steps have no dependency edge; add edges only when required input or real business/security/approval ordering requires them.

The model returns a typed workflow plan containing only agent IDs, data bindings, dependencies, and fan-out declarations. It cannot return tool names, connectors, permissions, or executable code. The runtime checks each resolved input and agent result against the pinned schemas. The model proposes orchestration; it does not bypass validation or authorization.

Before dispatch, the graph pauses at a plan-review interrupt. The UI renders a graph with the buyer HITL gate, agent nodes, dependency edges, parallel waves, and fan-out markers. Rejecting the plan finalizes the run without invoking agents. Approving resumes the same `run_id` and allows dispatch to begin.

### 4. Validate and annotate the plan

Before execution, check:

- Every selected agent exists in the current catalog.
- The plan includes a buyer goal, observable overall completion criteria, and observable success checks for each step.
- Inputs are objects and satisfy required agent input fields.
- Explicit contract constraints such as `minItems` are checked; missing required collection data becomes a clarification rather than an empty placeholder.
- Every reference resolves to request/context or a known prior step result.
- Common bare `$ref:path`, `$item:true`, and unprefixed fan-out reference paths are normalized into canonical bindings before structural rejection; all resulting paths remain subject to the same context, schema, and dependency validation.
- Referenced prior steps are declared as dependencies.
- Dependencies are unique, valid, and acyclic.
- Fan-out references a list and binds `$item`.
- Step, fan-out, and concurrency limits are enforced.
- Trust-zone and approval rules are enforced by server/tool policy, not merely described to the LLM.

If a plan fails structural validation, include the validator feedback in one traced planner-repair call and validate again. Do not show or execute either invalid draft. If the repair still fails, pause with a planner-retry action that preserves the current requirements; do not present a planner contract error as a new business input question. A buyer can retry planning with already confirmed values or stop. Actual missing or conflicting business inputs use the normal clarification path. Provider/model errors remain visible failures rather than being reported as a valid plan. Trace History can retry failed planning, outcome-review, or final-synthesis nodes from their saved LangGraph checkpoint; these retries preserve completed agent outputs. Agent/tool execution nodes with possible side effects are not replayed automatically. Agent-level automatic retry requires catalog-controlled `retry_safe: true` and a transient connection/timeout error; new/remote agents default to false. An invoked action with an uncertain result requests buyer direction before a replan can repeat it.

Generic research answers use a native typed `value`; valid legacy `value_json` data can still be read, while malformed legacy input gets field-specific validation feedback. Each structured draft has at most one local repair with unchanged research evidence. Exhaustion is an explicit retry-required failure. After worker/join and the post-wave gate, outcome review forces a saved-details retry/stop clarification for such failures, or the same safe-read error seen in two distinct generations. Parallel failures in one generation do not count as repeated execution. Manual retry invalidates the failed steps and dependents, preserves confirmed context, and returns through planning and approval. Uncertain side-effect agents retain their separate recovery path.

`capability_scope.py` evaluates optional catalog `input_schema.x-request-scope` metadata. All nine laptop workflow entries declare their fixed hardware-corpus boundary in `procurement_contracts.py`; generic research is unrestricted. Planning excludes out-of-scope entries and records their IDs in `catalog_loaded`. Plan validation and worker preflight check the authoritative run request again; the local SOP tool also refuses unrelated requests before producing a confirmation schema. Context and prior conversation text are not scope evidence. These checks add no category branch to graph wiring and preserve the existing one-repair/approval lifecycle. Completion rules preserve their pinned criteria while their agent alternatives are restricted to scope-compatible catalog entries; unknown/missing alternatives remain visible capability gaps. Shared planner guidance does not name unavailable laptop extractors as a default path. Existing approved plans/catalog snapshots are not migrated; start a new run after restarting to replace an already saved incorrect form. A failed initial plan with no approved graph uses the current catalog when retried, so its saved request can recover in the same run after restart.

Invocation-scoped model records survive both success and exceptions. Available raw responses, validation errors, latency and token usage from failed calls are persisted, without double-counting envelope records. OpenAI web-search usage is included; missing costs remain unknown. Intermediate worker/tool/model failures do not mark the entire run terminally failed while recovery is in progress. Terminal node/request failures and saved workflow results determine run status.

`public_sources.py` retrieves a bounded set of citation-only search pages: three per query, three concurrent reads, up to two independently checked redirects, five-second socket timeouts and 256 KiB per page. DNS addresses must all be public; connections are pinned to checked addresses while HTTPS verifies the original hostname. No credentials, cookies or ambient proxy settings are forwarded. HTML/plain text is supported; failures remain explicit gaps. DNS resolution is subject to the host resolver's timeout. Saved requirement evidence keeps excerpts up to 1,800 characters; later model prompts mark shorter excerpts as truncated and avoid repeating old page text during query planning. An excerpt's presence is necessary, but does not establish legal applicability; the model still assesses source relevance. Citation-only obligations stay `needs_review`, including legacy saved claims, and block RFP approval unless resolved with retrieved evidence.

The runtime keeps the active approved graph separate from the planner's candidate graph. Buyer-confirmed input-gate values retain provenance, and submitting them resumes the active graph. A generation bump alone does not make a still-valid approval stale: the saved context, successful gate output, buyer approval generation, and pinned policy version must still agree. The planner and outcome reviewer suppress a clarification when it repeats missing fields already present in confirmed context. If a replan repeats a completed step with the same registered agent, the runner reuses its saved result unless the plan explicitly lists it in `revisit_step_ids`; then the runtime invalidates that step and its dependents while retaining unrelated completed outputs. A buyer clarification can update the goal and completion criteria when it explicitly expands or changes the request; outcome-driven replans preserve the existing goal. Agent contracts can declare clarification topics; a planner question matching a selected typed gate's topics is deferred to that gate instead of asking the buyer twice.

Compute execution waves by topologically grouping every step whose dependencies have completed. Steps in one wave are dispatchable together. A fan-out step creates multiple runtime tasks in that wave; task concurrency is bounded by `WORKFLOW_MAX_CONCURRENCY`.

### 5. Execute ready work concurrently and review each wave

After plan approval, LangGraph's dispatcher selects all pending steps with satisfied dependencies and sends each through the generic agent executor. Use `Send` for independent agent calls and each fan-out item. The graph merges results using state reducers and joins mapped results. A runtime input-binding/schema failure or incomplete fan-out join is recorded as a failed step result for the outcome reviewer; it does not dispatch dependent work or silently retry a partial fan-out. Before the outcome decision, the post-wave gate handles any declared agent approval or input checkpoint, so the reviewer cannot bypass a required HITL decision. After each dependency-ready wave, a configured LLM reviews the completed results against per-step success checks and the pinned goal contract before dependent work proceeds. It can continue the approved plan, finish when the goal is evidenced, ask the buyer for clarification, or replan. Async Hub handlers are awaited directly; synchronous local handlers are run with `asyncio.to_thread` so they do not block other ready tasks on the event loop.

The synchronous web server submits async API work and streamed LangGraph events to one process-scoped event loop. Provider HTTP clients can schedule asynchronous cleanup after a request finishes, so the loop stays alive across requests and drains pending client cleanup before server shutdown. The webapp does not create a fresh `asyncio.run()` loop per HTTP request.

Outcome-review and final-synthesis prompts reserve buyer-confirmed context, the request/goal, criteria, approved plan, pending/failed/blocked step IDs, and workflow-control signals before allocating space to supporting evidence. These protected values are not compacted. The soft target is 24,000 characters, expandable for essential inputs up to the 100,000-character hard limit. If protected inputs alone exceed the limit, the safe model node fails explicitly rather than discarding them. Supporting evidence keeps normalized facts, citations and artifact IDs; raw supplier text, full transaction arrays and form schemas remain in saved state. Compaction marks omissions explicitly and shares the remaining budget without letting the largest result crowd out short facts. Verified gate results are projected with the current confirmed values and policy evidence, replacing stale proposal/missing-field text in model prompts. This remains a character-based prompt guard, not token-aware session-memory summarization.

If a replan repeats only already-completed steps, the runtime does not treat the empty remainder as an agent-contract failure. It gives the planner one repair attempt with explicit feedback; if no new registered work is identified, it preserves the run and asks the buyer for additional information or direction. For bounded selection requests such as “top five,” the plan may complete with fewer qualified results when the available evidence shows fewer candidates meet the constraints. It reports the actual count and reasons; it does not relax policy or replan to invent candidates. If missing quote data or unresolved technical evidence could change eligibility, the outcome reviewer asks for that data or a buyer decision. Repeated questions about fields already confirmed through an input gate are suppressed even when the planner returns no steps.

Pending steps in outcome-review evidence include dependency readiness and pinned confirmation-gate metadata. The reviewer can identify an owning gate using `input_gate_step_id`; a premature question can also match catalog-declared `clarification_topics`. The runtime continues only to an approved, dependency-ready gate with no failed/blocked work, unresolved workflow-control signal, outstanding human approval, missing approval provenance, or requested revisit. It does not select values or mark the gate confirmed: the agent runs, prepares its choices, and the normal post-wave gate still asks the buyer. Invalid/unknown owners and unrelated questions remain clarifications. These rules are category-independent and use the run's pinned contracts, including older catalogs when the model supplies an explicit owner.

Do not encode a fixed sequence such as “RFP, then extraction, then evaluation” in the dispatcher. The LLM plan and validated dependency graph determine the order for that request.

For default sourcing, planner guidance composes Award Advisor before RFP & Policy Architect and supplier outreach after the RFP. Award Advisor reports evaluated, hard-constraint eligible, fully qualified, and shortlisted counts; offer details; score components; ranking reasons; and exclusion evidence. A non-empty shortlist triggers buyer approval before final RFP preparation. The final RFP approval is recorded in the checkpoint before outreach can run. RFP drafting receives only recipient records from the shortlist, so quote prices and ranking data are not included in the supplier payload. Outreach and its local tool verify that vendor IDs and delivery addresses exactly match the approved RFP's shortlist without duplicates. The result validates a document/recipient fingerprint and a distinct receipt with a completed status for every approved recipient. Missing, failed, pending, duplicate or mismatched receipts produce an unresolved workflow-control signal and `distribution_complete=false`. Acknowledging that signal cannot satisfy the separately pinned completion requirement; uncertain distribution is not automatically repeated. If no vendor qualifies, an approved-result consumer is recorded as blocked and is not invoked; the outcome reviewer asks the buyer how to proceed if that downstream action remains part of the goal. It never claims the goal is complete or records a distribution. The local distribution adapter records a simulation only and does not contact vendors.

For an `x-approved-agent-ref` input, the source can be a matching approval-gated step in the current workflow or, during replanning an existing workflow, a prior same-conversation result with a persisted `approval_granted` event and runtime-stamped `buyer_approved` value. The trace store exposes only the result fields declared by downstream agent contracts in this receipt-backed memory artifact; ordinary conversation memory is never approval proof. A fresh `initial_plan`, including a retry after a failed initial plan, cannot use approval receipts from another run. For replans, validation compares the receipt's normalized originating request with the current request; a mismatched receipt is rejected or replaced by a unique current-workflow producer. Validation canonicalizes stale or malformed references to the catalog-declared result path and adds a dependency for current-workflow sources. With multiple matching producer steps or receipts, the plan must identify which one to use. Immediately before invoking a consumer, runtime rechecks the approval receipt against the current step generation. If the producer result is unapproved, the consumer is traced as blocked without invoking its tools; outcome review cannot override that block into completion and instead requests buyer direction with the recorded prerequisite reason. An input marked `x-required-when-agent-selected` becomes mandatory when its configured downstream capability is selected, so distribution cannot be planned with an RFP that omitted its approved recipient list. For an older pinned catalog without that annotation, the runtime infers the same condition when a required downstream input references an output field that passes through an approval-gated producer input. Non-empty declared result paths remain exact catalog contracts, and a current-workflow source's HITL gate still runs before dependent work.

Agents with unresolved decision-critical evidence can expose the optional `workflow_control` object in their registered output schema. Its `needs_buyer_input` status, reason, and question prevent completion unless an already-approved pending agent is named in `resolvable_by_agent_ids`; that resolver must explicitly return `status=resolved` with the source step in `resolves_step_ids`. An approval may resolve the signal only when the agent explicitly sets `may_be_resolved_by_approval` and the buyer approves that result generation. The runtime records a buyer response against that generation to avoid repeating the same question, and reopens it if the producing step runs again. This contract lets new domains report unresolved work without adding domain-specific branches to the supervisor.

If outcome review finds that a failed step depends on a completed ancestor that omitted an approved input, and a same-conversation receipt can supply that input, the runtime automatically replans the ancestor and its dependents. If the run is already paused on an older outcome clarification, Trace History offers a bounded **Continue with saved approvals** action; the server refreshes receipt-backed memory before replanning. Any changed graph still pauses for buyer approval.


#### Revising confirmed inputs after an unmet outcome

A clarification card offers revision actions derived from the run’s confirmed gate records. A buyer can select one directly, or tell the planner to revise requirements; a structured `revisit_step_ids` proposal for that saved gate is converted into the same `revise_input` checkpoint. The runtime discards that speculative draft and reopens the existing typed form with saved values and pinned evidence-backed policy limits. No agent runs and no value changes just because the planner proposed a revision.

Valid confirmation replaces only that gate’s context value, invalidates affected consumers and their descendants by generation, and replans from the pinned catalog. An agent's catalog-owned `input_schema.x-context-read-paths` can declare the context fields that determine its result. If none changed, that agent and unaffected descendants retain their saved results. Agents without this declaration retain conservative invalidation. Local discovery declares category, regions and history-factor weights, so CPU/RAM edits recompute evaluation and award without rereading quotes; location/category edits still redo discovery and extraction. This reuses the run's selected evidence, not a promise that an external source has not changed. Unrelated outputs and policy evidence remain available. Historical approval receipts are excluded after an input revision; current-generation producers must obtain any required new approvals. Even an unchanged graph requires execution approval after revised input. Invalid submissions return a form error without changing context; unchanged submissions ask for new direction without re-executing work; stopping leaves the previous confirmed values intact. Clear conversational edit requests resolve to a unique saved gate before model planning; ambiguous requests still require disambiguation, and no free-text answer silently changes a typed value. Trace events include `input_revision_requested`, `input_revision_proposed`, `input_revision_required`, `input_revision_validation_failed`, and `input_revision_confirmed`.

Award Advisor emits `needs_buyer_input` for zero qualified suppliers even when all failures are determinate. Its question offers requirement revision within policy, new evidence, or stopping. It offers proceeding with an existing shortlist only when a qualified shortlist actually exists. This is domain behavior in the registered agent; the workflow controller handles the generic signal and typed revision checkpoint.

### 6. Apply approval interrupts

When a completed step has `approval_after`, save an interrupt and expose its result for buyer review before the outcome reviewer or any dependent stage (including a terminal RFP draft). Declared input gates are handled at the same post-wave barrier, including terminal steps. Invalid submissions re-open the same typed form with the submitted value and validation feedback. A fan-out agent with a human gate is rejected before plan approval; model it as individual gated steps or a worker group followed by a separate approval collector. Approval resumes the same `run_id`; a decline cancels the dependent workflow. Missing plan inputs and outcome-review questions use a conversational clarification card; the answer is appended to the run history and the planner is called again. If the planner repeats a question while eligible buyer-confirmed gate values are already saved, offer a one-time retry using those values instead of asking the buyer to re-enter them.

For an agent gate marked `confirmation_required`, the selected policy agent must declare a `policy_version`. The run records that version and verifies the result carries the same version before showing the buyer's confirmation card. After the buyer confirms extracted values, the graph writes them to typed context and resumes the same approved plan; downstream inputs bind to that context. The gate submission does not automatically call the planner. An outcome review can later request replanning if the new evidence shows the approved plan cannot fulfill the goal. The active approved plan is stored separately from a proposed replan, and completed results remain available to the planner. If a model includes an already-completed step in a revised plan, the runner reuses its saved output when the agent contract matches, then validates the remaining steps. A changed graph waits for buyer approval before execution.

When a completed wave fails its purpose or a run of planned work still does not fulfill the goal, the outcome reviewer sends the planner the evidence, failed or incomplete step IDs, the pending plan, and the unmet criteria. Replanning uses the catalog snapshot pinned to the run. It increments generations for revisited steps and downstream dependents, preserving unaffected outputs while preventing stale results from satisfying the revised graph. A changed graph returns for buyer approval. After `WORKFLOW_REPLAN_CHECKPOINT_EVERY` replans (default eight, clamped from one to fifty), the graph asks the buyer whether to continue or stop. Stopping records an incomplete result rather than claiming success. Agent-declared SOP confirmation/input gates remain separate: policy constraints stay in force, and missing data is collected or reported as a data gap rather than guessed.

The local default uses a seeded quote corpus: after buyer-confirmed requirements, Vendor Discovery searches quote-file metadata by category and delivery region and returns matching vendor/history records, a history-only ranking using confirmed supplier-performance weights, and quote-file IDs. That ranking is a prescreen for possible RFP invitations, not proof that a current offer meets technical or commercial requirements. The planner can fan out one Vendor Quote File Extractor per returned ID, join normalized bids, then evaluate them. Evaluation keeps historical ranking separate from current quote eligibility and reports counts and reasons when fewer than the requested number qualify. The quote extractor reads only corpus IDs from its allowlisted repository tool; it cannot open arbitrary paths. JSON, CSV, and labelled-text fixtures intentionally use different keys, price formats, and missing fields. Values are normalized when evidence supports it, unknown values remain null, and source file/hash, verbatim content, record ID, and field-level citations are persisted to `.data/normalized_vendor_quotes.sqlite3`.

The default quote corpus now contains the heterogeneous laptop offers together: JSON revisions, CSV bundle prices, email-like text, multi-currency/tax cases, long delivery commitments, missing warranty, untrusted supplier text, shared sub-suppliers, and five complete 64 GB offers for the current top-five happy path. Discovery selects by confirmed category and delivery regions, then extraction fans out over every matching quote. The evaluator applies deterministic checks for explicitly stated CPU core counts and OS alternatives while leaving absent or ambiguous specs for review. `data/enterprise_eval/` is reserved for non-quote inputs (spend, retrieval, memory, tenant isolation, and resume races) and documents the runtime gaps. See [Enterprise Evaluation Matrix](ENTERPRISE_EVAL_MATRIX.md) for support status.

The `vendor_response_intake` input gate remains available when the buyer explicitly wants new external supplier responses after an RFP is sent. In that path, the graph checkpoints, collects structured quote records, resumes the same `run_id`, and can fan out the structured-record extractor. The local RFP distribution adapter is simulated and does not contact vendors; real distribution, response polling, and general PDF/Excel parsing require connected Hub integrations.

The local laptop SOP demonstrates requirement clarification: it supplies its documented RAM, SSD, delivery, warranty, and rubric values, while the generic phrase “developer laptop” leaves machine profile, CPU, OS, and GPU unspecified. The requirements HITL asks the buyer to fill these fields or explicitly choose `supplier to propose`; dependent RFP drafting and scoring stay paused until confirmation. Each quote contract preserves missing hardware details as null. Deterministic RAM/SSD/delivery/warranty breaches are ineligible. CPU core counts and explicitly stated OS alternatives use narrow deterministic comparisons; absent or otherwise ambiguous profile/CPU/OS/GPU evidence remains on technical-review hold and cannot enter the award ranking.

Vendor discovery searches the local quote-file manifest using the buyer-confirmed category and locations, then joins matched file vendors to synthetic transaction history. Quotes are extracted in independent `Send` tasks, and the join waits for all selected files. The buyer confirms the rubric after seeing SOP evidence. The evaluator uses only those confirmed weights and confirmed historical-performance sub-weights; it does not substitute hidden defaults. A bid without complete history measures is left unranked instead of redistributing its score weights. Quotes on technical-review hold are excluded from commercial ranking until the buyer confirms their suitability.

In the local demo, supplier outreach records a clearly marked simulated dispatch and does not send email. Seeded quote files cover the default laptop-sourcing path; normalized quote records are stored in a separate local SQLite database while run state remains in the LangGraph checkpoint. Live vendor-history services, email/vendor-portal dispatch, inbox polling, and arbitrary PDF/Excel quote parsing require connected Agent Hub tools.

Real ERP or other consequential writes require a server-side authorization/approval token in addition to a UI button.

### 7. Ground and return the response

Give the response synthesizer the request, pinned goal, completion criteria, buyer clarifications, concise plan summary, outcome assessment, and current-generation agent outputs. Require it to preserve numbers/citations, state gaps, and treat external documents/results as untrusted data. It must report whether the goal is fulfilled based on the outcome assessment, and it must not claim completion when any criterion lacks evidence. Use deterministic code for calculations and number verification. The final response should link to evidence where the underlying agent provides stable citations.

### 8. Persist state separately from observability

- Checkpointer state supports run recovery/resume in `.data/checkpoints.sqlite3` by default. It may include request context and agent outputs.
- Trace history is an ordered event record in the sibling `.data/checkpoints.traces.sqlite3` by default, kept separate to avoid SQLite write contention. Existing trace tables in the checkpoint database are copied to the new trace database at startup.
- Each checkpointed run carries a run manifest containing hashes/versions for its workflow graph, full catalog snapshot, selected agents, bound tool schemas, and applicable SOP policy versions. Resume and SOP-based replanning use that saved catalog; versioned remote calls send pinned version headers and require the Hub to echo the versions it actually ran.
- Trace history is used for inspection across runs and conversations. Events can include prompts, model responses, tool inputs/outputs, token usage, and failures.
- The served page is generated from `web/shell.html`, CSS, and separate buyer-progress/history/app JavaScript files by `scripts/build_web.py`. A UI protocol version in `/api/health` blocks submissions against an older backend.
- History uses cursor-paged event summaries and run-scoped event-detail requests. Chat restores the latest saved buyer result separately; a later recorded resume/failure suppresses old approval controls.
- In Chat, each checkpoint resume updates the existing workflow card and appends to its existing live trace panel; it does not add another copy of the plan and result. The live trace stays collapsed by default, with full per-action events available on expansion.
- Bounded same-conversation memory is implemented as a trace-derived projection: up to three recent result/clarification turns plus the latest receipt-verified approved artifact per source agent, limited to registered downstream fields and 18,000 serialized characters. This is not an authenticated long-term memory service or the deferred rolling-summary/token-aware context manager; define trusted user/tenant namespaces, retention, and deletion before adding those capabilities.
- Large files and extraction outputs belong in artifact/object storage; store bounded summaries and artifact references in graph state.

## Trace event envelope

Every persisted event should include:

```json
{
  "conversation_id": "browser conversation UUID",
  "run_id": "LangGraph thread UUID",
  "event": "planner_llm_completed",
  "timestamp": "UTC ISO-8601",
  "provider": "provider-id",
  "model": "model-id",
  "latency_ms": 123,
  "latency_status": "measured",
  "input_tokens": 150,
  "output_tokens": 42,
  "estimated_cost_usd": 0.00012,
  "metrics_status": "available",
  "request": {},
  "response": {},
  "usage": {"input_tokens": 150, "output_tokens": 42, "estimated_cost_usd": 0.00012}
}
```

All trace events include `latency_ms`, `latency_status`, `input_tokens`, `output_tokens`, `estimated_cost_usd`, and `metrics_status`. Latency is marked pending on start events and measured on completion; unavailable values stay null. A start event has pending usage; events that do not call a model use null token/cost values with `not_applicable`. Provider usage or configured token rates that are unavailable remain null and are labeled in the UI. The workflow usage summary includes totals grouped by provider and model.

The dispatcher emits `parallel_batch_started` with a group ID, ready task count, and LangGraph concurrency cap. Agent start/completion/retry events repeat the group ID and task position, so the trace shows which requests were dispatched together and their individual durations. A group represents work made ready together; LangGraph can queue tasks that exceed the concurrency cap.

Planner and response-synthesizer calls emit their own provider/model, latency, prompt/response, token counts, and estimated cost based on configured USD-per-million-token rates. An Agent Hub can expose internal model calls using this response envelope:

```json
{
  "__agent_result__": {"answer": "agent output"},
  "__agent_observability__": {
    "model_calls": [
      {
        "call_id": "hub-call-id",
        "provider": "provider-id",
        "model": "model-id",
        "duration_ms": 123,
        "request": {},
        "prompt": [],
        "response": {},
        "usage": {
          "input_tokens": 150,
          "output_tokens": 42,
          "estimated_cost_usd": 0.00012
        }
      }
    ]
  }
}
```

Without this optional Hub metadata, the trace can measure the overall agent invocation but cannot infer hidden model calls or their token usage. Keep exact prompts and raw responses inspectable in the PoC, but apply access control and redaction before production or external trace export.

## Planned decision-model execution path — immediate P0

Integrate **TypeSafe / Jev or OpenAI Decisions** for suitable decision/classification tasks after a complete call-site inventory. This is future work; the runtime sequence and source mapping in this document describe today's general-model and deterministic paths. See [Decision Models Plan](DECISION_MODELS_PLAN.md) for the migration scope.

At an eligible call site, assemble bounded current evidence and allowed outputs from a versioned task definition, invoke the selected adapter, validate the result and apply task-specific abstention rules. Only then feed the judgment into existing domain/controller checks. Missing credentials, refusal, malformed output, timeout or ambiguity must enter a bounded fallback, without skipping work or repeatedly invoking a side effect. Batch only independent questions sharing available evidence; wait for dependencies before asking dependent questions.

The outcome choice `continue/complete/replan/ask_user` is one migration candidate. `OutcomeAssessment` also carries a reason, question and step references, which still need evidence-backed assembly or model generation. A decision API response alone cannot replace the whole outcome contract. Initial/changed plan approval, fan-out joins, generation checks, unresolved evidence and exact distribution receipts remain authoritative. Record provider/model/task version, applied decision, evidence identity, latency and fallback; preserve the applied choice across checkpoint resume unless its inputs are explicitly invalidated. None of these planned decision-specific controls or trace fields exists yet.

## Current source mapping

| Component | Ownership |
|---|---|
| `src/procurement_poc/dynamic_graph.py` | Public runner construction, initial state, graph topology and routing |
| `workflow/planning.py`, `planning_context.py`, `planning_model.py`, `planning_review.py`, `planning_commit.py` | Planning pipeline: bounded context → model draft → validation/repair → committed plan |
| `workflow/planning_types.py`, `prompts.py` | Ephemeral phase contracts and planner instructions |
| `workflow/contracts.py`, `state.py` | Persisted state, reducers and generation/completion helpers |
| `workflow/validation.py`, `bindings.py`, `completion.py` | Plan/schema/reference validation, binding contracts and required endpoint evidence |
| `workflow/dispatch.py`, `worker.py` | Ready-step scheduling, bounded fan-out, invocation and complete-result joins |
| `workflow/approvals.py`, `gate_context.py` | Plan/agent approval and typed input confirmation |
| `workflow/outcomes.py`, `clarification.py`, `revision.py` | Post-wave review, recovery and selective invalidation |
| `workflow/evidence.py`, `presentation.py` | Bounded model evidence and final reports |
| `workflow/streaming.py`, `observability.py` | Checkpoint-scoped invoke/resume and progress/model events |
| `registry.py`, `catalog/`, `models.py` | Local/remote Hub, fixed capability schemas, registrations and shared records |
| `agents/`, `procurement_research/`, `procurement_*.py` | Procurement agent behavior, qualification, reporting and distribution contracts |
| `tools/` | Requirements, supplier, evaluation and spend adapters with agent-specific facades |
| `quote_repository.py` | Sample quote discovery, extraction, normalization and SQLite persistence |
| `credentials.py`, `model_runtime.py`, `model_config.py`, `web_search.py` | Call-time credentials outside snapshots, pinned model settings/invocation and public search |
| `runtime_identity.py`, `checkpoint.py`, `trace_store.py`, `trace_memory.py`, `agent_profiles.py` | Build identity, local run ownership, persistence and profile overrides |
| `supervisor.py`, `webapp.py`, `server/` | Application entry points, HTTP/SSE/history API |
| `web/shell.html`, `web/*.js`, `web/app.css` | Maintained UI sources; template declares load order |
| `web/index.html`, `scripts/build_web.py` | Generated self-contained page and reproducible bundler |
| `data/`, `tests/` | Synthetic inputs, recorded regression fixtures and automated coverage |

Python paths after the first row are relative to `src/procurement_poc/`. Workflow components compose the same runner and share its state contract and services. They do not introduce new persisted objects or change LangGraph node identities. The planning intermediate records are invocation-local; only committed dictionaries enter graph state. Catalog and tool domains remain separate from generic lifecycle decisions.

The UI is split into workspace state, requirements forms, buyer-facing language, history, workflow display, result cards, API streaming, settings and startup. Build and test tooling use the script order in `shell.html`. Edit source assets and run `make build-web`; the generated page is checked by `make check`.

## Registered decision evidence and terminal presentation

An agent may declare `output_schema.x-model-evidence` as result-field paths. The runtime copies those current-generation fields into protected `decision_evidence` for outcome review and synthesis. They are never sampled or truncated. The 24,000-character soft target may expand for essential evidence; the 100,000-character hard limit still fails explicitly. The local Award Advisor publishes a compact `decision_summary` with counts, every shortlisted offer, source citations and exclusions, avoiding repeated raw quote/history payloads.

A catalog may also declare `x-final-response` and `x-completion-scope`. The registered report is used only for a single terminal, non-fan-out step after the entire approved graph has completed with no failures, blocked results, pending approvals or unresolved control signals. Otherwise the existing synthesis path remains. Stage-scoped completion is stored as `approved_stage_completed`; this does not claim physical procurement fulfillment. Award Advisor and Supplier Outreach Coordinator have this contract; RFP/outreach descendants still execute through their existing approval barriers. A terminal report is also withheld while any pinned request endpoint lacks proof.

The quote-file extractor declares `input_schema.x-fan-out-source` with the discovery agent, result array and context alias. A missing alias can be canonicalized to a unique explicitly selected dependency before all existing reference/type/DAG validation. No source data or dependency is invented, and existing buyer arrays are preserved.

`workflow/presentation.py` owns final-response handling and catalog-declared reports. `procurement_reporting.py` owns the local shortlist summary/report; `procurement_requirements.py` owns form-factor interpretation. Procurement behavior stays outside the graph scheduler.

### Catalog-declared request completion

`output_schema.x-request-completion` declares request matching/exclusion patterns, a completion criterion, endpoint agent, and boolean result field. `workflow/completion.py` pins matching requirements before planning, adds their criteria to every plan, and checks current-generation output independently of the model. The local procurement contract requires `supplier_outreach_coordinator.distribution_complete=true` for sourcing/procurement and explicit distribution requests, excluding explicit shortlist-only/draft-only or no-distribution scope. These are catalog-owned English request patterns, not a general intent classifier. The planner remains responsible for choosing prerequisite agents and dependencies; the controller has no procurement-specific branches or fixed graph.

Before plan approval, `_validate_completion_coverage` requires every pinned endpoint in the validated graph (including retained completed steps on replan), as a non-fan-out step. Existing reference and approved-input validation enforces the endpoint prerequisites. An intermediate-only draft goes through one repair attempt; repeated failure offers saved-input retry without running agents. Missing workspace capabilities produce a specific recovery message. Outcome review still checks endpoint evidence independently as a second barrier. The changed graph returns for approval. An unavailable endpoint or attempted action without confirmation asks for focused recovery instead of claiming completion or automatically resending. Requirements, criteria, and distribution summaries are protected model evidence. This is a forward-only contract for new runs; closed traces and old pinned catalogs are not rewritten. A run keeps its pinned endpoint until completion or cancellation; start a new explicitly narrowed request to change that scope.

### Technical normalization and qualification checklist

`procurement_qualification.py` owns conservative technical matching and per-quote checklist generation. A broad Linux request accepts recognized distributions; specific distro/edition/release text must still match (including point releases within a requested release prefix). Negative, optional, compatibility-only, mixed/alternative or virtualized evidence stays under review. Unrecognized labels remain conservative text checks. This is deterministic normalization, not a general hardware-equivalence model.

The scorer retains each quote's independent RAM, SSD, delivery, effective warranty, device, profile, CPU, OS, GPU, commercial and history checks. The checklist includes commercially incomplete bids even though they bypass TCO ranking. Award Advisor carries it into the checkpoint and approval payload. The UI renders supplier data via text nodes, displays RAM counts prominently, and exposes a scrollable comparison table with explicit status labels and citations at approval and on completed-run views. Full checklists stay in state; protected model summaries retain RAM counts, all shortlisted offers and all exclusions without duplicating the entire table in essential model context.

## Generic procurement research path

`generic_catalog.py` registers category-independent requirements research, supplier research, RFP authoring and a separate approved distribution endpoint. `procurement_research/` owns model prompts and research orchestration; `research_contracts.py` compiles questions into the existing typed input-gate contract. `intake_profiles.py` defines the versioned clinical sample logistics intake separately from the graph. Its model response schema limits field IDs and count; compilation rejects duplicate/unknown IDs or incorrect types and restores canonical labels, order, required flags and suggestions. Missing profile fields remain unanswered, and public research cannot supply the buyer's study protocol or commercial preferences. Categories without a profile retain dynamic questions. The form schema carries the profile version, labelled examples and field groups; the generic UI renders these without category branches. Saved approval/input gates keep their original schemas. `web_search.py` provides bounded Tavily/OpenAI search with cited, timestamped sources. `model_runtime.py` supplies the run-pinned model configuration and buyer clarification history through invocation-local context; concurrent runs do not share these values.

The ordinary graph performs all dependency and approval checks. Requirements bind `context.procurement_brief`; supplier review binds `context.procurement_recipients`; distribution accepts only the approved `procurement_rfp_author` result and its selected recipients. Completion contracts accept either the local fixture or generic distribution endpoint, with each endpoint's own producer/gate requirements. Source citations, original request and mandatory obligations use locked values in the confirmation schema. Research is evidence, not approval authority.

`research_evidence.py` owns source merging, citation membership, source-text availability and normalized requirement identity. A source ID cannot change its URL. A repeated lookup with no excerpt retains previously retrieved text and its original timestamp, recording `refresh_without_text` separately; a new nonempty excerpt replaces the earlier one. RFP validation uses the merged current/confirmed evidence, so a citation-only refresh cannot create a false missing-text blocker. The UI discloses reused evidence without presenting it as newly retrieved.

`evidence_contract.py` binds every nested source reference in the strict model response schema to `available_source_ids`, supplied by the authoritative catalog for that draft. The adapter parses into the original Pydantic domain model; deterministic checks remain active for legacy/provider outputs. Empty catalogs allow empty citation/candidate collections and null optional contacts. Intake compilation validates buyer fields/options independently of obligation citations. `intake_obligation` quarantines unknown claim references as `reported_source_ids`, `invalid_source_ids` and an `evidence_issue`, keeps only real catalog IDs as usable citations, and forces `needs_review`. The entire record remains locked in the confirmation schema. `research_complete` is false while legal/unclassified applicability is unresolved; the form remains usable. Unknown website references still receive bounded repair; unsupported optional email evidence is discarded and cannot become a delivery address.

`requirement_policy.py` separates purpose (`legal_requirement`, `buyer_requirement`, `recommendation`, legacy `unclassified`) from source verification and proposal evidence. Only unresolved legal/unclassified applicability is a pre-RFP evidence blocker. Typed review issues identify `before_rfp`, `supplier_response` or `recommendation`; deferred issues require valid obligation indexes and cannot hide unresolved legal applicability. Buyer requirements reference real confirmed fields; their binding text is projected from those values, with model wording retained separately for audit. Legacy string issues remain blocking.

`rfp_evidence.py` reconciles prior/current obligations before prose validation. A contradictory completion flag cannot override unresolved applicability, omitted prior legal issues or explicit blocking gaps. Corrected uncertain clauses use `requirement_resolutions`: a deterministic ID for the original record, the replacement obligation's index and a reason. Unchanged, uniquely matched legacy advice may become a recommendation using an automatically audited text-plus-jurisdiction link. Ambiguous matches and changed wording do not qualify. Unknown/duplicate links, changed jurisdictions and replacement of established mandatory requirements are rejected. Correcting an explicitly legal `needs_review` claim to a buyer requirement or recommendation additionally requires `classification_evidence`: returned source IDs and exact nonblank retrieved quotes. An unclassified replacement cannot bypass this rule. Buyer replacements reference real confirmed fields and are projected from their exact values. Links retain both versions and quoted evidence for the final UI review; quote provenance is not deterministic proof of the legal inference. The saved buyer brief is unchanged. Older responses without purpose fields default conservatively to unclassified.

`rfp_document.py` composes the issued schedule from confirmed values and assessed conditions, including required proposal evidence, optional practices and pricing/response instructions. Existing intake-profile labels retain units; other field labels derive from their identifiers. New model responses leave `sections` empty. Older narrative remains validated and traceable but is not copied into the issued schedule, preventing prose from changing a remedy or turning advice into a mandatory response. Older value references are rendered literally before numeric validation, and corrupted control characters are rejected. This does not independently verify the model's legal interpretation.

`ResearchedRFP.buyer_questions` separates missing/conflicting buyer scope facts from research evidence gaps. Each question includes a field ID, issue type and reason; a populated confirmed field cannot be classified as missing. Explicit questions use the existing buyer-input control. Otherwise an unresolved draft triggers one targeted research plan and separate gap searches, followed by reassessment with merged evidence. Each draft retains the one-repair bound, and resolved evidence still passes numeric validation. Persistent gaps return a failed result with `requires_buyer_retry`, no document and no approval, retaining the invitation shortlist and research gaps. Existing generic failure routing provides retry/stop, restored retry reapproves the plan, and final RFP approval is still required. Old responses without typed questions default to research recovery. The UI names the research problem without asking for supplier certificates. Source availability and model applicability assessment remain distinct from actual supplier verification.

The generic recipient selector is implemented separately in `web/supplier-selection.js`. `demo_recipients.py` generates deterministic demo addresses from supplier identities; researched real email evidence is retained only on candidate records. The recipient schema and UI use demo addresses, and the RFP author normalizes legacy saved recipients before displaying the exact document for approval. A separate `invitation_shortlist` result remains visible when RFP evidence is blocked; it does not populate the approved `selected_suppliers` or bypass distribution requirements. Older pinned recipient gates are presented with explicit demo choices rather than asking for missing contact addresses. Persisted approvals are never silently rewritten.

### GPU intent and no-match recovery

`procurement_gpu.py` owns the local laptop adapter's graphics intent and its confirmation schema. The buyer can choose optional, required, prohibited or supplier-proposed graphics, or enter a specific model. Ambiguous negative/unknown answers are rejected at new form gates; legacy saved answers yield a focused clarification at evaluation. Required/prohibited matching uses explicit quote evidence, not a Boolean-like substring. Optional graphics imposes no eligibility constraint and does not verify supplier specifications.

The existing schema-driven laptop form renders `x-input-options` as labelled choices with a custom text option. Both browser and backend validate the schema pattern. `procurement_reporting.no_qualified_supplier_recovery` derives a question from checklist ambiguity or the closest offers' unresolved checks, preserving fallback explanations for older outputs. These are registered procurement behaviors; graph routing and saved-state contracts are unchanged.

Model prompts use compact JSON formatting for planning, repair, outcome review and final synthesis. The payload remains lossless; catalog contracts, protected evidence and approval checks are retained. Live latency and token savings require a separate model run.

### Trace 6cc3bb02: RFP consistency, scope evidence and research efficiency

`rfp_constraints.py` compares supported numeric operators and units in confirmed string/list specifications with generated RFP sections, title, compliance assessment and assembled obligations. Conflicts invoke the existing one-repair path using the same sources; persistent errors use the existing technical-retry path. Evidence reconciliation runs first because no RFP can be approved with unresolved applicability. Supported bounded quantities must occur in confirmed inputs or a sourced applicable obligation and its cited excerpt; a raw web number alone cannot authorize a new commitment. Numeric form values use explicit unit tokens in field IDs when present. Unitless numeric inputs cannot reliably establish their units, so a repeated buyer number is not classified as invented. Standard identifiers such as ISO 9001 are not service limits. Arbitrary semantic contradictions, unsupported units, unbounded numbers and association with a particular business field are not comprehensively detected. The exact confirmed brief remains in the document.

`supplier_fit.py` verifies that the role quote appears in the referenced retrieved excerpt. The model classifies scope fit; quote presence is a provenance check, not independent capability verification. Only supported `primary_provider` candidates are proposed by default. All candidates remain selectable, and restored buyer selections are retained. Missing role fields in older outputs mean unknown coverage.

`WebSearch.search_many` deduplicates a stage's public queries and combines OpenAI topics within the existing 600-character tool contract. Source and excerpt-read limits scale with the number of original topics; concurrency remains bounded at three source readers per request. Tavily queries stay separate. Model usage is recorded once per actual request, and stage-local grouping introduces no shared buyer cache. `model_evidence` keeps query/source IDs while removing duplicate source text; `model_brief` retains prior source text referenced by compliance obligations. Final compliance research still executes.

`procurement_distribution.py` keeps receipt evidence and document/recipient matching unchanged while producing a concise buyer report. `supplier-selection.js` renders addresses and receipt IDs inside collapsed details and reformats saved completion displays without altering persisted documents or receipts. Graph wiring and approval nodes are unchanged.
