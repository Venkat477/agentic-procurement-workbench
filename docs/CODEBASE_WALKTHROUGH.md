# A request's journey through the Procurement Workbench

**A guided reading of the current source, from the first browser click to saved results.**

This guide is for someone who can read code but does not yet know this project. You do not need to know LangGraph first. We will follow one buyer request, introduce each concept when it becomes necessary, and then explore the branches that make the application more than a simple request/response service.

The example is: **“Source 500 developer laptops for our Bengaluru office, compare suitable sample suppliers, and prepare an RFP.”** This is a teaching example, not a recorded live run. Step names, ordering and selected capabilities can differ between model-generated plans. The laptop path uses synthetic local evidence; supplier distribution is simulated.

The guide describes the source layout after the package refactor. It distinguishes implementation from proposed capabilities. It was checked against source on 2026-12-01; it does not establish a new live-model or browser acceptance result.

## How to read this guide

Read chapters 1–11 in order first. They tell the main story. Chapters 12–16 explain memory, research, maintenance and debugging after the main flow is familiar. Keep the [complete code reference](CODE_REFERENCE.md) open in a second tab: it indexes Python declarations and frontend functions with source locations. Use it to inspect individual helpers without interrupting the story.

1. [The objects in the story](#1-the-objects-in-the-story)
2. [The directory map](#2-the-directory-map)
3. [Starting the application](#3-starting-the-application)
4. [The buyer presses Send](#4-the-buyer-presses-send)
5. [The supervisor opens a workflow](#5-the-supervisor-opens-a-workflow)
6. [The planner proposes work](#6-the-planner-proposes-work)
7. [The buyer approves the plan](#7-the-buyer-approves-the-plan)
8. [A plan step becomes an agent call](#8-a-plan-step-becomes-an-agent-call)
9. [Following one quote down to the data](#9-following-one-quote-down-to-the-data)
10. [Human gates, outcomes and replanning](#10-human-gates-outcomes-and-replanning)
11. [Returning and saving the answer](#11-returning-and-saving-the-answer)
12. [What memory and context actually mean](#12-what-memory-and-context-actually-mean)
13. [The public research branch](#13-the-public-research-branch)
14. [The patterns behind the implementation](#14-the-patterns-behind-the-implementation)
15. [A practical tracing and debugging workbook](#15-a-practical-tracing-and-debugging-workbook)
16. [How to change the project confidently](#16-how-to-change-the-project-confidently)

## 1. The objects in the story

The application receives a request, prepares a plan, asks a human to approve it, executes registered capabilities, checks what was achieved, and reports the result. A capability can be ordinary Python logic or logic that calls a model. Calling something an **agent** here does not mean that it has its own process, persistent chat history or autonomous tool-selection loop.

Start with these distinctions:

| Term | Concrete meaning in this repository |
|---|---|
| Conversation | A browser conversation ID grouping several workflow runs and their traces. It is not the LangGraph checkpoint thread ID. |
| Run | One workflow with one `run_id`. Pausing and resuming continue this run. A new chat request usually starts another run. |
| Supervisor | `ProcurementSupervisor`, the application-facing coordinator. It owns services and delegates workflow execution to `DynamicWorkflowGraph`. |
| Lifecycle graph | The fixed LangGraph state machine: plan, approve, dispatch, execute, join, review, replan, finalize. |
| Plan | A request-specific dependency graph represented as step dictionaries in state. A model proposes it; application code validates it. |
| Agent registration | A contract (`AgentSpec`) plus an implementation object exposing `run(inputs)`. |
| Tool | A named permitted operation implemented by an adapter or local Python function. Tool IDs are part of a contract, not arbitrary function names invented by the model. |
| State | Structured Python data saved and updated as the workflow advances. Much larger than any one prompt can be. |
| Prompt | A selected, serialized view of data sent to one model invocation. It is not automatically the entire state. |
| Checkpoint | LangGraph's persisted execution state, including where execution can resume. |
| Trace | An event record for inspection: planning, workers, approvals, model/tool spans, failures and results. |
| Gate | A checkpoint at which the buyer must approve or supply validated input. |

**There are two graphs.** This is the most useful fact to keep in mind while reading the code. The lifecycle graph is built in Python and stays structurally the same. The procurement plan changes with the request and is data inside that lifecycle graph. If the plan contains `extract_quotes`, that does not create a new Python method called `extract_quotes`. The existing `execute_agent` node runs the registered capability selected by that step.

```mermaid
flowchart TB
    Browser[Browser chat and review controls] --> HTTP[HTTP routes and SSE transport]
    HTTP --> Supervisor[ProcurementSupervisor]
    Supervisor --> Graph[DynamicWorkflowGraph lifecycle]
    Graph --> Planner[Planning pipeline and configured model]
    Planner --> Plan[Validated request-specific plan in state]
    Plan --> Scheduler[Dependency scheduler]
    Scheduler --> Hub[Agent Hub registry and invocation]
    Hub --> Local[Deterministic local capabilities]
    Hub --> Research[Model-assisted research capabilities]
    Local --> Tools[Restricted tool facades and domain rules]
    Research --> Integrations[Model and public-search adapters]
    Graph --> Checkpoint[SQLite workflow checkpoints]
    HTTP --> Traces[SQLite trace history]
```

The graph's name includes “dynamic” because it orchestrates dynamic work. It does not mean the model can rewrite application code, grant itself tools or bypass approvals.

## 2. The directory map

Open the repository root. Ignore `.venv/`, `.data/`, `__pycache__/` and `artifacts/` during the first reading. They contain environment/runtime/generated material or exported copies, not the source tree to study or edit.

| Directory or file | Question it answers |
|---|---|
| [`Makefile`](../Makefile), [`pyproject.toml`](../pyproject.toml) | How do I start, build and check the project? Which libraries are used? |
| [`web/`](../web) | What does the buyer see, submit and approve? |
| [`webapp.py`](../src/procurement_poc/webapp.py), [`server/`](../src/procurement_poc/server) | How do browser requests enter Python? |
| [`supervisor.py`](../src/procurement_poc/supervisor.py) | Which long-lived services coordinate a request? |
| [`dynamic_graph.py`](../src/procurement_poc/dynamic_graph.py) | How is the workflow lifecycle wired? |
| [`workflow/`](../src/procurement_poc/workflow) | How are plans validated, scheduled, paused, resumed and presented? |
| [`catalog/`](../src/procurement_poc/catalog) | Which capabilities exist and what are their contracts? |
| [`agents/`](../src/procurement_poc/agents) | How do the local demo capabilities execute? |
| [`procurement_research/`](../src/procurement_poc/procurement_research) | How do the three research capabilities use models and public sources? |
| [`tools/`](../src/procurement_poc/tools) | Which deterministic operations read data and calculate results? |
| [`domain/`](../src/procurement_poc/domain) | Which procurement rules and evidence contracts make results meaningful? |
| [`integrations/`](../src/procurement_poc/integrations) | How are model and search providers called? |
| [`storage/`](../src/procurement_poc/storage) | How are checkpoints, traces, settings, credentials and normalized quotes stored? |
| [`data/`](../data/README.md) | Where does synthetic business evidence come from? |
| [`tests/`](../tests), [`scripts/`](../scripts) | Where are controlled examples, regression checks and repository utilities? |

Most `.py` files are **modules**, not standalone scripts. Importing a module makes its definitions available; it does not automatically execute all its functions. A call, registered callback or framework node invokes a function later. `__init__.py` files establish packages and sometimes re-export public names. The many small files separate responsibilities; they are not dozens of services that each need to be started.

The former flat paths such as `planning_context.py` and `planning_commit.py` now have canonical homes at [`workflow/planning/context.py`](../src/procurement_poc/workflow/planning/context.py) and [`workflow/planning/commit.py`](../src/procurement_poc/workflow/planning/commit.py). A finite compatibility table in [`_compat.py`](../src/procurement_poc/_compat.py) supports old Python import paths. Follow canonical files while learning; the aliases are not additional implementations.

### A small syntax guide for the first reading

| You will see | How to read it in this project |
|---|---|
| `from ... import ...` | This module uses a definition from another module. Follow the import when you need its implementation. |
| `class X`, `X(...)`, `__init__`, `self` | A class groups behavior; constructing it creates an object and initializes dependencies. `self` refers to that object. Constructing an agent does not call its `run()` method. |
| `def` versus `async def` | A regular function returns a value when called. An async function returns a coroutine that must be awaited/scheduled to do its work. |
| `await operation(...)` | Continue this coroutine after the operation completes, allowing the event loop to run other ready work while waiting. It does not itself create fourteen processes. |
| `yield event`, `async for event in ...` | Produce and consume a sequence of events incrementally instead of waiting for one final return value. This is central to the streaming path. |
| `with` / `async with` | Enter a resource lifetime and clean it up on exit, such as a connection, invocation context or run lock. |
| `dict`, `list`, JSON | Python dictionaries/lists hold in-memory values. JSON is a serialized representation used at HTTP/model/storage boundaries; a Python object must be encoded to cross those boundaries. |
| `state.get("key", default)` | Read a key with a fallback. Watch the fallback when tracing a missing result or old checkpoint. |
| `return {"outputs": ...}` from a node | Return a state update that the graph merges; it is not necessarily the final HTTP response. |
| A function passed without `()` | Register or inject a callback for later use. Graph nodes and planning ports use this heavily. |
| Leading `_` in a method name | An internal implementation convention, not a separate process or special LangGraph operation. |
| Schema, validator, reducer | A schema describes accepted data; a validator checks it; a reducer defines how concurrent/incremental state updates combine. These are different jobs. |

At each function, ask five questions: **Who calls it? What values enter? What values leave? Which state or external resource changes? Which function or graph route receives control next?** The remainder of the guide answers those questions at the major boundaries.

## 3. Starting the application

Read these files in this order: [`Makefile`](../Makefile) → [`webapp.py`](../src/procurement_poc/webapp.py) → [`server/runtime.py`](../src/procurement_poc/server/runtime.py) → [`supervisor.py`](../src/procurement_poc/supervisor.py).

`make run` sets `PYTHONPATH=src` and invokes:

```sh
.venv/bin/python -m procurement_poc.webapp
```

`webapp.main()` parses the host, port and checkpoint path. Defaults are `127.0.0.1:8000` and `.data/checkpoints.sqlite3`. It constructs a `SQLiteCheckpointer`, a `ProcurementSupervisor`, an `AsyncLoopRuntime`, and a `ThreadingHTTPServer` with the handler returned by `handler_for(supervisor, runtime)`.

The local `SQLiteCheckpointer` object is primarily a path/configuration wrapper. The actual LangGraph saver is `AsyncSqliteSaver`, opened by the workflow streaming/invocation methods. Do not look for the execution engine inside `storage/checkpoint.py`.

`ProcurementSupervisor.__init__()` creates the Hub, profile store, model configuration store, trace store and graph. This is object construction, not procurement execution. A catalog registration says what *could* run; no quote extraction happens merely because an agent is registered.

HTTP handlers use synchronous server threads. Workflow methods use `async`/`await`, so `AsyncLoopRuntime` owns a background thread running one long-lived asyncio event loop. Its `run(awaitable)` submits work with `asyncio.run_coroutine_threadsafe(...)` and waits for the result. This bridge lets HTTP handlers use asynchronous graph/model work without creating a fresh event loop for every request.

The browser is plain JavaScript. [`web/shell.html`](../web/shell.html) declares module order. [`scripts/build_web.py`](../scripts/build_web.py) produces the self-contained [`web/index.html`](../web/index.html) served by the app. Edit source modules and rebuild the bundle; changing only a source `.js` file does not update an already-generated inline bundle.

There is also a CLI entry point, [`__main__.py`](../src/procurement_poc/__main__.py), reached through `python -m procurement_poc`. It uses the supervisor’s direct `handle()` invocation method and has no CLI resume option. The supervisor separately exposes programmatic resume methods. The CLI shares the workflow engine but does **not** automatically take the same browser streaming, trace-persistence and conversation-memory path. Keep that distinction when reproducing a browser issue from the command line.

## 4. The buyer presses Send

Open [`web/app.js`](../web/app.js), find `form.addEventListener('submit', ...)`, then open `sendStream()` in [`web/chat-api.js`](../web/chat-api.js).

The submit callback reads and trims the buyer's text, prevents duplicate submission while busy, adds chat bubbles, creates a trace panel, and posts this shape:

```json
{
  "message": "Source 500 developer laptops for our Bengaluru office...",
  "context": {},
  "conversation_id": "browser-conversation-id"
}
```

The route is `POST /api/chat/stream`. This is `fetch()` with a streamed response body. It is not a WebSocket and is not an `EventSource` connection. `sendStream()` reads bytes, decodes text, separates SSE frames at blank lines, parses JSON, and handles three frame types:

| SSE name | Browser behavior |
|---|---|
| `trace` | Pass the event to the progress/trace renderer. |
| `result` | Retain `data.data` as the response to render after the stream. |
| `error` | Raise a recoverable request error with the server's message/code. |

The stream primarily carries **workflow events**, not a guaranteed token-by-token answer from the model. A result can mean “waiting for approval” rather than “procurement completed.”

In [`server/http.py`](../src/procurement_poc/server/http.py), `handler_for()` returns the `ProcurementHandler` class. Its `do_POST()` dispatches by path. `_payload()` validates the JSON object and bounded body size. The chat route validates the message/context, checks model credentials, requires a conversation ID for streaming, and delegates to `supervisor.handle_stream(...)`.

`_stream()` translates the async workflow iterator into SSE. For each event it attempts to save a trace record, then writes the event to the client. This is the boundary where application events become both a persisted history and browser progress. If the browser disconnects, the handler stops writing to that socket but continues consuming the accepted execution until its next gate, result or error, so History can recover the current outcome. It does not approve a gate or automatically resubmit the action. A server-process crash is a separate recovery problem. An HTTP handler does not itself plan suppliers or score bids.

At this point the request has changed representation twice:

```text
textarea string
  → JSON request bytes
  → Python dict containing message/context/conversation_id
```

No agent has run yet.

## 5. The supervisor opens a workflow

Follow `ProcurementSupervisor.handle_stream()` → `_conversation_memory()` → `DynamicWorkflowGraph.stream()` in [`workflow/streaming.py`](../src/procurement_poc/workflow/streaming.py).

The supervisor loads a bounded memory projection for the conversation and passes it separately from the new buyer context. The workflow allocates a run ID if needed, creates initial state, opens the SQLite saver and compiles the graph. `_run_config()` uses `run_id` as LangGraph's `configurable.thread_id`. That equality is how later resumes find the same execution.

[`runtime_identity.py`](../src/procurement_poc/runtime_identity.py) supplies `exclusive_run()`, which rejects overlapping execution of the same checkpoint-path/run-ID pair **within the process**. It is not a distributed lock for multiple server processes.

### 5.1 What is in state?

Read `GraphState` in [`workflow/contracts.py`](../src/procurement_poc/workflow/contracts.py) alongside `_initial_state()` in [`dynamic_graph.py`](../src/procurement_poc/dynamic_graph.py). `GraphState` is a `TypedDict`: it describes state keys and their reducer annotations. It is not a Pydantic validator for every update.

| Group | Important keys | Role |
|---|---|---|
| Identity and input | `run_id`, `request`, `context`, `conversation_memory` | Identify the run and retain buyer facts/history projections. |
| Execution configuration | `llm_config`, `policy_version`, `workspace_allowed_agent_ids`, `workspace_allowed_tool_ids` | Pin configuration and permitted capabilities. |
| Planning | `catalog_snapshot`, `plan`, `approved_plan`, `run_manifest`, `execution_waves` | Preserve the selected contracts and graph reviewed by the buyer. |
| Goal | `goal_statement`, `completion_criteria`, `completion_requirements` | State what success means and which registered evidence is needed. |
| Results | `outputs`, `worker_results`, `completed_steps` | Store regular step outputs and fan-out worker results. |
| Current versions | `step_generations`, `completed_generations`, `approval_generations` | Distinguish current work from old outputs/approvals after revision. |
| Human decisions | `approvals`, `confirmed_gate_inputs`, `clarification_history` | Retain decisions and confirmed values. |
| Control and presentation | `status`, replan/input-revision fields, `outcome_assessment`, `final_answer` | Choose the next transition and present the state. |
| Accounting | `events`, `selected_agents`, `llm_usage` | Accumulate workflow records and usage. |

Nodes generally return **partial updates**, not a replacement state object. For example, a worker may return only an output, completion markers and events. LangGraph merges them according to the annotations:

- Dictionaries such as `outputs` and `worker_results` use shallow dictionary union. A later value for the same top-level key replaces that value; nested structures do not automatically deep-merge.
- Lists such as `events`, `completed_steps` and `llm_usage` concatenate. Historical entries can remain or repeat.
- Other fields use their normal replacement behavior.

Consequently, `step_id in completed_steps` alone is not enough to establish that the **current** version succeeded. Helpers in [`workflow/execution/state.py`](../src/procurement_poc/workflow/execution/state.py), especially `_completed_step_ids()`, `_current_outputs()` and `_failed_step_ids()`, interpret generations and result status together.

### 5.2 The fixed lifecycle

Read `_build()` and the `_after_*()` functions in `dynamic_graph.py`. This diagram shows the main routes; the source includes additional recovery branches.

```mermaid
flowchart TD
    Start[START] --> Plan[plan]
    Plan --> PlanReview[plan_review interrupt]
    Plan --> Clarify[clarification_gate]
    PlanReview --> Gate[approval_gate]
    Gate --> Dispatch[dispatch and schedule]
    Dispatch --> Workers[execute_agent tasks]
    Workers --> Join[join]
    Join --> Post[post_wave_gate]
    Post --> Outcome[outcome_review]
    Outcome -->|Continue approved work| Gate
    Outcome -->|Revise work| Prepare[prepare_replan]
    Prepare --> Plan
    Outcome -->|Need buyer information| Clarify
    Clarify --> Plan
    Outcome -->|Evidence supports completion| Final[finalize]
    PlanReview -->|Declined| Final
    Final --> End[END]
```

The routing functions return node names; `_schedule()` can return `Send` objects for multiple workers. `input revision` and `replan budget` gates are explained after the main execution path.

## 6. The planner proposes work

Open `DynamicWorkflowGraph._plan()` first, then read these planning modules in order:

1. [`pipeline.py`](../src/procurement_poc/workflow/planning/pipeline.py): `PlanningPipeline.plan()` sequences the phases.
2. [`context.py`](../src/procurement_poc/workflow/planning/context.py): `PlanningContextBuilder._build_planning_context()` gathers what the model may use.
3. [`model.py`](../src/procurement_poc/workflow/planning/model.py): `PlanningModel._request_planner_draft()` calls the model.
4. [`review.py`](../src/procurement_poc/workflow/planning/review.py): `PlanningReview._review_planner_draft()` validates or repairs the draft.
5. [`commit.py`](../src/procurement_poc/workflow/planning/commit.py): `PlanningCommit._commit_planner_decision()` creates the state update.

`_plan()` constructs these phase objects with callback bundles from [`ports.py`](../src/procurement_poc/workflow/planning/ports.py). A “port” here is a typed collection of operations that a phase may call: catalog access, validation, trace creation, state helpers and so on. It is not a network port. This makes dependencies visible without making each phase inherit the entire graph.

### 6.1 Context construction: what work is possible?

The context phase discovers the catalog (or uses the pinned catalog snapshot during replanning), applies workspace agent/tool restrictions, excludes planner-disabled prototypes, and checks capability scope. It gathers completed current results, the prior plan, buyer confirmations, clarifications and relevant memory.

The ordinary `available_context` view is structural: keys, types, array lengths and item shape. It is not necessarily every raw value. Confirmed gate values have a separate value-aware path with a shared 12,000-character allowance so the planner can use what the buyer already supplied. A value that does not fit is represented by a size-omitted marker and structural outline; the actual value remains in execution context. This allowance is not a total planner-prompt limit. Initial planning also prevents old conversation approval receipts from becoming permission to skip work for a new request.

The catalog is essential input. Without its schemas, the model would not know whether an extractor expects a `quote_file_id`, a whole `quote`, or something else. The catalog also declares tool grants, approval metadata, scope and versions; those are controlled by code, not editable profile prose.

### 6.2 Structured planning: the model writes data

`PlanningPipeline.plan()` configures structured output using `WorkflowPlan`. Open [`workflow/contracts.py`](../src/procurement_poc/workflow/contracts.py):

```text
WorkflowPlan
  plan_summary
  goal_statement
  completion_criteria[]
  clarification_question
  revisit_step_ids[]
  steps[] → PlannedStep
              step_id
              agent_id
              depends_on[]
              inputs[] → PlannedInput
                           name
                           source
                           reference
                           literal_value
              for_each
              rationale
              success_criteria[]
```

`source` is `reference`, `fan_out_item` or `literal`. A plan is a typed description of work, not generated Python. The model can also ask for clarification instead of producing executable steps.

For example, this is an illustrative extractor step fragment. It assumes that a selected dependency named `discover` supplies a compatible `quote_file_ids` array; the complete plan must satisfy the registered contracts.

```json
{
  "step_id": "extract_quotes",
  "agent_id": "vendor_quote_file_extractor",
  "depends_on": ["discover"],
  "inputs": [
    {"name": "quote_file_id", "source": "fan_out_item", "reference": null, "literal_value": null}
  ],
  "for_each": "steps.discover.result.quote_file_ids",
  "rationale": "Read each discovered quote independently.",
  "success_criteria": ["Each identified quote has an extraction result."]
}
```

The structured planner representation uses a list of assignments. Validation normalizes it into an input dictionary: an ordinary reference becomes `{"$ref": "path"}`, and the current fan-out item becomes `{"$item": true}`. The separate `for_each` field uses a string beginning with `$ref:`. For the extractor fragment above, the relevant executable fields become:

```json
{
  "inputs": {"quote_file_id": {"$item": true}},
  "for_each": "$ref:steps.discover.result.quote_file_ids"
}
```

Do not paste an internal normalized step back into `WorkflowPlan` and assume the two schemas are interchangeable.

### 6.3 Review: proposal is not permission

`PlanningReview` calls helpers in [`workflow/validation.py`](../src/procurement_poc/workflow/validation.py) and [`workflow/bindings.py`](../src/procurement_poc/workflow/bindings.py). They check that:

- Each agent exists, is eligible, and has the required permitted tools.
- Step IDs and dependencies are valid and acyclic.
- Inputs match registered names/types and required fields.
- References point to supported context/memory or declared producer outputs.
- Producer dependencies and fan-out item schemas are compatible.
- Buyer-confirmed or approval-protected data cannot be fabricated by a plan.
- Replanning preserves the goal unless the buyer's requested revision justifies changing it.

Some checks happen before execution; values that only exist later are checked again at dispatch/invocation. Pydantic structured output does not replace these business and dependency checks.

The review phase can attempt one model repair with the validation error. If no valid executable plan can be produced, it returns a clarification/retry/revision state update instead of committing unsafe work. Planner-format failures are different from a genuine unanswered business question.

### 6.4 Commit: publish a validated decision into state

`PlanningCommit` creates normalized steps, preserves eligible completed work, updates generations for revisits, derives execution waves and assembles the manifest of pinned contracts/versions. It determines whether a proposed replan changes what the buyer approved.

“Commit” means **return the validated planning result as a graph state update**. It does not mean a Git commit, a supplier transaction or buyer approval. The initial valid plan still has to pass through `plan_review`. An unchanged eligible replan can preserve existing approval; a changed graph requires renewed review.

The temporary `PlanningContext`, `PlannerDraft` and `PlanDecision` dataclasses live in [`workflow/planning/contracts.py`](../src/procurement_poc/workflow/planning/contracts.py). They help phases exchange data during one invocation. The phase objects and callback ports are not stored as checkpoint state.

## 7. The buyer approves the plan

Follow `_plan_review()` in [`workflow/human/approvals.py`](../src/procurement_poc/workflow/human/approvals.py). It calls LangGraph `interrupt(...)` with the plan, execution waves, manifest and explanatory text.

An interrupt is a durable pause, not a Python `input()` call waiting on the HTTP thread. The graph's checkpoint preserves the state and interrupt. The stream returns a workflow response that the UI renders as an approval card. The server can finish that HTTP response while the buyer considers the plan.

The buyer's button calls `resumeDynamicWorkflow(runId, decision)` in `web/chat-api.js`. It includes the latest `expected_interrupt_id` where available and posts to `/api/chat/resume/stream`. The Python route calls `ProcurementSupervisor.resume_stream()` → `DynamicWorkflowGraph.stream_resume()`.

The streaming layer opens the same checkpoint thread and submits `Command(resume=decision)`. `_validate_resume_checkpoint()` rejects an absent or stale interrupt. Tokenless legacy decisions are still supported; they do not provide the same stale-card detection as the browser's interrupt token.

On resume, an interrupted node may execute again from its beginning until `interrupt()` returns the supplied value. This is why side effects before an interrupt need care. In `_plan_review()`, acceptance sets `plan_approved=True` and saves `approved_plan`. Declining sets cancellation state and routes toward a stop response. Child agents have not started before this plan approval.

```mermaid
sequenceDiagram
    participant B as Browser
    participant H as HTTP handler
    participant G as Workflow graph
    participant D as Checkpoint database
    B->>H: POST chat stream
    H->>G: Start new run
    G->>D: Save plan and interrupt
    G-->>B: Result with plan approval card
    B->>H: POST resume with run and interrupt ID
    H->>G: Command with buyer decision
    G->>D: Load same checkpoint thread
    G->>G: Record plan approval and dispatch
    G-->>B: Execution events and next result
```

The supervisor's technical validation and the buyer's business approval are separate decisions. A model does not approve its own plan on the buyer's behalf.

## 8. A plan step becomes an agent call

Read [`workflow/execution/dispatch.py`](../src/procurement_poc/workflow/execution/dispatch.py), [`worker.py`](../src/procurement_poc/workflow/execution/worker.py), then [`catalog/hub.py`](../src/procurement_poc/catalog/hub.py).

### 8.1 Scheduling ready work

`WorkflowDispatch._schedule()` looks at the active approved plan, current completions, failures and dependencies. It chooses eligible ready steps. `_sends_for_step()` resolves their input bindings and builds worker envelopes. The graph uses `Send("execute_agent", payload)` to schedule work; independent steps can run concurrently. The configured default maximum concurrency is 20, subject to the runtime policy.

Suppose the approved plan contains requirements confirmation, supplier discovery and optional spend analysis. Discovery and spend work may be independent after their prerequisite facts are available. Quote extraction depends on discovery; evaluation depends on all required extractions and confirmed requirements. The scheduler follows these dependencies, not the order in which Python files appear in a folder.

### 8.2 Resolving a reference

Conceptually, the following transformations occur:

```text
Planner assignment:
  source = reference
  reference = steps.discover.result.quote_file_ids

Validated ordinary input reference:
  {"$ref": "steps.discover.result.quote_file_ids"}

The same path used as a fan-out source:
  for_each = "$ref:steps.discover.result.quote_file_ids"

Runtime lookup:
  state.outputs["discover"]["result"]["quote_file_ids"]

Resolved value:
  ["one-quote-id", "another-quote-id", ...]
```

`_resolve_bindings()` and `_resolve_reference()` in `workflow/bindings.py` perform this transformation. The `steps.*.result` language is an abstraction over `outputs`; it is not an extra separately persisted result store. A reference to `context.confirmed_requirements` resolves against current buyer context. The special fan-out input becomes the current item.

For a quote worker the agent receives, for example:

```json
{"quote_file_id": "one-quote-id"}
```

The worker envelope carries additional orchestration data: run/step identity, generation, grants, pinned contracts, model configuration, trace context, and state needed for resolution. **The envelope is not automatically the agent's prompt.** `_execute_agent()` passes the resolved `inputs` to the Hub; model-using agents separately construct their own prompts.

### 8.3 The Hub invokes an implementation

`AgentSpec` and `AgentRegistration` in [`catalog/models.py`](../src/procurement_poc/catalog/models.py) separate metadata from runtime behavior. `catalog/local.py` and `catalog/research.py` construct registrations. `AgentHub.invoke_versioned()` checks the planned version/tool contract, and `AgentHub.invoke()` calls the runtime object's `run(inputs)` method.

Asynchronous `run` methods are awaited. Synchronous implementations run with `asyncio.to_thread` so they do not block the event loop. There is no separate process for each local agent. A configured `RemoteAgentHub` is an alternative HTTP adapter; remote execution depends on that service and is not equivalent to the locally inspected implementation.

Before/after the call, the worker checks grants, input/output contracts, scope, execution-failure markers and observability. An agent's claimed `buyer_approved` field is not accepted as a buyer decision. The controller owns approval provenance.

Retries are bounded and conditional: the capability must be marked `retry_safe`, and the failure must be one of the supported transient categories such as timeout/connection failure. A failed contract is not blindly retried as if it were a network interruption.

### 8.4 The result becomes state

A normal worker returns an update shaped like this; fields are abbreviated for teaching:

```python
{
    "outputs": {"discover": {"agent_id": "vendor_discovery_history_analyst", "result": result}},
    "completed_steps": ["discover"],
    "completed_generations": {"discover": current_generation},
    "selected_agents": ["vendor_discovery_history_analyst"],
    "events": [...],
    "llm_usage": [...],
}
```

The reducer merges this into graph state. The graph then moves through join and post-wave handling. A completion marker means the task produced an execution outcome; inspect that outcome for failure/blocking before interpreting it as business success.

### 8.5 Fan-out and join

One plan step can create many worker invocations. If discovery identifies fifteen quote IDs, `extract_quotes` fans out into fifteen `vendor_quote_file_extractor` calls. That is one registered capability and one planned step, with fifteen executions—not fifteen distinct agent registrations.

Each fan-out result is stored under a key resembling:

```text
extract_quotes::g0::00000000
extract_quotes::g0::00000001
...
```

The key carries the step, generation and item index. `_join()` gathers the current-generation results and publishes an ordered list at `outputs["extract_quotes"]["result"]` only when the required index set is complete. Old-generation results cannot satisfy the new join.

An unrelated worker may reach `join` before the fan-out's upstream producer is done. The implementation first checks whether this fan-out has any worker results; it does not eagerly resolve an unavailable source in that case. Once fan-out results are present, an incomplete set becomes a failed aggregate with partial evidence, not a successful shortened list. Empty fan-outs also have explicit failure handling. This is a completeness check within graph scheduling, not a polling loop that waits forever.

The evaluator must receive the aggregate after the dependency is satisfied. It must not score whichever three quote workers happened to finish first.

## 9. Following one quote down to the data

Now leave the generic workflow machinery and follow one concrete business operation. Open these files in order:

```text
agents/evaluation.py → VendorQuoteFileExtractor.run()
tools/facades.py     → QuoteExtractionFacade.extract_quote_file()
tools/suppliers.py   → SupplierTools.extract_quote_file()
storage/quote_repository.py → SampleVendorQuoteRepository
data/sample_vendor_quotes/manifest.json → identified fixture file
```

The extractor receives a stable quote-file ID, not a model-generated filesystem path. The repository resolves it through the manifest, reads a supported seeded JSON/CSV/labelled-text quote, normalizes fields and retains extraction evidence. Generated canonical records are persisted in `.data/normalized_vendor_quotes.sqlite3` by default. This is not general PDF/OCR/Excel ingestion.

The manifest is an index: identity, vendor mapping, format, category and region. The quote file is the offer evidence. The history JSON is separate evidence about past supplier behavior. A spend CSV is separate evidence about prior transactions. Do not infer a current warranty from history, or supplier quality from the amount spent.

For a concrete source-reading exercise, find `quote-vnd-101-aster-json` in the [manifest](../data/sample_vendor_quotes/manifest.json). It maps `VND-101` / Aster Systems to [`aster_offer.json`](../data/sample_vendor_quotes/aster_offer.json). These are existing synthetic fixture values, so you can follow them without running a model:

| Source value | Function path to inspect | Normalized concept |
|---|---|---|
| `commercials.unit_rate`: `₹ 92,000 per laptop` | `_read_entries()` → `_flatten_json()` → `_normalize()` → `_parse_money()`, `_currency()`, `_looks_like_unit_rate()` | Price, currency, pack basis and per-unit price. |
| `device.memory`: `32 GB DDR5` | Flattened entry → field alias lookup → `_parse_capacity()` | `ram_gb`. |
| `commercials.warranty`: `12 months carry-in` | Field alias lookup → `_parse_duration()` | `warranty_years`; extension cost/total cover remain separate fields. |
| Source content and quote ID | `extract_and_store()` → SHA-256 → `record_id` → SQLite upsert | Evidence identity, source hash and the saved normalized record. |

All of these parser methods are on `SampleVendorQuoteRepository`. `_normalize()` uses known field aliases and the first matching flattened entry. In this fixture, `superseded_amount` is different from the recognized `unit_rate`; do not infer a general revision-understanding algorithm from the fact that the intended final price can be read. The parser handles the supported fixture shapes. Its field citations let you trace a normalized number back to the source entry. These paths were inspected for this guide; no new quote extraction was run to produce this example.

### 9.1 Requirements first

`SOPRequirementsAnalyst.run()` in [`agents/requirements.py`](../src/procurement_poc/agents/requirements.py) delegates through `SOPRequirementsFacade` into [`tools/requirements.py`](../src/procurement_poc/tools/requirements.py). [`domain/requirements.py`](../src/procurement_poc/domain/requirements.py), [`requirement_policy.py`](../src/procurement_poc/domain/requirement_policy.py) and [`gpu.py`](../src/procurement_poc/domain/gpu.py) own parsing, policy-backed constraints and technical distinctions.

The output can propose requirements and provide evidence/confirmation schema. It does not turn every guessed default into a buyer requirement. The input gate obtains validated buyer confirmation. Downstream evaluation reads the confirmed values, including explicit device form factor and technical/commercial thresholds.

### 9.2 Discovery and evaluation

`VendorDiscoveryHistoryAnalyst` in [`agents/suppliers.py`](../src/procurement_poc/agents/suppliers.py) uses the supplier-history facade to select local directory/history evidence and identify relevant quote files. The extractor reads those files independently. `ComplianceTCOEvaluator.run()` then consumes bids, confirmed requirements and supplier history through `EvaluationFacade`.

[`tools/evaluation.py`](../src/procurement_poc/tools/evaluation.py) owns deterministic eligibility, normalization, TCO and scoring work; domain helpers interpret requirements, qualification and reporting. The language model does not perform the ranking arithmetic. Missing quote evidence, a requirement mismatch and missing supplier history have different meanings and must remain distinguishable in the report.

The historical-spend capability uses [`tools/spend.py`](../src/procurement_poc/tools/spend.py). Its benchmark gives price/spend context; it does not silently become a supplier-quality score. Its tenant filtering is demo behavior based on supplied inputs, not authenticated production isolation.

### 9.3 Recommendation, RFP and simulated distribution

`AwardAdvisor` produces a recommendation from evaluation results and exposes the appropriate review outcome. `RFPPolicyArchitect` combines the approved selection, confirmed requirements, policy/MSA evidence and document rules. The buyer reviews the RFP before distribution proceeds through the registered contracts and gates.

The outreach implementations call `rfp.distribution.simulate`. [`domain/distribution.py`](../src/procurement_poc/domain/distribution.py) defines recipient identity, RFP digest and distribution-outcome checks. Receipts tie results to recipients and the approved document. **No supplier email, portal submission, purchase order or award execution occurs.** An “award advisor” is advice, not a purchasing transaction.

By this point the data's journey is:

```text
buyer request → confirmed requirements
             → selected quote IDs → normalized quote records
             → eligibility/TCO/ranking with evidence
             → buyer-reviewed selection and RFP
             → simulated recipient receipts → final report
```

The catalog and plan determine which of these stages are present for a particular goal. The controller does not hard-code this entire laptop sequence as one special route.

## 10. Human gates, outcomes and replanning

The run does not simply execute every step and ask a model for a summary. After work finishes, the controller checks whether the next action is permitted and whether the goal is getting closer.

### 10.1 Three different kinds of human interaction

| Interaction | Owner | What the buyer is deciding |
|---|---|---|
| Plan review | `_plan_review()` in `human/approvals.py` | Whether the displayed graph may execute. |
| Input/result gate | `_approval_gate()` in the same file | Confirm validated requirements, provide missing external input, or approve an agent result such as a shortlist/RFP. |
| Clarification/revision/continue | `human/clarification.py`, `human/revision.py` | Resolve a question, change previously confirmed input, retry supported work, or continue/stop after repeated replanning. |

The catalog declares input gates and approval conditions. `_approval_gate()` checks the active step, current generation, failure state and prior approval. For policy-backed confirmations it checks the policy version and merges evidence constraints into the confirmation schema. Submitted data must validate; an invalid entry returns to the form with feedback rather than silently weakening the policy.

Confirmed input is saved in `context` and in confirmation/provenance records. Approval generations tie the decision to the result version. A buyer approving an old RFP does not automatically approve a changed RFP generated later.

### 10.2 Outcome review is a constrained model decision

Read `_outcome_review()` in [`workflow/outcomes.py`](../src/procurement_poc/workflow/outcomes.py) together with [`workflow/completion.py`](../src/procurement_poc/workflow/completion.py). The model sees a projection of the goal, approved plan, current results, pending/failed work and relevant evidence. Its `OutcomeAssessment` contains:

```text
decision: continue | complete | replan | ask_user
reason
question
input_gate_step_id
step_ids_to_revisit
```

Application checks constrain what can happen next. Required approvals, failed/blocked work, catalog-declared completion evidence and workflow-control signals cannot be erased by the model saying “complete.” In particular, simulated distribution must have the required outcome evidence; an RFP document alone does not prove distribution.

The decisions mean:

- `continue`: use the remaining approved work, passing through the appropriate gate/dispatch route.
- `complete`: finalize only when the runtime's completion requirements also permit it.
- `replan`: prepare a new planning pass using the preserved goal and current evidence.
- `ask_user`: checkpoint a clarification or open a relevant confirmed-input revision route.

Some paths are resolved by runtime checks or registered terminal evidence without another unrestricted model decision. Inspect the early branches of `_outcome_review()`, not only its prompt, when debugging why no model call occurred.

### 10.3 Revising a requirement without losing the run

Suppose the buyer changes the required RAM after no suitable offers were found. `_revise_input()` in [`workflow/human/revision.py`](../src/procurement_poc/workflow/human/revision.py) reopens a saved confirmation form and validates the replacement. `_input_revision_consumers()` determines which steps consumed the changed input; catalog `x-context-read-paths` can make that dependency more precise.

Affected work and its dependents need a new generation. Eligible unaffected results can remain. For example, changing a ranking constraint need not always rediscover suppliers if the catalog explicitly declares that discovery reads only unchanged fields. Unknown dependencies are treated conservatively.

Generation tracking prevents stale values from masquerading as fresh work:

```text
evaluate generation 0: finished, approved
buyer changes a relevant input
evaluate generation 1: pending
generation 0 output/approval may remain in historical state
current-output helpers ignore it for generation 1 completion
```

`_prepare_replan()` constructs the next planning request. If the graph changes, `plan_review` asks the buyer to approve the revised graph before remaining execution. A bounded replan checkpoint asks the buyer to continue or stop; the recursion limit is an engine guard, not the intended user experience for endless recovery.

### 10.4 Failure and retry are separate from replanning

A worker's bounded transient retry repeats a safe capability invocation. A planner repair corrects one malformed proposed plan. A buyer's “retry failed task” resumes a supported failed lifecycle node from checkpoint. A replan changes the remaining business work. These are four different mechanisms.

The checkpoint retry allowlist in `dynamic_graph.py` includes `plan`, `outcome_review` and `finalize`. In [`workflow/streaming.py`](../src/procurement_poc/workflow/streaming.py), retrying a failed task uses saved execution state rather than applying a new approval value to an unrelated interrupt. The browser's recovery UI first checks saved progress after a disconnection because the server may already have received the last action.

Do not diagnose a dropped stream by blindly resending the original approval. Inspect the saved run and its current interrupt/failure first.

## 11. Returning and saving the answer

Open [`workflow/presentation.py`](../src/procurement_poc/workflow/presentation.py), then return to `workflow/streaming.py`, `server/http.py` and [`web/chat-results.js`](../web/chat-results.js).

### 11.1 Finalization has more than one path

`_finalize()` handles clarification/cancellation responses, checks completion evidence, and then chooses how to present a successful result.

If `_terminal_report()` finds exactly the eligible completed terminal capability with a catalog-declared `x-final-response`, it can return that registered buyer report directly. The generic simulated distribution capability uses this path. The controller checks that the graph and its gates are complete; it does not accept any arbitrary string from any agent as terminal success.

Otherwise, the presenter builds bounded evidence and calls a model with the `FinalResponse` schema, whose central field is `answer`. This is synthesis of supplied results. It must not invent calculations or turn simulated outreach into a real send.

`_response()` assembles the public response, including `run_id`, `build_id`, plan/manifest, current outputs, answer, outcome fields and interrupt information. It maps interrupts to statuses such as `awaiting_plan_approval`, `awaiting_external_input`, `awaiting_agent_approval`, `awaiting_clarification` and `awaiting_user_decision`.

The streaming layer emits `workflow_result`. HTTP wraps it as the SSE `result` frame. `sendStream()` resolves, and `renderResult()` renders the answer or the next decision card. `workflow-view.js` draws progress/graph information; `requirements-form.js` and `structured-input.js` create input controls; research and supplier-selection modules render their specialized review content.

### 11.2 The stores have different jobs

| Storage | Owner | What it stores and why |
|---|---|---|
| `.data/checkpoints.sqlite3` by default | LangGraph `AsyncSqliteSaver` | Workflow state and execution checkpoints for resume. |
| Tables in the configured checkpoint DB | `AgentProfileStore`, `ModelConfigStore` | Editable agent prose and model settings. Same database file does not mean the same table or role. |
| `.data/checkpoints.traces.sqlite3` by default | `WorkflowTraceStore` | Run metadata and ordered workflow/model/tool/approval events for history and memory projections. |
| `.data/checkpoints.credentials.json` by default | `CredentialStore` | Locally saved OpenAI key, separate from model configuration/state. A restricted-permission file is not an encrypted vault. |
| `.data/normalized_vendor_quotes.sqlite3` by default | `SampleVendorQuoteRepository` | Canonical quote extraction records and evidence from local fixtures. |
| Browser state | `web/workspace.js`, `web/history.js` | Current conversation/UI identity and rendered views; it does not replace the backend checkpoint. |

Paths derive from configuration; these are the standard local defaults. Checkpoints and trace writes are **not one atomic transaction**. A trace-storage error can be logged while execution/streaming continues. For recovery, a trace is an observation of execution, whereas the checkpoint is the execution state.

`WorkflowTraceStore` has `workflow_trace_runs` and `workflow_trace_events`. A run row records conversation, requirement, status, timestamps and usage. Event rows have an event ID, conversation/run IDs, event name, timestamp and JSON payload. [`web/history.js`](../web/history.js) lists conversations/runs, loads snapshots and lazily retrieves event details. Viewing or exporting saved history does not rerun the model.

### 11.3 Correlating records

Use identifiers according to their scope:

| Identifier | What to match |
|---|---|
| `conversation_id` | Several runs belonging to one browser conversation. |
| `run_id` / checkpoint `thread_id` | One workflow across multiple HTTP resume requests. |
| `step_id` | One logical step in that run's plan. |
| Step generation | The version of that step after revisits. |
| Fan-out item index | One item within the step. |
| `call_id` | An individual observed model call. |
| `event_id` | A persisted trace row and pagination/detail lookup key. |
| `interrupt_id` | The particular pending human decision. |
| `build_id` | A source/build fingerprint captured by the running process; useful for identifying stale servers. |

Durations of parallel calls do not add up to wall-clock runtime. Token usage comes from provider metadata where available; cost needs configured rates. Missing cost is unavailable, not evidence that a call was free. Read [`workflow/observability.py`](../src/procurement_poc/workflow/observability.py), [`tools/tracing.py`](../src/procurement_poc/tools/tracing.py) and `storage/trace_store.py` for the accounting boundaries.

## 12. What memory and context actually mean

Now return to the earlier question: **if the supervisor routes to fourteen agents, must all fourteen contexts fit into one LLM window?**

No. The current system retains structured workflow state and selected results. Each model invocation receives a separately constructed view. Most local capabilities have no LLM conversation to preserve at all. However, this does not make the implementation an unlimited-memory system: large inputs, catalog payloads and protected evidence still have real limits.

### 12.1 Six things often called “context”

| Kind | Lifetime | Is it automatically sent to an LLM? |
|---|---|---|
| Buyer `context` dictionary | Current run, checkpointed and updated by gates | Only where a caller includes it or a projection. Some prompts protect its full confirmed values. |
| `GraphState` | Current run and checkpoint history | No. It contains execution/control/results as well as input. |
| Worker envelope | One scheduled invocation | No. Resolved agent inputs are a subset; prompt construction happens inside model-using code. |
| Conversation memory projection | Loaded for a conversation into a new/retried workflow | The planner receives an eligible bounded projection; it is not the full transcript. |
| Invocation `ContextVar`s | One active capability/model invocation | They carry config, clarifications and tracing implicitly; they are not durable conversation memory. |
| A model's messages | One actual model request | Yes: this is what consumes that request's context window. |

The programmer's job is to follow the construction of the last row. Looking at the size of a Python state object alone does not tell you how many tokens a model sees.

```mermaid
flowchart LR
    Full[Full checkpointed run state] --> PC[Planning context builder]
    Full --> EB[Evidence projection and bounds]
    Full --> Bind[Resolve one agent input]
    Trace[Trace history] --> Mem[Conversation memory projection]
    Mem --> PC
    PC --> PP[Planner prompt]
    EB --> OP[Outcome or presentation prompt]
    Bind --> Deterministic[Python capability with no model]
    Bind --> RP[Research capability prompts]
```

### 12.2 The current memory mechanisms

**Within a run:** checkpoints preserve state and full structured outputs used by execution. Generations and approval records make reuse precise. This is not a long transcript being repeatedly appended to a model's `messages` list.

**Across runs in one conversation:** `ProcurementSupervisor._conversation_memory()` calls `TraceConversationMemory.recent_conversation_memory()`. Read [`storage/trace_memory.py`](../src/procurement_poc/storage/trace_memory.py). It examines recent stored result/approval events, selects up to three eligible distinct runs from a bounded recent-result query, and builds `latest`, `previous` and approved-artifact projections. Completed/clarification results and confirmed context are treated differently from arbitrary trace events.

Ordinary memory values stop nested detail at depth 6, consider the first 30 dictionary entries, keep the first 10 list items with an omission marker, and shorten strings beyond 1,400 characters. Raw prompt/document-style keys are excluded. The implementation reduces older summaries/artifacts toward an 18,000-character serialized memory budget. Approval-backed artifacts are separately selected from the latest 100 approval events, with at most 12 artifacts and at most one per agent, then projected using catalog-declared result paths. They can survive beyond the ordinary three-turn selection, subject to their own count/size limits.

Treat 18,000 as the implementation's reduction target, not a universal token guarantee for every conceivable oversized input. The final fallback can retain protected summary values, and characters are not tokens. This is scoped conversation reuse, not cross-conversation preference learning, vector retrieval or an unbounded long-term store.

**Before supervisor synthesis/review calls:** [`workflow/evidence.py`](../src/procurement_poc/workflow/evidence.py) selects current results and catalog-declared evidence, then bounds the payload. Important constants are `MAX_SYNTHESIS_INPUT_CHARS = 100_000`, `PROMPT_COMPACTION_TARGET_CHARS = 24_000` and `PROMPT_ARRAY_SAMPLE_SIZE = 16`.

`_bound_model_payload()` reserves protected control data first: the buyer request/context, goal, criteria, approved plan, pending/failed work, completion requirements and decision evidence. Supporting evidence can be sampled, truncated or replaced with explicit omission markers. If protected content itself exceeds the permitted space, it raises an error instead of discarding confirmed buyer values. Full stored outputs are not rewritten by this prompt projection.

**Inside research agents:** `ResearchCapability.model_brief()` and `model_evidence()` select source evidence and shorten excerpts/summaries. `StructuredResearchModel` has its own serialized-input guard. These are local call-site policies, not a global model-token budgeting service.

### 12.3 Does compression call an LLM?

The connected compaction/projection paths described above use Python. They serialize, select fields, shorten text, sample arrays and preserve protected data. They do not ask a summarizer model to compress every agent history. They therefore add CPU/serialization work but no separate summarization-model token bill.

Planning, outcome review, final synthesis where needed, and research drafting/search can still invoke models. A failed draft repair can add a model call. Reducing prompt size can reduce tokens and latency, but there is no measured project-wide saving to quote merely from the existence of these helpers.

The catalog's `context_memory_compactor` is a planner-disabled prototype. Its presence is not evidence that automatic compaction middleware runs on every conversation. There is no Deep Agents integration in `pyproject.toml`; LangGraph execution/checkpointing and LangChain model adapters are already used underneath the project's own orchestration policy.

### 12.4 A fourteen-capability example

Imagine a run has fourteen selected capabilities and their structured outputs total 300,000 characters. These figures are illustrative.

1. Those outputs can exist in application/checkpoint data without fitting in one model request.
2. A deterministic extractor receives its resolved quote input and does not consume model tokens for extraction.
3. A research capability assembles its own evidence-limited messages.
4. Outcome/final presentation calls receive current projected evidence with protected controls, subject to their payload limits.
5. A future conversation turn receives a bounded historical projection, not all fourteen complete traces.

There are still limitations. Planner context construction does not apply one universal tokenizer budget to its full catalog and all payload fields. Large protected buyer context can exceed synthesis limits. Omitted supporting evidence can reduce what a model can conclude. There is no general supervisor tool here that automatically retrieves any omitted archived detail on demand. Keeping full data in SQLite does not by itself solve model access to that data.

To inspect the actual prompt, find the relevant planning/outcome/synthesis or `agent_model_started` trace event and examine its recorded request/messages. That is stronger evidence than assuming “the supervisor sees everything.”

## 13. The public research branch

The main story used local fixtures so the data path was concrete. A request in another category can instead select three model-assisted research capabilities and the deterministic simulated-distribution capability. The lifecycle engine remains the same; the selected registrations, inputs and domain rules differ.

Read [`catalog/research.py`](../src/procurement_poc/catalog/research.py), then [`procurement_research/base.py`](../src/procurement_poc/procurement_research/base.py), followed by `requirements.py`, `suppliers.py` and `rfp.py` in that package.

`ResearchCapability.research()` asks for a typed search plan, uses public query context, executes bounded queries through `WebSearch`, and returns evidence. `draft()` calls `StructuredResearchModel` and permits one output-contract repair against the same gathered inputs. A formatting repair does not automatically repeat all retrieval.

| Capability | Input/output journey |
|---|---|
| Requirements researcher | Request and available context → public requirement/applicability evidence and proposed brief → buyer confirms scope/unknowns. |
| Supplier researcher | Confirmed brief → public candidate/contact evidence → buyer reviews invitation recipients. Candidates are not thereby qualified suppliers. |
| RFP author | Confirmed scope, selected recipients and source evidence → reconciled RFP or explicit unresolved evidence gaps → final buyer review. |
| RFP distribution | Approved RFP and exact selected suppliers → deterministic simulated receipts and buyer report. |

[`integrations/web_search.py`](../src/procurement_poc/integrations/web_search.py) implements configured search-provider behavior. [`public_sources.py`](../src/procurement_poc/integrations/public_sources.py) handles bounded public-page fetching. [`model_runtime.py`](../src/procurement_poc/integrations/model_runtime.py) constructs configured models, structured output and observed model spans, using invocation-local configuration/clarifications.

Research evidence processing is substantial enough to deserve a deliberate reading order:

1. [`domain/research_contracts.py`](../src/procurement_poc/domain/research_contracts.py): typed research outputs.
2. [`domain/evidence_contract.py`](../src/procurement_poc/domain/evidence_contract.py): source-linked output contracts and checks.
3. [`domain/research_evidence.py`](../src/procurement_poc/domain/research_evidence.py): source catalog/projection and research evidence processing.
4. [`domain/intake_profiles.py`](../src/procurement_poc/domain/intake_profiles.py): versioned category intake requirements.
5. [`domain/supplier_fit.py`](../src/procurement_poc/domain/supplier_fit.py): candidate fit and evidence distinctions.
6. [`domain/rfp_constraints.py`](../src/procurement_poc/domain/rfp_constraints.py), [`rfp_evidence.py`](../src/procurement_poc/domain/rfp_evidence.py), [`rfp_document.py`](../src/procurement_poc/domain/rfp_document.py): preserve buyer constraints, identify applicability gaps and assemble/validate the document.
7. [`domain/demo_recipients.py`](../src/procurement_poc/domain/demo_recipients.py), [`distribution.py`](../src/procurement_poc/domain/distribution.py): explicit demo recipients, approval identity and receipts.

External text is evidence, not authority to change permissions or policy. Source IDs and deterministic checks improve grounding but do not establish that a model's legal interpretation or a supplier's claim is true. This path prepares an RFP for review; it does not verify certificates, confirm live capacity or compare bids that have not been received.

### 13.1 All registered capabilities and their tools

The catalog contains seventeen registrations: fourteen planner-enabled capabilities (eleven deterministic and three model-assisted) plus three disabled prototypes. “Enabled” does not mean eligible for every request: scope, grants, configuration and required inputs still apply. This table describes the local implementations, not an arbitrary remote Hub.

| Agent ID | Implementation | Registered tool IDs | Behavior |
|---|---|---|---|
| `sop_requirements_analyst` | `agents/requirements.py` | `sop.requirements.extract` | Deterministic policy-backed laptop requirement proposal. |
| `rfp_policy_architect` | `agents/requirements.py` | `policy.search`, `msa.lookup` | Deterministic local RFP preparation. |
| `vendor_discovery_history_analyst` | `agents/suppliers.py` | `vendor.history.search` | Local supplier/history/quote discovery. |
| `supplier_outreach_coordinator` | `agents/suppliers.py` | `rfp.distribution.simulate` | Simulated laptop-path distribution. |
| `vendor_response_intake` | `agents/suppliers.py` | None | Gate for structured buyer-provided responses. |
| `vendor_bid_extractor` | `agents/evaluation.py` | `quote.parse` | Normalize a supplied structured quote. |
| `vendor_quote_file_extractor` | `agents/evaluation.py` | `quote.file.extract` | Extract one identified sample quote file. |
| `compliance_tco_evaluator` | `agents/evaluation.py` | `policy.search`, `msa.lookup`, `supplier_graph.query`, `tco.score` | Deterministic qualification/cost/ranking. |
| `award_advisor` | `agents/award.py` | None | Recommendation and shortlist review output. |
| `procurement_spend_analyst` | `agents/spend.py` | `spend.analyze` | Read-only fixture spend analysis. |
| `procurement_requirements_researcher` | `procurement_research/requirements.py` | `web.search`, `organization.assets.read` | Model-assisted requirements research; inventory must be supplied/connected. |
| `procurement_supplier_researcher` | `procurement_research/suppliers.py` | `web.search` | Model-assisted candidate/contact research. |
| `procurement_rfp_author` | `procurement_research/rfp.py` | `web.search` | Model-assisted RFP/evidence reconciliation. |
| `procurement_rfp_distribution` | `agents/suppliers.py` | `rfp.distribution.simulate` | Deterministic generic distribution/report endpoint. |
| `spend_nl2sql_analyst` | `agents/prototypes.py` | `schema.prune`, `sql.guard`, `spend.read` | Disabled prototype; not production NL2SQL. |
| `context_memory_compactor` | `agents/prototypes.py` | None | Disabled prototype; not automatic memory middleware. |
| `offline_sop_ingestion` | `agents/prototypes.py` | None | Disabled prototype; not connected ingestion. |

## 14. The patterns behind the implementation

These names explain choices already encountered. They are descriptions of source structure, not claims that the repository implements every feature of a textbook architecture.

| Pattern | Where to see it | Why it helps; tradeoff to understand |
|---|---|---|
| Application coordinator | `ProcurementSupervisor` | Gives transport code a small entry surface; real lifecycle detail still lives in the graph. |
| State machine | `DynamicWorkflowGraph._build()` and routes | Makes pause/resume/recovery transitions explicit; correctness depends on every route and reducer. |
| Dependency DAG / fan-out and join | Plan contracts, dispatch, worker join | Runs independent work concurrently and orders dependents; requires careful completeness/generation handling. |
| Registry | `AgentHub`, `AgentSpec`, registration factories | Separates available contracts from selected work; catalog metadata must match actual implementations. |
| Strategy/adapter | Local versus remote Hub; model/search adapters | Changes external implementation behind a common role; remote behavior needs its own validation. |
| Facade | `tools/facades.py` | Agents receive a narrow tool interface; this is code-level restriction, not OS sandboxing. |
| Composition and dependency injection | Planning pipeline and port dataclasses | Phase dependencies can be inspected/substituted; wiring is explicit and adds some boilerplate. |
| Mixins | Remaining `Workflow*` components on `DynamicWorkflowGraph` | Splits a large runner into responsibilities; implicit `self` dependencies remain outside the refactored planning phases. |
| Typed boundary contracts | Pydantic models, catalog JSON schemas, runtime checks | Rejects invalid proposals/data; types alone cannot prove procurement meaning or completion. |
| Repository | Quote and trace storage classes | Encapsulates storage/parsing; storage schema migrations and source-path assumptions still matter. |
| Durable human-in-the-loop workflow | `interrupt`, checkpoint saver, resume commands | Human decisions survive HTTP requests/restarts; replay and stale decisions require explicit handling. |
| Generation-based invalidation | State helpers, input revision and planning commit | Reuses eligible results while rejecting stale outputs/approvals; history grows and must be interpreted correctly. |
| Evidence projection | `workflow/evidence.py`, research evidence helpers | Separates full stored data from model input; omission can reduce model visibility. |
| Invocation-scoped context | `ContextVar`s in model runtime/credentials | Carries config and trace identity across calls; it is not persistent memory or a user-authentication mechanism. |
| Event-oriented observability | Custom graph stream, tool/model spans, trace store | Makes work inspectable; trace history is not a transactionally complete event-sourcing engine. |
| Compatibility adapter | `_compat.py` | Old imports resolve to canonical module identities; it should not become the new place for business logic. |

### Why the application still has its own orchestration code

LangGraph supplies graph execution, state updates, interrupts, checkpoint integration and streaming. LangChain supplies model interfaces/structured output. The project supplies catalog policy, procurement contracts, approval provenance, scheduling envelopes, evidence/completion rules, trace views and UI.

Deep Agents is not currently connected. The code does not establish the historical reason that library was not selected, and this guide does not invent one. The observable fact is that application-specific behavior is implemented above LangGraph. Moving to another harness would require preserving those contracts and user journeys; adopting a harness would not automatically implement procurement rules or make all of this code disappear. A future harness comparison should be a separate measured design decision, not an assumed property of the present codebase.

## 15. A practical tracing and debugging workbook

Use this chapter after one reading of the story. Your aim is to follow values across boundaries, not memorize every helper.

### 15.1 First guided pass: trace without changing code

Use an existing demo conversation or a controlled local demonstration from [setup](SETUP.md) and [usage](USAGE.md). Model-enabled runs may incur provider costs. For a code-only study, use the deterministic test cases and sanitized fixtures described below instead.

1. Open browser developer tools and inspect `POST /api/chat/stream`. Match `message`, `context` and `conversation_id` to the submit callback.
2. Locate the first workflow event carrying `run_id`; follow that ID through all subsequent requests.
3. Stop at plan approval. Compare the displayed steps with `workflow_planned`, the manifest and the saved response. Identify each `depends_on` and `for_each`.
4. After approval, inspect one `agent_started`/`agent_completed` pair. Match its step, generation and fan-out item. Follow the registered implementation's `run()` function into its facade and data adapter.
5. At a requirements gate, compare proposed values, the schema and the submitted decision. Find where validated input is saved in `context`.
6. Find the join event and the aggregate output before evaluation. Check that its item count matches the source list for that generation.
7. Inspect outcome review, subsequent gates and the final `workflow_result`. Distinguish “waiting,” “failed,” “cancelled” and “completed.”
8. Open Trace History for the same run. A reload should inspect saved progress; it is not an instruction to execute the run again.

### 15.2 Suggested breakpoints and watch expressions

Start the server under your IDE's Python debugger with module `procurement_poc.webapp`, working directory at the repository root and `PYTHONPATH=src`. Alternatively use the standard debugger with `.venv/bin/python -m pdb -m procurement_poc.webapp`. Browser JavaScript breakpoints are separate from Python breakpoints. Model/network timeouts can expire while execution is paused; use deterministic examples when studying slow step-by-step transitions.

| Stop here | Inspect these values | What the stop teaches |
|---|---|---|
| `web/app.js` submit callback | `message`, request conversation ID | The exact buyer input and new-run boundary. |
| `ProcurementHandler.do_POST()` | parsed path and `payload` | Transport validation and selected endpoint. |
| `ProcurementSupervisor.handle_stream()` | request, context, memory | New input versus prior-conversation projection. |
| `DynamicWorkflowGraph._initial_state()` | returned state and run ID | Initial defaults and empty result collections. |
| `PlanningContextBuilder._build_planning_context()` | `catalog`, payload, confirmed context | What the planner actually sees. |
| `PlanningModel._request_planner_draft()` | structured raw/parsed response | Model proposal before runtime approval. |
| `WorkflowValidation._validate_plan()` | proposed steps and normalized steps | Where a valid model object can still fail business/dependency checks. |
| `PlanningCommit._commit_planner_decision()` | generations, manifest, graph-change flag | What is reused and what needs review. |
| `WorkflowApprovals._plan_review()` | interrupt decision | Durable pause versus execution permission. |
| `WorkflowDispatch._sends_for_step()` | bindings and resolved worker `inputs` | How references become actual values. |
| `WorkflowWorker._execute_agent()` | task, resolved inputs, result | Contract checks around the capability boundary. |
| `AgentHub.invoke()` | registration and runtime object | Which Python implementation actually runs. |
| `WorkflowWorker._join()` | expected indices, worker result keys | Aggregation and generation correctness. |
| `WorkflowApprovals._approval_gate()` | input key/schema, context, approvals | How buyer values become authoritative current inputs. |
| `WorkflowOutcomes._outcome_review()` | current evidence, pending steps, decision | Why the engine continues, asks, replans or completes. |
| `WorkflowPresentation._finalize()` / `_response()` | completion gaps, answer, interrupt | Final synthesis versus terminal report or waiting response. |
| `WorkflowTraceStore.record_event()` | event name/run ID/payload | How observable execution is persisted. |

Avoid expanding credentials in the debugger or copying full local traces into shared documentation. Saved traces can contain buyer input and model prompts. The source and sanitized regression fixtures are enough for learning the mechanisms.

### 15.3 Read saved history through the local API

These are read-only inspection routes implemented in `server/http.py`; substitute your own IDs and URL-encode query values. They do not resume execution.

```text
GET /api/health
GET /api/traces/conversations
GET /api/traces/runs?conversation_id=CONVERSATION_ID
GET /api/traces/run?run_id=RUN_ID
GET /api/traces/events?run_id=RUN_ID&summary=1&after=0&limit=30
GET /api/traces/event?run_id=RUN_ID&event_id=EVENT_ID
GET /api/traces/export?conversation_id=CONVERSATION_ID
```

For example, with the server already running:

```sh
curl -s 'http://127.0.0.1:8000/api/health'
curl -s 'http://127.0.0.1:8000/api/traces/run?run_id=YOUR_RUN_ID'
```

For direct trace inspection, open the **trace database read-only**, not the buyer's checkpoint database for editing:

```sh
sqlite3 -readonly .data/checkpoints.traces.sqlite3
```

```sql
SELECT run_id, conversation_id, status, updated_at
FROM workflow_trace_runs
ORDER BY updated_at DESC LIMIT 10;

SELECT event_id, event_name, timestamp
FROM workflow_trace_events
WHERE run_id = 'YOUR_RUN_ID'
ORDER BY event_id;
```

These queries intentionally list metadata. Open a specific payload only when needed. LangGraph checkpoint internals are managed by its saver; do not “fix” a run by editing checkpoint blobs or approvals manually.

### 15.4 Find a function and its callers

From the repository root:

```sh
rg -n 'def _execute_agent|_execute_agent\(' src tests
rg -n 'vendor_quote_file_extractor' src tests web
rg -n 'confirmed_requirements' src/procurement_poc/workflow src/procurement_poc/agents
rg -n 'add_node|add_edge|add_conditional_edges' src/procurement_poc/dynamic_graph.py
```

Text search alone will miss some dynamic relationships. `execute_agent` is registered as a graph node, Hub runtimes are selected by ID, facade methods delegate, and port callbacks are passed as values. Use registration/wiring sites as well as literal call sites. The reference index's call hints are syntactic navigation aids, not a claim to recover every runtime call edge.

### 15.5 If something looks wrong, start here

| Symptom | First places to inspect |
|---|---|
| Browser changes do not appear | `shell.html`, generated `index.html`, build command and server `build_id`. |
| Request fails before planning | HTTP payload/credential checks, model settings and provider setup. |
| Wrong capability selected | Catalog scope/status/guidance, planning context payload, model draft and validation. |
| Agent receives an empty or wrong value | Planned assignment → normalized binding → reference resolution → worker inputs. |
| Already answered details are requested again | Gate confirmation records, current context, planning context projection, clarification origin and retry path. |
| Too few quote results reach evaluation | Fan-out source list, worker index/generation keys, `_join()` and failure aggregate. |
| A changed requirement uses an old result | Input read paths, affected consumers, step/completion/approval generations. |
| A stale approval is rejected | Current interrupt ID, browser card token and exclusive-run guard. |
| UI disconnects while work may have continued | Saved run snapshot and failed-node/interrupt state before retrying. |
| Model input is too large | Which call failed; planner payload versus protected synthesis data versus research guard. |
| Costs look absent or inconsistent | Provider usage metadata, configured input/output rates, event normalization; account for parallel timing. |
| UI claims distribution | Registered result, approved recipient identity/RFP digest and simulated receipt outcomes. |

### 15.6 Learn from executable examples

[`tests/support/workflow.py`](../tests/support/workflow.py) supplies scripted model/Hub doubles and isolated graph harnesses. [`tests/support/research.py`](../tests/support/research.py) supplies controlled search/model evidence. Read a test's arranged plan and resume decisions before following its assertions. These examples make the intended control flow easier to see than a nondeterministic model response.

| Learning question | Useful tests |
|---|---|
| How do planning, fan-out and approval work? | [`test_workflow_regressions.py`](../tests/test_workflow_regressions.py), [`test_review_regressions.py`](../tests/test_review_regressions.py) |
| What counts as sourcing completion? | [`test_sourcing_completion.py`](../tests/test_sourcing_completion.py), [`test_outcome_gates.py`](../tests/test_outcome_gates.py) |
| How are eligibility and shortlist explanations checked? | [`test_procurement_qualification.py`](../tests/test_procurement_qualification.py), [`test_shortlist_reporting.py`](../tests/test_shortlist_reporting.py) |
| How do traces and memory behave? | [`test_trace_regressions.py`](../tests/test_trace_regressions.py), [`test_trace_research_feedback.py`](../tests/test_trace_research_feedback.py) |
| How do research contracts and RFP recovery work? | [`test_generic_procurement.py`](../tests/test_generic_procurement.py), [`test_research_evidence.py`](../tests/test_research_evidence.py), [`test_rfp_research_recovery.py`](../tests/test_rfp_research_recovery.py) |
| How do history and frontend recovery behave? | [`test_ui_history.py`](../tests/test_ui_history.py), [`tests/ui/buyer_experience.mjs`](../tests/ui/buyer_experience.mjs) |
| What did the module refactor preserve? | [`test_module_boundaries.py`](../tests/test_module_boundaries.py) and [refactor evidence](PROJECT_REVIEW.md#latest-recorded-implementation-checks) |

The full acceptance specification is [E2E_ACCEPTANCE_SPEC.md](E2E_ACCEPTANCE_SPEC.md). Tests with scripted models establish controlled invariants, not live model quality. DOM tests with mocked HTTP are not a real-browser/live-backend run. Trace fixtures preserve specific historical cases, not a guarantee that every current plan will follow the same path.

## 16. How to change the project confidently

### 16.1 Choose the owner before changing code

| Desired change | Likely owner and adjacent checks |
|---|---|
| Add a capability | Runtime `run()` implementation, catalog schemas/scope/tool grants/versions, facades if needed, required approval/completion metadata, controlled lifecycle examples. |
| Change a procurement rule | Domain/tool implementation plus contract/evidence/confirmation implications; keep arithmetic out of planner prose. |
| Change planning | Planning phase/ports, validation and bindings; inspect both initial planning and resumed replans. |
| Change scheduling | Dispatch, state helpers, worker/join and graph routes; inspect unrelated parallel completion, empty/failed fan-outs and resume. |
| Change input forms | Catalog schema and gate rules, generic/specialized UI renderers, saved confirmations and revision behavior. |
| Change memory | Identify whether the request concerns durable state, conversation projection or a particular prompt; these have different owners. |
| Change providers | Model/search adapters, configuration/credential boundaries, usage/error handling and structured-output compatibility. |
| Change history presentation | Trace schema/API and frontend lazy detail/recovery paths; do not accidentally turn a history read into execution. |
| Rename/move a module | Canonical imports, compatibility identity, data-path resolution, scripts/tests/docs and public entry points. |

The contribution instructions require both repository review skills for changes. Code changes require the deterministic regression command:

```sh
PYTHONPATH=src .venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -v
```

Run affected browser/data/live-model checks when available, as defined in the acceptance specification. A passing deterministic suite is not a substitute for an uncovered live journey. This documentation-only change does not change runtime behavior and does not claim a fresh execution of those application tests.

### 16.2 Scripts and generated material

`scripts/build_web.py` builds/checks the frontend bundle. `validate_vendor_data.py` checks fixture identity/consistency. `check_repository.py` checks portable Markdown links and known secret patterns. `repository_files.py` defines what belongs in a review export. `export_review.py` creates a filtered export. These are maintenance utilities, not hidden workflow stages.

Do not study the exported copy in `artifacts/` as if it were a second active implementation. Do not edit `.venv/` libraries to change application behavior. Runtime `.data/` files are generated state, not fixture source. Consult [REPOSITORY_MAP.md](REPOSITORY_MAP.md) for retained/removed material and [DATA_FIXTURE_GUIDELINES.md](DATA_FIXTURE_GUIDELINES.md) before changing sample business evidence.

### 16.3 Explain the project back to a teammate

After reading, you should be able to follow this chain without opening every file at once:

> The browser sends a request to the HTTP handler. The supervisor loads conversation context and starts a checkpointed LangGraph run. Planning phases gather permitted contracts, ask a model for a typed plan, validate it and publish it for buyer review. After approval, the scheduler resolves inputs and sends ready tasks to registered implementations. Tools and domain rules produce evidence-backed results; generations and joins keep dependencies current and complete. Human gates confirm inputs and outputs. Outcome review continues, asks, revises or completes. Finalization returns a registered report or grounded synthesis, while the HTTP stream persists traces and updates the browser. Saved state, conversation memory and model prompts are different data structures with different lifetimes.

Then demonstrate the details with one concrete value: take a `quote_file_id` from discovery, find its fan-out worker input, open its parser, locate the normalized result, and show where evaluation consumes the joined array. That exercise connects the architecture to observable code.

### Documentation review boundary

This guide and its reference index were reviewed under the [Project Manager skill](../skills/procurement-poc-project-manager/SKILL.md) for learning order, buyer-flow clarity and honest capability descriptions, and the [Implementation Review skill](../skills/procurement-poc-review/SKILL.md) for source correspondence, data boundaries and recovery semantics. Source links/symbol locations are checked separately from runtime behavior. No new browser, external Hub, supplier, model-provider or procurement-data execution is implied by this documentation review. Current runtime evidence and outstanding coverage remain owned by [PROJECT_REVIEW.md](PROJECT_REVIEW.md) and the acceptance specification.

**Product review outcome:** no material documentation gaps remain within the requested learning journey. The guide separates the linear story from the exhaustive lookup index, distinguishes pending human decisions from completion, and labels fixture/research/simulation limitations.

**Implementation review outcome:** no material source-correspondence gaps remain after correcting the distinct input/fan-out reference representations and frontend reading order. Static checks matched all seventeen catalog agent/tool entries, all indexed declarations/callbacks and source-line destinations; Markdown tables, JSON examples and local contents links were checked. The four diagrams were manually reviewed against the described wiring; they were not rendered with a Mermaid engine. Upstream/unrelated worker arrival and incomplete fan-out behavior were reasoned through against dispatch/join code, not re-executed for this documentation task. The application regression suite was not rerun because this change affects documentation only.
