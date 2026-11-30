# Architecture and trust boundaries

The implementation uses Python, LangGraph/LangChain, Pydantic, SQLite and a vanilla HTML/CSS/JavaScript UI. It is a source-checkout, single-process PoC. [Implementation Flow](IMPLEMENTATION_FLOW.md) contains the detailed graph/reference rules; [Repository Map](REPOSITORY_MAP.md) maps source files to responsibilities.

## Ownership

| Component | Responsibility |
|---|---|
| `web/` | Chat, forms, graph/progress, research review, recipients, model/agent settings and history |
| `webapp.py`, `server/` | Startup, local JSON/SSE transport and one long-lived async event loop |
| `supervisor.py` | Application boundary, catalog/profile/model stores and conversation context |
| `dynamic_graph.py`, `workflow/` | Graph topology; planning, contract validation, scheduling, gates, evidence shaping, outcome review and completion |
| `registry.py`, `catalog/`, `generic_catalog.py` | Local/remote Hub adapters, immutable capability contracts and registered tool grants |
| `agents/`, `procurement_research/` | Business capabilities: sample procurement and public-research-to-RFP stages |
| Domain helpers and `tools/` | Deterministic rules, provenance, quote normalization, calculations and restricted tool facades |
| `checkpoint.py`, `trace_store.py`, `trace_memory.py` | Durable local workflow state, trace events and bounded conversation projection |
| `credentials.py`, `model_config.py`, `model_runtime.py` | Separate credential storage/resolution, non-secret model snapshots and invocation-time authentication |

The graph does not branch on India, clinical logistics, packaging or a supplier name. Domain scope/profile selection belongs to catalog/agent helpers. Adding an agent is not sufficient by itself: its schemas, tool grants, input/approval contracts, scope and completion contribution must be valid.

## Runtime and external services

```mermaid
flowchart TB
    subgraph Local[Local machine: one trusted PoC process]
        Browser[Browser UI]
        Server[Threaded HTTP server]
        Loop[Single async event loop]
        Supervisor[Supervisor]
        Graph[LangGraph state machine]
        Hub[Local catalog and grants]
        Agents[Domain capabilities]
        Tools[Deterministic tools]
        State[(Checkpoints / settings)]
        Trace[(Trace store)]
        Quotes[(Normalized sample quotes)]
        Browser <--> Server
        Server --> Loop --> Supervisor --> Graph
        Graph <--> Hub
        Hub --> Agents --> Tools
        Graph <--> State
        Server --> Trace
        Tools --> Quotes
    end
    Graph <-->|Prompts and structured output| Model[Configured LLM service]
    Agents -->|Public research queries| Search[OpenAI or Tavily]
    Search --> Agents
    Agents -->|Credential-free bounded reads| Pages[Public HTML / plain text]
    Graph -. alternative catalog / invocation .-> Remote[Optional remote Agent Hub]
```

The browser's request/context can reach model providers. Query prompts instruct minimization, but that is not comprehensive data-loss prevention. Local storage is not encryption or authentication. External content is evidence, not permission to modify grants, criteria or approvals. There is no production sandbox separating Python capability runtimes; local facades and catalog checks are application controls, not malicious-code isolation.

## Human approval and resume

```mermaid
sequenceDiagram
    participant B as Buyer/browser
    participant H as HTTP/supervisor
    participant G as LangGraph
    participant M as Model
    participant A as Registered agent
    participant D as SQLite stores
    B->>H: New request
    H->>G: Request + permitted catalog + bounded context
    G->>M: Draft typed graph and goal
    M-->>G: Proposed plan
    G->>G: Validate scope, schemas, bindings and DAG
    G->>D: Persist plan-review interrupt
    G-->>B: Show exact plan
    B->>H: Approve current interrupt
    H->>G: Resume same run
    G->>A: Invoke dependency-ready permitted work
    A-->>G: Result or explicit gap/failure
    G->>D: Checkpoint result and required gate
    G-->>B: Confirm input or review result
    B->>H: Submit typed values / approval
    H->>G: Resume with expected interrupt ID
    G->>G: Validate and retain confirmed values
    G->>M: Review completed wave against goal
    M-->>G: Continue / clarify / replan / complete
    G->>G: Enforce deterministic completion barriers
    G-->>B: Next gate or evidenced outcome
```

Browser resumes include an expected interrupt ID; stale submissions are rejected. A process-local lock rejects competing mutation of the same run. Legacy clients can omit the token, and multiple server processes do not share this lock. History restores the saved current gate; failed HTTP/stream activity does not automatically replay a mutation.

`approved_plan` is distinct from a proposed plan. Changed work is revalidated and approved. Replanning invalidates affected steps/descendants by generation; unrelated valid completed results can remain. A completed invocation can contain a failed result, so dependency and completion checks inspect failure state as well as completion markers.

## Scheduling and completion

```mermaid
flowchart LR
    Dispatch[Dispatch ready work] --> Workers[One or more workers]
    Workers --> Join[Join current-generation results]
    Join --> Gates[Post-wave input / approval gates]
    Gates --> Outcome[Outcome review]
    Outcome -->|Continue| Dispatch
    Outcome -->|Replan| Plan[New candidate plan and approval]
    Plan --> Dispatch
    Outcome -->|Ask buyer| Question[Clarification or saved-input revision]
    Question --> Plan
    Outcome -->|Criteria evidenced| Final[Finalize]
```

A join may run after any worker completes. It must wait for an upstream fan-out producer and all expected worker indexes before publishing the downstream collection. Empty and failed fan-outs have explicit paths; human-gated fan-out is rejected before execution. Full lifecycle edges are defined in `dynamic_graph.py`.

Sourcing completion is pinned through catalog rules, not just model prose. For default distribution goals, exact approved recipient identities and document digest must match unique successful per-recipient receipts. A shortlist alone is not completion unless the buyer explicitly requested that narrower outcome. Local receipts use `simulated_not_sent`; they are not external delivery proof.

## Research and evidence contract

1. The research model plans up to four public queries, including compliance for requirements/RFP work.
2. Search returns sources separately from generated summaries. Selected public pages get bounded retrieval; unsupported media and failed reads remain gaps.
3. The model's structured response schema binds nested source references to the call's authoritative source catalog. Domain validation remains active for legacy/provider output.
4. Intake compiles a typed buyer form. An invalid compliance citation is quarantined with its original reported reference and `needs_review`; valid buyer fields survive. The claim remains locked in the confirmed brief.
5. Final drafting rechecks the confirmed scope. Current/prior obligations are reconciled by identity and jurisdiction; a completion flag cannot clear missing applicability.
6. A tentative legal correction needs explicit linkage, rationale and an exact retrieved quotation. Established obligations stay protected. Buyer requirements are rendered from confirmed values, not model paraphrases.
7. The final document contains binding requirements, optional recommendations, requested supplier evidence, research corrections, sources and exact recipients. Final approval precedes simulated distribution.

Membership and quote checks establish provenance. They do not establish source authority, legal entailment, effective dates or supplier compliance. The numeric-consistency guard is lexical and bounded, not a theorem prover or complete semantic check. Existing text retained after a citation-only refresh keeps its original retrieval date.

## Persistence and context

| Store / context | Content and boundary |
|---|---|
| LangGraph checkpoint SQLite | Request, plan/manifests, input gates, outputs/generations, approvals and pending interrupts |
| Model/profile tables in checkpoint DB | Model selection, credential-variable names and editable role guidance; no API-key values |
| Separate `*.credentials.json` file | Explicitly saved OpenAI key, atomic `0600` writes, unencrypted and shared by this local app; excluded from Git/export |
| Trace SQLite | Conversation/run indexes, events, model/tool payloads, available usage and saved result snapshots |
| Normalized quote SQLite | Source hashes, citations, normalized fixture values and retained original text |
| Ordinary conversation memory | Up to three eligible turns, with compaction and a combined serialized character budget |
| Receipt-backed memory | Latest verified approved results by source agent, derived from persisted approval events; reusable only under matching existing-run replan rules |

The default memory budget is 18,000 serialized characters, not a token-aware long-term memory system. Large planner/reviewer contexts have separate bounded compaction; full trace/checkpoint data can still accumulate on disk. A browser conversation ID does not authorize access to any of these records.

## Local API inventory

| Method / route | Purpose |
|---|---|
| `GET /api/health` | Runtime build identity and UI/API version |
| `GET /api/agents`, `GET /api/agents/{id}` | Filtered catalog summary / details |
| `POST /api/agents/{id}/profile` | Edit local description/guidance or reset; not tool/schema/grant changes |
| `GET /api/providers`, `GET /api/model-config` | Provider choices and public configuration / research status |
| `POST /api/model-config`, `POST /api/model-config/test` | Save settings / test the configured model |
| `POST /api/credentials/openai` | Save a write-only shared local key with `{"api_key":"…"}`, or remove with `{"api_key":null}`; returns presence/source only |
| `POST /api/chat`, `POST /api/chat/stream` | Start a request; streaming requires a conversation ID |
| `POST /api/chat/resume`, `POST /api/chat/resume/stream` | Resume a saved run and current gate |
| `GET /api/traces/conversations`, `/runs`, `/events`, `/run`, `/event` | History summaries, pagination, saved current result and expanded payloads |
| `GET /api/traces/export?conversation_id=…` | Read-only snapshot of every persisted run and full event payload in one conversation; 400 for missing ID, 404 for unknown ID |

Trace endpoints above share the `/api/traces/` prefix. API bodies are bounded to 2 MB. SSE sends trace/result/error activity. The interface has no authentication, production rate limiting or versioned public API compatibility guarantee. Do not expose it to an untrusted network.

Conversation export uses one SQLite read snapshot, without History's event pagination or summary limits. The UI fetches it only on an explicit copy action, ignores responses for a superseded ID and offers selectable JSON if clipboard access fails. It exports saved data only and does not resume a workflow or upload the contents.

New-chat endpoints validate model credentials before starting a run and return HTTP 409 with `code: model_configuration_required` when missing. OpenAI calls resolve the separate Settings key before environment and working-directory `.env` values. Credentials are read at invocation time, outside pinned model snapshots/checkpoints; worker contexts also supply the resolver to default OpenAI research. The separate local file has owner-only permissions and is unencrypted. See [Setup](SETUP.md) for precedence and [Security](../SECURITY.md) for boundaries.

## Planned decision-model integration — immediate P0

The [TypeSafe / Jev or OpenAI Decisions workstream](DECISION_MODELS_PLAN.md) will add a provider-neutral decision interface for eligible classification and bounded-judgment calls. It is **not part of the current runtime**. Inventory every decision site across request routing, capability relevance, requirements/evidence, supplier roles and outcome/recovery paths; keep domain questions in their registered capability/helper owners.

The proposed path is: current evidence plus a versioned task contract → configured decision adapter → typed result validation and calibrated abstention → existing controller/domain checks. Unsupported, uncertain or failed decisions fall back within a bounded budget to the existing model path or a buyer question. Full plan/RFP generation and deterministic computations remain on their current paths. A choice such as `complete` cannot bypass receipt, evidence, dependency or approval barriers.

Plan to pin provider/model/task versions and record validated decisions with the step generation, so resume does not silently reroute completed work. Add per-task switches, provider-specific credential resolution and separate decision/fallback trace metrics. Benchmark before activation; this architecture proposal does not establish speed, accuracy or an available Settings option. Future acceptance is [E2E-18](E2E_ACCEPTANCE_SPEC.md#e2e-18--decision-model-routing-planned).

## Extension boundaries

Implement a capability runtime, register fixed schemas/grants and scope, add appropriate input/approval metadata, and define observable completion evidence. Add deterministic lifecycle/domain tests and affected live acceptance. Preserve the controller's generic design. Remote Hub implementations must return the requested agent/tool-contract version envelope and enforce their own authenticated permissions. New external write tools require durable idempotency and auditable authorization; the existing local simulation is not sufficient.
