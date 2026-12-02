# Code reference: files, declarations and callbacks

**Lookup companion to [the guided walkthrough](CODEBASE_WALKTHROUGH.md). Start with the walkthrough; use this document when you want to open a particular implementation.**

This snapshot covers all 95 maintained Python modules under `src/procurement_poc/`, all 5 utility scripts, and 3 shared test-support modules: 593 named class/function/method declarations plus 15 anonymous lambda locations. It also covers all 12 maintained frontend JavaScript files and their 287 function/callback expressions. Classes count separately from their methods.

Each Python section gives responsibility, local import links, module data/schema names, declared class fields, and source links for every named definition. Function signatures show argument names/defaults; inspect the source for full annotations/decorators. Direct call hints are a short syntactic sample from that function’s own body, excluding nested function bodies. They do not prove that every branch executes, resolve all dynamic dispatch, or replace the workflow graph. A returned-key note lists possible literal dictionary branches, not a promise that all keys are returned together.

Source fragments use `#L<number>` so repository viewers can jump to the definition. If your local Markdown viewer opens only the file, use Go to Line with that number. Browser Find works well with an exact name such as `_resolve_reference`, `SampleVendorQuoteRepository` or `resumeDynamicWorkflow`.

## Index

- [Application entry and coordination](#application-entry-and-coordination)
- [HTTP transport and event loop](#http-transport-and-event-loop)
- [Workflow contracts and shared lifecycle helpers](#workflow-contracts-and-shared-lifecycle-helpers)
- [Planning phases](#planning-phases)
- [Execution and current-state interpretation](#execution-and-current-state-interpretation)
- [Human decisions and revision](#human-decisions-and-revision)
- [Catalog and Hub](#catalog-and-hub)
- [Local capability implementations](#local-capability-implementations)
- [Research capability implementations](#research-capability-implementations)
- [Tool operations and restricted facades](#tool-operations-and-restricted-facades)
- [Domain rules and evidence contracts](#domain-rules-and-evidence-contracts)
- [Provider integrations](#provider-integrations)
- [Persistence and settings](#persistence-and-settings)
- [Repository utility scripts](#repository-utility-scripts)
- [Shared deterministic example harnesses](#shared-deterministic-example-harnesses)
- [Frontend functions and callbacks](#frontend-functions-and-callbacks)
- [Non-function source and surrounding project material](#non-function-source-and-surrounding-project-material)

## Application entry and coordination

### src/procurement_poc/__init__.py

[Open source](../src/procurement_poc/__init__.py). Package entry and installation of the finite legacy-import compatibility layer. Importing the package does not start a procurement run.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/__main__.py

[Open source](../src/procurement_poc/__main__.py). Command-line argument parsing and direct supervisor invocation. There is no CLI resume flag; programmatic resume belongs to the supervisor/API. Compare the CLI’s non-streaming path with the browser path before diagnosing a trace difference.

**Direct local imports:** [procurement_poc.storage.checkpoint](../src/procurement_poc/storage/checkpoint.py), [procurement_poc.supervisor](../src/procurement_poc/supervisor.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [main](../src/procurement_poc/__main__.py#L12) | `async ()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `argparse.ArgumentParser`, `parser.add_argument`, `parser.parse_args`, `json.loads`, `args.context_file.read_text`. |

### src/procurement_poc/_compat.py

[Open source](../src/procurement_poc/_compat.py). Lazy aliases from old module names to canonical modules. Shared module identity matters for types, ContextVars and mocking; this is not another business implementation.

**Module data/configuration:** [LEGACY_MODULES](../src/procurement_poc/_compat.py#L12). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [_LegacyModuleLoader](../src/procurement_poc/_compat.py#L59) | `class: Loader` | Component/type declaration; inspect the members below. |
| [_LegacyModuleLoader.__init__](../src/procurement_poc/_compat.py#L60) | `(self, target)` | Constructs and stores this component’s dependencies/configuration. |
| [_LegacyModuleLoader.create_module](../src/procurement_poc/_compat.py#L63) | `(self, spec)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [_LegacyModuleLoader.exec_module](../src/procurement_poc/_compat.py#L66) | `(self, module)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `import_module`. |
| [_LegacyModuleFinder](../src/procurement_poc/_compat.py#L70) | `class: MetaPathFinder` | Component/type declaration; inspect the members below. |
| [_LegacyModuleFinder.find_spec](../src/procurement_poc/_compat.py#L71) | `(self, fullname, path=None, target=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `spec_from_loader`, `_LegacyModuleLoader`. |
| [install_legacy_imports](../src/procurement_poc/_compat.py#L78) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `sys.meta_path.insert`, `_LegacyModuleFinder`. |

### src/procurement_poc/dynamic_graph.py

[Open source](../src/procurement_poc/dynamic_graph.py). Composition root for the workflow: initial state, per-call planning collaborators, fixed LangGraph nodes/edges and conditional routing.

**Direct local imports:** [procurement_poc.storage.model_config](../src/procurement_poc/storage/model_config.py), [procurement_poc.integrations.model_runtime](../src/procurement_poc/integrations/model_runtime.py), [procurement_poc.catalog.hub](../src/procurement_poc/catalog/hub.py), [procurement_poc.workflow.validation](../src/procurement_poc/workflow/validation.py), [procurement_poc.workflow.evidence](../src/procurement_poc/workflow/evidence.py), [procurement_poc.workflow.human.revision](../src/procurement_poc/workflow/human/revision.py), [procurement_poc.workflow.presentation](../src/procurement_poc/workflow/presentation.py), [procurement_poc.workflow.completion](../src/procurement_poc/workflow/completion.py), [procurement_poc.runtime_identity](../src/procurement_poc/runtime_identity.py), [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py), [procurement_poc.workflow.observability](../src/procurement_poc/workflow/observability.py), [procurement_poc.workflow.streaming](../src/procurement_poc/workflow/streaming.py), [procurement_poc.workflow.human.gate_context](../src/procurement_poc/workflow/human/gate_context.py), [procurement_poc.workflow.human.approvals](../src/procurement_poc/workflow/human/approvals.py), [procurement_poc.workflow.outcomes](../src/procurement_poc/workflow/outcomes.py), [procurement_poc.workflow.human.clarification](../src/procurement_poc/workflow/human/clarification.py), [procurement_poc.workflow.execution.state](../src/procurement_poc/workflow/execution/state.py), [procurement_poc.workflow.execution.dispatch](../src/procurement_poc/workflow/execution/dispatch.py), [procurement_poc.workflow.execution.worker](../src/procurement_poc/workflow/execution/worker.py), [procurement_poc.workflow.planning](../src/procurement_poc/workflow/planning/__init__.py), [procurement_poc.workflow.prompts](../src/procurement_poc/workflow/prompts.py), [procurement_poc.workflow.planning.context](../src/procurement_poc/workflow/planning/context.py), [procurement_poc.workflow.planning.model](../src/procurement_poc/workflow/planning/model.py), [procurement_poc.workflow.planning.review](../src/procurement_poc/workflow/planning/review.py), [procurement_poc.workflow.planning.commit](../src/procurement_poc/workflow/planning/commit.py), [procurement_poc.workflow.planning.ports](../src/procurement_poc/workflow/planning/ports.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [DynamicWorkflowGraph](../src/procurement_poc/dynamic_graph.py#L48) | `class: WorkflowValidation, WorkflowEvidence, WorkflowRevision, WorkflowPresentation, WorkflowCompletion, WorkflowObservability, WorkflowStreaming, WorkflowGateContext, WorkflowApprovals, WorkflowOutcomes, WorkflowClarification, WorkflowState, WorkflowDispatch, WorkflowWorker` | Compose focused lifecycle components without changing checkpoint node identities. |
| [DynamicWorkflowGraph.__init__](../src/procurement_poc/dynamic_graph.py#L68) | `(self, hub, model_config, checkpoint_path, max_retries=1)` | Constructs and stores this component’s dependencies/configuration. |
| [DynamicWorkflowGraph.close](../src/procurement_poc/dynamic_graph.py#L81) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [DynamicWorkflowGraph._plan](../src/procurement_poc/dynamic_graph.py#L87) | `async (self, state)` | Wires phase ports/collaborators for this planning invocation and calls the pipeline. Calls: `PlanningPipeline`, `PlanningContextBuilder`, `ContextPorts`, `PlanningModel`, `ModelPorts`. |
| [DynamicWorkflowGraph._initial_state](../src/procurement_poc/dynamic_graph.py#L135) | `(self, request, context, run_id, conversation_memory=None)` | Builds the initial durable state dictionary for a new run. Calls: `asdict`, `self.model_config.load`. |
| [DynamicWorkflowGraph._run_config](../src/procurement_poc/dynamic_graph.py#L186) | `(cls, run_id)` | Returns dictionary branch(es) containing `configurable`, `run_name`, `tags`, `metadata`, `max_concurrency`, `recursion_limit`. Calls: `cls._max_concurrency`. |
| [DynamicWorkflowGraph.test_model](../src/procurement_poc/dynamic_graph.py#L196) | `async (self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._get_base_model`, `asdict`, `self.model_config.load`, `model.ainvoke`. |
| [DynamicWorkflowGraph._get_base_model](../src/procurement_poc/dynamic_graph.py#L201) | `(self, config_snapshot=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `asdict`, `self.model_config.load`, `configured_model`. |
| [DynamicWorkflowGraph._build](../src/procurement_poc/dynamic_graph.py#L205) | `(self, checkpointer)` | Registers lifecycle node functions, graph edges and conditional routes, then compiles with the supplied saver. Calls: `StateGraph`, `graph.add_node`, `graph.add_edge`, `graph.add_conditional_edges`, `graph.compile`. |
| [DynamicWorkflowGraph._after_plan](../src/procurement_poc/dynamic_graph.py#L260) | `(state)` | Conditional lifecycle route; inspect returned node names and state predicates. |
| [DynamicWorkflowGraph._after_input_revision](../src/procurement_poc/dynamic_graph.py#L272) | `(state)` | Conditional lifecycle route; inspect returned node names and state predicates. |
| [DynamicWorkflowGraph._after_plan_review](../src/procurement_poc/dynamic_graph.py#L278) | `(state)` | Conditional lifecycle route; inspect returned node names and state predicates. |
| [DynamicWorkflowGraph._after_outcome_review](../src/procurement_poc/dynamic_graph.py#L282) | `(cls, state)` | Conditional lifecycle route; inspect returned node names and state predicates. Calls: `cls._replans_per_checkpoint`. |
| [DynamicWorkflowGraph._after_post_wave_gate](../src/procurement_poc/dynamic_graph.py#L296) | `(cls, state)` | Conditional lifecycle route; inspect returned node names and state predicates. Calls: `cls._has_pending_human_gate`. |
| [DynamicWorkflowGraph._after_replan_budget](../src/procurement_poc/dynamic_graph.py#L306) | `(state)` | Conditional lifecycle route; inspect returned node names and state predicates. |
| [DynamicWorkflowGraph._after_clarification](../src/procurement_poc/dynamic_graph.py#L310) | `(state)` | Conditional lifecycle route; inspect returned node names and state predicates. |
| [DynamicWorkflowGraph._after_approval](../src/procurement_poc/dynamic_graph.py#L318) | `(state)` | Conditional lifecycle route; inspect returned node names and state predicates. |
| [DynamicWorkflowGraph._noop](../src/procurement_poc/dynamic_graph.py#L324) | `(_)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |

### src/procurement_poc/runtime_identity.py

[Open source](../src/procurement_poc/runtime_identity.py). Build fingerprint and process-local exclusion for overlapping execution of one saved run.

**Module data/configuration:** [BUILD_ID](../src/procurement_poc/runtime_identity.py#L23), [_active_runs](../src/procurement_poc/runtime_identity.py#L24), [_lock](../src/procurement_poc/runtime_identity.py#L25). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [source_build_id](../src/procurement_poc/runtime_identity.py#L8) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `Path(__file__).resolve`, `Path`, `(root / 'src' / 'procurement_poc').rglob`, `(root / 'web').glob`, `sha256`. |
| [exclusive_run](../src/procurement_poc/runtime_identity.py#L29) | `(checkpoint_path, run_id)` | Reject competing resumes instead of queuing an old approval for the next gate. The local HTTP server is one process. Distributed workers require an external lease/transaction and are deliberately outside this guard's guarantee. Calls: `Path(checkpoint_path).resolve`, `Path`, `_active_runs.discard`. |

### src/procurement_poc/supervisor.py

[Open source](../src/procurement_poc/supervisor.py). Application coordinator and service ownership: Hub, graph, trace/profile/config stores, streaming memory preparation and public administration methods.

**Direct local imports:** [procurement_poc.storage.agent_profiles](../src/procurement_poc/storage/agent_profiles.py), [procurement_poc.storage.checkpoint](../src/procurement_poc/storage/checkpoint.py), [procurement_poc.storage.model_config](../src/procurement_poc/storage/model_config.py), [procurement_poc.catalog.hub](../src/procurement_poc/catalog/hub.py), [procurement_poc.storage.trace_store](../src/procurement_poc/storage/trace_store.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [ProcurementSupervisor](../src/procurement_poc/supervisor.py#L14) | `class` | Thin application boundary around the discovered agent catalog and LangGraph runner. |
| [ProcurementSupervisor.__init__](../src/procurement_poc/supervisor.py#L17) | `(self, checkpointer=None, max_retries=1)` | Constructs and stores this component’s dependencies/configuration. Calls: `SQLiteCheckpointer`, `checkpoint_path.with_name`, `WorkflowTraceStore`, `build_agent_hub`, `AgentProfileStore`. |
| [ProcurementSupervisor.handle](../src/procurement_poc/supervisor.py#L42) | `async (self, request, context=None, run_id=None)` | Direct, non-streaming graph invocation; compare browser-only memory/trace handling separately. Calls: `self._dependency_error`, `self.dynamic_graph.invoke`. |
| [ProcurementSupervisor.handle_stream](../src/procurement_poc/supervisor.py#L47) | `async (self, request, context=None, run_id=None, conversation_id=None)` | Loads conversation memory and streams a new workflow through the graph. Calls: `self._dependency_error`, `self._conversation_memory`, `self.dynamic_graph.stream`. |
| [ProcurementSupervisor._conversation_memory](../src/procurement_poc/supervisor.py#L65) | `async (self, conversation_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.agent_catalog`, `self.trace_store.recent_conversation_memory`. |
| [ProcurementSupervisor._refresh_planner_retry_memory](../src/procurement_poc/supervisor.py#L90) | `async (self, run_id, decision)` | Returns dictionary branch(es) containing `_trusted_conversation_memory`. Calls: `self.trace_store.conversation_id_for_run`, `self._conversation_memory`. |
| [ProcurementSupervisor.resume](../src/procurement_poc/supervisor.py#L109) | `async (self, run_id, decision)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._dependency_error`, `self._refresh_planner_retry_memory`, `self.dynamic_graph.resume`. |
| [ProcurementSupervisor.resume_stream](../src/procurement_poc/supervisor.py#L115) | `async (self, run_id, decision)` | Refreshes supported retry context and streams continuation of an existing run. Calls: `self._dependency_error`, `self._refresh_planner_retry_memory`, `self.dynamic_graph.stream_resume`. |
| [ProcurementSupervisor.invoke_agent](../src/procurement_poc/supervisor.py#L122) | `async (self, agent_id, inputs)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.hub.invoke`. |
| [ProcurementSupervisor.agent_catalog](../src/procurement_poc/supervisor.py#L125) | `async (self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.hub.catalog`. |
| [ProcurementSupervisor.agent_catalog_summary](../src/procurement_poc/supervisor.py#L180) | `async (self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.agent_catalog`. |
| [ProcurementSupervisor.agent_details](../src/procurement_poc/supervisor.py#L192) | `async (self, agent_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `next`, `self.agent_catalog`, `LookupError`. |
| [ProcurementSupervisor.save_agent_profile](../src/procurement_poc/supervisor.py#L198) | `async (self, agent_id, description, planner_guidance, reset=False)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.agent_details`, `self.agent_profiles.reset`, `self.agent_profiles.save`. |
| [ProcurementSupervisor.test_model](../src/procurement_poc/supervisor.py#L206) | `async (self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._dependency_error`, `self.dynamic_graph.test_model`. |
| [ProcurementSupervisor._dependency_error](../src/procurement_poc/supervisor.py#L211) | `(self, action)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [ProcurementSupervisor.close](../src/procurement_poc/supervisor.py#L216) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.dynamic_graph.close`. |

### src/procurement_poc/webapp.py

[Open source](../src/procurement_poc/webapp.py). Server process entry point: configuration, service construction, HTTP serving and shutdown.

**Direct local imports:** [procurement_poc.storage.checkpoint](../src/procurement_poc/storage/checkpoint.py), [procurement_poc.supervisor](../src/procurement_poc/supervisor.py), [procurement_poc.runtime_identity](../src/procurement_poc/runtime_identity.py), [procurement_poc.server.runtime](../src/procurement_poc/server/runtime.py), [procurement_poc.server.http](../src/procurement_poc/server/http.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [main](../src/procurement_poc/webapp.py#L13) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `argparse.ArgumentParser`, `parser.add_argument`, `parser.parse_args`, `ProcurementSupervisor`, `SQLiteCheckpointer`. |

## HTTP transport and event loop

### src/procurement_poc/server/__init__.py

[Open source](../src/procurement_poc/server/__init__.py). Local HTTP transport and async runtime ownership.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/server/http.py

[Open source](../src/procurement_poc/server/http.py). HTTP routing, input checks, settings/history endpoints and SSE conversion/persistence. The handler class is nested inside handler_for().

**Direct local imports:** [procurement_poc.storage.model_config](../src/procurement_poc/storage/model_config.py), [procurement_poc.integrations.web_search](../src/procurement_poc/integrations/web_search.py), [procurement_poc.storage.credentials](../src/procurement_poc/storage/credentials.py), [procurement_poc.supervisor](../src/procurement_poc/supervisor.py), [procurement_poc.runtime_identity](../src/procurement_poc/runtime_identity.py), [procurement_poc.server.runtime](../src/procurement_poc/server/runtime.py).

**Module data/configuration:** [WEB_ROOT](../src/procurement_poc/server/http.py#L20). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [_resume_decision](../src/procurement_poc/server/http.py#L23) | `(payload)` | Returns dictionary branch(es) containing `retry_failed_task`. |
| [handler_for](../src/procurement_poc/server/http.py#L40) | `(supervisor, async_runtime=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `AsyncLoopRuntime`. |
| [handler_for.ProcurementHandler](../src/procurement_poc/server/http.py#L46) | `class: BaseHTTPRequestHandler` | Component/type declaration; inspect the members below. |
| [handler_for.ProcurementHandler._json](../src/procurement_poc/server/http.py#L47) | `(self, status, payload)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.dumps`, `self.send_response`, `self.send_header`, `self.end_headers`, `self.wfile.write`. |
| [handler_for.ProcurementHandler._payload](../src/procurement_poc/server/http.py#L56) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.loads`, `self.rfile.read`. |
| [handler_for.ProcurementHandler._stream](../src/procurement_poc/server/http.py#L65) | `(self, events, conversation_id=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.send_response`, `self.send_header`, `self.end_headers`, `runtime.run`, `forward`. |
| [handler_for.ProcurementHandler._stream.send_frame](../src/procurement_poc/server/http.py#L77) | `(frame)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.wfile.write`, `self.wfile.flush`. |
| [handler_for.ProcurementHandler._stream.forward](../src/procurement_poc/server/http.py#L81) | `async ()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `asyncio.to_thread`, `logging.exception`, `json.dumps`, `datetime.now(timezone.utc).isoformat`, `datetime.now`. |
| [handler_for.ProcurementHandler.do_GET](../src/procurement_poc/server/http.py#L142) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `urlparse`, `parse_qs`, `self._json`, `runtime.run`, `supervisor.agent_catalog_summary`. |
| [handler_for.ProcurementHandler.do_POST](../src/procurement_poc/server/http.py#L240) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `urlparse`, `unquote`, `self._payload`, `runtime.run`, `supervisor.save_agent_profile`. |
| [handler_for.ProcurementHandler.log_message](../src/procurement_poc/server/http.py#L341) | `(self, format, *args)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |

### src/procurement_poc/server/runtime.py

[Open source](../src/procurement_poc/server/runtime.py). Bridge from synchronous HTTP threads to one persistent asyncio event-loop thread and controlled shutdown.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [AsyncLoopRuntime](../src/procurement_poc/server/runtime.py#L11) | `class` | Keep async clients on one event loop for the lifetime of the sync HTTP server. |
| [AsyncLoopRuntime.__init__](../src/procurement_poc/server/runtime.py#L14) | `(self)` | Constructs and stores this component’s dependencies/configuration. Calls: `asyncio.new_event_loop`, `threading.Event`, `threading.Thread`, `self._thread.start`, `self._ready.wait`. |
| [AsyncLoopRuntime._run_loop](../src/procurement_poc/server/runtime.py#L27) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `asyncio.set_event_loop`, `self._ready.set`, `self._loop.run_forever`, `asyncio.all_tasks`, `task.cancel`. |
| [AsyncLoopRuntime.run](../src/procurement_poc/server/runtime.py#L40) | `(self, awaitable)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `threading.current_thread`, `asyncio.run_coroutine_threadsafe(awaitable, self._loop).result`, `asyncio.run_coroutine_threadsafe`. |
| [AsyncLoopRuntime.close](../src/procurement_poc/server/runtime.py#L47) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.run`, `drain_async_clients`, `logging.exception`, `self._loop.call_soon_threadsafe`. |
| [AsyncLoopRuntime.close.drain_async_clients](../src/procurement_poc/server/runtime.py#L51) | `async ()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `gc.collect`, `asyncio.sleep`, `asyncio.all_tasks`, `asyncio.current_task`, `task.done`. |

## Workflow contracts and shared lifecycle helpers

### src/procurement_poc/workflow/__init__.py

[Open source](../src/procurement_poc/workflow/__init__.py). Domain-independent planning, human review and graph execution components.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/workflow/bindings.py

[Open source](../src/procurement_poc/workflow/bindings.py). Input-schema checks, supported references, fan-out item binding and runtime value resolution.

**Direct local imports:** [procurement_poc.catalog.models](../src/procurement_poc/catalog/models.py), [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowBindings](../src/procurement_poc/workflow/bindings.py#L12) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowBindings._canonical_fanout_reference](../src/procurement_poc/workflow/bindings.py#L13) | `(self, reference, step, agents, steps_by_id, context)` | Resolve a catalog-declared alias only to one explicitly selected dependency. |
| [WorkflowBindings._validate_binding_contracts](../src/procurement_poc/workflow/bindings.py#L39) | `(self, proposed, agents, steps_by_id, inputs_by_step, for_each_by_step, context, memory, request)` | Reject impossible bindings before the buyer approves a graph. Dynamic gate values and open schemas remain runtime-validated. A fan-out output is an array of agent results, not the per-worker result schema. Calls: `reference_schema`, `compatible`, `gated`, `self._resolve_reference`, `self._validate_json_schema_value`. |
| [WorkflowBindings._validate_binding_contracts.path_schema](../src/procurement_poc/workflow/bindings.py#L49) | `(schema, path, reference)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `segment.isdigit`. |
| [WorkflowBindings._validate_binding_contracts.reference_schema](../src/procurement_poc/workflow/bindings.py#L67) | `(reference)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `path_schema`. |
| [WorkflowBindings._validate_binding_contracts.compatible](../src/procurement_poc/workflow/bindings.py#L82) | `(source, target, label)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `types`, `source_types.intersection`, `compatible`. |
| [WorkflowBindings._validate_binding_contracts.compatible.types](../src/procurement_poc/workflow/bindings.py#L83) | `(schema)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowBindings._validate_binding_contracts.gated](../src/procurement_poc/workflow/bindings.py#L101) | `(reference)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowBindings._planned_inputs_to_dict](../src/procurement_poc/workflow/bindings.py#L136) | `(inputs, step_id, explicit_buyer_texts=None, input_schema=None)` | Translate schema-constrained assignments into runtime bindings. Calls: `canonical_common_input`, `binding.validate_binding_shape`, `WorkflowBindings._buyer_literal_is_explicit`. |
| [WorkflowBindings._planned_inputs_to_dict.canonical_common_input](../src/procurement_poc/workflow/bindings.py#L147) | `(name)` | Returns dictionary branch(es) containing `$ref`. |
| [WorkflowBindings._buyer_literal_is_explicit](../src/procurement_poc/workflow/bindings.py#L206) | `(value, buyer_texts)` | Allow only scalar literals that are explicitly present in buyer text. Calls: `tokens`, `re.findall`. |
| [WorkflowBindings._buyer_literal_is_explicit.tokens](../src/procurement_poc/workflow/bindings.py#L210) | `(text)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.findall`, `token[0].isdigit`. |
| [WorkflowBindings._normalize_request_field_references](../src/procurement_poc/workflow/bindings.py#L243) | `(cls, value)` | Route structured request.&lt;field&gt; bindings to their context.&lt;field&gt; source. The workflow request is stored as plain text. Older or imprecise model plans sometimes treat it as an object; normalize those references to the structured context namespace so missing data follows the normal clarification path. Calls: `cls._normalize_request_field_reference`, `cls._normalize_request_field_references`. |
| [WorkflowBindings._normalize_request_field_reference](../src/procurement_poc/workflow/bindings.py#L259) | `(reference)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowBindings._validate_input_schema](../src/procurement_poc/workflow/bindings.py#L265) | `(step_id, inputs, agent)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `MissingPlanInputError`. |
| [WorkflowBindings._references](../src/procurement_poc/workflow/bindings.py#L285) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `WorkflowBindings._references`. |
| [WorkflowBindings._contains_item_binding](../src/procurement_poc/workflow/bindings.py#L299) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `WorkflowBindings._contains_item_binding`. |
| [WorkflowBindings._validate_reference](../src/procurement_poc/workflow/bindings.py#L309) | `(reference, step, steps_by_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowBindings._assert_acyclic](../src/procurement_poc/workflow/bindings.py#L327) | `(steps)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `visit`. |
| [WorkflowBindings._assert_acyclic.visit](../src/procurement_poc/workflow/bindings.py#L332) | `(step_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `visit`, `visiting.remove`. |
| [WorkflowBindings._validate_json_schema_value](../src/procurement_poc/workflow/bindings.py#L348) | `(cls, value, schema, path)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `math.isfinite`, `map`, `cls._validate_json_schema_value`, `abs`, `re.search`. |
| [WorkflowBindings._resolve_bindings](../src/procurement_poc/workflow/bindings.py#L410) | `(cls, value, graph_data, item=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._resolve_reference`, `cls._resolve_bindings`. |
| [WorkflowBindings._resolve_reference](../src/procurement_poc/workflow/bindings.py#L422) | `(reference, graph_data)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |

### src/procurement_poc/workflow/completion.py

[Open source](../src/procurement_poc/workflow/completion.py). Catalog-declared endpoint requirements and evidence-based completion gaps, independent of a model merely saying complete.

**Direct local imports:** [procurement_poc.catalog.scope](../src/procurement_poc/catalog/scope.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowCompletion](../src/procurement_poc/workflow/completion.py#L11) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowCompletion._request_completion_requirements](../src/procurement_poc/workflow/completion.py#L13) | `(state, catalog)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `deepcopy`, `WorkflowCompletion._matching_completion_requirements`, `request_in_scope`. |
| [WorkflowCompletion._matching_completion_requirements](../src/procurement_poc/workflow/completion.py#L30) | `(state, catalog)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.search`, `deepcopy`. |
| [WorkflowCompletion._completion_criteria_with_requirements](../src/procurement_poc/workflow/completion.py#L43) | `(criteria, requirements)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `dict.fromkeys`. |
| [WorkflowCompletion._validate_completion_coverage](../src/procurement_poc/workflow/completion.py#L47) | `(steps, requirements)` | Reject an intermediate-only graph before it can reach plan approval. Calls: `selected.intersection`. |
| [WorkflowCompletion._completion_capability_gap](../src/procurement_poc/workflow/completion.py#L60) | `(requirements, permitted, discovered)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `allowed.intersection`. |
| [WorkflowCompletion._completion_gaps](../src/procurement_poc/workflow/completion.py#L73) | `(self, state)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._current_outputs`, `self._active_plan`. |
| [WorkflowCompletion._enforce_completion_requirements](../src/procurement_poc/workflow/completion.py#L92) | `(self, state, assessment)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._completion_gaps`, `self._failed_step_ids`, `self._blocked_step_ids`, `available.intersection`, `self._pending_completion_steps`. |
| [WorkflowCompletion._pending_completion_steps](../src/procurement_poc/workflow/completion.py#L122) | `(self, state)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._completed_step_ids`, `self._active_plan`. |

### src/procurement_poc/workflow/contracts.py

[Open source](../src/procurement_poc/workflow/contracts.py). Pydantic model decisions, TypedDict state and reducer annotations. Compare proposed plan contracts with normalized executable steps.

**PlannedInput declared fields:** [name](../src/procurement_poc/workflow/contracts.py#L15), [source](../src/procurement_poc/workflow/contracts.py#L16), [reference](../src/procurement_poc/workflow/contracts.py#L19), [literal_value](../src/procurement_poc/workflow/contracts.py#L22).

**PlannedStep declared fields:** [step_id](../src/procurement_poc/workflow/contracts.py#L41), [agent_id](../src/procurement_poc/workflow/contracts.py#L42), [depends_on](../src/procurement_poc/workflow/contracts.py#L43), [inputs](../src/procurement_poc/workflow/contracts.py#L44), [for_each](../src/procurement_poc/workflow/contracts.py#L47), [rationale](../src/procurement_poc/workflow/contracts.py#L48), [success_criteria](../src/procurement_poc/workflow/contracts.py#L49).

**WorkflowPlan declared fields:** [plan_summary](../src/procurement_poc/workflow/contracts.py#L57), [goal_statement](../src/procurement_poc/workflow/contracts.py#L58), [completion_criteria](../src/procurement_poc/workflow/contracts.py#L59), [clarification_question](../src/procurement_poc/workflow/contracts.py#L60), [revisit_step_ids](../src/procurement_poc/workflow/contracts.py#L63), [steps](../src/procurement_poc/workflow/contracts.py#L66).

**OutcomeAssessment declared fields:** [decision](../src/procurement_poc/workflow/contracts.py#L89), [reason](../src/procurement_poc/workflow/contracts.py#L92), [question](../src/procurement_poc/workflow/contracts.py#L93), [input_gate_step_id](../src/procurement_poc/workflow/contracts.py#L94), [step_ids_to_revisit](../src/procurement_poc/workflow/contracts.py#L98).

**FinalResponse declared fields:** [answer](../src/procurement_poc/workflow/contracts.py#L105).

**GraphState declared fields:** [run_id](../src/procurement_poc/workflow/contracts.py#L113), [request](../src/procurement_poc/workflow/contracts.py#L114), [context](../src/procurement_poc/workflow/contracts.py#L115), [conversation_memory](../src/procurement_poc/workflow/contracts.py#L116), [llm_config](../src/procurement_poc/workflow/contracts.py#L117), [policy_version](../src/procurement_poc/workflow/contracts.py#L118), [workspace_allowed_agent_ids](../src/procurement_poc/workflow/contracts.py#L119), [workspace_allowed_tool_ids](../src/procurement_poc/workflow/contracts.py#L120), [catalog_snapshot](../src/procurement_poc/workflow/contracts.py#L121), [run_manifest](../src/procurement_poc/workflow/contracts.py#L122), [plan](../src/procurement_poc/workflow/contracts.py#L123), [approved_plan](../src/procurement_poc/workflow/contracts.py#L124), [plan_summary](../src/procurement_poc/workflow/contracts.py#L125), [goal_statement](../src/procurement_poc/workflow/contracts.py#L126), [completion_criteria](../src/procurement_poc/workflow/contracts.py#L127), [completion_requirements](../src/procurement_poc/workflow/contracts.py#L128), [execution_waves](../src/procurement_poc/workflow/contracts.py#L129), [outputs](../src/procurement_poc/workflow/contracts.py#L130), [worker_results](../src/procurement_poc/workflow/contracts.py#L131), [completed_steps](../src/procurement_poc/workflow/contracts.py#L132), [step_generations](../src/procurement_poc/workflow/contracts.py#L133), [completed_generations](../src/procurement_poc/workflow/contracts.py#L134), [approval_generations](../src/procurement_poc/workflow/contracts.py#L135), [confirmed_gate_inputs](../src/procurement_poc/workflow/contracts.py#L136), [events](../src/procurement_poc/workflow/contracts.py#L137), [selected_agents](../src/procurement_poc/workflow/contracts.py#L138), [approvals](../src/procurement_poc/workflow/contracts.py#L139), [workflow_control_acknowledgements](../src/procurement_poc/workflow/contracts.py#L140), [llm_usage](../src/procurement_poc/workflow/contracts.py#L141), [plan_approved](../src/procurement_poc/workflow/contracts.py#L142), [replan_requested](../src/procurement_poc/workflow/contracts.py#L143), [replan_reason](../src/procurement_poc/workflow/contracts.py#L144), [replan_review_required](../src/procurement_poc/workflow/contracts.py#L145), [replan_step_ids](../src/procurement_poc/workflow/contracts.py#L146), [replan_count](../src/procurement_poc/workflow/contracts.py#L147), [replans_since_checkpoint](../src/procurement_poc/workflow/contracts.py#L148), [clarification_origin](../src/procurement_poc/workflow/contracts.py#L149), [clarification_replan_pending](../src/procurement_poc/workflow/contracts.py#L150), [planner_context_retry_count](../src/procurement_poc/workflow/contracts.py#L151), [clarification_history](../src/procurement_poc/workflow/contracts.py#L152), [outcome_decision](../src/procurement_poc/workflow/contracts.py#L153), [outcome_assessment](../src/procurement_poc/workflow/contracts.py#L154), [workflow_resolution](../src/procurement_poc/workflow/contracts.py#L155), [status](../src/procurement_poc/workflow/contracts.py#L156), [clarification_question](../src/procurement_poc/workflow/contracts.py#L157), [pending_input_revision](../src/procurement_poc/workflow/contracts.py#L158), [input_revision_review_required](../src/procurement_poc/workflow/contracts.py#L159), [input_revision_count](../src/procurement_poc/workflow/contracts.py#L160), [final_answer](../src/procurement_poc/workflow/contracts.py#L161).

**WorkerState declared fields:** [llm_config](../src/procurement_poc/workflow/contracts.py#L165), [clarification_history](../src/procurement_poc/workflow/contracts.py#L166), [request](../src/procurement_poc/workflow/contracts.py#L167), [context](../src/procurement_poc/workflow/contracts.py#L168), [outputs](../src/procurement_poc/workflow/contracts.py#L169), [step](../src/procurement_poc/workflow/contracts.py#L170), [inputs](../src/procurement_poc/workflow/contracts.py#L171), [fan_out_index](../src/procurement_poc/workflow/contracts.py#L172), [fan_out_item](../src/procurement_poc/workflow/contracts.py#L173), [dispatch_error](../src/procurement_poc/workflow/contracts.py#L174), [parallel_group_id](../src/procurement_poc/workflow/contracts.py#L175), [parallel_group_size](../src/procurement_poc/workflow/contracts.py#L176), [step_generation](../src/procurement_poc/workflow/contracts.py#L177), [parallel_index](../src/procurement_poc/workflow/contracts.py#L178), [parallel](../src/procurement_poc/workflow/contracts.py#L179), [concurrency_limit](../src/procurement_poc/workflow/contracts.py#L180), [workspace_allowed_agent_ids](../src/procurement_poc/workflow/contracts.py#L181), [workspace_allowed_tool_ids](../src/procurement_poc/workflow/contracts.py#L182), [tool_contract_version](../src/procurement_poc/workflow/contracts.py#L183).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [PlannedInput](../src/procurement_poc/workflow/contracts.py#L10) | `class: BaseModel` | One typed assignment from a plan step to a registered agent input. |
| [PlannedInput.validate_binding_shape](../src/procurement_poc/workflow/contracts.py#L25) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [PlannedStep](../src/procurement_poc/workflow/contracts.py#L38) | `class: BaseModel` | Component/type declaration; inspect the members below. |
| [WorkflowPlan](../src/procurement_poc/workflow/contracts.py#L54) | `class: BaseModel` | Component/type declaration; inspect the members below. |
| [WorkflowPlan.validate_decision_shape](../src/procurement_poc/workflow/contracts.py#L68) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [OutcomeAssessment](../src/procurement_poc/workflow/contracts.py#L88) | `class: BaseModel` | Component/type declaration; inspect the members below. |
| [FinalResponse](../src/procurement_poc/workflow/contracts.py#L104) | `class: BaseModel` | Component/type declaration; inspect the members below. |
| [MissingPlanInputError](../src/procurement_poc/workflow/contracts.py#L108) | `class: ValueError` | Raised when a planner placeholder violates an agent's declared input contract. |
| [GraphState](../src/procurement_poc/workflow/contracts.py#L112) | `class: TypedDict` | Component/type declaration; inspect the members below. |
| [WorkerState](../src/procurement_poc/workflow/contracts.py#L164) | `class: TypedDict` | Component/type declaration; inspect the members below. |

### src/procurement_poc/workflow/evidence.py

[Open source](../src/procurement_poc/workflow/evidence.py). Current-result projection, context outlines and bounded model payloads while preserving full checkpointed outputs.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowEvidence](../src/procurement_poc/workflow/evidence.py#L9) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowEvidence._context_outline](../src/procurement_poc/workflow/evidence.py#L26) | `(cls, context, depth=0)` | Returns dictionary branch(es) containing `type`, `fields`, `length`, `item_shape`. Calls: `cls._context_outline`. |
| [WorkflowEvidence._compact_prompt_value](../src/procurement_poc/workflow/evidence.py#L47) | `(cls, value, max_chars, depth=0)` | Build a bounded evidence view without mutating the checkpointed agent result. Calls: `json.dumps`, `entries.sort`, `cls._allocate_prompt_budgets`, `cls._compact_prompt_value`. |
| [WorkflowEvidence._compact_prompt_value.entry_order](../src/procurement_poc/workflow/evidence.py#L76) | `(item)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.dumps`. |
| [WorkflowEvidence._allocate_prompt_budgets](../src/procurement_poc/workflow/evidence.py#L155) | `(sizes, total)` | Keep short facts whole; share the remainder across bulky evidence. |
| [WorkflowEvidence._project_evidence](../src/procurement_poc/workflow/evidence.py#L166) | `(cls, value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._project_evidence`. |
| [WorkflowEvidence._model_outputs](../src/procurement_poc/workflow/evidence.py#L180) | `(self, state)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `deepcopy`, `self._current_outputs`, `self._confirmed_gate_records`, `self._project_evidence`. |
| [WorkflowEvidence._bound_model_payload](../src/procurement_poc/workflow/evidence.py#L194) | `(cls, payload)` | Reserve the control contract first; compact only supporting evidence. Calls: `size`, `cls._project_evidence`, `cls._allocate_prompt_budgets`, `cls._compact_prompt_value`. |

**Anonymous Python callables:** [lambda at 196:16](../src/procurement_poc/workflow/evidence.py#L196). These are callbacks/key functions at the linked expressions, not separately importable symbols.

### src/procurement_poc/workflow/observability.py

[Open source](../src/procurement_poc/workflow/observability.py). Trace envelopes and model-usage/cost accounting used by lifecycle nodes.

**Direct local imports:** [procurement_poc.runtime_identity](../src/procurement_poc/runtime_identity.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowObservability](../src/procurement_poc/workflow/observability.py#L11) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowObservability._trace_event](../src/procurement_poc/workflow/observability.py#L13) | `(event, run_id, **details)` | Returns dictionary branch(es) containing `kind`, `build_id`, `event`, `run_id`, `timestamp`, `latency_ms`, `latency_status`, `input_tokens`. Calls: `datetime.now(timezone.utc).isoformat`, `datetime.now`. |
| [WorkflowObservability._raw_message_details](../src/procurement_poc/workflow/observability.py#L57) | `(message)` | Returns dictionary branch(es) containing `content`, `tool_calls`, `model`, `finish_reason`. |
| [WorkflowObservability._usage_with_cost](../src/procurement_poc/workflow/observability.py#L69) | `(message, config)` | Returns dictionary branch(es) containing `input_tokens`, `output_tokens`, `total_tokens`, `cached_input_tokens`, `input_cost_per_1m_tokens_usd`, `output_cost_per_1m_tokens_usd`, `cached_input_cost_per_1m_tokens_usd`, `input_cost_usd`. Calls: `token_count`. |
| [WorkflowObservability._usage_with_cost.token_count](../src/procurement_poc/workflow/observability.py#L75) | `(*keys)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowObservability._unwrap_agent_observability](../src/procurement_poc/workflow/observability.py#L124) | `(result)` | Unwrap the optional Agent Hub response envelope carrying model-level spans. |
| [WorkflowObservability._record_agent_model_calls](../src/procurement_poc/workflow/observability.py#L137) | `(self, task, model_calls, writer)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `uuid.uuid4`, `self._trace_event`. |

### src/procurement_poc/workflow/outcomes.py

[Open source](../src/procurement_poc/workflow/outcomes.py). Post-wave outcome assessment, guarded transitions and preparation for selective replanning.

**Direct local imports:** [procurement_poc.catalog.hub](../src/procurement_poc/catalog/hub.py), [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowOutcomes](../src/procurement_poc/workflow/outcomes.py#L15) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowOutcomes._outcome_review](../src/procurement_poc/workflow/outcomes.py#L16) | `async (self, state)` | Checks current progress and guarded model assessment before continuation, clarification, replanning or completion. Calls: `self._active_plan`, `self._completed_step_ids`, `self._workflow_control_requests`, `self._plan_projection`, `self._model_outputs`. |
| [WorkflowOutcomes._prepare_replan](../src/procurement_poc/workflow/outcomes.py#L403) | `(self, state)` | Invalidate reviewer-selected work and its dependents before asking the planner again. Calls: `self._active_plan`, `self._failed_step_ids`, `get_stream_writer()`, `self._trace_event`. |

### src/procurement_poc/workflow/presentation.py

[Open source](../src/procurement_poc/workflow/presentation.py). Registered terminal reports, bounded final synthesis and public response/interrupt presentation.

**Direct local imports:** [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py), [procurement_poc.runtime_identity](../src/procurement_poc/runtime_identity.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowPresentation](../src/procurement_poc/workflow/presentation.py#L15) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowPresentation._result_field](../src/procurement_poc/workflow/presentation.py#L17) | `(result, path)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowPresentation._decision_evidence](../src/procurement_poc/workflow/presentation.py#L24) | `(self, state)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._current_outputs`, `self._active_plan`, `self._contains_execution_failure`, `self._contains_execution_block`, `deepcopy`. |
| [WorkflowPresentation._terminal_report](../src/procurement_poc/workflow/presentation.py#L40) | `(self, state)` | Use a registered report only after the entire approved graph and its gates finish. Calls: `self._active_plan`, `self._completion_gaps`, `self._completed_step_ids`, `self._failed_step_ids`, `self._blocked_step_ids`. |
| [WorkflowPresentation._finalize](../src/procurement_poc/workflow/presentation.py#L65) | `async (self, state)` | Produces cancellation/clarification output, an eligible registered terminal report, or bounded model synthesis. Calls: `self._trace_event`, `self._completion_gaps`, `self._terminal_report`, `perf_counter`, `self._get_base_model(model_config).with_structured_output`. |
| [WorkflowPresentation._response](../src/procurement_poc/workflow/presentation.py#L201) | `(self, state, run_id)` | Builds the public result with current outputs and buyer-facing interrupt/status metadata. Calls: `self._blocked_step_ids`, `self._has_confirmed_gate_context`, `self._input_revision_options`, `dict.fromkeys`, `self._active_plan`. |

### src/procurement_poc/workflow/prompts.py

[Open source](../src/procurement_poc/workflow/prompts.py). Supervisor planning and outcome instructions. Prompt guidance supplements runtime checks; it does not replace them.

**Module data/configuration:** [PLANNING_CONTRACT](../src/procurement_poc/workflow/prompts.py#L3). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [planner_instructions](../src/procurement_poc/workflow/prompts.py#L28) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. |

### src/procurement_poc/workflow/streaming.py

[Open source](../src/procurement_poc/workflow/streaming.py). Checkpoint-backed invoke/resume, async event streaming, interrupt validation and supported failed-node retry.

**Direct local imports:** [procurement_poc.runtime_identity](../src/procurement_poc/runtime_identity.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowStreaming](../src/procurement_poc/workflow/streaming.py#L15) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowStreaming.invoke](../src/procurement_poc/workflow/streaming.py#L16) | `async (self, request, context=None, run_id=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `uuid.uuid4`, `self._initial_state`, `exclusive_run`, `AsyncSqliteSaver.from_conn_string`, `self._build`. |
| [WorkflowStreaming.stream](../src/procurement_poc/workflow/streaming.py#L28) | `async (self, request, context=None, run_id=None, conversation_memory=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `uuid.uuid4`, `perf_counter`, `self._initial_state`, `self._stream_graph`, `self._trace_event`. |
| [WorkflowStreaming.stream_resume](../src/procurement_poc/workflow/streaming.py#L58) | `async (self, run_id, decision)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `perf_counter`, `Command`, `self._stream_graph`, `self._trace_event`. |
| [WorkflowStreaming._failed_node_names](../src/procurement_poc/workflow/streaming.py#L84) | `(cls, snapshot)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowStreaming._ensure_retryable_failed_task](../src/procurement_poc/workflow/streaming.py#L92) | `(cls, snapshot)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._failed_node_names`. |
| [WorkflowStreaming._stream_graph](../src/procurement_poc/workflow/streaming.py#L104) | `async (self, graph_input, run_id, *, retry_failed_task=False)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._run_config`, `exclusive_run`, `AsyncSqliteSaver.from_conn_string`, `self._build`, `app.aget_state`. |
| [WorkflowStreaming._stream_graph.total_or_none](../src/procurement_poc/workflow/streaming.py#L201) | `(field)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowStreaming._stream_graph.model_total](../src/procurement_poc/workflow/streaming.py#L212) | `(calls, field)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowStreaming.resume](../src/procurement_poc/workflow/streaming.py#L253) | `async (self, run_id, decision)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `exclusive_run`, `AsyncSqliteSaver.from_conn_string`, `self._build`, `self._run_config`, `self._ensure_retryable_failed_task`. |
| [WorkflowStreaming._validate_resume_checkpoint](../src/procurement_poc/workflow/streaming.py#L268) | `(snapshot, decision)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |

### src/procurement_poc/workflow/validation.py

[Open source](../src/procurement_poc/workflow/validation.py). Validate a proposed dependency graph against registered agents, bindings, approval provenance and available inputs; return executable records.

**Direct local imports:** [procurement_poc.catalog.models](../src/procurement_poc/catalog/models.py), [procurement_poc.catalog.scope](../src/procurement_poc/catalog/scope.py), [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py), [procurement_poc.workflow.bindings](../src/procurement_poc/workflow/bindings.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowValidation](../src/procurement_poc/workflow/validation.py#L14) | `class: WorkflowBindings` | Component/type declaration; inspect the members below. |
| [WorkflowValidation._agent_record](../src/procurement_poc/workflow/validation.py#L16) | `(agent)` | Returns dictionary branch(es) containing `agent_id`, `name`, `description`, `tools`, `input_schema`, `output_schema`, `trust_zone`, `approval_after`. |
| [WorkflowValidation._normalized_request_signature](../src/procurement_poc/workflow/validation.py#L39) | `(cls, value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.findall`. |
| [WorkflowValidation._validate_plan](../src/procurement_poc/workflow/validation.py#L42) | `(self, proposed, catalog, context=None, conversation_memory=None, completed_plan_steps=None, request='', buyer_clarifications=None, allow_prior_approved_results=True)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.compile`, `step_id_pattern.fullmatch`, `validate_request_scope`, `self._planned_inputs_to_dict`, `self._normalize_request_field_references`. |
| [WorkflowValidation._validate_plan.is_approved_source](../src/procurement_poc/workflow/validation.py#L69) | `(candidate, expected_agent_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowValidation._validate_plan.verified_memory_sources](../src/procurement_poc/workflow/validation.py#L80) | `(expected_agent_id)` | Return only prior same-conversation results carrying a persisted HITL receipt. Calls: `self._resolve_reference`. |

## Planning phases

### src/procurement_poc/workflow/planning/__init__.py

[Open source](../src/procurement_poc/workflow/planning/__init__.py). Planning pipeline assembled from explicit, independently usable phases.

**Module data/configuration:** [WorkflowPlanning](../src/procurement_poc/workflow/planning/__init__.py#L5), [__all__](../src/procurement_poc/workflow/planning/__init__.py#L6). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/workflow/planning/commit.py

[Open source](../src/procurement_poc/workflow/planning/commit.py). Converts a valid decision into state updates: normalized plan, pinned manifest, generations, execution waves and renewed-review requirement.

**Direct local imports:** [procurement_poc.runtime_identity](../src/procurement_poc/runtime_identity.py), [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py), [procurement_poc.workflow.planning.contracts](../src/procurement_poc/workflow/planning/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [PlanningCommit](../src/procurement_poc/workflow/planning/commit.py#L17) | `class` | Component/type declaration; inspect the members below. |
| [PlanningCommit.__init__](../src/procurement_poc/workflow/planning/commit.py#L18) | `(self, ports)` | Constructs and stores this component’s dependencies/configuration. |
| [PlanningCommit._commit_planner_decision](../src/procurement_poc/workflow/planning/commit.py#L21) | `(self, state, context, decision, writer)` | Publishes the validated plan and manifest with reuse/generation/review decisions. Calls: `completed_ids.difference_update`, `self.ports.trace_event`, `self.ports.plan_projection`, `self.ports.execution_waves`, `next`. |

### src/procurement_poc/workflow/planning/context.py

[Open source](../src/procurement_poc/workflow/planning/context.py). Builds the permitted catalog and planner payload, including current confirmed values and eligible memory.

**Direct local imports:** [procurement_poc.catalog.hub](../src/procurement_poc/catalog/hub.py), [procurement_poc.catalog.scope](../src/procurement_poc/catalog/scope.py), [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py), [procurement_poc.workflow.prompts](../src/procurement_poc/workflow/prompts.py), [procurement_poc.workflow.planning.contracts](../src/procurement_poc/workflow/planning/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [PlanningContextBuilder](../src/procurement_poc/workflow/planning/context.py#L17) | `class` | Component/type declaration; inspect the members below. |
| [PlanningContextBuilder.__init__](../src/procurement_poc/workflow/planning/context.py#L18) | `(self, ports)` | Constructs and stores this component’s dependencies/configuration. |
| [PlanningContextBuilder._configured_allowlist](../src/procurement_poc/workflow/planning/context.py#L22) | `(primary, legacy)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [PlanningContextBuilder._build_planning_context](../src/procurement_poc/workflow/planning/context.py#L28) | `async (self, state, writer)` | Selects permitted contracts and builds the planner payload from current state and eligible memory. Calls: `self.ports.active_plan`, `self.ports.trace_event`, `RemoteAgentHub._parse_spec`, `self.ports.catalog`, `self._configured_allowlist`. |

### src/procurement_poc/workflow/planning/contracts.py

[Open source](../src/procurement_poc/workflow/planning/contracts.py). Ephemeral records passed between planning phases, separate from durable graph state.

**Direct local imports:** [procurement_poc.catalog.models](../src/procurement_poc/catalog/models.py), [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py).

**PlanningContext declared fields:** [is_replan](../src/procurement_poc/workflow/planning/contracts.py#L13), [discovered_by_id](../src/procurement_poc/workflow/planning/contracts.py#L14), [agent_specs](../src/procurement_poc/workflow/planning/contracts.py#L15), [catalog](../src/procurement_poc/workflow/planning/contracts.py#L16), [completion_requirements](../src/procurement_poc/workflow/planning/contracts.py#L17), [permitted_tool_ids](../src/procurement_poc/workflow/planning/contracts.py#L18), [completed_ids](../src/procurement_poc/workflow/planning/contracts.py#L19), [previous_plan](../src/procurement_poc/workflow/planning/contracts.py#L20), [completed_records](../src/procurement_poc/workflow/planning/contracts.py#L21), [planner_conversation_memory](../src/procurement_poc/workflow/planning/contracts.py#L22), [payload](../src/procurement_poc/workflow/planning/contracts.py#L23).

**PlannerDraft declared fields:** [plan](../src/procurement_poc/workflow/planning/contracts.py#L28), [structured](../src/procurement_poc/workflow/planning/contracts.py#L29), [schema_validation_error](../src/procurement_poc/workflow/planning/contracts.py#L30), [usage_records](../src/procurement_poc/workflow/planning/contracts.py#L31).

**PlanDecision declared fields:** [plan](../src/procurement_poc/workflow/planning/contracts.py#L36), [goal_statement](../src/procurement_poc/workflow/planning/contracts.py#L37), [completion_criteria](../src/procurement_poc/workflow/planning/contracts.py#L38), [usage_records](../src/procurement_poc/workflow/planning/contracts.py#L39), [validated_steps](../src/procurement_poc/workflow/planning/contracts.py#L40), [revisited_step_ids](../src/procurement_poc/workflow/planning/contracts.py#L41).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [PlanningContext](../src/procurement_poc/workflow/planning/contracts.py#L12) | `class` | Component/type declaration; inspect the members below. |
| [PlannerDraft](../src/procurement_poc/workflow/planning/contracts.py#L27) | `class` | Component/type declaration; inspect the members below. |
| [PlanDecision](../src/procurement_poc/workflow/planning/contracts.py#L35) | `class` | Component/type declaration; inspect the members below. |

### src/procurement_poc/workflow/planning/model.py

[Open source](../src/procurement_poc/workflow/planning/model.py). Requests the structured WorkflowPlan and records its model-call outcome/usage.

**Direct local imports:** [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py), [procurement_poc.workflow.planning.contracts](../src/procurement_poc/workflow/planning/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [PlanningModel](../src/procurement_poc/workflow/planning/model.py#L16) | `class` | Component/type declaration; inspect the members below. |
| [PlanningModel.__init__](../src/procurement_poc/workflow/planning/model.py#L17) | `(self, ports)` | Constructs and stores this component’s dependencies/configuration. |
| [PlanningModel._request_planner_draft](../src/procurement_poc/workflow/planning/model.py#L20) | `async (self, state, context, planner, writer)` | Calls the structured planner and packages its parsed draft, schema error and usage. Calls: `self.ports.planner_instructions`, `json.dumps`, `uuid.uuid4`, `perf_counter`, `self.ports.trace_event`. |

### src/procurement_poc/workflow/planning/pipeline.py

[Open source](../src/procurement_poc/workflow/planning/pipeline.py). Sequences context → model draft → review/repair → commit, using explicit collaborator objects.

**Direct local imports:** [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py), [procurement_poc.workflow.planning.contracts](../src/procurement_poc/workflow/planning/contracts.py), [procurement_poc.workflow.planning.context](../src/procurement_poc/workflow/planning/context.py), [procurement_poc.workflow.planning.model](../src/procurement_poc/workflow/planning/model.py), [procurement_poc.workflow.planning.review](../src/procurement_poc/workflow/planning/review.py), [procurement_poc.workflow.planning.commit](../src/procurement_poc/workflow/planning/commit.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [PlanningPipeline](../src/procurement_poc/workflow/planning/pipeline.py#L15) | `class` | Run independent planning phases through explicit collaborators. |
| [PlanningPipeline.__init__](../src/procurement_poc/workflow/planning/pipeline.py#L18) | `(self, *, context, model, review, commit, model_factory, trace_event)` | Constructs and stores this component’s dependencies/configuration. |
| [PlanningPipeline.plan](../src/procurement_poc/workflow/planning/pipeline.py#L28) | `async (self, state)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.trace_event`, `self.model_factory(planner_config).with_structured_output`, `self.model_factory`, `self.context._build_planning_context`, `self.model._request_planner_draft`. |

### src/procurement_poc/workflow/planning/ports.py

[Open source](../src/procurement_poc/workflow/planning/ports.py). Frozen dataclasses of explicit callbacks/services supplied by graph wiring. These are in-process dependency interfaces, not network ports.

**Direct local imports:** [procurement_poc.catalog.models](../src/procurement_poc/catalog/models.py), [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py).

**Module data/configuration:** [Record](../src/procurement_poc/workflow/planning/ports.py#L16), [TraceEvent](../src/procurement_poc/workflow/planning/ports.py#L17). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

**ContextPorts declared fields:** [catalog](../src/procurement_poc/workflow/planning/ports.py#L22), [active_plan](../src/procurement_poc/workflow/planning/ports.py#L23), [agent_record](../src/procurement_poc/workflow/planning/ports.py#L24), [completed_step_ids](../src/procurement_poc/workflow/planning/ports.py#L25), [context_outline](../src/procurement_poc/workflow/planning/ports.py#L26), [model_outputs](../src/procurement_poc/workflow/planning/ports.py#L27), [planner_confirmed_context](../src/procurement_poc/workflow/planning/ports.py#L28), [recovered_confirmed_gate_steps](../src/procurement_poc/workflow/planning/ports.py#L29), [request_completion_requirements](../src/procurement_poc/workflow/planning/ports.py#L30), [trace_event](../src/procurement_poc/workflow/planning/ports.py#L31).

**ModelPorts declared fields:** [planner_instructions](../src/procurement_poc/workflow/planning/ports.py#L36), [raw_message_details](../src/procurement_poc/workflow/planning/ports.py#L37), [trace_event](../src/procurement_poc/workflow/planning/ports.py#L38), [usage_with_cost](../src/procurement_poc/workflow/planning/ports.py#L39).

**ReviewPorts declared fields:** [clarification_resolved_by_gate](../src/procurement_poc/workflow/planning/ports.py#L44), [completion_capability_gap](../src/procurement_poc/workflow/planning/ports.py#L45), [completion_criteria_with_requirements](../src/procurement_poc/workflow/planning/ports.py#L46), [confirmation_gate_step_ids](../src/procurement_poc/workflow/planning/ports.py#L47), [confirmed_gate_context_keys](../src/procurement_poc/workflow/planning/ports.py#L48), [confirmed_gate_records](../src/procurement_poc/workflow/planning/ports.py#L49), [validate_completion_coverage](../src/procurement_poc/workflow/planning/ports.py#L50), [validate_plan](../src/procurement_poc/workflow/planning/ports.py#L51).

**CommitPorts declared fields:** [agent_record](../src/procurement_poc/workflow/planning/ports.py#L56), [execution_waves](../src/procurement_poc/workflow/planning/ports.py#L57), [max_concurrency](../src/procurement_poc/workflow/planning/ports.py#L58), [plan_projection](../src/procurement_poc/workflow/planning/ports.py#L59), [trace_event](../src/procurement_poc/workflow/planning/ports.py#L60).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [ContextPorts](../src/procurement_poc/workflow/planning/ports.py#L21) | `class` | Component/type declaration; inspect the members below. |
| [ModelPorts](../src/procurement_poc/workflow/planning/ports.py#L35) | `class` | Component/type declaration; inspect the members below. |
| [ReviewPorts](../src/procurement_poc/workflow/planning/ports.py#L43) | `class: ModelPorts` | Component/type declaration; inspect the members below. |
| [CommitPorts](../src/procurement_poc/workflow/planning/ports.py#L55) | `class` | Component/type declaration; inspect the members below. |

### src/procurement_poc/workflow/planning/review.py

[Open source](../src/procurement_poc/workflow/planning/review.py). Reviews a draft, validates/reconciles it, permits bounded repair and returns a decision or clarification/recovery update.

**Direct local imports:** [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py), [procurement_poc.workflow.planning.contracts](../src/procurement_poc/workflow/planning/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [PlanningReview](../src/procurement_poc/workflow/planning/review.py#L16) | `class` | Component/type declaration; inspect the members below. |
| [PlanningReview.__init__](../src/procurement_poc/workflow/planning/review.py#L17) | `(self, ports)` | Constructs and stores this component’s dependencies/configuration. |
| [PlanningReview._review_planner_draft](../src/procurement_poc/workflow/planning/review.py#L20) | `async (self, state, context, draft, planner, writer)` | Validates/repairs the proposal and returns either PlanDecision or an immediate recovery state update. Calls: `self.ports.planner_instructions`, `self.ports.completion_capability_gap`, `clarification_update`, `plan.validate_decision_shape`, `input_revision_update`. |
| [PlanningReview._review_planner_draft.clarification_update](../src/procurement_poc/workflow/planning/review.py#L58) | `(question, origin='planner')` | Returns dictionary branch(es) containing `plan`, `approved_plan`, `plan_summary`, `goal_statement`, `completion_criteria`, `completion_requirements`, `clarification_question`, `clarification_origin`. Calls: `self.ports.trace_event`. |
| [PlanningReview._review_planner_draft.normalize_clarification_question](../src/procurement_poc/workflow/planning/review.py#L82) | `(question, candidate_steps)` | Suppress questions already answered by a confirmation gate, with or without a plan. Calls: `self.ports.clarification_resolved_by_gate`, `self.ports.trace_event`, `self.ports.confirmed_gate_context_keys`, `self.ports.confirmation_gate_step_ids`. |
| [PlanningReview._review_planner_draft.replan_no_new_work_update](../src/procurement_poc/workflow/planning/review.py#L107) | `(reused_step_ids)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.ports.trace_event`, `clarification_update`. |
| [PlanningReview._review_planner_draft.validate_candidate_plan](../src/procurement_poc/workflow/planning/review.py#L127) | `(candidate)` | Validate a plan and identify only the completed results it explicitly invalidates. Calls: `self._prune_completed_step_repeats`, `self.ports.validate_plan`, `self.ports.validate_completion_coverage`. |
| [PlanningReview._review_planner_draft.input_revision_update](../src/procurement_poc/workflow/planning/review.py#L195) | `(candidate)` | Returns dictionary branch(es) containing `pending_input_revision`, `status`, `clarification_question`, `llm_usage`. Calls: `self.ports.confirmed_gate_records`, `self.ports.trace_event`. |
| [PlanningReview._prune_completed_step_repeats](../src/procurement_poc/workflow/planning/review.py#L409) | `(proposed, completed_plan_steps=None, repeat_completed_ids=None)` | Reuse completed step outputs instead of asking the model to remember not to repeat them. |

## Execution and current-state interpretation

### src/procurement_poc/workflow/execution/__init__.py

[Open source](../src/procurement_poc/workflow/execution/__init__.py). Dependency scheduling, worker execution, and result state.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/workflow/execution/dispatch.py

[Open source](../src/procurement_poc/workflow/execution/dispatch.py). Selects dependency-ready approved work, resolves inputs, enforces approved-input provenance and schedules Send envelopes.

**Direct local imports:** [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowDispatch](../src/procurement_poc/workflow/execution/dispatch.py#L14) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowDispatch._schedule](../src/procurement_poc/workflow/execution/dispatch.py#L15) | `(self, state)` | Schedules currently ready approved work as Send envelopes or routes to outcome/finalization. Calls: `self._failed_step_ids`, `self._completed_step_ids`, `self._active_plan`, `self._sends_for_step`, `uuid.uuid4`. |
| [WorkflowDispatch._unapproved_input_reason](../src/procurement_poc/workflow/execution/dispatch.py#L76) | `(self, state, step)` | Enforce catalog-declared approval provenance immediately before invocation. Calls: `self._active_plan`, `self._resolve_reference`, `parts.index`. |
| [WorkflowDispatch._sends_for_step](../src/procurement_poc/workflow/execution/dispatch.py#L160) | `(self, state, step)` | Builds one or many worker tasks from a step and resolves its reference/item inputs. Calls: `self._unapproved_input_reason`, `Send`, `self._resolve_bindings`, `self._resolve_reference`. |
| [WorkflowDispatch._preflight_failure_update](../src/procurement_poc/workflow/execution/dispatch.py#L268) | `(self, task, stage, error_type, message)` | Return a failed step result for errors found before an agent is invoked. Calls: `get_stream_writer()`, `self._trace_event`. |
| [WorkflowDispatch._blocked_step_update](../src/procurement_poc/workflow/execution/dispatch.py#L331) | `(self, task, reason)` | Persist a prerequisite block without invoking the downstream agent. Calls: `get_stream_writer()`, `self._trace_event`. |

### src/procurement_poc/workflow/execution/state.py

[Open source](../src/procurement_poc/workflow/execution/state.py). Interprets active plans, generations, current outputs, failure/blocking/control signals and execution policy.

**Direct local imports:** [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowState](../src/procurement_poc/workflow/execution/state.py#L10) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowState._buyer_retry_message](../src/procurement_poc/workflow/execution/state.py#L11) | `(self, state, step_ids)` | Keep catalog-declared buyer explanations; never display raw exception text. Calls: `self._active_plan`, `self._current_outputs`, `dict.fromkeys`. |
| [WorkflowState._buyer_retry_step_ids](../src/procurement_poc/workflow/execution/state.py#L29) | `(self, state)` | Stop repeated safe-read failures; uncertain side effects keep their separate recovery gate. Calls: `self._failed_step_ids`, `self._active_plan`, `errors`, `self._current_outputs`. |
| [WorkflowState._buyer_retry_step_ids.errors](../src/procurement_poc/workflow/execution/state.py#L35) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `errors`. |
| [WorkflowState._plan_projection](../src/procurement_poc/workflow/execution/state.py#L57) | `(step)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowState._active_plan](../src/procurement_poc/workflow/execution/state.py#L61) | `(state)` | Return the buyer-approved execution graph, with legacy checkpoint fallback. |
| [WorkflowState._execution_waves](../src/procurement_poc/workflow/execution/state.py#L69) | `(steps, completed_ids=None)` | Describe topological batches; every step in a batch is ready together. |
| [WorkflowState._max_concurrency](../src/procurement_poc/workflow/execution/state.py#L91) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowState._approval_condition_matches](../src/procurement_poc/workflow/execution/state.py#L99) | `(agent, result)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowState._has_pending_human_gate](../src/procurement_poc/workflow/execution/state.py#L115) | `(cls, state)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._completed_step_ids`, `cls._failed_step_ids`, `cls._active_plan`, `cls._contains_execution_block`, `cls._approval_condition_matches`. |
| [WorkflowState._completed_step_ids](../src/procurement_poc/workflow/execution/state.py#L141) | `(cls, state)` | Return steps completed in their current revision, with legacy checkpoint support. Calls: `cls._active_plan`, `cls._confirmed_gate_records`, `cls._contains_execution_failure`. |
| [WorkflowState._current_outputs](../src/procurement_poc/workflow/execution/state.py#L168) | `(cls, state)` | Exclude superseded step results after a workflow replan. Calls: `cls._completed_step_ids`. |
| [WorkflowState._contains_execution_failure](../src/procurement_poc/workflow/execution/state.py#L178) | `(cls, value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._contains_execution_failure`. |
| [WorkflowState._contains_execution_block](../src/procurement_poc/workflow/execution/state.py#L188) | `(cls, value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._contains_execution_block`. |
| [WorkflowState._execution_block_reasons](../src/procurement_poc/workflow/execution/state.py#L198) | `(cls, value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._execution_block_reasons`, `dict.fromkeys`. |
| [WorkflowState._blocked_step_ids](../src/procurement_poc/workflow/execution/state.py#L219) | `(cls, state)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._current_outputs`, `cls._contains_execution_block`. |
| [WorkflowState._workflow_control_requests](../src/procurement_poc/workflow/execution/state.py#L227) | `(cls, state)` | Read optional, schema-declared agent signals that require buyer direction. Calls: `cls._active_plan`, `cls._current_outputs`, `signals`, `depends_on`, `cls._completed_step_ids`. |
| [WorkflowState._workflow_control_requests.depends_on](../src/procurement_poc/workflow/execution/state.py#L234) | `(step_id, ancestor_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowState._workflow_control_requests.signals](../src/procurement_poc/workflow/execution/state.py#L247) | `(step_id, output)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowState._failed_step_ids](../src/procurement_poc/workflow/execution/state.py#L317) | `(cls, state)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._current_outputs`, `cls._contains_execution_failure`. |
| [WorkflowState._replans_per_checkpoint](../src/procurement_poc/workflow/execution/state.py#L325) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowState._decision_approved](../src/procurement_poc/workflow/execution/state.py#L333) | `(decision)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |

### src/procurement_poc/workflow/execution/worker.py

[Open source](../src/procurement_poc/workflow/execution/worker.py). Checks/invokes one capability, records success/failure, handles safe bounded retries, and joins complete fan-out results by generation/index.

**Direct local imports:** [procurement_poc.integrations.model_runtime](../src/procurement_poc/integrations/model_runtime.py), [procurement_poc.catalog.scope](../src/procurement_poc/catalog/scope.py), [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowWorker](../src/procurement_poc/workflow/execution/worker.py#L15) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowWorker._execute_agent](../src/procurement_poc/workflow/execution/worker.py#L16) | `async (self, task)` | Validates, invokes and records a capability execution with conditional bounded retries. Calls: `PermissionError`, `self._blocked_step_update`, `self._trace_event`, `self._preflight_failure_update`, `validate_request_scope`. |
| [WorkflowWorker._join](../src/procurement_poc/workflow/execution/worker.py#L254) | `(self, state)` | Aggregates fan-out results by generation/index and preserves incomplete joins as failure evidence. Calls: `self._completed_step_ids`, `self._active_plan`, `self._resolve_reference`. |

## Human decisions and revision

### src/procurement_poc/workflow/human/__init__.py

[Open source](../src/procurement_poc/workflow/human/__init__.py). Buyer approvals, clarification, and confirmed-input revision.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/workflow/human/approvals.py

[Open source](../src/procurement_poc/workflow/human/approvals.py). Durable plan/result/input gates, policy-backed confirmation and human approval records.

**Direct local imports:** [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowApprovals](../src/procurement_poc/workflow/human/approvals.py#L13) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowApprovals._plan_review](../src/procurement_poc/workflow/human/approvals.py#L14) | `(self, state)` | Pause after drafting a plan so a buyer can approve before any agent executes. Calls: `self._trace_event`, `interrupt`, `self._decision_approved`. |
| [WorkflowApprovals._confirmation_schema_with_evidence_constraints](../src/procurement_poc/workflow/human/approvals.py#L70) | `(sop_result, schema_key='confirmation_schema')` | Merge policy-supplied JSON Schema constraints without field-specific workflow rules. Calls: `deepcopy`. |
| [WorkflowApprovals._approval_gate](../src/procurement_poc/workflow/human/approvals.py#L96) | `(self, state)` | Checks current result/input gate conditions, interrupts for a decision and persists validated confirmations/approvals. Calls: `self._completed_step_ids`, `self._failed_step_ids`, `self._active_plan`, `self._blocked_step_ids`, `self._approval_condition_matches`. |

### src/procurement_poc/workflow/human/clarification.py

[Open source](../src/procurement_poc/workflow/human/clarification.py). Clarification interrupts, saved-context retries and bounded continue/stop decisions.

**Direct local imports:** [procurement_poc.catalog.hub](../src/procurement_poc/catalog/hub.py), [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowClarification](../src/procurement_poc/workflow/human/clarification.py#L13) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowClarification._replan_budget_gate](../src/procurement_poc/workflow/human/clarification.py#L14) | `(self, state)` | Returns dictionary branch(es) containing `status`, `workflow_resolution`, `final_answer`, `replans_since_checkpoint`. Calls: `self._replans_per_checkpoint`, `self._trace_event`, `interrupt`, `self._decision_approved`. |
| [WorkflowClarification._clarification_gate](../src/procurement_poc/workflow/human/clarification.py#L43) | `(self, state)` | Returns dictionary branch(es) containing `clarification_question`, `clarification_origin`, `clarification_replan_pending`, `replan_requested`, `replan_step_ids`, `replan_reason`, `status`, `workflow_resolution`. Calls: `self._buyer_retry_step_ids`, `self._buyer_retry_message`, `self._blocked_step_ids`, `self._has_confirmed_gate_context`, `self._trace_event`. |

### src/procurement_poc/workflow/human/gate_context.py

[Open source](../src/procurement_poc/workflow/human/gate_context.py). Finds valid confirmation records and produces value-aware confirmed context for planning/recovery.

**Direct local imports:** [procurement_poc.catalog.models](../src/procurement_poc/catalog/models.py), [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowGateContext](../src/procurement_poc/workflow/human/gate_context.py#L12) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowGateContext._pending_clarification_gate_steps](../src/procurement_poc/workflow/human/gate_context.py#L13) | `(self, state, assessment)` | Hand a premature question to its approved, runnable confirmation gate. Gate ownership is model-declared or matched against pinned catalog topics; the controller has no procurement-category or question-text rules. Calls: `self._failed_step_ids`, `self._blocked_step_ids`, `self._workflow_control_requests`, `self._has_pending_human_gate`, `self._completed_step_ids`. |
| [WorkflowGateContext._confirmation_gate_step_ids](../src/procurement_poc/workflow/human/gate_context.py#L44) | `(steps, catalog, question)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.findall`. |
| [WorkflowGateContext._gate_step_agents](../src/procurement_poc/workflow/human/gate_context.py#L62) | `(cls, state)` | Find pinned confirmation-gate agents for planned and checkpointed output steps. |
| [WorkflowGateContext._confirmed_gate_records](../src/procurement_poc/workflow/human/gate_context.py#L90) | `(cls, state)` | Resolve confirmed gate provenance without tying buyer approval to a replan generation. Calls: `cls._gate_step_agents`, `cls._contains_execution_failure`, `cls._validate_json_schema_value`, `next`. |
| [WorkflowGateContext._confirmed_gate_context_keys](../src/procurement_poc/workflow/human/gate_context.py#L179) | `(cls, state)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._confirmed_gate_records`. |
| [WorkflowGateContext._recovered_confirmed_gate_steps](../src/procurement_poc/workflow/human/gate_context.py#L183) | `(cls, state, catalog)` | Rebuild completed gate plan records when an older checkpoint dropped its plan. Calls: `cls._confirmed_gate_records`, `cls._agent_record`. |
| [WorkflowGateContext._clarification_resolved_by_gate](../src/procurement_poc/workflow/human/gate_context.py#L208) | `(cls, state, catalog, question)` | Detect repeated questions about fields already supplied through a typed confirmation gate. Calls: `re.findall`, `cls._confirmed_gate_records`. |
| [WorkflowGateContext._recoverable_approved_input_steps](../src/procurement_poc/workflow/human/gate_context.py#L261) | `(cls, state, catalog)` | Find completed ancestors that omitted an input available from a verified approval. Calls: `cls._normalized_request_signature`, `cls._resolve_reference`, `cls._active_plan`, `cls._failed_step_ids`, `cls._completed_step_ids`. |
| [WorkflowGateContext._planner_confirmed_context](../src/procurement_poc/workflow/human/gate_context.py#L340) | `(cls, state, catalog)` | Expose bounded values only for fields already confirmed at a catalog-declared HITL gate. Calls: `cls._confirmed_gate_context_keys`, `json.dumps`, `cls._context_outline`. |
| [WorkflowGateContext._has_confirmed_gate_context](../src/procurement_poc/workflow/human/gate_context.py#L370) | `(cls, state)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._confirmed_gate_context_keys`. |

### src/procurement_poc/workflow/human/revision.py

[Open source](../src/procurement_poc/workflow/human/revision.py). Reopens confirmed input, identifies affected consumers and invalidates dependent work for replanning.

**Direct local imports:** [procurement_poc.workflow.contracts](../src/procurement_poc/workflow/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowRevision](../src/procurement_poc/workflow/human/revision.py#L14) | `class` | Component/type declaration; inspect the members below. |
| [WorkflowRevision._requested_input_revision](../src/procurement_poc/workflow/human/revision.py#L15) | `(self, state, answer)` | Recognize an explicit edit request; values still require typed confirmation. Calls: `re.search`, `self._confirmed_gate_records`, `self._gate_step_agents`. |
| [WorkflowRevision._input_revision_consumers](../src/procurement_poc/workflow/human/revision.py#L32) | `(self, state, gate_step_id, input_key, revised_value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `object`, `self._active_plan`, `self._references`, `at`. |
| [WorkflowRevision._input_revision_consumers.at](../src/procurement_poc/workflow/human/revision.py#L38) | `(context, path)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowRevision._input_revision_options](../src/procurement_poc/workflow/human/revision.py#L68) | `(cls, state)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._confirmed_gate_records`. |
| [WorkflowRevision._revise_input](../src/procurement_poc/workflow/human/revision.py#L75) | `(self, state)` | Reconfirm saved typed input; no agent or planner can silently change it. Calls: `next`, `self._confirmed_gate_records`, `self._gate_step_agents`, `self._confirmation_schema_with_evidence_constraints`, `self._trace_event`. |

## Catalog and Hub

### src/procurement_poc/catalog/__init__.py

[Open source](../src/procurement_poc/catalog/__init__.py). Registered local capabilities and their fixed contracts.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/catalog/contracts.py

[Open source](../src/procurement_poc/catalog/contracts.py). Quote/bid JSON schemas and local tool contracts/grants. Read these before changing extractor fields or permissions.

**Direct local imports:** [procurement_poc.catalog.research](../src/procurement_poc/catalog/research.py), [procurement_poc.domain.contracts](../src/procurement_poc/domain/contracts.py).

**Module data/configuration:** [QUOTE_RECORD_SCHEMA](../src/procurement_poc/catalog/contracts.py#L10), [EXTRACTED_BID_SCHEMA](../src/procurement_poc/catalog/contracts.py#L40), [FILE_EXTRACTED_BID_SCHEMA](../src/procurement_poc/catalog/contracts.py#L71), [LOCAL_TOOL_CONTRACTS](../src/procurement_poc/catalog/contracts.py#L93). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/catalog/hub.py

[Open source](../src/procurement_poc/catalog/hub.py). Catalog lookup, registration validation, versioned invocation and local/remote Hub construction.

**Direct local imports:** [procurement_poc.catalog.models](../src/procurement_poc/catalog/models.py), [procurement_poc.catalog.contracts](../src/procurement_poc/catalog/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [AgentHub](../src/procurement_poc/catalog/hub.py#L20) | `class` | Agent Hub contract: catalog discovery plus agent-id based invocation. |
| [AgentHub.__init__](../src/procurement_poc/catalog/hub.py#L23) | `(self, registrations)` | Constructs and stores this component’s dependencies/configuration. Calls: `PermissionError`, `replace`, `AgentRegistration`. |
| [AgentHub.catalog](../src/procurement_poc/catalog/hub.py#L45) | `async (self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._apply_profiles`. |
| [AgentHub.set_profile_store](../src/procurement_poc/catalog/hub.py#L48) | `(self, profile_store)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [AgentHub._apply_profiles](../src/procurement_poc/catalog/hub.py#L51) | `(self, specs)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `replace`. |
| [AgentHub.get](../src/procurement_poc/catalog/hub.py#L66) | `(self, agent_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `LookupError`. |
| [AgentHub.invoke](../src/procurement_poc/catalog/hub.py#L72) | `async (self, agent_id, inputs)` | Selects the registered runtime and awaits its run method or moves synchronous work to a thread. Calls: `LookupError`, `inspect.iscoroutinefunction`, `runner`, `asyncio.to_thread`, `inspect.isawaitable`. |
| [AgentHub.invoke_versioned](../src/procurement_poc/catalog/hub.py#L85) | `async (self, agent_id, inputs, version, tool_contract_version)` | Checks pinned capability/tool contracts before invoking the selected implementation. Calls: `hashlib.sha256`, `json.dumps`, `self.invoke`. |
| [RemoteAgentHub](../src/procurement_poc/catalog/hub.py#L97) | `class` | HTTP adapter for a hub exposing GET /agents and POST /agents/{id}/invoke. |
| [RemoteAgentHub.__init__](../src/procurement_poc/catalog/hub.py#L100) | `(self, base_url, bearer_token='')` | Constructs and stores this component’s dependencies/configuration. Calls: `base_url.rstrip`. |
| [RemoteAgentHub.set_profile_store](../src/procurement_poc/catalog/hub.py#L105) | `(self, profile_store)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [RemoteAgentHub.catalog](../src/procurement_poc/catalog/hub.py#L108) | `async (self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `asyncio.to_thread`, `self._parse_spec`, `replace`. |
| [RemoteAgentHub.invoke](../src/procurement_poc/catalog/hub.py#L131) | `async (self, agent_id, inputs)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._request_async`, `quote`. |
| [RemoteAgentHub.invoke_versioned](../src/procurement_poc/catalog/hub.py#L134) | `async (self, agent_id, inputs, version, tool_contract_version)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._request_async`, `quote`. |
| [RemoteAgentHub._request_async](../src/procurement_poc/catalog/hub.py#L153) | `async (self, method, path, body, extra_headers=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `asyncio.to_thread`. |
| [RemoteAgentHub._request](../src/procurement_poc/catalog/hub.py#L156) | `(self, method, path, body, extra_headers=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.dumps`, `Request`, `urljoin`, `urlopen`, `json.loads`. |
| [RemoteAgentHub._parse_spec](../src/procurement_poc/catalog/hub.py#L177) | `(record)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `AgentSpec`. |
| [build_agent_hub](../src/procurement_poc/catalog/hub.py#L232) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `RemoteAgentHub`, `build_demo_hub`. |
| [build_demo_hub](../src/procurement_poc/catalog/hub.py#L239) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `AgentHub`, `local_registrations`. |

### src/procurement_poc/catalog/local.py

[Open source](../src/procurement_poc/catalog/local.py). Local registration factory. Follow each AgentRegistration from its AgentSpec to the constructed runtime and restricted facade.

**Direct local imports:** [procurement_poc.agents](../src/procurement_poc/agents/__init__.py), [procurement_poc.catalog.models](../src/procurement_poc/catalog/models.py), [procurement_poc.catalog.research](../src/procurement_poc/catalog/research.py), [procurement_poc.domain.contracts](../src/procurement_poc/domain/contracts.py), [procurement_poc.domain.reporting](../src/procurement_poc/domain/reporting.py), [procurement_poc.domain.distribution](../src/procurement_poc/domain/distribution.py), [procurement_poc.tools](../src/procurement_poc/tools/__init__.py), [procurement_poc.catalog.contracts](../src/procurement_poc/catalog/contracts.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [local_registrations](../src/procurement_poc/catalog/local.py#L45) | `()` | Build the local catalog. Replace this factory with an authenticated hub client in deployment. Calls: `DemoTools`, `AgentRegistration`, `AgentSpec`, `SOPRequirementsAnalyst`, `SOPRequirementsFacade`. |

### src/procurement_poc/catalog/models.py

[Open source](../src/procurement_poc/catalog/models.py). Capability metadata and registration dataclasses. A registration connects a contract to a runtime object.

**AgentSpec declared fields:** [agent_id](../src/procurement_poc/catalog/models.py#L9), [name](../src/procurement_poc/catalog/models.py#L10), [tool_allowlist](../src/procurement_poc/catalog/models.py#L11), [description](../src/procurement_poc/catalog/models.py#L12), [input_schema](../src/procurement_poc/catalog/models.py#L13), [output_schema](../src/procurement_poc/catalog/models.py#L14), [trust_zone](../src/procurement_poc/catalog/models.py#L15), [approval_after](../src/procurement_poc/catalog/models.py#L16), [approval_after_condition](../src/procurement_poc/catalog/models.py#L17), [input_gate](../src/procurement_poc/catalog/models.py#L18), [input_gate_schema](../src/procurement_poc/catalog/models.py#L19), [version](../src/procurement_poc/catalog/models.py#L20), [planner_guidance](../src/procurement_poc/catalog/models.py#L21), [model_configuration](../src/procurement_poc/catalog/models.py#L22), [capability_status](../src/procurement_poc/catalog/models.py#L23), [planner_enabled](../src/procurement_poc/catalog/models.py#L24), [status_note](../src/procurement_poc/catalog/models.py#L25), [retry_safe](../src/procurement_poc/catalog/models.py#L26).

**AgentRegistration declared fields:** [spec](../src/procurement_poc/catalog/models.py#L31), [runtime](../src/procurement_poc/catalog/models.py#L32).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [AgentSpec](../src/procurement_poc/catalog/models.py#L8) | `class` | Component/type declaration; inspect the members below. |
| [AgentRegistration](../src/procurement_poc/catalog/models.py#L30) | `class` | Component/type declaration; inspect the members below. |

### src/procurement_poc/catalog/research.py

[Open source](../src/procurement_poc/catalog/research.py). Public-research registrations, completion scope and generic tool contracts. Three research runtimes plus deterministic simulated distribution.

**Direct local imports:** [procurement_poc.catalog.models](../src/procurement_poc/catalog/models.py), [procurement_poc.domain.contracts](../src/procurement_poc/domain/contracts.py), [procurement_poc.domain.distribution](../src/procurement_poc/domain/distribution.py), [procurement_poc.procurement_research](../src/procurement_poc/procurement_research/__init__.py), [procurement_poc.domain.research_contracts](../src/procurement_poc/domain/research_contracts.py), [procurement_poc.agents](../src/procurement_poc/agents/__init__.py), [procurement_poc.tools](../src/procurement_poc/tools/__init__.py).

**Module data/configuration:** [GENERIC_TOOL_CONTRACTS](../src/procurement_poc/catalog/research.py#L10). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [generic_registrations](../src/procurement_poc/catalog/research.py#L21) | `(tools)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `AgentRegistration`, `AgentSpec`, `ProcurementRequirementsResearcher`, `ProcurementSupplierResearcher`, `ProcurementRFPAuthor`. |

### src/procurement_poc/catalog/scope.py

[Open source](../src/procurement_poc/catalog/scope.py). Declared request-scope checks that stop local laptop fixtures from serving unsupported categories.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [request_in_scope](../src/procurement_poc/catalog/scope.py#L7) | `(schema, request)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.search`. |
| [validate_request_scope](../src/procurement_poc/catalog/scope.py#L13) | `(schema, request, name)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `request_in_scope`. |

## Local capability implementations

### src/procurement_poc/agents/__init__.py

[Open source](../src/procurement_poc/agents/__init__.py). Public capability imports; implementations are grouped by responsibility.

**Direct local imports:** [procurement_poc.agents.requirements](../src/procurement_poc/agents/requirements.py), [procurement_poc.agents.suppliers](../src/procurement_poc/agents/suppliers.py), [procurement_poc.agents.evaluation](../src/procurement_poc/agents/evaluation.py), [procurement_poc.agents.award](../src/procurement_poc/agents/award.py), [procurement_poc.agents.spend](../src/procurement_poc/agents/spend.py), [procurement_poc.agents.prototypes](../src/procurement_poc/agents/prototypes.py).

**Module data/configuration:** [__all__](../src/procurement_poc/agents/__init__.py#L9). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/agents/award.py

[Open source](../src/procurement_poc/agents/award.py). Recommendation and shortlist-review results derived from evaluation evidence; no award transaction.

**Direct local imports:** [procurement_poc.domain.reporting](../src/procurement_poc/domain/reporting.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [AwardAdvisor](../src/procurement_poc/agents/award.py#L9) | `class` | Component/type declaration; inspect the members below. |
| [AwardAdvisor.run](../src/procurement_poc/agents/award.py#L10) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `offer_summary`, `json.dumps`, `next`, `no_qualified_supplier_recovery`, `id`. |
| [AwardAdvisor.run.offer_summary](../src/procurement_poc/agents/award.py#L30) | `(bid, position=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |

**Anonymous Python callables:** [lambda at 101:17](../src/procurement_poc/agents/award.py#L101). These are callbacks/key functions at the linked expressions, not separately importable symbols.

### src/procurement_poc/agents/evaluation.py

[Open source](../src/procurement_poc/agents/evaluation.py). Structured/file quote extraction adapters and deterministic evaluation orchestration.

**Direct local imports:** [procurement_poc.domain.requirements](../src/procurement_poc/domain/requirements.py), [procurement_poc.tools](../src/procurement_poc/tools/__init__.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [VendorBidExtractor](../src/procurement_poc/agents/evaluation.py#L10) | `class` | Component/type declaration; inspect the members below. |
| [VendorBidExtractor.__init__](../src/procurement_poc/agents/evaluation.py#L11) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [VendorBidExtractor.run](../src/procurement_poc/agents/evaluation.py#L14) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `asyncio.to_thread`. |
| [VendorQuoteFileExtractor](../src/procurement_poc/agents/evaluation.py#L19) | `class` | Component/type declaration; inspect the members below. |
| [VendorQuoteFileExtractor.__init__](../src/procurement_poc/agents/evaluation.py#L20) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [VendorQuoteFileExtractor.run](../src/procurement_poc/agents/evaluation.py#L23) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `asyncio.to_thread`. |
| [ComplianceTCOEvaluator](../src/procurement_poc/agents/evaluation.py#L26) | `class` | Component/type declaration; inspect the members below. |
| [ComplianceTCOEvaluator.__init__](../src/procurement_poc/agents/evaluation.py#L27) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [ComplianceTCOEvaluator.run](../src/procurement_poc/agents/evaluation.py#L30) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `self.tools.score_bids`, `evaluation_requirements`, `self.tools.supplier_risks`, `self.tools.search_policy`, `self.tools.lookup_active_msa`. |

### src/procurement_poc/agents/prototypes.py

[Open source](../src/procurement_poc/agents/prototypes.py). Planner-disabled demonstrations for NL2SQL, memory compaction and offline ingestion. Their methods are not proof of connected production capability.

**Direct local imports:** [procurement_poc.tools](../src/procurement_poc/tools/__init__.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [SpendNL2SQLAnalyst](../src/procurement_poc/agents/prototypes.py#L9) | `class` | Component/type declaration; inspect the members below. |
| [SpendNL2SQLAnalyst.__init__](../src/procurement_poc/agents/prototypes.py#L10) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [SpendNL2SQLAnalyst.run](../src/procurement_poc/agents/prototypes.py#L13) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `self.tools.prune_spend_schema`, `self.tools.safe_spend_query`, `self.tools.execute_spend_demo`. |
| [ContextMemoryCompactor](../src/procurement_poc/agents/prototypes.py#L22) | `class` | Component/type declaration; inspect the members below. |
| [ContextMemoryCompactor.run](../src/procurement_poc/agents/prototypes.py#L23) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `self.compact`. |
| [ContextMemoryCompactor.compact](../src/procurement_poc/agents/prototypes.py#L29) | `(self, request, context, watermark_tokens=1200)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.dumps`. |
| [OfflineSOPIngestionAgent](../src/procurement_poc/agents/prototypes.py#L39) | `class` | Component/type declaration; inspect the members below. |
| [OfflineSOPIngestionAgent.run](../src/procurement_poc/agents/prototypes.py#L40) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. |

### src/procurement_poc/agents/requirements.py

[Open source](../src/procurement_poc/agents/requirements.py). Deterministic local requirement proposal and policy-backed RFP construction adapters.

**Direct local imports:** [procurement_poc.tools](../src/procurement_poc/tools/__init__.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [RFPPolicyArchitect](../src/procurement_poc/agents/requirements.py#L8) | `class` | Component/type declaration; inspect the members below. |
| [RFPPolicyArchitect.__init__](../src/procurement_poc/agents/requirements.py#L9) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [RFPPolicyArchitect.run](../src/procurement_poc/agents/requirements.py#L12) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `self.tools.search_policy`, `self.tools.lookup_active_msa`. |
| [SOPRequirementsAnalyst](../src/procurement_poc/agents/requirements.py#L71) | `class` | Component/type declaration; inspect the members below. |
| [SOPRequirementsAnalyst.__init__](../src/procurement_poc/agents/requirements.py#L72) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [SOPRequirementsAnalyst.run](../src/procurement_poc/agents/requirements.py#L75) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `self.tools.extract_requirements`. |

### src/procurement_poc/agents/spend.py

[Open source](../src/procurement_poc/agents/spend.py). Read-only historical-spend capability adapter over the supplied transaction fixture.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [ProcurementSpendAnalyst](../src/procurement_poc/agents/spend.py#L8) | `class` | Summarizes approved spend for a tenant and optional discovered vendors. |
| [ProcurementSpendAnalyst.__init__](../src/procurement_poc/agents/spend.py#L11) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [ProcurementSpendAnalyst.run](../src/procurement_poc/agents/spend.py#L14) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `asyncio.to_thread`. |

### src/procurement_poc/agents/suppliers.py

[Open source](../src/procurement_poc/agents/suppliers.py). Local discovery/history, external structured-response intake, and approved simulated distribution adapters.

**Direct local imports:** [procurement_poc.domain.distribution](../src/procurement_poc/domain/distribution.py), [procurement_poc.tools](../src/procurement_poc/tools/__init__.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [SupplierOutreachCoordinator](../src/procurement_poc/agents/suppliers.py#L9) | `class` | Component/type declaration; inspect the members below. |
| [SupplierOutreachCoordinator.__init__](../src/procurement_poc/agents/suppliers.py#L10) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [SupplierOutreachCoordinator.run](../src/procurement_poc/agents/suppliers.py#L13) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `distribution_outcome`, `approved_recipients`, `self.tools.distribute_rfp`. |
| [VendorDiscoveryHistoryAnalyst](../src/procurement_poc/agents/suppliers.py#L28) | `class` | Component/type declaration; inspect the members below. |
| [VendorDiscoveryHistoryAnalyst.__init__](../src/procurement_poc/agents/suppliers.py#L29) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [VendorDiscoveryHistoryAnalyst.run](../src/procurement_poc/agents/suppliers.py#L32) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `self.tools.search_vendor_history`. |
| [VendorResponseIntake](../src/procurement_poc/agents/suppliers.py#L38) | `class` | Component/type declaration; inspect the members below. |
| [VendorResponseIntake.run](../src/procurement_poc/agents/suppliers.py#L39) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. |

## Research capability implementations

### src/procurement_poc/procurement_research/__init__.py

[Open source](../src/procurement_poc/procurement_research/__init__.py). Public capability imports; implementations are grouped by responsibility.

**Direct local imports:** [procurement_poc.procurement_research.base](../src/procurement_poc/procurement_research/base.py), [procurement_poc.procurement_research.requirements](../src/procurement_poc/procurement_research/requirements.py), [procurement_poc.procurement_research.suppliers](../src/procurement_poc/procurement_research/suppliers.py), [procurement_poc.procurement_research.rfp](../src/procurement_poc/procurement_research/rfp.py).

**Module data/configuration:** [__all__](../src/procurement_poc/procurement_research/__init__.py#L7). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/procurement_research/base.py

[Open source](../src/procurement_poc/procurement_research/base.py). Shared query planning, bounded retrieval/draft repair and prompt evidence projection for research agents.

**Direct local imports:** [procurement_poc.integrations.model_runtime](../src/procurement_poc/integrations/model_runtime.py), [procurement_poc.domain.research_contracts](../src/procurement_poc/domain/research_contracts.py), [procurement_poc.integrations.web_search](../src/procurement_poc/integrations/web_search.py).

**Module data/configuration:** [PUBLIC_RESEARCH_RULES](../src/procurement_poc/procurement_research/base.py#L12). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [ResearchCapability](../src/procurement_poc/procurement_research/base.py#L30) | `class` | Component/type declaration; inspect the members below. |
| [ResearchCapability.__init__](../src/procurement_poc/procurement_research/base.py#L31) | `(self, model=None, search=None)` | Constructs and stores this component’s dependencies/configuration. Calls: `StructuredResearchModel`, `WebSearch`. |
| [ResearchCapability.draft](../src/procurement_poc/procurement_research/base.py#L35) | `async (self, schema, instruction, payload, spans, validate=None, *, sources=None)` | Repair output once against the same inputs; never repeat retrieval for a formatting error. Calls: `self.model.call`, `validate`, `validation_feedback`, `ResearchOutputError`, `answer.model_dump`. |
| [ResearchCapability.research](../src/procurement_poc/procurement_research/base.py#L56) | `async (self, request, context, purpose, spans, *, separate_queries=False)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.draft`, `buyer_clarifications`, `datetime.now(timezone.utc).date().isoformat`, `datetime.now(timezone.utc).date`, `datetime.now`. |
| [ResearchCapability.research.validate_plan](../src/procurement_poc/procurement_research/base.py#L62) | `(plan)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [ResearchCapability.model_brief](../src/procurement_poc/procurement_research/base.py#L83) | `(brief)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `deepcopy`. |
| [ResearchCapability.model_evidence](../src/procurement_poc/procurement_research/base.py#L92) | `(research)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `source_catalog`, `dict.fromkeys`. |

### src/procurement_poc/procurement_research/requirements.py

[Open source](../src/procurement_poc/procurement_research/requirements.py). Researches category requirements/applicability and proposes a buyer-confirmable brief.

**Direct local imports:** [procurement_poc.integrations.model_runtime](../src/procurement_poc/integrations/model_runtime.py), [procurement_poc.domain.research_contracts](../src/procurement_poc/domain/research_contracts.py), [procurement_poc.tools](../src/procurement_poc/tools/__init__.py), [procurement_poc.domain.intake_profiles](../src/procurement_poc/domain/intake_profiles.py), [procurement_poc.procurement_research.base](../src/procurement_poc/procurement_research/base.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [ProcurementRequirementsResearcher](../src/procurement_poc/procurement_research/requirements.py#L12) | `class: ResearchCapability` | Component/type declaration; inspect the members below. |
| [ProcurementRequirementsResearcher.run](../src/procurement_poc/procurement_research/requirements.py#L13) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `deepcopy`, `buyer_clarifications`, `_traced_tool_call`, `self.research`, `select_intake_profile`. |

**Anonymous Python callables:** [lambda at 22:85](../src/procurement_poc/procurement_research/requirements.py#L22), [lambda at 52:8](../src/procurement_poc/procurement_research/requirements.py#L52). These are callbacks/key functions at the linked expressions, not separately importable symbols.

### src/procurement_poc/procurement_research/rfp.py

[Open source](../src/procurement_poc/procurement_research/rfp.py). Drafts/reconciles an RFP with approved scope, recipients and evidence; surfaces unresolved applicability gaps.

**Direct local imports:** [procurement_poc.integrations.model_runtime](../src/procurement_poc/integrations/model_runtime.py), [procurement_poc.domain.research_contracts](../src/procurement_poc/domain/research_contracts.py), [procurement_poc.domain.demo_recipients](../src/procurement_poc/domain/demo_recipients.py), [procurement_poc.domain.rfp_constraints](../src/procurement_poc/domain/rfp_constraints.py), [procurement_poc.domain.rfp_evidence](../src/procurement_poc/domain/rfp_evidence.py), [procurement_poc.domain.requirement_policy](../src/procurement_poc/domain/requirement_policy.py), [procurement_poc.domain.rfp_document](../src/procurement_poc/domain/rfp_document.py), [procurement_poc.procurement_research.base](../src/procurement_poc/procurement_research/base.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [ProcurementRFPAuthor](../src/procurement_poc/procurement_research/rfp.py#L15) | `class: ResearchCapability` | Component/type declaration; inspect the members below. |
| [ProcurementRFPAuthor.run](../src/procurement_poc/procurement_research/rfp.py#L16) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `demo_recipient`, `deepcopy`, `self.research`, `source_catalog`, `brief_with_requirement_ids`. |
| [ProcurementRFPAuthor.run.validate_draft](../src/procurement_poc/procurement_research/rfp.py#L27) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `assess_rfp_evidence`, `value.model_copy`, `rendered_sections`, `validate_rfp_constraints`. |

### src/procurement_poc/procurement_research/suppliers.py

[Open source](../src/procurement_poc/procurement_research/suppliers.py). Researches invitation candidates/contacts against the confirmed brief; preserves qualification limitations.

**Direct local imports:** [procurement_poc.integrations.model_runtime](../src/procurement_poc/integrations/model_runtime.py), [procurement_poc.domain.research_contracts](../src/procurement_poc/domain/research_contracts.py), [procurement_poc.domain.demo_recipients](../src/procurement_poc/domain/demo_recipients.py), [procurement_poc.domain.supplier_fit](../src/procurement_poc/domain/supplier_fit.py), [procurement_poc.procurement_research.base](../src/procurement_poc/procurement_research/base.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [ProcurementSupplierResearcher](../src/procurement_poc/procurement_research/suppliers.py#L13) | `class: ResearchCapability` | Component/type declaration; inspect the members below. |
| [ProcurementSupplierResearcher.run](../src/procurement_poc/procurement_research/suppliers.py#L14) | `async (self, inputs)` | Registered capability entry; inspect input reads, delegated operations and returned result. Calls: `self.research`, `source_catalog`, `self.draft`, `self.model_brief`, `buyer_clarifications`. |
| [ProcurementSupplierResearcher.run.validate_candidates](../src/procurement_poc/procurement_research/suppliers.py#L18) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `validate_sources`. |

## Tool operations and restricted facades

### src/procurement_poc/tools/__init__.py

[Open source](../src/procurement_poc/tools/__init__.py). Local tool API. Domain adapters and grants remain separate from orchestration.

**Direct local imports:** [procurement_poc.tools.runtime](../src/procurement_poc/tools/runtime.py), [procurement_poc.tools.facades](../src/procurement_poc/tools/facades.py), [procurement_poc.tools.tracing](../src/procurement_poc/tools/tracing.py), [procurement_poc.domain.qualification](../src/procurement_poc/domain/qualification.py).

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/tools/evaluation.py

[Open source](../src/procurement_poc/tools/evaluation.py). Reproducible bid eligibility, cost and scoring calculations and associated reporting evidence.

**Direct local imports:** [procurement_poc.domain.qualification](../src/procurement_poc/domain/qualification.py), [procurement_poc.tools.tracing](../src/procurement_poc/tools/tracing.py), [procurement_poc.tools.suppliers](../src/procurement_poc/tools/suppliers.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [EvaluationTools](../src/procurement_poc/tools/evaluation.py#L14) | `class` | Component/type declaration; inspect the members below. |
| [EvaluationTools.score_bids](../src/procurement_poc/tools/evaluation.py#L20) | `(self, bids, confirmed_requirements, supplier_history, shortlist_size=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |
| [EvaluationTools.score_bids.score](../src/procurement_poc/tools/evaluation.py#L27) | `()` | Returns dictionary branch(es) containing `quantity`, `qualification_checklist`, `analysis_complete`, `evaluation_status`, `quote_count_evaluated`, `requested_shortlist_size`, `award_ready_count`, `hard_constraint_eligible_count`. Calls: `abs`, `_technical_requirement_findings`, `_rank_supplier_history`, `dict.fromkeys`, `qualification_checklist`. |
| [EvaluationTools.supplier_risks](../src/procurement_poc/tools/evaluation.py#L262) | `(self, supplier_names)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |
| [EvaluationTools.supplier_risks.find_risks](../src/procurement_poc/tools/evaluation.py#L263) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. |

**Anonymous Python callables:** [lambda at 170:21](../src/procurement_poc/tools/evaluation.py#L170), [lambda at 224:53](../src/procurement_poc/tools/evaluation.py#L224). These are callbacks/key functions at the linked expressions, not separately importable symbols.

### src/procurement_poc/tools/facades.py

[Open source](../src/procurement_poc/tools/facades.py). Narrow interfaces passed to capabilities. Each facade delegates only its intended operations to the shared tool runtime.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [QuoteExtractionFacade](../src/procurement_poc/tools/facades.py#L9) | `class` | Least-privilege tool view passed to the untrusted-document worker. |
| [QuoteExtractionFacade.__init__](../src/procurement_poc/tools/facades.py#L12) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [QuoteExtractionFacade.extract_quote](../src/procurement_poc/tools/facades.py#L15) | `(self, quote)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.extract_quote`. |
| [QuoteExtractionFacade.extract_quote_file](../src/procurement_poc/tools/facades.py#L18) | `(self, quote_file_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.extract_quote_file`. |
| [RFPPolicyFacade](../src/procurement_poc/tools/facades.py#L22) | `class` | Component/type declaration; inspect the members below. |
| [RFPPolicyFacade.__init__](../src/procurement_poc/tools/facades.py#L23) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [RFPPolicyFacade.search_policy](../src/procurement_poc/tools/facades.py#L26) | `(self, query)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.search_policy`. |
| [RFPPolicyFacade.lookup_active_msa](../src/procurement_poc/tools/facades.py#L29) | `(self, category)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.lookup_active_msa`. |
| [SOPRequirementsFacade](../src/procurement_poc/tools/facades.py#L33) | `class` | Component/type declaration; inspect the members below. |
| [SOPRequirementsFacade.__init__](../src/procurement_poc/tools/facades.py#L34) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [SOPRequirementsFacade.extract_requirements](../src/procurement_poc/tools/facades.py#L37) | `(self, request, context)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.extract_sop_requirements`. |
| [SupplierOutreachFacade](../src/procurement_poc/tools/facades.py#L41) | `class` | Component/type declaration; inspect the members below. |
| [SupplierOutreachFacade.__init__](../src/procurement_poc/tools/facades.py#L42) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [SupplierOutreachFacade.distribute_rfp](../src/procurement_poc/tools/facades.py#L45) | `(self, rfp, suppliers)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.simulate_rfp_distribution`. |
| [SupplierHistoryFacade](../src/procurement_poc/tools/facades.py#L49) | `class` | Read-only vendor-directory and transaction-history capability. |
| [SupplierHistoryFacade.__init__](../src/procurement_poc/tools/facades.py#L52) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [SupplierHistoryFacade.search_vendor_history](../src/procurement_poc/tools/facades.py#L55) | `(self, request, context)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.search_vendor_history`. |
| [EvaluationFacade](../src/procurement_poc/tools/facades.py#L59) | `class` | Component/type declaration; inspect the members below. |
| [EvaluationFacade.__init__](../src/procurement_poc/tools/facades.py#L60) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [EvaluationFacade.fx_to_usd](../src/procurement_poc/tools/facades.py#L64) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [EvaluationFacade.search_policy](../src/procurement_poc/tools/facades.py#L67) | `(self, query)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.search_policy`. |
| [EvaluationFacade.lookup_active_msa](../src/procurement_poc/tools/facades.py#L70) | `(self, category)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.lookup_active_msa`. |
| [EvaluationFacade.score_bids](../src/procurement_poc/tools/facades.py#L73) | `(self, bids, confirmed_requirements, supplier_history, shortlist_size=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.score_bids`. |
| [EvaluationFacade.supplier_risks](../src/procurement_poc/tools/facades.py#L82) | `(self, supplier_names)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.supplier_risks`. |
| [SpendAnalyticsFacade](../src/procurement_poc/tools/facades.py#L86) | `class` | Component/type declaration; inspect the members below. |
| [SpendAnalyticsFacade.__init__](../src/procurement_poc/tools/facades.py#L87) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [SpendAnalyticsFacade.prune_spend_schema](../src/procurement_poc/tools/facades.py#L90) | `(self, question)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.prune_spend_schema`. |
| [SpendAnalyticsFacade.safe_spend_query](../src/procurement_poc/tools/facades.py#L93) | `(self, columns, tenant_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.safe_spend_query`. |
| [SpendAnalyticsFacade.execute_spend_demo](../src/procurement_poc/tools/facades.py#L96) | `(self, sql)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.execute_spend_demo`. |
| [ProcurementSpendFacade](../src/procurement_poc/tools/facades.py#L100) | `class` | Narrow read-only facade for procurement transaction-spend benchmarking. |
| [ProcurementSpendFacade.__init__](../src/procurement_poc/tools/facades.py#L103) | `(self, tools)` | Constructs and stores this component’s dependencies/configuration. |
| [ProcurementSpendFacade.analyze_historical_spend](../src/procurement_poc/tools/facades.py#L106) | `(self, question, tenant_id, vendor_ids=None, category=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._tools.analyze_historical_spend`. |

### src/procurement_poc/tools/requirements.py

[Open source](../src/procurement_poc/tools/requirements.py). Deterministic requirement/policy/MSA operations exposed through requirement and RFP facades.

**Direct local imports:** [procurement_poc.domain.contracts](../src/procurement_poc/domain/contracts.py), [procurement_poc.catalog.scope](../src/procurement_poc/catalog/scope.py), [procurement_poc.domain.gpu](../src/procurement_poc/domain/gpu.py), [procurement_poc.domain.requirements](../src/procurement_poc/domain/requirements.py), [procurement_poc.tools.tracing](../src/procurement_poc/tools/tracing.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [RequirementsTools](../src/procurement_poc/tools/requirements.py#L15) | `class` | Component/type declaration; inspect the members below. |
| [RequirementsTools.search_policy](../src/procurement_poc/tools/requirements.py#L34) | `(self, query)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |
| [RequirementsTools.search_policy.search](../src/procurement_poc/tools/requirements.py#L35) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [RequirementsTools.extract_sop_requirements](../src/procurement_poc/tools/requirements.py#L40) | `(self, request, context)` | Resolve the local SOP fixture and user-stated values without filling unknowns. Calls: `validate_request_scope`, `_traced_tool_call`. |
| [RequirementsTools.extract_sop_requirements.extract](../src/procurement_poc/tools/requirements.py#L43) | `()` | Returns dictionary branch(es) containing `policy_version`, `proposed_requirements`, `requirement_types`, `confirmation_schema`, `missing_requirements`, `conflicts`, `clarification_questions`, `evidence`. Calls: `re.search`, `re.escape`, `next`, `quantity_match.group`, `request_profile.group`. |
| [RequirementsTools.lookup_active_msa](../src/procurement_poc/tools/requirements.py#L235) | `(self, category)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |

**Anonymous Python callables:** [lambda at 239:13](../src/procurement_poc/tools/requirements.py#L239). These are callbacks/key functions at the linked expressions, not separately importable symbols.

### src/procurement_poc/tools/runtime.py

[Open source](../src/procurement_poc/tools/runtime.py). Assembles DemoTools, fixture repositories, directory/history/spend inputs and cross-source identity validation.

**Direct local imports:** [procurement_poc.storage.quote_repository](../src/procurement_poc/storage/quote_repository.py), [procurement_poc.tools.requirements](../src/procurement_poc/tools/requirements.py), [procurement_poc.tools.suppliers](../src/procurement_poc/tools/suppliers.py), [procurement_poc.tools.evaluation](../src/procurement_poc/tools/evaluation.py), [procurement_poc.tools.spend](../src/procurement_poc/tools/spend.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [DemoTools](../src/procurement_poc/tools/runtime.py#L17) | `class: RequirementsTools, SupplierTools, EvaluationTools, SpendTools` | Component/type declaration; inspect the members below. |
| [DemoTools.__init__](../src/procurement_poc/tools/runtime.py#L18) | `(self)` | Constructs and stores this component’s dependencies/configuration. Calls: `SampleVendorQuoteRepository`, `Path(__file__).resolve`, `Path`, `json.loads`, `history_path.read_text`. |
| [DemoTools._validate_vendor_data](../src/procurement_poc/tools/runtime.py#L38) | `(self, vendor_records)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._identity_key`. |
| [DemoTools._identity_key](../src/procurement_poc/tools/runtime.py#L59) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.sub`. |

### src/procurement_poc/tools/spend.py

[Open source](../src/procurement_poc/tools/spend.py). Fixture spend filtering/aggregation plus separate prototype SQL-related operations.

**Direct local imports:** [procurement_poc.tools.tracing](../src/procurement_poc/tools/tracing.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [validate_demo_sql](../src/procurement_poc/tools/spend.py#L10) | `(sql, tenant_id)` | Narrow demo guard; production must use SQLGlot AST validation. Calls: `re.search`. |
| [SpendTools](../src/procurement_poc/tools/spend.py#L23) | `class` | Component/type declaration; inspect the members below. |
| [SpendTools.prune_spend_schema](../src/procurement_poc/tools/spend.py#L24) | `(self, question)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |
| [SpendTools.prune_spend_schema.prune](../src/procurement_poc/tools/spend.py#L25) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [SpendTools.safe_spend_query](../src/procurement_poc/tools/spend.py#L37) | `(self, columns, tenant_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |
| [SpendTools.safe_spend_query.build_query](../src/procurement_poc/tools/spend.py#L38) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `next`, `validate_demo_sql`. |
| [SpendTools.execute_spend_demo](../src/procurement_poc/tools/spend.py#L52) | `(self, sql)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |
| [SpendTools.execute_spend_demo.execute](../src/procurement_poc/tools/spend.py#L53) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [SpendTools.analyze_historical_spend](../src/procurement_poc/tools/spend.py#L64) | `(self, question, tenant_id, vendor_ids=None, category=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |
| [SpendTools.analyze_historical_spend.analyze](../src/procurement_poc/tools/spend.py#L71) | `()` | Returns dictionary branch(es) containing `source`, `tenant_id`, `category`, `requested_vendor_ids`, `unknown_vendor_ids`, `approved_po_count`, `approved_quantity`, `approved_spend_usd`. Calls: `summarize`. |
| [SpendTools.analyze_historical_spend.analyze.summarize](../src/procurement_poc/tools/spend.py#L100) | `(rows)` | Returns dictionary branch(es) containing `approved_po_count`, `approved_quantity`, `approved_spend_usd`, `average_unit_spend_usd`, `minimum_unit_spend_usd`, `maximum_unit_spend_usd`, `evidence_po_ids`, `monthly_trend`. Calls: `Decimal`. |

### src/procurement_poc/tools/suppliers.py

[Open source](../src/procurement_poc/tools/suppliers.py). Local supplier/history discovery, quote extraction/normalization, supplier relationships and simulated RFP receipts.

**Direct local imports:** [procurement_poc.storage.quote_repository](../src/procurement_poc/storage/quote_repository.py), [procurement_poc.domain.distribution](../src/procurement_poc/domain/distribution.py), [procurement_poc.tools.tracing](../src/procurement_poc/tools/tracing.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [_rank_supplier_history](../src/procurement_poc/tools/suppliers.py#L12) | `(suppliers, factor_weights)` | Rank historical suppliers only when every buyer-approved score factor exists. Calls: `ranked.sort`. |
| [SupplierTools](../src/procurement_poc/tools/suppliers.py#L59) | `class` | Component/type declaration; inspect the members below. |
| [SupplierTools.search_vendor_history](../src/procurement_poc/tools/suppliers.py#L60) | `(self, request, context)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |
| [SupplierTools.search_vendor_history.search](../src/procurement_poc/tools/suppliers.py#L61) | `()` | Returns dictionary branch(es) containing `source`, `query`, `requested_regions`, `supplier_count`, `suppliers`, `historical_ranking`, `candidate_vendor_ids`, `quote_file_count`. Calls: `json.dumps`, `normalize_region`, `self.quote_repository.search`, `set(requested_regions).issubset`, `_rank_supplier_history`. |
| [SupplierTools.extract_quote_file](../src/procurement_poc/tools/suppliers.py#L155) | `(self, quote_file_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |
| [SupplierTools.simulate_rfp_distribution](../src/procurement_poc/tools/suppliers.py#L162) | `(self, rfp, suppliers)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |
| [SupplierTools.simulate_rfp_distribution.distribute](../src/procurement_poc/tools/suppliers.py#L163) | `()` | Returns dictionary branch(es) containing `dispatch_id`, `dispatch_status`, `channel`, `rfp_title`, `supplier_count`, `recipients`, `rfp_digest`, `recipient_results`. Calls: `approved_recipients`, `uuid.uuid4`, `rfp_digest`. |
| [SupplierTools.extract_quote](../src/procurement_poc/tools/suppliers.py#L191) | `(self, quote)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_traced_tool_call`. |
| [SupplierTools.extract_quote.extract](../src/procurement_poc/tools/suppliers.py#L192) | `()` | Returns dictionary branch(es) containing `vendor`, `vendor_id`, `quoted_price`, `pack_size`, `unit_price`, `currency`, `warranty_years`, `lead_time_days`. Calls: `SampleVendorQuoteRepository._parse_tax_inclusion`. |

**Anonymous Python callables:** [lambda at 48:21](../src/procurement_poc/tools/suppliers.py#L48), [lambda at 74:32](../src/procurement_poc/tools/suppliers.py#L74), [lambda at 159:13](../src/procurement_poc/tools/suppliers.py#L159). These are callbacks/key functions at the linked expressions, not separately importable symbols.

### src/procurement_poc/tools/tracing.py

[Open source](../src/procurement_poc/tools/tracing.py). Tool observation wrappers and invocation-context trace correlation.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [_traced_tool_call](../src/procurement_poc/tools/tracing.py#L11) | `(tool_id, request, operation)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `uuid.uuid4`, `perf_counter`, `operation`. |

## Domain rules and evidence contracts

### src/procurement_poc/domain/__init__.py

[Open source](../src/procurement_poc/domain/__init__.py). Procurement rules, research contracts, and RFP evidence validation.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/domain/contracts.py

[Open source](../src/procurement_poc/domain/contracts.py). Shared procurement requirement/history schemas and policy metadata used across catalog, tools and gates.

**Module data/configuration:** [LAPTOP_FIXTURE_SCOPE](../src/procurement_poc/domain/contracts.py#L4), [SOURCING_COMPLETION](../src/procurement_poc/domain/contracts.py#L10), [SUPPLIER_HISTORY_ITEM](../src/procurement_poc/domain/contracts.py#L31), [SUPPLIER_HISTORY_INPUT](../src/procurement_poc/domain/contracts.py#L42), [CPU_REQUIREMENT_SCHEMA](../src/procurement_poc/domain/contracts.py#L46), [SHORTLIST_DECISION_SCHEMA](../src/procurement_poc/domain/contracts.py#L54). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/domain/demo_recipients.py

[Open source](../src/procurement_poc/domain/demo_recipients.py). Explicit synthetic recipient identifiers and demo delivery constraints.

**Module data/configuration:** [DEMO_EMAIL_DOMAIN](../src/procurement_poc/domain/demo_recipients.py#L3), [DEMO_DELIVERY_NOTICE](../src/procurement_poc/domain/demo_recipients.py#L4). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [demo_recipient](../src/procurement_poc/domain/demo_recipients.py#L7) | `(recipient)` | Returns dictionary branch(es) containing `vendor_id`, `name`, `email`. Calls: `identity.encode('utf-8').hex`. |

### src/procurement_poc/domain/distribution.py

[Open source](../src/procurement_poc/domain/distribution.py). Recipient identity, approved RFP digest and per-recipient receipt validation/reporting.

**Module data/configuration:** [DISTRIBUTION_SCOPE](../src/procurement_poc/domain/distribution.py#L9). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [recipient_key](../src/procurement_poc/domain/distribution.py#L15) | `(recipient)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [approved_recipients](../src/procurement_poc/domain/distribution.py#L25) | `(rfp, supplied)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `recipient_key`. |
| [rfp_digest](../src/procurement_poc/domain/distribution.py#L43) | `(rfp)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `hashlib.sha256`, `json.dumps`. |
| [distribution_outcome](../src/procurement_poc/domain/distribution.py#L48) | `(rfp, recipients, receipt)` | Returns dictionary branch(es) containing `distribution_complete`, `distribution_summary`, `buyer_report`, `workflow_control`. Calls: `recipient_key`, `rfp_digest`, `dict.fromkeys`. |

### src/procurement_poc/domain/evidence_contract.py

[Open source](../src/procurement_poc/domain/evidence_contract.py). Source-aware output schemas and validation connecting research statements to allowed evidence identities.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [evidence_response_schema](../src/procurement_poc/domain/evidence_contract.py#L5) | `(model, source_ids)` | Keep the domain model for parsing, with finite source choices on the wire. This constrains provenance, not whether a source actually supports a claim. Empty catalogs permit empty collections and null optional references only. Calls: `convert_to_openai_function`, `visit`. |
| [evidence_response_schema.visit](../src/procurement_poc/domain/evidence_contract.py#L15) | `(node)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `visit`. |

### src/procurement_poc/domain/gpu.py

[Open source](../src/procurement_poc/domain/gpu.py). GPU intent and evidence normalization used to avoid confusing unspecified, integrated and dedicated requirements.

**Module data/configuration:** [GPU_QUESTION](../src/procurement_poc/domain/gpu.py#L8), [AMBIGUOUS_GPU_VALUES](../src/procurement_poc/domain/gpu.py#L14), [GPU_OPTIONS](../src/procurement_poc/domain/gpu.py#L15), [GPU_REQUIREMENT_SCHEMA](../src/procurement_poc/domain/gpu.py#L33). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [_text](../src/procurement_poc/domain/gpu.py#L23) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.sub`. |
| [_case_pattern](../src/procurement_poc/domain/gpu.py#L27) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `char.isalpha`, `re.escape`. |
| [gpu_intent](../src/procurement_poc/domain/gpu.py#L43) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_text`. |
| [gpu_check](../src/procurement_poc/domain/gpu.py#L60) | `(requested, quoted)` | Returns dictionary branch(es) containing `detail`, `clarification_question`, `status`, `value`. Calls: `gpu_intent`, `_text`, `re.fullmatch`, `re.search`, `re.escape`. |

### src/procurement_poc/domain/intake_profiles.py

[Open source](../src/procurement_poc/domain/intake_profiles.py). Versioned category intake schema and reconciliation helpers, including the clinical logistics profile.

**Direct local imports:** [procurement_poc.domain.research_contracts](../src/procurement_poc/domain/research_contracts.py).

**Module data/configuration:** [CLINICAL_LOGISTICS](../src/procurement_poc/domain/intake_profiles.py#L18), [PROFILES](../src/procurement_poc/domain/intake_profiles.py#L55). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [_field](../src/procurement_poc/domain/intake_profiles.py#L12) | `(key, title, description, *, kind='string', required=True, scope='general', examples=(), options=(), group='scope', minimum=None)` | Returns dictionary branch(es) containing `field_id`, `question`, `explanation`, `value_type`, `required`, `scope`, `examples`, `options`. |
| [select_intake_profile](../src/procurement_poc/domain/intake_profiles.py#L58) | `(request)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `next`, `deepcopy`, `re.search`. |
| [intake_response_schema](../src/procurement_poc/domain/intake_profiles.py#L63) | `(profile)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `create_model`, `Field`. |
| [profile_instructions](../src/procurement_poc/domain/intake_profiles.py#L72) | `(profile)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [compile_profiled_brief](../src/procurement_poc/domain/intake_profiles.py#L85) | `(request, context, brief, research, *, profile=None, missing_organization_identity=False)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `compile_brief`, `current.model_dump`, `dict.fromkeys`, `re.search`, `limit.start`. |

### src/procurement_poc/domain/qualification.py

[Open source](../src/procurement_poc/domain/qualification.py). Qualification evidence/checklist rules and distinct missing-data/mismatch outcomes.

**Direct local imports:** [procurement_poc.domain.requirements](../src/procurement_poc/domain/requirements.py), [procurement_poc.domain.gpu](../src/procurement_poc/domain/gpu.py).

**Module data/configuration:** [TECHNICAL_FIELDS](../src/procurement_poc/domain/qualification.py#L11), [PROPOSAL_VALUES](../src/procurement_poc/domain/qualification.py#L17), [LINUX_DISTRIBUTIONS](../src/procurement_poc/domain/qualification.py#L19). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [_os_text](../src/procurement_poc/domain/qualification.py#L25) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.sub`. |
| [operating_system_matches](../src/procurement_poc/domain/qualification.py#L31) | `(requested, quoted)` | A broad Linux requirement accepts known distributions, never the reverse. More specific distribution, version and edition text must still be evidenced. Compatibility claims, negation and unresolved alternatives need human review. Calls: `_os_text`, `re.search`, `re.escape`. |
| [technical_checks](../src/procurement_poc/domain/qualification.py#L62) | `(confirmed, bid)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `explicit_form_factor`, `gpu_check`, `re.sub`, `re.fullmatch`, `re.search`. |
| [technical_requirement_findings](../src/procurement_poc/domain/qualification.py#L106) | `(confirmed, bid)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `technical_checks`. |
| [qualification_checklist](../src/procurement_poc/domain/qualification.py#L110) | `(confirmed, bids, qualified, shortlisted)` | Show every quote, including independent checks skipped by TCO early exits. Calls: `identity`, `technical_checks`. |
| [qualification_checklist.identity](../src/procurement_poc/domain/qualification.py#L125) | `(bid)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |

### src/procurement_poc/domain/reporting.py

[Open source](../src/procurement_poc/domain/reporting.py). Buyer-readable shortlist/no-match explanations from deterministic evaluation evidence.

**Module data/configuration:** [SHORTLIST_SCOPE](../src/procurement_poc/domain/reporting.py#L52), [OFFER_FIELDS](../src/procurement_poc/domain/reporting.py#L57). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [no_qualified_supplier_recovery](../src/procurement_poc/domain/reporting.py#L7) | `(evaluation)` | Point to buyer ambiguity or the fewest unresolved checks, without waiving policy. |
| [shortlist_decision_summary](../src/procurement_poc/domain/reporting.py#L65) | `(award)` | Keep every shortlisted offer; omit duplicate scorecards and raw documents. |
| [shortlist_buyer_report](../src/procurement_poc/domain/reporting.py#L82) | `(summary)` | Describe achieved work without claiming any downstream procurement action. Calls: `value`, `money`, `dict.fromkeys`. |
| [shortlist_buyer_report.value](../src/procurement_poc/domain/reporting.py#L102) | `(offer, key)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [shortlist_buyer_report.money](../src/procurement_poc/domain/reporting.py#L106) | `(offer, key)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |

**Anonymous Python callables:** [lambda at 26:53](../src/procurement_poc/domain/reporting.py#L26), [lambda at 42:69](../src/procurement_poc/domain/reporting.py#L42). These are callbacks/key functions at the linked expressions, not separately importable symbols.

### src/procurement_poc/domain/requirement_policy.py

[Open source](../src/procurement_poc/domain/requirement_policy.py). Policy schema/evidence and confirmed-constraint helpers; prevents model prose from weakening deterministic limits.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [requirement_kind](../src/procurement_poc/domain/requirement_policy.py#L5) | `(item)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [applicability_gap](../src/procurement_poc/domain/requirement_policy.py#L9) | `(item)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `requirement_kind`. |
| [validate_buyer_basis](../src/procurement_poc/domain/requirement_policy.py#L14) | `(item, specifications, *, confirmed=True)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `requirement_kind`. |
| [confirmed_requirement](../src/procurement_poc/domain/requirement_policy.py#L24) | `(item, specifications)` | Buyer authority comes from confirmed values, never model paraphrases. Calls: `validate_buyer_basis`, `requirement_kind`, `buyer_condition_texts`. |
| [buyer_condition_texts](../src/procurement_poc/domain/requirement_policy.py#L34) | `(specifications)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.dumps`. |
| [issue_disposition](../src/procurement_poc/domain/requirement_policy.py#L39) | `(issues, obligations)` | Deferred notes cannot hide unknown applicability or impersonate an advisory. Calls: `applicability_gap`, `requirement_kind`, `issue.model_dump`. |

### src/procurement_poc/domain/requirements.py

[Open source](../src/procurement_poc/domain/requirements.py). Requirement interpretation and normalization shared by intake/evaluation, including explicit confirmed input handling.

**Module data/configuration:** [FORM_FACTOR_SCHEMA](../src/procurement_poc/domain/requirements.py#L8). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [explicit_form_factor](../src/procurement_poc/domain/requirements.py#L15) | `(text)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.search`. |
| [evaluation_requirements](../src/procurement_poc/domain/requirements.py#L25) | `(confirmed, request)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `explicit_form_factor`. |
| [form_factor_findings](../src/procurement_poc/domain/requirements.py#L36) | `(confirmed, bid)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `explicit_form_factor`. |

### src/procurement_poc/domain/research_contracts.py

[Open source](../src/procurement_poc/domain/research_contracts.py). Typed query/research/brief/candidate/RFP outputs with schema validators.

**Direct local imports:** [procurement_poc.workflow.validation](../src/procurement_poc/workflow/validation.py), [procurement_poc.domain.research_evidence](../src/procurement_poc/domain/research_evidence.py), [procurement_poc.domain.requirement_policy](../src/procurement_poc/domain/requirement_policy.py).

**Module data/configuration:** [RESEARCH_VERSION](../src/procurement_poc/domain/research_contracts.py#L13), [RECIPIENT_ITEM](../src/procurement_poc/domain/research_contracts.py#L303), [RECIPIENT_SCHEMA](../src/procurement_poc/domain/research_contracts.py#L309). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

**SearchQuestion declared fields:** [query](../src/procurement_poc/domain/research_contracts.py#L21), [purpose](../src/procurement_poc/domain/research_contracts.py#L22).

**ResearchPlan declared fields:** [category](../src/procurement_poc/domain/research_contracts.py#L26), [jurisdiction](../src/procurement_poc/domain/research_contracts.py#L27), [queries](../src/procurement_poc/domain/research_contracts.py#L28), [missing_organization_identity](../src/procurement_poc/domain/research_contracts.py#L29).

**SuggestedOption declared fields:** [value](../src/procurement_poc/domain/research_contracts.py#L33), [basis](../src/procurement_poc/domain/research_contracts.py#L34), [source_ids](../src/procurement_poc/domain/research_contracts.py#L35).

**RequirementField declared fields:** [field_id](../src/procurement_poc/domain/research_contracts.py#L39), [question](../src/procurement_poc/domain/research_contracts.py#L40), [explanation](../src/procurement_poc/domain/research_contracts.py#L41), [value_type](../src/procurement_poc/domain/research_contracts.py#L42), [value](../src/procurement_poc/domain/research_contracts.py#L43), [origin](../src/procurement_poc/domain/research_contracts.py#L45), [scope](../src/procurement_poc/domain/research_contracts.py#L46), [provided_evidence](../src/procurement_poc/domain/research_contracts.py#L47), [source_ids](../src/procurement_poc/domain/research_contracts.py#L48), [required](../src/procurement_poc/domain/research_contracts.py#L49), [options](../src/procurement_poc/domain/research_contracts.py#L50).

**ComplianceObligation declared fields:** [requirement](../src/procurement_poc/domain/research_contracts.py#L80), [jurisdiction](../src/procurement_poc/domain/research_contracts.py#L81), [applicability](../src/procurement_poc/domain/research_contracts.py#L82), [source_ids](../src/procurement_poc/domain/research_contracts.py#L83), [verification](../src/procurement_poc/domain/research_contracts.py#L84), [kind](../src/procurement_poc/domain/research_contracts.py#L85), [buyer_field_ids](../src/procurement_poc/domain/research_contracts.py#L87), [response_evidence](../src/procurement_poc/domain/research_contracts.py#L89).

**ProcurementBrief declared fields:** [category](../src/procurement_poc/domain/research_contracts.py#L111), [summary](../src/procurement_poc/domain/research_contracts.py#L112), [fields](../src/procurement_poc/domain/research_contracts.py#L113), [obligations](../src/procurement_poc/domain/research_contracts.py#L114), [limitations](../src/procurement_poc/domain/research_contracts.py#L115).

**CandidateSupplier declared fields:** [name](../src/procurement_poc/domain/research_contracts.py#L119), [website_source_id](../src/procurement_poc/domain/research_contracts.py#L120), [email](../src/procurement_poc/domain/research_contracts.py#L121), [email_source_id](../src/procurement_poc/domain/research_contracts.py#L122), [relevance](../src/procurement_poc/domain/research_contracts.py#L123), [unverified_requirements](../src/procurement_poc/domain/research_contracts.py#L124), [service_role](../src/procurement_poc/domain/research_contracts.py#L125), [service_role_reason](../src/procurement_poc/domain/research_contracts.py#L127), [service_role_evidence](../src/procurement_poc/domain/research_contracts.py#L128).

**SupplierResearch declared fields:** [candidates](../src/procurement_poc/domain/research_contracts.py#L142), [limitations](../src/procurement_poc/domain/research_contracts.py#L143).

**RFPSection declared fields:** [title](../src/procurement_poc/domain/research_contracts.py#L147), [text](../src/procurement_poc/domain/research_contracts.py#L148).

**ClassificationEvidence declared fields:** [source_id](../src/procurement_poc/domain/research_contracts.py#L152), [quote](../src/procurement_poc/domain/research_contracts.py#L153).

**RequirementResolution declared fields:** [prior_requirement_id](../src/procurement_poc/domain/research_contracts.py#L158), [replacement_index](../src/procurement_poc/domain/research_contracts.py#L160), [reason](../src/procurement_poc/domain/research_contracts.py#L161), [classification_evidence](../src/procurement_poc/domain/research_contracts.py#L163).

**BuyerScopeQuestion declared fields:** [field_id](../src/procurement_poc/domain/research_contracts.py#L168), [issue](../src/procurement_poc/domain/research_contracts.py#L169), [question](../src/procurement_poc/domain/research_contracts.py#L170), [reason](../src/procurement_poc/domain/research_contracts.py#L171).

**RFPReviewIssue declared fields:** [detail](../src/procurement_poc/domain/research_contracts.py#L176), [stage](../src/procurement_poc/domain/research_contracts.py#L177), [obligation_indexes](../src/procurement_poc/domain/research_contracts.py#L178).

**ResearchedRFP declared fields:** [title](../src/procurement_poc/domain/research_contracts.py#L183), [sections](../src/procurement_poc/domain/research_contracts.py#L184), [obligations](../src/procurement_poc/domain/research_contracts.py#L186), [unresolved_issues](../src/procurement_poc/domain/research_contracts.py#L187), [compliance_research_complete](../src/procurement_poc/domain/research_contracts.py#L189), [compliance_assessment](../src/procurement_poc/domain/research_contracts.py#L190), [requirement_resolutions](../src/procurement_poc/domain/research_contracts.py#L191), [buyer_questions](../src/procurement_poc/domain/research_contracts.py#L193).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [StrictModel](../src/procurement_poc/domain/research_contracts.py#L16) | `class: BaseModel` | Component/type declaration; inspect the members below. |
| [SearchQuestion](../src/procurement_poc/domain/research_contracts.py#L20) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [ResearchPlan](../src/procurement_poc/domain/research_contracts.py#L25) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [SuggestedOption](../src/procurement_poc/domain/research_contracts.py#L32) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [RequirementField](../src/procurement_poc/domain/research_contracts.py#L38) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [RequirementField.read_legacy_value](../src/procurement_poc/domain/research_contracts.py#L54) | `(cls, data)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.loads`, `model_validator`. |
| [RequirementField.validate_typed_value](../src/procurement_poc/domain/research_contracts.py#L67) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.dumps`, `WorkflowValidation._validate_json_schema_value`, `model_validator`. |
| [ComplianceObligation](../src/procurement_poc/domain/research_contracts.py#L79) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [ComplianceObligation.read_legacy_kind](../src/procurement_poc/domain/research_contracts.py#L94) | `(cls, data)` | Returns dictionary branch(es) containing `kind`, `buyer_field_ids`, `response_evidence`. Calls: `model_validator`. |
| [ComplianceObligation.validate_kind](../src/procurement_poc/domain/research_contracts.py#L100) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `model_validator`. |
| [ProcurementBrief](../src/procurement_poc/domain/research_contracts.py#L110) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [CandidateSupplier](../src/procurement_poc/domain/research_contracts.py#L118) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [CandidateSupplier.read_legacy_role](../src/procurement_poc/domain/research_contracts.py#L133) | `(cls, data)` | Returns dictionary branch(es) containing `service_role`, `service_role_reason`, `service_role_evidence`. Calls: `model_validator`. |
| [SupplierResearch](../src/procurement_poc/domain/research_contracts.py#L141) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [RFPSection](../src/procurement_poc/domain/research_contracts.py#L146) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [ClassificationEvidence](../src/procurement_poc/domain/research_contracts.py#L151) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [RequirementResolution](../src/procurement_poc/domain/research_contracts.py#L157) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [BuyerScopeQuestion](../src/procurement_poc/domain/research_contracts.py#L167) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [RFPReviewIssue](../src/procurement_poc/domain/research_contracts.py#L175) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [ResearchedRFP](../src/procurement_poc/domain/research_contracts.py#L182) | `class: StrictModel` | Component/type declaration; inspect the members below. |
| [ResearchedRFP.read_legacy_issues](../src/procurement_poc/domain/research_contracts.py#L198) | `(cls, data)` | Returns dictionary branch(es) containing `unresolved_issues`. Calls: `model_validator`. |
| [ResearchedRFP.reject_corrupted_text](../src/procurement_poc/domain/research_contracts.py#L206) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `ord`, `model_validator`. |
| [compile_brief](../src/procurement_poc/domain/research_contracts.py#L213) | `(request, context, brief, research, *, missing_organization_identity=False)` | Returns dictionary branch(es) containing `policy_version`, `summary`, `proposed_requirements`, `confirmation_schema`, `missing_requirements`, `clarification_questions`, `research_sources`, `compliance_requirements`. Calls: `source_catalog`, `json.dumps`, `validate_sources`, `WorkflowValidation._validate_json_schema_value`, `intake_obligation`. |

**Anonymous Python callables:** [lambda at 61:64](../src/procurement_poc/domain/research_contracts.py#L61). These are callbacks/key functions at the linked expressions, not separately importable symbols.

### src/procurement_poc/domain/research_evidence.py

[Open source](../src/procurement_poc/domain/research_evidence.py). Source catalogs, evidence classifications and research result normalization/projection.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [source_catalog](../src/procurement_poc/domain/research_evidence.py#L7) | `(research, previous_sources=())` | A lookup without page text cannot erase text already retrieved for the same URL. Calls: `deepcopy`. |
| [validate_sources](../src/procurement_poc/domain/research_evidence.py#L27) | `(ids, sources)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [grounded_obligation](../src/procurement_poc/domain/research_evidence.py#L33) | `(obligation, sources)` | A URL or generated search summary alone cannot substantiate an obligation. Calls: `obligation.model_dump`, `validate_sources`. |
| [intake_obligation](../src/procurement_poc/domain/research_evidence.py#L42) | `(obligation, sources)` | Retain a tentative claim without trusting or guessing its invalid citations. Buyer fields are validated independently. This record remains in the immutable brief and must be resolved at the final RFP gate, including after checkpoint resume. Calls: `obligation.model_dump`, `grounded_obligation`. |
| [text_key](../src/procurement_poc/domain/research_evidence.py#L58) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `' '.join(value.split()).rstrip`. |
| [obligation_key](../src/procurement_poc/domain/research_evidence.py#L62) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `text_key`. |
| [unique_issues](../src/procurement_poc/domain/research_evidence.py#L66) | `(values)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `text_key`. |

### src/procurement_poc/domain/rfp_constraints.py

[Open source](../src/procurement_poc/domain/rfp_constraints.py). Reconciles RFP statements against confirmed buyer constraints and detects unsupported additions/contradictions.

**Direct local imports:** [procurement_poc.domain.requirement_policy](../src/procurement_poc/domain/requirement_policy.py).

**Module data/configuration:** [_OPERATORS](../src/procurement_poc/domain/rfp_constraints.py#L11), [_UNITS](../src/procurement_poc/domain/rfp_constraints.py#L20), [_PATTERN](../src/procurement_poc/domain/rfp_constraints.py#L29), [_QUANTITY](../src/procurement_poc/domain/rfp_constraints.py#L33). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [_bounds](../src/procurement_poc/domain/rfp_constraints.py#L38) | `(text)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_PATTERN.finditer`, `Decimal`. |
| [_quantities](../src/procurement_poc/domain/rfp_constraints.py#L44) | `(text)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_QUANTITY.finditer`, `Decimal`. |
| [validate_rfp_constraints](../src/procurement_poc/domain/rfp_constraints.py#L50) | `(draft, brief, *, obligations=None, sources=None)` | Reject conflicting operators at the same confirmed numeric boundary. If several fields use the same boundary, this lexical check cannot attribute prose to one field; it only rejects operators absent from the confirmed set. Calls: `applicability_gap`, `o.model_dump`, `re.findall`, `Decimal`, `_quantities`. |

### src/procurement_poc/domain/rfp_document.py

[Open source](../src/procurement_poc/domain/rfp_document.py). Assembles/reconciles structured RFP sections and checks scope/recipient consistency.

**Direct local imports:** [procurement_poc.domain.requirement_policy](../src/procurement_poc/domain/requirement_policy.py), [procurement_poc.domain.intake_profiles](../src/procurement_poc/domain/intake_profiles.py).

**Module data/configuration:** [_FIELD](../src/procurement_poc/domain/rfp_document.py#L8). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [rendered_sections](../src/procurement_poc/domain/rfp_document.py#L11) | `(draft, brief)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `buyer_condition_texts`, `_FIELD.sub`, `section.model_copy`. |
| [rendered_sections.substitute](../src/procurement_poc/domain/rfp_document.py#L14) | `(match)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [solicitation_sections](../src/procurement_poc/domain/rfp_document.py#L30) | `(brief, obligations, request)` | Build the issued schedule from authoritative conditions, not paraphrases. The researched narrative stays in the model trace. It cannot turn optional advice into a requirement or offer an alternative to a confirmed remedy. This scaffold does not choose domain rules, values, dates or suppliers. Calls: `select_intake_profile`, `buyer_condition_texts`, `requirement_kind`, `field.replace('_', ' ').capitalize`. |

### src/procurement_poc/domain/rfp_evidence.py

[Open source](../src/procurement_poc/domain/rfp_evidence.py). Determines evidence readiness and targeted research gaps before final RFP approval.

**Direct local imports:** [procurement_poc.domain.research_evidence](../src/procurement_poc/domain/research_evidence.py), [procurement_poc.domain.requirement_policy](../src/procurement_poc/domain/requirement_policy.py).

**RFPEvidence declared fields:** [ready](../src/procurement_poc/domain/rfp_evidence.py#L26), [obligations](../src/procurement_poc/domain/rfp_evidence.py#L27), [issues](../src/procurement_poc/domain/rfp_evidence.py#L28), [resolutions](../src/procurement_poc/domain/rfp_evidence.py#L29), [deferred_issues](../src/procurement_poc/domain/rfp_evidence.py#L30).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [requirement_id](../src/procurement_poc/domain/rfp_evidence.py#L11) | `(obligation)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.dumps`, `obligation_key`, `hashlib.sha256(value.encode()).hexdigest`, `hashlib.sha256`. |
| [brief_with_requirement_ids](../src/procurement_poc/domain/rfp_evidence.py#L16) | `(brief)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `deepcopy`, `requirement_id`. |
| [RFPEvidence](../src/procurement_poc/domain/rfp_evidence.py#L25) | `class` | Component/type declaration; inspect the members below. |
| [research_feedback](../src/procurement_poc/domain/rfp_evidence.py#L33) | `(draft, brief, sources, assessment)` | Explain deterministic blockers to the next attempt, without changing evidence. Calls: `text_key`, `o.model_dump`, `obligation_key`, `requirement_id`. |
| [assess_rfp_evidence](../src/procurement_poc/domain/rfp_evidence.py#L62) | `(draft, brief, sources)` | Missing applicability evidence wins over prose validation and completion flags. Previously unresolved wording may be corrected with an explicit link to its original record. A link alone never establishes that the issue is resolved. Already established requirements keep their existing preservation rule. Calls: `grounded_obligation`, `requirement_id`, `validate_buyer_basis`, `dict.fromkeys`, `confirmed_requirement`. |

### src/procurement_poc/domain/supplier_fit.py

[Open source](../src/procurement_poc/domain/supplier_fit.py). Candidate capability/contact/fit checks, preserving the difference between invitation and qualification.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [supplier_fit](../src/procurement_poc/domain/supplier_fit.py#L4) | `(candidate, source)` | Returns dictionary branch(es) containing `service_role`, `service_role_reason`, `service_role_evidence`, `service_role_evidence_status`, `suggested_for_invitation`. |

## Provider integrations

### src/procurement_poc/integrations/__init__.py

[Open source](../src/procurement_poc/integrations/__init__.py). Model invocation, public search, and bounded source retrieval.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/integrations/model_runtime.py

[Open source](../src/procurement_poc/integrations/model_runtime.py). Configured model construction, invocation-local metadata, structured research output validation and observed model spans.

**Direct local imports:** [procurement_poc.storage.model_config](../src/procurement_poc/storage/model_config.py), [procurement_poc.domain.evidence_contract](../src/procurement_poc/domain/evidence_contract.py), [procurement_poc.storage.credentials](../src/procurement_poc/storage/credentials.py).

**Module data/configuration:** [_invocation_config](../src/procurement_poc/integrations/model_runtime.py#L19), [_invocation_clarifications](../src/procurement_poc/integrations/model_runtime.py#L20), [_invocation_model_calls](../src/procurement_poc/integrations/model_runtime.py#L23), [_invocation_trace_context](../src/procurement_poc/integrations/model_runtime.py#L24). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [ResearchOutputError](../src/procurement_poc/integrations/model_runtime.py#L27) | `class: ValueError` | A bounded model-output repair needs explicit buyer retry if exhausted. |
| [validation_feedback](../src/procurement_poc/integrations/model_runtime.py#L32) | `(error)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `map`, `error.errors`. |
| [observed_model_call](../src/procurement_poc/integrations/model_runtime.py#L40) | `(provider, model, stage, prompt, spans=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `uuid.uuid4`, `perf_counter`, `validation_feedback`. |
| [buyer_clarifications](../src/procurement_poc/integrations/model_runtime.py#L67) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [CredentialSafeModel](../src/procurement_poc/integrations/model_runtime.py#L71) | `class` | Keep provider authentication responses (which can echo key fragments) out of traces. |
| [CredentialSafeModel.__init__](../src/procurement_poc/integrations/model_runtime.py#L73) | `(self, model)` | Constructs and stores this component’s dependencies/configuration. |
| [CredentialSafeModel.with_structured_output](../src/procurement_poc/integrations/model_runtime.py#L76) | `(self, *args, **kwargs)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `CredentialSafeModel`, `self._model.with_structured_output`. |
| [CredentialSafeModel.ainvoke](../src/procurement_poc/integrations/model_runtime.py#L79) | `async (self, *args, **kwargs)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._model.ainvoke`, `CredentialConfigurationError`. |
| [configured_model](../src/procurement_poc/integrations/model_runtime.py#L88) | `(snapshot, max_retries=1, credentials=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `ModelConfig`, `(credentials or current_credentials()).require_model`, `current_credentials`, `init_chat_model`, `CredentialSafeModel`. |
| [invoke_with_model_config](../src/procurement_poc/integrations/model_runtime.py#L109) | `async (hub, agent_id, inputs, version, tool_version, config, clarifications=None, trace_context=None, credentials=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_invocation_config.set`, `_invocation_clarifications.set`, `_invocation_model_calls.set`, `_invocation_trace_context.set`, `credential_context`. |
| [StructuredResearchModel](../src/procurement_poc/integrations/model_runtime.py#L138) | `class` | Component/type declaration; inspect the members below. |
| [StructuredResearchModel.call](../src/procurement_poc/integrations/model_runtime.py#L139) | `async (self, schema, instruction, payload, spans)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.dumps`, `ResearchOutputError`, `evidence_response_schema`, `observed_model_call`, `configured_model(config).with_structured_output(response_schema, **options).ainvoke`. |
| [model_envelope](../src/procurement_poc/integrations/model_runtime.py#L171) | `(result, spans)` | Returns dictionary branch(es) containing `__agent_result__`, `__agent_observability__`. |

### src/procurement_poc/integrations/public_sources.py

[Open source](../src/procurement_poc/integrations/public_sources.py). Bounded public-page reads with URL/address checks and extraction of page text; not general document ingestion.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [_PageText](../src/procurement_poc/integrations/public_sources.py#L13) | `class: HTMLParser` | Component/type declaration; inspect the members below. |
| [_PageText.__init__](../src/procurement_poc/integrations/public_sources.py#L16) | `(self)` | Constructs and stores this component’s dependencies/configuration. Calls: `super().__init__`. |
| [_PageText.handle_starttag](../src/procurement_poc/integrations/public_sources.py#L21) | `(self, tag, attrs)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [_PageText.handle_endtag](../src/procurement_poc/integrations/public_sources.py#L25) | `(self, tag)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [_PageText.handle_data](../src/procurement_poc/integrations/public_sources.py#L29) | `(self, data)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [_public_addresses](../src/procurement_poc/integrations/public_sources.py#L34) | `(host, port)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `socket.getaddrinfo`, `ipaddress.ip_address`. |
| [read_public_source](../src/procurement_poc/integrations/public_sources.py#L41) | `(url, *, max_bytes=262144, max_chars=6000)` | Pin each connection to a checked IP while retaining hostname TLS verification. Redirects are independently checked. No cookies, authorization or ambient proxy settings are forwarded. Unsupported/binary/blocked pages remain explicit gaps. Calls: `urlsplit`, `_public_addresses`, `ssl.create_default_context`, `cls`, `connection.request`. |

**Anonymous Python callables:** [lambda at 61:45](../src/procurement_poc/integrations/public_sources.py#L61). These are callbacks/key functions at the linked expressions, not separately importable symbols.

### src/procurement_poc/integrations/web_search.py

[Open source](../src/procurement_poc/integrations/web_search.py). Configured public-search provider adapters and normalized search-result evidence.

**Direct local imports:** [procurement_poc.tools](../src/procurement_poc/tools/__init__.py), [procurement_poc.integrations.public_sources](../src/procurement_poc/integrations/public_sources.py), [procurement_poc.integrations.model_runtime](../src/procurement_poc/integrations/model_runtime.py), [procurement_poc.storage.credentials](../src/procurement_poc/storage/credentials.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [NoRedirect](../src/procurement_poc/integrations/web_search.py#L21) | `class: HTTPRedirectHandler` | Component/type declaration; inspect the members below. |
| [NoRedirect.redirect_request](../src/procurement_poc/integrations/web_search.py#L22) | `(self, req, fp, code, msg, headers, newurl)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [public_url](../src/procurement_poc/integrations/web_search.py#L26) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `urlsplit`, `ipaddress.ip_address`. |
| [WebSearch](../src/procurement_poc/integrations/web_search.py#L43) | `class` | Provider endpoints are fixed infrastructure; queries/jurisdictions come from the model. |
| [WebSearch.__init__](../src/procurement_poc/integrations/web_search.py#L45) | `(self, provider=None, transport=None, source_reader=None, credentials=None)` | Constructs and stores this component’s dependencies/configuration. Calls: `os.getenv`. |
| [WebSearch.credentials](../src/procurement_poc/integrations/web_search.py#L54) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `current_credentials`. |
| [WebSearch.provider](../src/procurement_poc/integrations/web_search.py#L58) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.credentials.resolve`. |
| [WebSearch.configuration](../src/procurement_poc/integrations/web_search.py#L63) | `(self)` | Returns dictionary branch(es) containing `provider`, `credential_configured`, `credential_source`, `model`. Calls: `os.getenv`, `self.credentials.status`. |
| [WebSearch._post](../src/procurement_poc/integrations/web_search.py#L70) | `(url, key, body)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `Request`, `json.dumps`, `build_opener(NoRedirect).open`, `build_opener`, `response.read`. |
| [WebSearch.search](../src/procurement_poc/integrations/web_search.py#L85) | `async (self, query, *, topic_count=1)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `asyncio.to_thread`. |
| [WebSearch.search_many](../src/procurement_poc/integrations/web_search.py#L91) | `async (self, queries)` | Consolidate this stage's public queries without caching across buyer runs. OpenAI can research several topics in one turn. Keep each request inside the existing tool's 600-character contract; Tavily keeps separate queries. Calls: `asyncio.gather`, `self.search`. |
| [WebSearch._search](../src/procurement_poc/integrations/web_search.py#L118) | `(self, query, *, topic_count=1)` | Returns dictionary branch(es) containing `query`, `provider`, `sources`, `research_summary`, `summary_is_model_generated`, `retrieved_at`. Calls: `self.configuration`, `self.transport`, `self.credentials.resolve`, `observed_model_call`, `os.getenv`. |

**Anonymous Python callables:** [lambda at 89:91](../src/procurement_poc/integrations/web_search.py#L89). These are callbacks/key functions at the linked expressions, not separately importable symbols.

## Persistence and settings

### src/procurement_poc/storage/__init__.py

[Open source](../src/procurement_poc/storage/__init__.py). Local persistence, configuration, credentials, and conversation projections.

No named class/function declarations. This file establishes data, imports or package exports.

### src/procurement_poc/storage/agent_profiles.py

[Open source](../src/procurement_poc/storage/agent_profiles.py). Stores editable agent description/guidance while capability contracts remain catalog-controlled.

**Direct local imports:** [procurement_poc.storage.sqlite_utils](../src/procurement_poc/storage/sqlite_utils.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [AgentProfileStore](../src/procurement_poc/storage/agent_profiles.py#L10) | `class` | Persist editable planner-facing agent profile text beside workflow state. |
| [AgentProfileStore.__init__](../src/procurement_poc/storage/agent_profiles.py#L13) | `(self, database_path)` | Constructs and stores this component’s dependencies/configuration. Calls: `Path`, `self.path.parent.mkdir`, `sqlite_connection`, `connection.execute`. |
| [AgentProfileStore.get](../src/procurement_poc/storage/agent_profiles.py#L26) | `(self, agent_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `sqlite_connection`, `connection.execute`, `json.loads`. |
| [AgentProfileStore.save](../src/procurement_poc/storage/agent_profiles.py#L32) | `(self, agent_id, description, planner_guidance)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `sqlite_connection`, `connection.execute`, `json.dumps`. |
| [AgentProfileStore.reset](../src/procurement_poc/storage/agent_profiles.py#L51) | `(self, agent_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `sqlite_connection`, `connection.execute`. |

### src/procurement_poc/storage/checkpoint.py

[Open source](../src/procurement_poc/storage/checkpoint.py). Checkpoint path wrapper retained at the application boundary. Actual LangGraph saver use lives in workflow/streaming.py.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [SQLiteCheckpointer](../src/procurement_poc/storage/checkpoint.py#L6) | `class` | Path configuration for LangGraph's local SQLite checkpointer. |
| [SQLiteCheckpointer.__init__](../src/procurement_poc/storage/checkpoint.py#L9) | `(self, path='.data/checkpoints.sqlite3')` | Constructs and stores this component’s dependencies/configuration. Calls: `Path`, `self.path.parent.mkdir`. |

### src/procurement_poc/storage/credentials.py

[Open source](../src/procurement_poc/storage/credentials.py). Saved/environment/dotenv resolution, credential presence checks and invocation-scoped credential context.

**Module data/configuration:** [_current](../src/procurement_poc/storage/credentials.py#L125). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [CredentialConfigurationError](../src/procurement_poc/storage/credentials.py#L14) | `class: RuntimeError` | Component/type declaration; inspect the members below. |
| [CredentialStore](../src/procurement_poc/storage/credentials.py#L18) | `class` | Component/type declaration; inspect the members below. |
| [CredentialStore.__init__](../src/procurement_poc/storage/credentials.py#L19) | `(self, path=None, dotenv_path=None)` | Constructs and stores this component’s dependencies/configuration. Calls: `Path.cwd`. |
| [CredentialStore._saved](../src/procurement_poc/storage/credentials.py#L23) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.path.exists`, `os.open`, `os.fdopen`, `json.load`, `CredentialConfigurationError`. |
| [CredentialStore._dotenv](../src/procurement_poc/storage/credentials.py#L36) | `(self, name)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.dotenv_path.read_text(encoding='utf-8-sig').splitlines`, `self.dotenv_path.read_text`, `CredentialConfigurationError`, `re.match`. |
| [CredentialStore.resolve](../src/procurement_poc/storage/credentials.py#L63) | `(self, name)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._saved`, `self._dotenv`. |
| [CredentialStore.status](../src/procurement_poc/storage/credentials.py#L76) | `(self, name='OPENAI_API_KEY')` | Returns dictionary branch(es) containing `configured`, `source`, `saved`. Calls: `self.resolve`, `self._saved`, `self.path.exists`. |
| [CredentialStore.save_openai](../src/procurement_poc/storage/credentials.py#L84) | `(self, value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `value.isascii`, `char.isspace`, `ord`, `self.path.parent.mkdir`, `tempfile.mkstemp`. |
| [CredentialStore.require_model](../src/procurement_poc/storage/credentials.py#L106) | `(self, config)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._saved`, `self._dotenv`, `self.resolve`, `CredentialConfigurationError`. |
| [current_credentials](../src/procurement_poc/storage/credentials.py#L127) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `CredentialStore`. |
| [credential_context](../src/procurement_poc/storage/credentials.py#L131) | `(store)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_current.set`, `_current.reset`. |

### src/procurement_poc/storage/model_config.py

[Open source](../src/procurement_poc/storage/model_config.py). Model/provider configuration, public settings projection and credential-store ownership.

**Direct local imports:** [procurement_poc.storage.sqlite_utils](../src/procurement_poc/storage/sqlite_utils.py), [procurement_poc.storage.credentials](../src/procurement_poc/storage/credentials.py).

**Module data/configuration:** [PROVIDERS](../src/procurement_poc/storage/model_config.py#L14), [PROVIDER_BY_ID](../src/procurement_poc/storage/model_config.py#L46). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

**ModelConfig declared fields:** [provider](../src/procurement_poc/storage/model_config.py#L51), [model](../src/procurement_poc/storage/model_config.py#L52), [base_url](../src/procurement_poc/storage/model_config.py#L53), [api_key_env](../src/procurement_poc/storage/model_config.py#L54), [temperature](../src/procurement_poc/storage/model_config.py#L55), [provider_options](../src/procurement_poc/storage/model_config.py#L56), [input_cost_per_1m_tokens](../src/procurement_poc/storage/model_config.py#L57), [output_cost_per_1m_tokens](../src/procurement_poc/storage/model_config.py#L58), [cached_input_cost_per_1m_tokens](../src/procurement_poc/storage/model_config.py#L59).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [ModelConfig](../src/procurement_poc/storage/model_config.py#L50) | `class` | Component/type declaration; inspect the members below. |
| [ModelConfigStore](../src/procurement_poc/storage/model_config.py#L62) | `class` | Persists model selection and endpoint settings, never API key values. |
| [ModelConfigStore.__init__](../src/procurement_poc/storage/model_config.py#L65) | `(self, database_path)` | Constructs and stores this component’s dependencies/configuration. Calls: `Path`, `CredentialStore`, `self.path.with_suffix`, `self.path.parent.mkdir`, `sqlite_connection`. |
| [ModelConfigStore.load](../src/procurement_poc/storage/model_config.py#L72) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `sqlite_connection`, `connection.execute('SELECT payload FROM model_config WHERE config_id = 1').fetchone`, `connection.execute`, `json.loads`, `ModelConfig`. |
| [ModelConfigStore.save](../src/procurement_poc/storage/model_config.py#L93) | `(self, payload)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.load`, `ModelConfig`, `self._optional_rate`, `self._validate`, `sqlite_connection`. |
| [ModelConfigStore._optional_rate](../src/procurement_poc/storage/model_config.py#L115) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [ModelConfigStore._validate](../src/procurement_poc/storage/model_config.py#L121) | `(config)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `math.isfinite`, `reserved.intersection`. |
| [ModelConfigStore.public](../src/procurement_poc/storage/model_config.py#L145) | `(config, credentials=None)` | Returns dictionary branch(es) containing `credential_configured`, `credential_source`. Calls: `CredentialStore`, `credentials.status`, `CredentialStore(dotenv_path=credentials.dotenv_path).status`, `asdict`. |

### src/procurement_poc/storage/quote_repository.py

[Open source](../src/procurement_poc/storage/quote_repository.py). Manifest-indexed quote reads, supported-format parsing, normalization, field evidence and canonical-record persistence.

**Direct local imports:** [procurement_poc.storage.sqlite_utils](../src/procurement_poc/storage/sqlite_utils.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [SampleVendorQuoteRepository](../src/procurement_poc/storage/quote_repository.py#L17) | `class` | Local heterogeneous quote corpus and persistent normalized-record store. |
| [SampleVendorQuoteRepository.__init__](../src/procurement_poc/storage/quote_repository.py#L45) | `(self, corpus_path=None, database_path=None)` | Constructs and stores this component’s dependencies/configuration. Calls: `Path(__file__).resolve`, `Path`, `Path(corpus_path or repo_root / 'data' / 'sample_vendor_quotes').resolve`, `Path(configured_db).resolve`, `self.database_path.parent.mkdir`. |
| [SampleVendorQuoteRepository.search](../src/procurement_poc/storage/quote_repository.py#L59) | `(self, category, locations)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._key`, `self._region_key`, `requested_regions.issubset`. |
| [SampleVendorQuoteRepository.extract_and_store](../src/procurement_poc/storage/quote_repository.py#L72) | `(self, quote_file_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `LookupError`, `(self.corpus_path / str(record['file_name'])).resolve`, `source_path.is_relative_to`, `source_path.is_file`, `source_path.read_text`. |
| [SampleVendorQuoteRepository._initialize_store](../src/procurement_poc/storage/quote_repository.py#L107) | `(self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `sqlite_connection`, `connection.execute`. |
| [SampleVendorQuoteRepository._read_entries](../src/procurement_poc/storage/quote_repository.py#L125) | `(self, path, content, file_format)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.loads`, `self._flatten_json`, `csv.DictReader`, `content.splitlines`, `next`. |
| [SampleVendorQuoteRepository._flatten_json](../src/procurement_poc/storage/quote_repository.py#L150) | `(self, value, prefix, source_file, entries)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._flatten_json`. |
| [SampleVendorQuoteRepository._normalize](../src/procurement_poc/storage/quote_repository.py#L161) | `(self, entries, metadata, source_file, verbatim, source_hash)` | Returns dictionary branch(es) containing `quote_file_id`, `source_file`, `vendor`, `vendor_id`, `quote_reference`, `quoted_price`, `pack_size`, `unit_price`. Calls: `find`, `key.rsplit`, `self._clean_text`, `self._parse_money`, `self._currency`. |
| [SampleVendorQuoteRepository._normalize.find](../src/procurement_poc/storage/quote_repository.py#L169) | `(name)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self._key`, `key.rsplit`. |
| [SampleVendorQuoteRepository._key](../src/procurement_poc/storage/quote_repository.py#L249) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.sub`. |
| [SampleVendorQuoteRepository._region_key](../src/procurement_poc/storage/quote_repository.py#L253) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.sub`. |
| [SampleVendorQuoteRepository._clean_text](../src/procurement_poc/storage/quote_repository.py#L258) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [SampleVendorQuoteRepository._usable_text](../src/procurement_poc/storage/quote_repository.py#L265) | `(cls, value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._clean_text`. |
| [SampleVendorQuoteRepository._currency](../src/procurement_poc/storage/quote_repository.py#L272) | `(currency_value, quote_value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [SampleVendorQuoteRepository._parse_percentage](../src/procurement_poc/storage/quote_repository.py#L283) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.search`, `Decimal`, `match.group`. |
| [SampleVendorQuoteRepository._parse_tax_inclusion](../src/procurement_poc/storage/quote_repository.py#L295) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [SampleVendorQuoteRepository._parse_money](../src/procurement_poc/storage/quote_repository.py#L306) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.search`, `match.group`, `Decimal`. |
| [SampleVendorQuoteRepository._parse_pack_size](../src/procurement_poc/storage/quote_repository.py#L324) | `(explicit_value, price_text)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.search`, `match.group`. |
| [SampleVendorQuoteRepository._looks_like_unit_rate](../src/procurement_poc/storage/quote_repository.py#L337) | `(price_key, price_text)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `SampleVendorQuoteRepository._key`, `re.search`. |
| [SampleVendorQuoteRepository._is_included_or_free](../src/procurement_poc/storage/quote_repository.py#L343) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.search`. |
| [SampleVendorQuoteRepository._parse_capacity](../src/procurement_poc/storage/quote_repository.py#L350) | `(cls, value, target_unit, entries, semantic)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._usable_text`, `next`, `cls._key`, `label.rsplit`, `re.search`. |
| [SampleVendorQuoteRepository._parse_duration](../src/procurement_poc/storage/quote_repository.py#L383) | `(cls, value, entries, semantic)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `cls._usable_text`, `next`, `cls._key`, `label.rsplit`, `re.search`. |

### src/procurement_poc/storage/sqlite_utils.py

[Open source](../src/procurement_poc/storage/sqlite_utils.py). Connection lifetime helpers used by repository/settings/trace operations.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [sqlite_connection](../src/procurement_poc/storage/sqlite_utils.py#L12) | `(database, *, timeout=5.0)` | Commit or roll back a short transaction, then always close its connection. ``sqlite3.Connection``'s built-in context manager handles transactions but deliberately leaves the connection open. Centralizing the lifecycle here avoids accumulating idle handles and locks across request threads. Calls: `sqlite3.connect`, `connection.commit`, `connection.rollback`, `connection.close`. |

### src/procurement_poc/storage/trace_memory.py

[Open source](../src/procurement_poc/storage/trace_memory.py). Bounded conversation projection from eligible result and approval events; not an automatic LLM summarizer or global preference store.

**Direct local imports:** [procurement_poc.storage.sqlite_utils](../src/procurement_poc/storage/sqlite_utils.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [TraceConversationMemory](../src/procurement_poc/storage/trace_memory.py#L9) | `class` | Component/type declaration; inspect the members below. |
| [TraceConversationMemory._compact_memory_value](../src/procurement_poc/storage/trace_memory.py#L11) | `(value, depth=0)` | Keep conversational memory useful without carrying raw document payloads. Calls: `TraceConversationMemory._compact_memory_value`. |
| [TraceConversationMemory._approved_result_projection](../src/procurement_poc/storage/trace_memory.py#L39) | `(result, paths)` | Retain only registered downstream fields for an approved memory artifact. Calls: `TraceConversationMemory._compact_memory_value`, `reversed`, `merge`. |
| [TraceConversationMemory._approved_result_projection.merge](../src/procurement_poc/storage/trace_memory.py#L49) | `(target, source)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `merge`. |
| [TraceConversationMemory.recent_conversation_memory](../src/procurement_poc/storage/trace_memory.py#L76) | `(self, conversation_id, limit=3, approved_result_paths=None)` | Return bounded result and clarification context for one local conversation. Calls: `sqlite_connection`, `connection.execute`, `dict.fromkeys`, `json.loads`, `self._approved_result_projection`. |

### src/procurement_poc/storage/trace_store.py

[Open source](../src/procurement_poc/storage/trace_store.py). Separate trace database, run/event recording, history queries, snapshots and legacy trace migration.

**Direct local imports:** [procurement_poc.storage.sqlite_utils](../src/procurement_poc/storage/sqlite_utils.py), [procurement_poc.storage.trace_memory](../src/procurement_poc/storage/trace_memory.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [WorkflowTraceStore](../src/procurement_poc/storage/trace_store.py#L14) | `class: TraceConversationMemory` | Persists UI traces separately from the LangGraph checkpoint database. |
| [WorkflowTraceStore.__init__](../src/procurement_poc/storage/trace_store.py#L19) | `(self, database_path, legacy_database_path=None)` | Constructs and stores this component’s dependencies/configuration. Calls: `Path`, `self.path.parent.mkdir`, `threading.RLock`, `sqlite_connection`, `connection.execute`. |
| [WorkflowTraceStore._migrate_legacy_traces](../src/procurement_poc/storage/trace_store.py#L63) | `(self, legacy_database_path)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `Path`, `legacy_path.exists`, `legacy_path.resolve`, `self.path.resolve`, `sqlite_connection`. |
| [WorkflowTraceStore._normalize_trace_metrics](../src/procurement_poc/storage/trace_store.py#L95) | `(event)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [WorkflowTraceStore.record_event](../src/procurement_poc/storage/trace_store.py#L131) | `(self, payload, conversation_id=None)` | Store one streamed event and return it enriched with its conversation ID. Calls: `self._normalize_trace_metrics`, `datetime.now(timezone.utc).isoformat`, `datetime.now`, `json.dumps`, `sqlite_connection`. |
| [WorkflowTraceStore.list_conversations](../src/procurement_poc/storage/trace_store.py#L206) | `(self, limit=100)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `sqlite_connection`, `connection.execute`. |
| [WorkflowTraceStore.list_runs](../src/procurement_poc/storage/trace_store.py#L226) | `(self, conversation_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `sqlite_connection`, `connection.execute`, `json.loads`. |
| [WorkflowTraceStore.conversation_id_for_run](../src/procurement_poc/storage/trace_store.py#L245) | `(self, run_id)` | Look up the local conversation that owns a checkpointed run. Calls: `sqlite_connection`, `connection.execute`. |
| [WorkflowTraceStore.get_conversation_trace](../src/procurement_poc/storage/trace_store.py#L254) | `(self, conversation_id)` | Export every stored payload in one consistent, read-only snapshot. Calls: `sqlite_connection`, `connection.execute`, `json.loads`, `datetime.now(timezone.utc).isoformat`, `datetime.now`. |
| [WorkflowTraceStore.get_run_events](../src/procurement_poc/storage/trace_store.py#L291) | `(self, run_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `sqlite_connection`, `connection.execute`, `self._normalize_trace_metrics`, `json.loads`. |
| [WorkflowTraceStore.get_event_page](../src/procurement_poc/storage/trace_store.py#L299) | `(self, run_id, after=0, limit=30)` | Small event summaries; full prompts/results are fetched only on expansion. Calls: `sqlite_connection`, `connection.execute`, `self._normalize_trace_metrics`, `json.loads`. |
| [WorkflowTraceStore.get_event](../src/procurement_poc/storage/trace_store.py#L317) | `(self, run_id, event_id)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `sqlite_connection`, `connection.execute`, `self._normalize_trace_metrics`, `json.loads`. |
| [WorkflowTraceStore.get_run_snapshot](../src/procurement_poc/storage/trace_store.py#L325) | `(self, run_id)` | Restore the latest buyer result without downloading the full trace. Never expose an old approval while a newer request is running or failed. Recovery is read-only; only the existing resume API can mutate checkpoints. Calls: `sqlite_connection`, `connection.execute`, `json.loads`, `reversed`. |

## Repository utility scripts

### scripts/build_web.py

[Open source](../scripts/build_web.py). Read shell-declared asset order, build the self-contained frontend bundle, or check existing bundle parity.

**Module data/configuration:** [ROOT](../scripts/build_web.py#L10). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [build](../scripts/build_web.py#L13) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `(web / 'shell.html').read_text`, `(web / 'app.css').read_text`, `re.findall`, `(web / name).read_text`. |

### scripts/check_repository.py

[Open source](../scripts/check_repository.py). Validate portable Markdown link destinations and known-secret patterns within the shareable inventory.

**Module data/configuration:** [ROOT](../scripts/check_repository.py#L8). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [broken_links](../scripts/check_repository.py#L11) | `(root, paths)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `(root / path).read_text`, `re.sub`, `re.finditer`, `match.group`, `urlsplit`. |
| [main](../scripts/check_repository.py#L29) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `repository_files`, `secret_findings`, `broken_links`, `SystemExit`. |

### scripts/export_review.py

[Open source](../scripts/export_review.py). Produce a filtered review export rather than copying local runtime data/environment material.

**Module data/configuration:** [ROOT](../scripts/export_review.py#L9), [PROJECT_NAME](../scripts/export_review.py#L10). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [export](../scripts/export_review.py#L13) | `(root, output)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `Path(root).resolve`, `Path`, `Path(output).resolve`, `output.with_suffix`, `output.exists`. |
| [main](../scripts/export_review.py#L39) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `argparse.ArgumentParser`, `parser.add_argument`, `parser.parse_args`, `export`, `args.output.resolve`. |

### scripts/repository_files.py

[Open source](../scripts/repository_files.py). Define the shareable repository inventory/exclusions and known-secret signature detection used by checks/export.

**Module data/configuration:** [ROOT_FILES](../scripts/repository_files.py#L5), [ROOT_DIRS](../scripts/repository_files.py#L7), [LOCAL_DIRS](../scripts/repository_files.py#L8), [LOCAL_SUFFIXES](../scripts/repository_files.py#L10), [SECRET_PATTERNS](../scripts/repository_files.py#L11). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [local_only](../scripts/repository_files.py#L19) | `(path)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [repository_files](../scripts/repository_files.py#L27) | `(root)` | Return sorted relative files without following symlinks or copying state. Calls: `Path(root).resolve`, `Path`, `root.iterdir`, `visit`. |
| [repository_files.visit](../scripts/repository_files.py#L31) | `(path)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `path.relative_to`, `local_only`, `path.is_symlink`, `path.is_dir`, `path.iterdir`. |
| [secret_findings](../scripts/repository_files.py#L48) | `(root, paths)` | Conservative known-token checks, not a complete secret/PII detector. Calls: `(Path(root) / path).read_bytes`, `Path`, `text.splitlines`, `pattern.search`. |

### scripts/validate_vendor_data.py

[Open source](../scripts/validate_vendor_data.py). Check canonical supplier IDs and consistency across the quote, history and spend fixtures.

**Module data/configuration:** [ROOT](../scripts/validate_vendor_data.py#L13). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [identity_key](../scripts/validate_vendor_data.py#L16) | `(value)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `re.sub`. |
| [fail](../scripts/validate_vendor_data.py#L20) | `(message)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `SystemExit`. |
| [main](../scripts/validate_vendor_data.py#L24) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `json.loads`, `(ROOT / 'data/sample_vendor_history/vendor_history.json').read_text`, `fail`, `(ROOT / 'data/sample_vendor_quotes/manifest.json').read_text`, `identity_key`. |

## Shared deterministic example harnesses

### tests/support/__init__.py

[Open source](../tests/support/__init__.py). Reusable test doubles and fixtures; no production runtime dependencies.

No named class/function declarations. This file establishes data, imports or package exports.

### tests/support/research.py

[Open source](../tests/support/research.py). Controlled public evidence, category examples and research-model doubles.

**Direct local imports:** [procurement_poc.dynamic_graph](../src/procurement_poc/dynamic_graph.py).

**Module data/configuration:** [SOURCE](../tests/support/research.py#L11), [RESEARCH](../tests/support/research.py#L13). Open these assignments for schemas, constants, provider maps or shared context variables; they are not functions.

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [SearchDouble](../tests/support/research.py#L15) | `class` | Component/type declaration; inspect the members below. |
| [SearchDouble.__init__](../tests/support/research.py#L16) | `(self)` | Constructs and stores this component’s dependencies/configuration. |
| [SearchDouble.search](../tests/support/research.py#L17) | `async (self, query)` | Returns dictionary branch(es) containing `query`. Calls: `deepcopy`. |
| [ModelDouble](../tests/support/research.py#L21) | `class` | Component/type declaration; inspect the members below. |
| [ModelDouble.__init__](../tests/support/research.py#L22) | `(self, brief, *, draft=None, suppliers=None, missing_identity=True)` | Constructs and stores this component’s dependencies/configuration. |
| [ModelDouble.call](../tests/support/research.py#L24) | `async (self, schema, instruction, payload, spans)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `AssertionError`, `schema.model_validate`, `deepcopy`. |
| [field](../tests/support/research.py#L43) | `(key, question, value=None, evidence='', *, kind='string', options=None, scope='general')` | Returns dictionary branch(es) containing `field_id`, `question`, `explanation`, `value_type`, `value_json`, `origin`, `scope`, `provided_evidence`. Calls: `json.dumps`. |
| [cases](../tests/support/research.py#L48) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `field`. |
| [brief_for](../tests/support/research.py#L70) | `(case)` | Returns dictionary branch(es) containing `category`, `summary`, `fields`, `obligations`, `limitations`. |
| [ref](../tests/support/research.py#L75) | `(name, path)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `PlannedInput`. |
| [generic_plan](../tests/support/research.py#L77) | `()` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_plan`, `_step`, `ref`. |

### tests/support/workflow.py

[Open source](../tests/support/workflow.py). Scripted planner/Hub doubles and an isolated persistent graph harness.

**Direct local imports:** [procurement_poc.dynamic_graph](../src/procurement_poc/dynamic_graph.py).

| Definition and source | Arguments / bases | Reading note and direct call hints |
|---|---|---|
| [_StructuredDouble](../tests/support/workflow.py#L13) | `class` | Component/type declaration; inspect the members below. |
| [_StructuredDouble.__init__](../tests/support/workflow.py#L14) | `(self, owner, schema)` | Constructs and stores this component’s dependencies/configuration. |
| [_StructuredDouble.ainvoke](../tests/support/workflow.py#L18) | `async (self, messages)` | Returns dictionary branch(es) containing `parsed`, `raw`, `parsing_error`. Calls: `plan.model_dump_json`, `assessment.model_dump_json`, `FinalResponse`, `AssertionError`, `SimpleNamespace`. |
| [_ModelDouble](../tests/support/workflow.py#L40) | `class` | Component/type declaration; inspect the members below. |
| [_ModelDouble.__init__](../tests/support/workflow.py#L41) | `(self, plans, assessments=None)` | Constructs and stores this component’s dependencies/configuration. |
| [_ModelDouble.with_structured_output](../tests/support/workflow.py#L50) | `(self, schema, **_)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `_StructuredDouble`. |
| [_HubDouble](../tests/support/workflow.py#L53) | `class` | Component/type declaration; inspect the members below. |
| [_HubDouble.__init__](../tests/support/workflow.py#L54) | `(self, agents, *, barrier_count=0, slow_item='', responses=None)` | Constructs and stores this component’s dependencies/configuration. Calls: `asyncio.Event`. |
| [_HubDouble.catalog](../tests/support/workflow.py#L72) | `async (self)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [_HubDouble.invoke_versioned](../tests/support/workflow.py#L75) | `async (self, agent_id, inputs, version, tool_contract_version)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `self.all_started.set`, `self.all_started.wait`, `self.release_slow.wait`. |
| [_Harness](../tests/support/workflow.py#L92) | `class: DynamicWorkflowGraph` | Component/type declaration; inspect the members below. |
| [_Harness.__init__](../tests/support/workflow.py#L93) | `(self, hub, model, directory)` | Constructs and stores this component’s dependencies/configuration. Calls: `ModelConfigStore`, `Path`, `super().__init__`. |
| [_Harness._get_base_model](../tests/support/workflow.py#L98) | `(self, config_snapshot=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |
| [_step](../tests/support/workflow.py#L101) | `(step_id, agent_id='worker', *, depends_on=None, for_each=None, inputs=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `PlannedStep`. |
| [_plan](../tests/support/workflow.py#L119) | `(*steps)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `WorkflowPlan`. |
| [_agent](../tests/support/workflow.py#L129) | `(*, agent_id='worker', input_schema=None, output_schema=None, approval_after=False, approval_after_condition=None)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `AgentSpec`, `agent_id.title`. |
| [_result](../tests/support/workflow.py#L154) | `(events)` | Implementation helper; use its arguments and direct calls to follow the data in this module. Calls: `AssertionError`. |
| [_trace_names](../tests/support/workflow.py#L160) | `(events)` | Implementation helper; use its arguments and direct calls to follow the data in this module. |

## Frontend functions and callbacks

Read the modules in the script order declared by [shell.html](../web/shell.html), shown here. They share browser globals; these are not ES-module imports. `web/index.html` is the generated served bundle. CSS and HTML contain structure/style, not additional Python functions.

Every function declaration, function expression and arrow function in the maintained `web/*.js` sources is indexed below. Anonymous callbacks are labelled by their containing assignment/call where possible. Labels with `→` show lexical nesting, not a chronological execution trace. Small inline callbacks are included so a breakpoint can be placed at their exact line. An IIFE executes immediately; an event handler executes when its event occurs; an array callback executes when its enclosing operation runs.

### web/workspace.js

[Open source](../web/workspace.js). Shared DOM bindings, conversation identity, busy/view state and chat primitives. Loaded before dependent scripts.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [makeId](../web/workspace.js#L26) | `(none)` | FunctionDeclaration |
| [loadConversationId](../web/workspace.js#L29) | `(none)` | FunctionDeclaration |
| [setView](../web/workspace.js#L37) | `view` | FunctionDeclaration |
| [setView → sideNavButtons.forEach callback](../web/workspace.js#L44) | `button` | ArrowFunctionExpression |
| [setRequestBusy](../web/workspace.js#L50) | `busy` | FunctionDeclaration |
| [setRequestBusy → chat.querySelectorAll('.sample-request').forEach callback](../web/workspace.js#L53) | `button` | ArrowFunctionExpression |
| [setRequestBusy → chat.querySelectorAll('.approval-callout button, .recovery-actions button').forEach callback](../web/workspace.js#L55) | `button` | ArrowFunctionExpression |
| [addMessage](../web/workspace.js#L60) | `role, text` | FunctionDeclaration |
| [formatTimestamp](../web/workspace.js#L73) | `value` | FunctionDeclaration |
| [showHistoryEmpty](../web/workspace.js#L77) | `container, message` | FunctionDeclaration |

### web/requirements-form.js

[Open source](../web/requirements-form.js). Specialized confirmed-requirements controls and typed form-value extraction.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [requirementLabel](../web/requirements-form.js#L12) | `key` | FunctionDeclaration |
| [requirementLabel → key.replaceAll('_', ' ').replace callback](../web/requirements-form.js#L13) | `letter` | ArrowFunctionExpression |
| [buildRequirementsForm](../web/requirements-form.js#L15) | `schema, proposedValue` | FunctionDeclaration |
| [buildRequirementsForm → isBlankValue](../web/requirements-form.js#L18) | `value` | ArrowFunctionExpression |
| [buildRequirementsForm → renderObject](../web/requirements-form.js#L19) | `container, objectSchema, objectValue, path` | ArrowFunctionExpression |
| [buildRequirementsForm → renderObject → Object.entries(objectSchema.properties &#124;&#124; {}).sort callback](../web/requirements-form.js#L21) | `[left], [right]` | ArrowFunctionExpression |
| [buildRequirementsForm → renderObject → entries.forEach callback](../web/requirements-form.js#L22) | `[key, fieldSchema]` | ArrowFunctionExpression |
| [buildRequirementsForm → renderObject → entries.forEach callback → options.some callback](../web/requirements-form.js#L69) | `option` | ArrowFunctionExpression |
| [buildRequirementsForm → renderObject → entries.forEach callback → choice.addEventListener("change") callback](../web/requirements-form.js#L72) | `(none)` | ArrowFunctionExpression |
| [buildRequirementsForm → renderObject → entries.forEach callback → input.addEventListener("input") callback](../web/requirements-form.js#L78) | `(none)` | ArrowFunctionExpression |
| [readRequirementsForm](../web/requirements-form.js#L102) | `formRoot` | FunctionDeclaration |
| [readRequirementsForm → raw.split(',').map callback](../web/requirements-form.js#L118) | `item` | ArrowFunctionExpression |
| [readRequirementsForm → path.slice(0, -1).forEach callback](../web/requirements-form.js#L121) | `key` | ArrowFunctionExpression |

### web/buyer-experience.js

[Open source](../web/buyer-experience.js). BuyerUI labels, readable output, lazy details and progress presentation; no backend approval or qualification authority.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [immediately invoked function](../web/buyer-experience.js#L2) | `(none)` | ArrowFunctionExpression |
| [immediately invoked function → text](../web/buyer-experience.js#L17) | `value` | FunctionDeclaration |
| [immediately invoked function → label](../web/buyer-experience.js#L22) | `id, fallback` | FunctionDeclaration |
| [immediately invoked function → element](../web/buyer-experience.js#L23) | `tag, className, copy` | FunctionDeclaration |
| [immediately invoked function → get](../web/buyer-experience.js#L27) | `path` | async FunctionDeclaration |
| [immediately invoked function → lazyDetails](../web/buyer-experience.js#L33) | `title, load, format = value =&gt; JSON.stringify(value, null, 2)` | FunctionDeclaration |
| [immediately invoked function → lazyDetails → anonymous function](../web/buyer-experience.js#L33) | `value` | ArrowFunctionExpression |
| [immediately invoked function → lazyDetails → render](../web/buyer-experience.js#L36) | `(none)` | async ArrowFunctionExpression |
| [immediately invoked function → nearBottom](../web/buyer-experience.js#L46) | `(none)` | FunctionDeclaration |
| [immediately invoked function → scrollIfFollowing](../web/buyer-experience.js#L47) | `following` | FunctionDeclaration |
| [immediately invoked function → summary](../web/buyer-experience.js#L48) | `id, result, inputConfirmed = false` | FunctionDeclaration |
| [immediately invoked function → summary → number](../web/buyer-experience.js#L50) | `value` | ArrowFunctionExpression |
| [immediately invoked function → summary → result.shortlisted_suppliers?.map callback](../web/buyer-experience.js#L70) | `s` | ArrowFunctionExpression |
| [immediately invoked function → progress](../web/buyer-experience.js#L79) | `wrapper` | FunctionDeclaration |
| [immediately invoked function → progress → stepFor](../web/buyer-experience.js#L87) | `event` | ArrowFunctionExpression |
| [immediately invoked function → progress → start](../web/buyer-experience.js#L102) | `(none)` | FunctionExpression |
| [immediately invoked function → progress → start → setInterval callback](../web/buyer-experience.js#L104) | `(none)` | ArrowFunctionExpression |
| [immediately invoked function → progress → add](../web/buyer-experience.js#L109) | `event` | FunctionExpression |
| [immediately invoked function → progress → finish](../web/buyer-experience.js#L155) | `status` | FunctionExpression |
| [readableValue](../web/buyer-experience.js#L168) | `value` | FunctionDeclaration |
| [readableValue → Object.entries(value).map callback](../web/buyer-experience.js#L171) | `[key, child]` | ArrowFunctionExpression |
| [renderReadableResult](../web/buyer-experience.js#L174) | `result` | FunctionDeclaration |

### web/research-review.js

[Open source](../web/research-review.js). Research-source, compliance and RFP result rendering with review links.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [renderResearchSources](../web/research-review.js#L2) | `sources` | FunctionDeclaration |
| [appendResearchLinks](../web/research-review.js#L19) | `node, ids, sources` | FunctionDeclaration |
| [renderCompliance](../web/research-review.js#L28) | `obligations, sources` | FunctionDeclaration |
| [renderProcurementResearch](../web/research-review.js#L44) | `id, result` | FunctionDeclaration |

### web/structured-input.js

[Open source](../web/structured-input.js). Generic JSON-schema-driven input editor, including nested values and validation feedback.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [buildInputEditor](../web/structured-input.js#L2) | `schema, proposed` | FunctionDeclaration |
| [buildInputEditor → examples](../web/structured-input.js#L6) | `node, spec` | ArrowFunctionExpression |
| [buildInputEditor → feedback](../web/structured-input.js#L9) | `node, getControl` | ArrowFunctionExpression |
| [buildInputEditor → feedback → clear](../web/structured-input.js#L13) | `(none)` | ArrowFunctionExpression |
| [buildInputEditor → feedback → fail](../web/structured-input.js#L15) | `message` | ArrowFunctionExpression |
| [buildInputEditor → make](../web/structured-input.js#L27) | `spec, value, title, required = true` | ArrowFunctionExpression |
| [buildInputEditor → make → read](../web/structured-input.js#L35) | `(none)` | ArrowFunctionExpression |
| [buildInputEditor → make → spec.type.find callback](../web/structured-input.js#L38) | `t` | ArrowFunctionExpression |
| [buildInputEditor → make → appendField](../web/structured-input.js#L43) | `target, key` | ArrowFunctionExpression |
| [buildInputEditor → make → (section.fields &#124;&#124; []).filter callback](../web/structured-input.js#L50) | `key` | ArrowFunctionExpression |
| [buildInputEditor → make → supplied](../web/structured-input.js#L55) | `key` | ArrowFunctionExpression |
| [buildInputEditor → make → keys.some callback](../web/structured-input.js#L56) | `key` | ArrowFunctionExpression |
| [buildInputEditor → make → keys.forEach callback](../web/structured-input.js#L57) | `key` | ArrowFunctionExpression |
| [buildInputEditor → make → Object.keys(spec.properties &#124;&#124; {}).forEach callback](../web/structured-input.js#L59) | `key` | ArrowFunctionExpression |
| [buildInputEditor → make → read](../web/structured-input.js#L60) | `(none)` | ArrowFunctionExpression |
| [buildInputEditor → make → read → readers.map callback](../web/structured-input.js#L60) | `[key, read]` | ArrowFunctionExpression |
| [buildInputEditor → make → read → readers.map(([key, read])=&gt;[key,read()]).filter callback](../web/structured-input.js#L60) | `[,value]` | ArrowFunctionExpression |
| [buildInputEditor → make → refreshButtons](../web/structured-input.js#L70) | `(none)` | ArrowFunctionExpression |
| [buildInputEditor → make → addItem](../web/structured-input.js#L77) | `initial` | ArrowFunctionExpression |
| [buildInputEditor → make → addItem → remove.onclick](../web/structured-input.js#L81) | `(none)` | ArrowFunctionExpression |
| [buildInputEditor → make → add.onclick](../web/structured-input.js#L88) | `(none)` | ArrowFunctionExpression |
| [buildInputEditor → make → feedback callback](../web/structured-input.js#L93) | `(none)` | ArrowFunctionExpression |
| [buildInputEditor → make → read](../web/structured-input.js#L94) | `(none)` | ArrowFunctionExpression |
| [buildInputEditor → make → read → rows.map callback](../web/structured-input.js#L98) | `row` | ArrowFunctionExpression |
| [buildInputEditor → make → spec.enum.forEach callback](../web/structured-input.js#L106) | `option, index` | ArrowFunctionExpression |
| [buildInputEditor → make → spec.enum.findIndex callback](../web/structured-input.js#L107) | `option` | ArrowFunctionExpression |
| [buildInputEditor → make → spec['x-options'].map callback](../web/structured-input.js#L118) | `o` | ArrowFunctionExpression |
| [buildInputEditor → make → spec['x-options'].flatMap callback](../web/structured-input.js#L120) | `option` | ArrowFunctionExpression |
| [buildInputEditor → make → feedback callback](../web/structured-input.js#L124) | `(none)` | ArrowFunctionExpression |
| [buildInputEditor → make → read](../web/structured-input.js#L125) | `(none)` | ArrowFunctionExpression |

### web/supplier-selection.js

[Open source](../web/supplier-selection.js). Invitation/recipient selection and simulated-distribution presentation.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [demoRecipient](../web/supplier-selection.js#L2) | `recipient` | FunctionDeclaration |
| [demoRecipient → [...new TextEncoder().encode(identity)].map callback](../web/supplier-selection.js#L4) | `byte` | ArrowFunctionExpression |
| [buildSupplierSelection](../web/supplier-selection.js#L8) | `proposed, result, schema` | FunctionDeclaration |
| [buildSupplierSelection → saved.map callback](../web/supplier-selection.js#L13) | `item` | ArrowFunctionExpression |
| [buildSupplierSelection → (result?.candidates &#124;&#124; []).map callback](../web/supplier-selection.js#L14) | `item` | ArrowFunctionExpression |
| [buildSupplierSelection → [...candidates.values(), ...saved].map callback](../web/supplier-selection.js#L15) | `item` | ArrowFunctionExpression |
| [buildSupplierSelection → update](../web/supplier-selection.js#L20) | `(none)` | ArrowFunctionExpression |
| [buildSupplierSelection → update → readers.filter callback](../web/supplier-selection.js#L20) | `item` | ArrowFunctionExpression |
| [buildSupplierSelection → update → readers.forEach callback](../web/supplier-selection.js#L20) | `item` | ArrowFunctionExpression |
| [buildSupplierSelection → root.readValue](../web/supplier-selection.js#L49) | `(none)` | ArrowFunctionExpression |
| [buildSupplierSelection → root.readValue → readers.filter callback](../web/supplier-selection.js#L50) | `item` | ArrowFunctionExpression |
| [buildSupplierSelection → root.readValue → readers.filter(item =&gt; item.input.checked).map callback](../web/supplier-selection.js#L50) | `item` | ArrowFunctionExpression |
| [renderInvitationShortlist](../web/supplier-selection.js#L63) | `data` | FunctionDeclaration |
| [renderInvitationShortlist → Object.values(data.outputs &#124;&#124; {}).find callback](../web/supplier-selection.js#L66) | `entry` | ArrowFunctionExpression |
| [renderInvitationShortlist → recipients.map callback](../web/supplier-selection.js#L77) | `r` | ArrowFunctionExpression |
| [completedDistribution](../web/supplier-selection.js#L83) | `data` | FunctionDeclaration |
| [completedDistribution → Object.values(data.outputs &#124;&#124; {}).find callback](../web/supplier-selection.js#L85) | `entry` | ArrowFunctionExpression |
| [distributionPresentation](../web/supplier-selection.js#L90) | `data` | FunctionDeclaration |
| [distributionPresentation → recipients.map callback](../web/supplier-selection.js#L97) | `r` | ArrowFunctionExpression |
| [distributionPresentation → Object.values(data.outputs).some callback](../web/supplier-selection.js#L98) | `e` | ArrowFunctionExpression |

### web/history.js

[Open source](../web/history.js). Load conversations/runs/events/snapshots, restore saved work and copy stored trace exports.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [resetTraceCopy](../web/history.js#L10) | `id = traceCopyId.value` | FunctionDeclaration |
| [copyConversationTrace](../web/history.js#L15) | `(none)` | async FunctionDeclaration |
| [copyConversationTrace → current](../web/history.js#L19) | `(none)` | ArrowFunctionExpression |
| [loadTraceHistory](../web/history.js#L45) | `preferredConversationId` | async FunctionDeclaration |
| [loadTraceHistory → conversations.some callback](../web/history.js#L63) | `item` | ArrowFunctionExpression |
| [loadConversationRuns](../web/history.js#L68) | `id` | async FunctionDeclaration |
| [loadConversationRuns → runs.find callback](../web/history.js#L80) | `run` | ArrowFunctionExpression |
| [loadConversationRuns → button.onclick](../web/history.js#L85) | `(none)` | ArrowFunctionExpression |
| [loadConversationRuns → button.onclick → historyRuns.querySelectorAll('.history-run').forEach callback](../web/history.js#L87) | `item` | ArrowFunctionExpression |
| [loadRunTrace](../web/history.js#L96) | `run` | async FunctionDeclaration |
| [loadRunTrace → reopen.onclick](../web/history.js#L112) | `(none)` | ArrowFunctionExpression |
| [loadRunTrace → appendPage](../web/history.js#L115) | `data` | ArrowFunctionExpression |
| [loadRunTrace → appendPage → BuyerUI.lazyDetails("Inspect event payload") callback](../web/history.js#L124) | `(none)` | ArrowFunctionExpression |
| [loadRunTrace → more.onclick](../web/history.js#L129) | `(none)` | async ArrowFunctionExpression |
| [showSavedSnapshot](../web/history.js#L140) | `snapshot, wrapper = null` | FunctionDeclaration |
| [showSavedSnapshot → [...chat.querySelectorAll('.message.assistant')].find callback](../web/history.js#L143) | `item` | ArrowFunctionExpression |
| [showSavedSnapshot → retry.onclick](../web/history.js#L160) | `(none)` | ArrowFunctionExpression |
| [showSavedSnapshot → refresh.onclick](../web/history.js#L163) | `(none)` | ArrowFunctionExpression |
| [showSavedSnapshot → inspect.onclick](../web/history.js#L165) | `(none)` | ArrowFunctionExpression |
| [recoverRun](../web/history.js#L168) | `runId, wrapper` | async FunctionDeclaration |
| [recoverRun → actions?.querySelectorAll('button').forEach callback](../web/history.js#L171) | `b` | ArrowFunctionExpression |
| [recoverRun → actions?.querySelectorAll('button').forEach callback](../web/history.js#L178) | `b` | ArrowFunctionExpression |
| [openSavedRun](../web/history.js#L180) | `run` | async FunctionDeclaration |
| [restoreConversation](../web/history.js#L193) | `(none)` | async FunctionDeclaration |
| [restoreConversation → runs.filter callback](../web/history.js#L200) | `run, i` | ArrowFunctionExpression |
| [restoreConversation → selected.map callback](../web/history.js#L201) | `run` | ArrowFunctionExpression |
| [initializeWorkspace](../web/history.js#L217) | `(none)` | async FunctionDeclaration |

### web/workflow-view.js

[Open source](../web/workflow-view.js). Trace panels and graph/progress rendering; matches step/generation activity to visual nodes.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [createTracePanel](../web/workflow-view.js#L2) | `wrapper, progressBubble = null, runId = ''` | FunctionDeclaration |
| [createTracePanel → [...wrapper.querySelectorAll('.trace-panel')].find callback](../web/workflow-view.js#L3) | `existing` | ArrowFunctionExpression |
| [createTracePanel → disclosure.ontoggle](../web/workflow-view.js#L36) | `(none)` | ArrowFunctionExpression |
| [createTracePanel → add](../web/workflow-view.js#L38) | `event` | FunctionExpression |
| [createTracePanel → finish](../web/workflow-view.js#L48) | `status` | FunctionExpression |
| [createTracePanel → setRunId](../web/workflow-view.js#L53) | `value` | FunctionExpression |
| [createTracePanel → flush](../web/workflow-view.js#L55) | `(none)` | FunctionDeclaration |
| [createTracePanel → flush → usage.by_model.map callback](../web/workflow-view.js#L80) | `item` | ArrowFunctionExpression |
| [createTracePanel → flush → BuyerUI.lazyDetails("Inspect request, response, and usage") callback](../web/workflow-view.js#L102) | `(none)` | ArrowFunctionExpression |
| [createTracePanel → flush → event.steps.map callback](../web/workflow-view.js#L107) | `step` | ArrowFunctionExpression |
| [createTracePanel → flush → event.steps.map callback](../web/workflow-view.js#L108) | `step` | ArrowFunctionExpression |
| [createTracePanel → flush → event.steps.map callback → step.depends_on.map callback](../web/workflow-view.js#L108) | `id` | ArrowFunctionExpression |
| [createTracePanel → flush → event.steps.map callback → step.approved_input_provenance.map callback](../web/workflow-view.js#L108) | `source` | ArrowFunctionExpression |
| [renderWorkflowGraph](../web/workflow-view.js#L115) | `data` | FunctionDeclaration |
| [renderWorkflowGraph → [ {title:'Buyer requirement', detail:'Received'}, {title:'Agent discovery and planning', detail:'Catalog reviewed; plan not finalized'}, {title:'Waiting for your clarification', detail:question, className:'waiting'}, {title:'Execution graph', detail:'Appears after clarification', className:'pending'}, ].forEach callback](../web/workflow-view.js#L129) | `stage` | ArrowFunctionExpression |
| [renderWorkflowGraph → steps.map callback](../web/workflow-view.js#L137) | `step` | ArrowFunctionExpression |
| [renderWorkflowGraph → steps.map callback](../web/workflow-view.js#L140) | `step` | ArrowFunctionExpression |
| [renderWorkflowGraph → [...new Set(steps.map(step =&gt; Number(step.execution_wave &#124;&#124; 1)))].sort callback](../web/workflow-view.js#L140) | `a, b` | ArrowFunctionExpression |
| [renderWorkflowGraph → [...new Set(steps.map(step =&gt; Number(step.execution_wave &#124;&#124; 1)))].sort((a, b) =&gt; a - b).map callback](../web/workflow-view.js#L140) | `wave` | ArrowFunctionExpression |
| [renderWorkflowGraph → [...new Set(steps.map(step =&gt; Number(step.execution_wave &#124;&#124; 1)))].sort((a, b) =&gt; a - b).map callback → steps.filter callback](../web/workflow-view.js#L142) | `step` | ArrowFunctionExpression |
| [renderWorkflowGraph → [...new Set(steps.map(step =&gt; Number(step.execution_wave &#124;&#124; 1)))].sort((a, b) =&gt; a - b).map callback → steps.filter(step =&gt; Number(step.execution_wave &#124;&#124; 1) === wave).map callback](../web/workflow-view.js#L142) | `step` | ArrowFunctionExpression |
| [renderWorkflowGraph → [...new Set(steps.map(step =&gt; Number(step.execution_wave &#124;&#124; 1)))].sort((a, b) =&gt; a - b).map callback → steps.filter callback](../web/workflow-view.js#L143) | `step` | ArrowFunctionExpression |
| [renderWorkflowGraph → [...new Set(steps.map(step =&gt; Number(step.execution_wave &#124;&#124; 1)))].sort((a, b) =&gt; a - b).map callback → steps.filter callback](../web/workflow-view.js#L144) | `step` | ArrowFunctionExpression |
| [renderWorkflowGraph → [...new Set(steps.map(step =&gt; Number(step.execution_wave &#124;&#124; 1)))].sort((a, b) =&gt; a - b).map callback → steps.filter(step =&gt; Number(step.execution_wave &#124;&#124; 1) === wave && step.for_each).map callback](../web/workflow-view.js#L144) | `step` | ArrowFunctionExpression |
| [renderWorkflowGraph → waves.map callback](../web/workflow-view.js#L147) | `wave` | ArrowFunctionExpression |
| [renderWorkflowGraph → waves.forEach callback](../web/workflow-view.js#L154) | `wave, index` | ArrowFunctionExpression |
| [renderWorkflowGraph → waves.forEach callback → wave.step_ids.forEach callback](../web/workflow-view.js#L158) | `stepId, row` | ArrowFunctionExpression |
| [renderWorkflowGraph → steps.some callback](../web/workflow-view.js#L163) | `step` | ArrowFunctionExpression |
| [renderWorkflowGraph → waves.find callback](../web/workflow-view.js#L175) | `wave` | ArrowFunctionExpression |
| [renderWorkflowGraph → (firstWave?.step_ids &#124;&#124; []).forEach callback](../web/workflow-view.js#L176) | `stepId` | ArrowFunctionExpression |
| [renderWorkflowGraph → steps.forEach callback](../web/workflow-view.js#L183) | `step` | ArrowFunctionExpression |
| [renderWorkflowGraph → steps.forEach callback → (step.depends_on &#124;&#124; []).forEach callback](../web/workflow-view.js#L183) | `dependencyId` | ArrowFunctionExpression |
| [renderWorkflowGraph → steps.flatMap callback](../web/workflow-view.js#L191) | `step` | ArrowFunctionExpression |
| [renderWorkflowGraph → steps.filter callback](../web/workflow-view.js#L192) | `step` | ArrowFunctionExpression |
| [renderWorkflowGraph → addNode](../web/workflow-view.js#L193) | `x, y, title, subtitle, footer, fill, stroke` | ArrowFunctionExpression |
| [renderWorkflowGraph → addNode → [[title, y + 21, 12, '700'], [subtitle, y + 42, 11, '600'], [footer, y + 62, 9, '400']].forEach callback](../web/workflow-view.js#L196) | `[text, textY, size, weight]` | ArrowFunctionExpression |
| [renderWorkflowGraph → waves.forEach callback](../web/workflow-view.js#L203) | `wave` | ArrowFunctionExpression |
| [renderWorkflowGraph → waves.forEach callback → wave.step_ids.forEach callback](../web/workflow-view.js#L208) | `stepId` | ArrowFunctionExpression |
| [renderWorkflowGraph → waves.forEach callback → wave.step_ids.forEach callback → (step.depends_on &#124;&#124; []).map callback](../web/workflow-view.js#L211) | `id` | ArrowFunctionExpression |
| [renderWorkflowGraph → terminalSteps.forEach callback](../web/workflow-view.js#L224) | `step` | ArrowFunctionExpression |

### web/chat-results.js

[Open source](../web/chat-results.js). Render workflow response statuses and approval/input/clarification actions.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [renderQualificationChecklist](../web/chat-results.js#L2) | `checklist` | FunctionDeclaration |
| [approvalResultPresentation](../web/chat-results.js#L38) | `agentId, result` | FunctionDeclaration |
| [approvalResultPresentation → amount](../web/chat-results.js#L42) | `value, currency` | ArrowFunctionExpression |
| [approvalResultPresentation → qualified.map callback](../web/chat-results.js#L54) | `vendor` | ArrowFunctionExpression |
| [approvalResultPresentation → Object.entries(result.exclusion_reasons &#124;&#124; {}).sort callback](../web/chat-results.js#L60) | `a, b` | ArrowFunctionExpression |
| [approvalResultPresentation → exclusionReasons.map callback](../web/chat-results.js#L61) | `[reason, count]` | ArrowFunctionExpression |
| [approvalResultPresentation → shortlisted.forEach callback](../web/chat-results.js#L67) | `vendor, index` | ArrowFunctionExpression |
| [approvalResultPresentation → shortlisted.forEach callback → pct](../web/chat-results.js#L75) | `value` | ArrowFunctionExpression |
| [approvalResultPresentation → qualified.forEach callback](../web/chat-results.js#L80) | `vendor` | ArrowFunctionExpression |
| [approvalResultPresentation → (result.excluded_quotes &#124;&#124; []).forEach callback](../web/chat-results.js#L91) | `vendor` | ArrowFunctionExpression |
| [approvalResultPresentation → Object.entries(result.exclusion_reasons).forEach callback](../web/chat-results.js#L96) | `[reason, count]` | ArrowFunctionExpression |
| [approvalResultPresentation → invitees.map callback](../web/chat-results.js#L105) | `item` | ArrowFunctionExpression |
| [approvalResultPresentation → Object.entries(document.confirmed_requirements &#124;&#124; result.confirmed_requirements &#124;&#124; {}).forEach callback](../web/chat-results.js#L107) | `[key, value]` | ArrowFunctionExpression |
| [approvalResultPresentation → (document.submission_instructions &#124;&#124; []).forEach callback](../web/chat-results.js#L112) | `item` | ArrowFunctionExpression |
| [renderResult](../web/chat-results.js#L118) | `wrapper, data` | FunctionDeclaration |
| [renderResult → (data.plan &#124;&#124; []).map callback](../web/chat-results.js#L136) | `step` | ArrowFunctionExpression |
| [renderResult → (data.plan &#124;&#124; []).map callback → availableAgents.find callback](../web/chat-results.js#L136) | `candidate` | ArrowFunctionExpression |
| [renderResult → agentNames.forEach callback](../web/chat-results.js#L138) | `name` | ArrowFunctionExpression |
| [renderResult → BuyerUI.lazyDetails("Technical details · capabilities") callback](../web/chat-results.js#L139) | `(none)` | ArrowFunctionExpression |
| [renderResult → BuyerUI.lazyDetails("Technical details · capabilities") callback → (data.plan &#124;&#124; []).map callback](../web/chat-results.js#L139) | `step` | ArrowFunctionExpression |
| [renderResult → (data.plan &#124;&#124; []).forEach callback](../web/chat-results.js#L141) | `step, index` | ArrowFunctionExpression |
| [renderResult → (data.plan &#124;&#124; []).forEach callback → availableAgents.find callback](../web/chat-results.js#L144) | `candidate` | ArrowFunctionExpression |
| [renderResult → (data.plan &#124;&#124; []).forEach callback → data.execution_waves?.find callback](../web/chat-results.js#L146) | `group` | ArrowFunctionExpression |
| [renderResult → (data.plan &#124;&#124; []).forEach callback → (step.approved_input_provenance &#124;&#124; []).map callback](../web/chat-results.js#L150) | `source` | ArrowFunctionExpression |
| [renderResult → (data.completion_criteria &#124;&#124; []).forEach callback](../web/chat-results.js#L174) | `criterion` | ArrowFunctionExpression |
| [renderResult → BuyerUI.lazyDetails("Technical details · saved result") callback](../web/chat-results.js#L179) | `(none)` | ArrowFunctionExpression |
| [renderResult → wrapper.refreshGraph](../web/chat-results.js#L190) | `(none)` | ArrowFunctionExpression |
| [renderResult → graphDetails.addEventListener("toggle") callback](../web/chat-results.js#L194) | `(none)` | ArrowFunctionExpression |
| [renderResult → workflowDetails.addEventListener("toggle") callback](../web/chat-results.js#L195) | `(none)` | ArrowFunctionExpression |
| [renderResult → Object.values(data.outputs &#124;&#124; {}).find callback](../web/chat-results.js#L217) | `entry` | ArrowFunctionExpression |
| [renderResult → Object.values(data.outputs &#124;&#124; {}).map callback](../web/chat-results.js#L263) | `output` | ArrowFunctionExpression |
| [renderResult → Object.values(data.outputs &#124;&#124; {}).map(output =&gt; output?.result) .find callback](../web/chat-results.js#L264) | `result` | ArrowFunctionExpression |
| [renderResult → input.addEventListener("input") callback](../web/chat-results.js#L306) | `(none)` | ArrowFunctionExpression |
| [renderResult → inputEditor.addEventListener("input") callback](../web/chat-results.js#L317) | `(none)` | ArrowFunctionExpression |
| [renderResult → inputEditor.addEventListener("change") callback](../web/chat-results.js#L318) | `(none)` | ArrowFunctionExpression |
| [renderResult → retry.onclick](../web/chat-results.js#L329) | `(none)` | ArrowFunctionExpression |
| [renderResult → revise.onclick](../web/chat-results.js#L335) | `(none)` | ArrowFunctionExpression |
| [renderResult → retry.onclick](../web/chat-results.js#L345) | `(none)` | ArrowFunctionExpression |
| [renderResult → continueButton.onclick](../web/chat-results.js#L353) | `(none)` | ArrowFunctionExpression |
| [renderResult → stop.onclick](../web/chat-results.js#L362) | `(none)` | ArrowFunctionExpression |
| [renderResult → continueButton.onclick](../web/chat-results.js#L366) | `(none)` | ArrowFunctionExpression |
| [renderResult → stop.onclick](../web/chat-results.js#L367) | `(none)` | ArrowFunctionExpression |
| [renderResult → submit.onclick](../web/chat-results.js#L372) | `(none)` | ArrowFunctionExpression |
| [renderResult → submit.onclick → validate](../web/chat-results.js#L375) | `candidate, schema, path` | ArrowFunctionExpression |
| [renderResult → submit.onclick → validate → schema.enum.some callback](../web/chat-results.js#L376) | `option` | ArrowFunctionExpression |
| [renderResult → submit.onclick → validate → required.filter callback](../web/chat-results.js#L386) | `key` | ArrowFunctionExpression |
| [renderResult → submit.onclick → validate → Object.keys(candidate).filter callback](../web/chat-results.js#L390) | `key` | ArrowFunctionExpression |
| [renderResult → submit.onclick → validate → Object.entries(candidate).forEach callback](../web/chat-results.js#L393) | `[key, child]` | ArrowFunctionExpression |
| [renderResult → submit.onclick → validate → schema['x-property-sum'].properties.reduce callback](../web/chat-results.js#L395) | `total, key` | ArrowFunctionExpression |
| [renderResult → submit.onclick → validate → candidate.forEach callback](../web/chat-results.js#L402) | `child, index` | ArrowFunctionExpression |
| [renderResult → submit.onclick → validate → valid](../web/chat-results.js#L405) | `candidateType` | ArrowFunctionExpression |
| [renderResult → submit.onclick → [...inputEditor.querySelectorAll('input[data-path]')].find callback](../web/chat-results.js#L428) | `input` | ArrowFunctionExpression |
| [renderResult → cancel.onclick](../web/chat-results.js#L436) | `(none)` | ArrowFunctionExpression |
| [renderResult → (data.plan &#124;&#124; []).some callback](../web/chat-results.js#L439) | `step` | ArrowFunctionExpression |
| [renderResult → (data.plan &#124;&#124; []).some callback](../web/chat-results.js#L440) | `step` | ArrowFunctionExpression |
| [renderResult → approve.onclick](../web/chat-results.js#L443) | `(none)` | ArrowFunctionExpression |
| [renderResult → decline.onclick](../web/chat-results.js#L445) | `(none)` | ArrowFunctionExpression |
| [renderResult → [...wrapper.querySelectorAll('.result-card')].find callback](../web/chat-results.js#L451) | `existing` | ArrowFunctionExpression |

### web/chat-api.js

[Open source](../web/chat-api.js). JSON/SSE transport, resume decisions with interrupt identity and connection-recovery actions.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [requiresSavedDetailsRetry](../web/chat-api.js#L2) | `data` | FunctionDeclaration |
| [workflowPendingMessage](../web/chat-api.js#L6) | `data` | FunctionDeclaration |
| [resumeDynamicWorkflow](../web/chat-api.js#L19) | `runId, decision` | async FunctionDeclaration |
| [resumeDynamicWorkflow → [...chat.querySelectorAll('.result-card')].find callback](../web/chat-api.js#L21) | `card` | ArrowFunctionExpression |
| [resumeDynamicWorkflow → [...chat.querySelectorAll('.message.assistant')].find callback](../web/chat-api.js#L22) | `item` | ArrowFunctionExpression |
| [resumeDynamicWorkflow → existingCard.querySelectorAll('button').forEach callback](../web/chat-api.js#L31) | `button` | ArrowFunctionExpression |
| [resumeDynamicWorkflow → existingCard.querySelectorAll('button').forEach callback](../web/chat-api.js#L64) | `button` | ArrowFunctionExpression |
| [sendJson](../web/chat-api.js#L71) | `path, payload` | async FunctionDeclaration |
| [sendStream](../web/chat-api.js#L77) | `path, payload, onTrace` | async FunctionDeclaration |
| [sendStream → response.json().catch callback](../web/chat-api.js#L80) | `(none)` | ArrowFunctionExpression |
| [sendStream → consumeFrame](../web/chat-api.js#L88) | `frame` | FunctionDeclaration |
| [showRequestRecovery](../web/chat-api.js#L115) | `wrapper, runId` | FunctionDeclaration |
| [showRequestRecovery → recover.onclick](../web/chat-api.js#L120) | `(none)` | ArrowFunctionExpression |

### web/workspace-settings.js

[Open source](../web/workspace-settings.js). Catalog/profile detail and provider/model/credential settings UI.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [renderAgents](../web/workspace-settings.js#L2) | `agents, source` | FunctionDeclaration |
| [renderAgents → agents.some callback](../web/workspace-settings.js#L8) | `agent` | ArrowFunctionExpression |
| [renderAgents → agents.forEach callback](../web/workspace-settings.js#L17) | `agent` | ArrowFunctionExpression |
| [renderAgents → agents.forEach callback → String(agent.name &#124;&#124; 'A').split(/\s+/).filter(Boolean).slice(0, 2).map callback](../web/workspace-settings.js#L22) | `part` | ArrowFunctionExpression |
| [renderAgents → agents.forEach callback → entry.addEventListener("click") callback](../web/workspace-settings.js#L30) | `(none)` | ArrowFunctionExpression |
| [selectAgent](../web/workspace-settings.js#L39) | `agentId` | async FunctionDeclaration |
| [selectAgent → [...agentList.querySelectorAll('.agent-card')].forEach callback](../web/workspace-settings.js#L46) | `entry` | ArrowFunctionExpression |
| [selectAgent → availableAgents.find callback](../web/workspace-settings.js#L52) | `agent` | ArrowFunctionExpression |
| [capabilityStatusLabel](../web/workspace-settings.js#L69) | `agent` | FunctionDeclaration |
| [capabilityStatusClass](../web/workspace-settings.js#L75) | `agent` | FunctionDeclaration |
| [renderAgentDetail](../web/workspace-settings.js#L80) | `agent` | FunctionDeclaration |
| [renderAgentDetail → tools.forEach callback](../web/workspace-settings.js#L109) | `tool` | ArrowFunctionExpression |
| [renderAgentDetail → guardrails.forEach callback](../web/workspace-settings.js#L118) | `value` | ArrowFunctionExpression |
| [renderAgentDetail → document.getElementById('save-agent-profile').addEventListener("click") callback](../web/workspace-settings.js#L130) | `(none)` | ArrowFunctionExpression |
| [renderAgentDetail → document.getElementById('reset-agent-profile').addEventListener("click") callback](../web/workspace-settings.js#L131) | `(none)` | ArrowFunctionExpression |
| [saveAgentProfile](../web/workspace-settings.js#L133) | `reset` | async FunctionDeclaration |
| [saveAgentProfile → availableAgents.map callback](../web/workspace-settings.js#L149) | `agent` | ArrowFunctionExpression |
| [renderProviders](../web/workspace-settings.js#L167) | `providers, config` | FunctionDeclaration |
| [renderProviders → providers.forEach callback](../web/workspace-settings.js#L170) | `provider` | ArrowFunctionExpression |
| [providerSelect.addEventListener("change") callback](../web/workspace-settings.js#L185) | `(none)` | ArrowFunctionExpression |
| [providerSelect.addEventListener("change") callback → providerCatalog.find callback](../web/workspace-settings.js#L186) | `item` | ArrowFunctionExpression |
| [readOptionalRate](../web/workspace-settings.js#L189) | `id` | FunctionDeclaration |
| [document.getElementById('save-model').addEventListener("click") callback](../web/workspace-settings.js#L196) | `(none)` | async ArrowFunctionExpression |
| [credentialSourceLabel](../web/workspace-settings.js#L236) | `source` | FunctionDeclaration |
| [updateKeyControls](../web/workspace-settings.js#L239) | `(none)` | FunctionDeclaration |
| [renderOpenaiCredential](../web/workspace-settings.js#L244) | `status, supported = true` | FunctionDeclaration |
| [openaiKeyInput.addEventListener("input") callback](../web/workspace-settings.js#L253) | `(none)` | ArrowFunctionExpression |
| [saveOpenaiCredential](../web/workspace-settings.js#L254) | `remove = false` | async FunctionDeclaration |
| [saveOpenaiKey.addEventListener("click") callback](../web/workspace-settings.js#L274) | `(none)` | ArrowFunctionExpression |
| [removeOpenaiKey.addEventListener("click") callback](../web/workspace-settings.js#L275) | `(none)` | ArrowFunctionExpression |
| [renderResearchStatus](../web/workspace-settings.js#L276) | `research` | FunctionDeclaration |
| [document.getElementById('refresh-research').addEventListener("click") callback](../web/workspace-settings.js#L283) | `(none)` | async ArrowFunctionExpression |
| [loadAgents](../web/workspace-settings.js#L290) | `(none)` | async FunctionDeclaration |
| [loadModelSettings](../web/workspace-settings.js#L298) | `(none)` | async FunctionDeclaration |

### web/app.js

[Open source](../web/app.js). Startup wiring, navigation, example requests and the main chat submit callback.

| Function / callback source | Parameters | Syntax |
|---|---|---|
| [renderWelcome](../web/app.js#L7) | `(none)` | FunctionDeclaration |
| [renderWelcome → button.addEventListener("click") callback](../web/app.js#L16) | `(none)` | ArrowFunctionExpression |
| [setSidebarCollapsed](../web/app.js#L27) | `collapsed` | FunctionDeclaration |
| [sidebarToggle.addEventListener("click") callback](../web/app.js#L38) | `(none)` | ArrowFunctionExpression |
| [document.getElementById('sidebar-backdrop').addEventListener("click") callback](../web/app.js#L39) | `(none)` | ArrowFunctionExpression |
| [document.getElementById('workspace-sidebar').addEventListener("keydown") callback](../web/app.js#L40) | `event` | ArrowFunctionExpression |
| [document.getElementById('agent-hub-back').addEventListener("click") callback](../web/app.js#L41) | `(none)` | ArrowFunctionExpression |
| [sideNavButtons.forEach callback](../web/app.js#L46) | `button` | ArrowFunctionExpression |
| [sideNavButtons.forEach callback → button.addEventListener("click") callback](../web/app.js#L46) | `(none)` | ArrowFunctionExpression |
| [document.getElementById('history-refresh').addEventListener("click") callback](../web/app.js#L47) | `(none)` | ArrowFunctionExpression |
| [historyConversation.addEventListener("change") callback](../web/app.js#L48) | `(none)` | ArrowFunctionExpression |
| [traceCopyId.addEventListener("input") callback](../web/app.js#L49) | `(none)` | ArrowFunctionExpression |
| [document.getElementById('new-conversation').addEventListener("click") callback](../web/app.js#L51) | `(none)` | ArrowFunctionExpression |
| [messageInput.addEventListener("keydown") callback](../web/app.js#L65) | `event` | ArrowFunctionExpression |
| [form.addEventListener("submit") callback](../web/app.js#L66) | `event` | async ArrowFunctionExpression |
| [form.addEventListener("submit") callback → settings.onclick](../web/app.js#L90) | `(none)` | ArrowFunctionExpression |

## Non-function source and surrounding project material

| Location | Read it for |
|---|---|
| [pyproject.toml](../pyproject.toml) | Python version, build metadata, framework/model dependencies and package discovery. |
| [Makefile](../Makefile) | Run/build/test/check/export commands and environment defaults. |
| [web/shell.html](../web/shell.html), [web/app.css](../web/app.css) | UI elements, asset ordering, layout and styles. |
| [web/index.html](../web/index.html) | Generated served UI; trace source functions in the maintained files above. |
| [data/README.md](../data/README.md) | Runtime fixtures versus evaluation-only assets. |
| [tests/fixtures/README.md](../tests/fixtures/README.md) | Sanitized historical trace fixture provenance and limits. |
| [E2E_ACCEPTANCE_SPEC.md](E2E_ACCEPTANCE_SPEC.md) | Test-case inventory and automated/manual/live acceptance boundaries. |
| [AGENTS.md](../AGENTS.md), [CONTRIBUTING.md](../CONTRIBUTING.md) | Repository change/review obligations, not runtime behavior. |
| [REPOSITORY_MAP.md](REPOSITORY_MAP.md) | Maintained files, generated/local material and compatibility decisions. |

Test case methods are intentionally not mixed into the production function index. Read the acceptance map and the walkthrough’s test-reading table, then the relevant `test_*.py` case. The shared harness functions are indexed above because they are useful for following controlled example runs. Third-party `.venv` code, caches, runtime databases and exported `artifacts/` copies are outside this maintained-source index.

## Keeping this reference accurate

This is a source snapshot dated 2026-12-01. Python entries were enumerated with the standard-library AST, including nested named declarations and lambda locations; JavaScript entries were enumerated with Acorn, including callbacks. No application modules were imported to generate the index, and no buyer database or provider was accessed. Curated module/entry-point notes explain responsibility; declaration docstrings, field names and direct calls provide additional navigation.

After moving/renaming code, refresh affected paths, definition lines, signatures, fields and responsibility notes. Verify all referenced source lines and review the main story for semantic changes. A complete symbol inventory is a navigation aid, not proof that every function or user journey has been executed.
