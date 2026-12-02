# Architecture and trust boundaries

The implementation uses Python, LangGraph/LangChain, Pydantic, SQLite and a vanilla HTML/CSS/JavaScript UI. It is a source-checkout, single-process PoC. [Codebase Walkthrough](CODEBASE_WALKTHROUGH.md) contains the detailed graph/reference rules; [Repository Map](REPOSITORY_MAP.md) maps source files to responsibilities.

## Ownership

| Component | Responsibility |
|---|---|
| `web/` | Chat, forms, graph/progress, research review, recipients, model/agent settings and history |
| `webapp.py`, `server/` | Startup, local JSON/SSE transport and one long-lived async event loop |
| `supervisor.py` | Application boundary, catalog/profile/model stores and conversation context |
| `dynamic_graph.py`, `workflow/` | Graph topology; planning, contract validation, scheduling, gates, evidence shaping, outcome review and completion |
| `catalog/hub.py`, `catalog/`, `catalog/research.py` | Local/remote Hub adapters, catalog-controlled capability contracts and registered tool grants |
| `agents/`, `procurement_research/` | Business capabilities: sample procurement and public-research-to-RFP stages |
| `domain/` and `tools/` | Deterministic rules, provenance, quote normalization, calculations and restricted tool facades |
| `storage/checkpoint.py`, `storage/trace_store.py`, `storage/trace_memory.py` | Durable local workflow state, trace events and bounded conversation projection |
| `storage/credentials.py`, `storage/model_config.py`, `integrations/model_runtime.py` | Separate credential storage/resolution, non-secret model snapshots and invocation-time authentication |

The planner is composed from independently constructed context, model, review and commit phases with explicit dependency contracts in `workflow/planning/ports.py`. Execution and human-review modules are grouped under `workflow/execution/` and `workflow/human/`; their existing runtime mixins remain. Legacy Python module paths resolve through a finite lazy compatibility table, while internal imports use canonical package locations. No collaborator objects are added to checkpoint state.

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
    H->>G: Request + context and conversation projection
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
    alt Model assessment needed
        G->>M: Review completed wave against goal
        M-->>G: Continue / clarify / replan / complete
    end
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

A join can be reached from unrelated worker activity. It skips a fan-out with no returned workers before resolving that fan-out’s source. Once results exist, it publishes a successful collection only when every expected current-generation index is present; an incomplete set becomes a failed aggregate with partial evidence, not a shortened success or an indefinite polling wait. Empty and failed fan-outs have explicit paths; human-gated fan-out is rejected before execution. Full lifecycle edges are defined in `dynamic_graph.py`.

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

Conversation memory is reduced toward an 18,000-character serialized budget; its fallback does not establish a universal hard cap for arbitrary oversized values. Planning uses structural outlines plus a separate 12,000-character allowance for confirmed gate values, with an explicit size-omitted outline when a value does not fit. This does **not** bound the entire planner payload/catalog. Outcome/final-synthesis evidence has a 100,000-character limit and a 24,000-character compaction target that expands to retain protected controls; oversized protected inputs cause an error. Research model calls have a separate 100,000-character input guard. These are Python projections and character checks, not a global tokenizer budget or automatic LLM summarization service. Full trace/checkpoint data can accumulate on disk. See [memory and context](CODEBASE_WALKTHROUGH.md#12-what-memory-and-context-actually-mean). A browser conversation ID does not authorize access to these records.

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

## Trace and optional Hub observability contracts

[`workflow/observability.py`](../src/procurement_poc/workflow/observability.py) creates controller trace events; [`storage/trace_store.py`](../src/procurement_poc/storage/trace_store.py) normalizes stored `trace_event` metrics and attaches conversation identity. A model-completion event can contain the following illustrative fields; its values are examples, not a recorded benchmark:

```json
{
  "kind": "trace_event",
  "event": "planner_llm_completed",
  "run_id": "example-run",
  "conversation_id": "example-conversation",
  "timestamp": "2026-12-01T00:00:00+00:00",
  "call_id": "example-call",
  "provider": "example-provider",
  "model": "example-model",
  "latency_ms": 123,
  "latency_status": "measured",
  "input_tokens": 150,
  "output_tokens": 42,
  "estimated_cost_usd": null,
  "metrics_status": "cost_rate_unconfigured"
}
```

Start events can have pending metrics; unavailable values remain null, and non-model events use not-applicable usage. `workflow_result` has a separate `data` response envelope and should not be mistaken for a model-call event. `parallel_batch_started` identifies a group of ready tasks; worker events carry batch position and generation. A batch can exceed the concurrency cap and be queued. Summed parallel-call latency is not elapsed workflow time.

The Hub may return an optional envelope around its business result:

```json
{
  "__agent_result__": {"answer": "example business result"},
  "__agent_observability__": {
    "model_calls": [
      {
        "call_id": "example-hub-call",
        "provider": "example-provider",
        "model": "example-model",
        "duration_ms": 123,
        "request": {},
        "prompt": [],
        "response": {},
        "usage": {"input_tokens": 150, "output_tokens": 42, "estimated_cost_usd": null}
      }
    ]
  }
}
```

`_unwrap_agent_observability()` separates the result before its registered output-schema check; model spans are accounted for separately. Without internal spans, the controller can measure the Hub invocation but cannot infer hidden model calls or token usage. Costs require supplied usage/rates and remain estimates. Full prompt/result payloads may be stored locally; this is not an authenticated or redacted production audit service.

## Extension boundaries

Implement a capability runtime, register fixed schemas/grants and scope, add appropriate input/approval metadata, and define observable completion evidence. Add deterministic lifecycle/domain tests and affected live acceptance. Preserve the controller's generic design. Remote Hub implementations must return the requested agent/tool-contract version envelope and enforce their own authenticated permissions. New external write tools require durable idempotency and auditable authorization; the existing local simulation is not sufficient.
