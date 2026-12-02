# Repository map and cleanup decisions

The public project name is **Agentic Procurement Workbench** (`agentic-procurement-workbench`). The import namespace stays `procurement_poc` for compatibility. Modules are separated by responsibility; cohesive validators and tests are not split merely to meet an arbitrary line count.

For a first reading, follow [a request's journey through the code](CODEBASE_WALKTHROUGH.md), from browser startup through planning, agents, human review, memory and saved results. Its [code reference](CODE_REFERENCE.md) links every maintained runtime Python declaration and frontend function/callback, plus repository scripts and shared test harnesses. This map is the shorter ownership overview.

## Runtime source

| Location | Ownership |
|---|---|
| `__main__.py`, `webapp.py`, `supervisor.py` | Stable CLI/server entry points and application boundary |
| `dynamic_graph.py`, `runtime_identity.py` | Graph construction/routing, explicit planning wiring, build identity and local resume ownership |
| `_compat.py` | Finite lazy aliases for legacy module paths; canonical imports share the same module objects |
| `server/` | HTTP/SSE/routes/assets and the process-long async loop |
| `catalog/` | Capability models, scope filtering, local/remote Hub, schemas, registrations and fixed tool grants |
| `workflow/planning/` | Independent context, model, review and commit phases; `pipeline.py` coordinates them and `ports.py` declares their injected dependencies |
| `workflow/execution/` | Dependency-ready dispatch, bounded workers, joins, generations and failure state |
| `workflow/human/` | Plan/result approval, input confirmation, clarification and saved-input revision |
| `workflow/contracts.py`, `workflow/validation.py`, `workflow/bindings.py` | Persisted state, schema subset, references and approval-provenance validation |
| `workflow/outcomes.py`, `workflow/completion.py` | Goal review, recovery decisions and deterministic completion barriers |
| `workflow/evidence.py`, `workflow/presentation.py`, `workflow/prompts.py` | Evidence projections, buyer responses and planner instructions |
| `workflow/streaming.py`, `workflow/observability.py` | Checkpoint-backed invoke/resume/streams and model/event accounting |
| `agents/` | Local sample capability implementations and three explicitly disabled prototypes |
| `procurement_research/` | Shared research execution plus intake, supplier and final-RFP capabilities |
| `domain/` | Procurement/research contracts, requirement policy, qualification, RFP evidence/document/constraints, recipient and receipt rules |
| `integrations/` | Configured model invocation, public search and bounded source reads |
| `storage/` | Checkpoint paths, SQLite helpers, quotes, traces/conversation projection, model/profile settings and credentials |
| `tools/` | Deterministic data operations, restricted agent facades, fixture loading and tool tracing |

All locations above are relative to `src/procurement_poc/`. The package root has seven Python files; domain, integration and storage implementations no longer share that flat directory. This reorganization reduces navigation overhead, not total business logic.

### Planning composition and compatibility

The graph constructs `PlanningPipeline` from four phase objects with explicit `ContextPorts`, `ModelPorts`, `ReviewPorts` and `CommitPorts`. Their callbacks are wired on each planning invocation so subclass overrides and current services remain effective. Phases do not inherit the graph. The remaining execution/review/human components still use the existing mixin composition; converting every runtime component is not claimed here.

Planning phases return ordinary dictionary state updates containing data values. Collaborator objects, callback ports and intermediate planning records remain invocation-local; they are not persisted as runtime objects. State itself also contains lists and scalar fields. Node names, state fields/reducers, public runner imports, catalog definitions, HTTP routes and CLI commands remain stable.

Old imports such as `procurement_poc.registry`, `procurement_poc.model_runtime` and `procurement_poc.workflow.worker` are maintained by the explicit table in `_compat.py`. Each alias resolves lazily to the canonical module, preserving class identity, shared context variables and patching through old paths. Internal source imports use the canonical locations. The compatibility layer does not redirect unknown names or eagerly import model libraries. Filesystem tools should use the new paths in this map; aliases are Python imports, not duplicate source files. The former `WorkflowPlanning` import remains an alias for `PlanningPipeline`; its internal mixin/subclass-construction API is not retained.

`agents/__init__.py` and `procurement_research/__init__.py` retain their public class exports. `webapp.py` retains server command and test/client imports while delegating transport/runtime ownership. Source-checkout asset lookup in the moved quote repository still resolves the repository's `data/` directory independently of the current working directory.

## Frontend

| File | Responsibility |
|---|---|
| `shell.html`, `app.css` | Page structure, declared script order and styling |
| `workspace.js`, `app.js` | Shared state and startup/event wiring |
| `requirements-form.js`, `structured-input.js` | Requirement selectors and generic schema-driven input controls |
| `buyer-experience.js` | Buyer-oriented labels, summaries and readable values |
| `research-review.js`, `supplier-selection.js` | Sources/RFP corrections and invitation selection |
| `workflow-view.js`, `chat-results.js` | Graph/progress and result/approval presentation |
| `chat-api.js`, `history.js`, `workspace-settings.js` | Requests/SSE/resume, saved history and configuration |
| `index.html` | Generated self-contained served bundle; intentionally retained |

Frontend paths are relative to `web/`. The server and DOM harness derive asset order from the template, so the extracted modules use the same order in source and bundle.

## Tests, data and documentation

- `tests/support/workflow.py` owns shared scripted planner/Hub doubles and an isolated persistent graph harness. `tests/support/research.py` owns controlled research sources, category examples and model/search doubles. Test cases no longer import these helpers from unrelated test-case modules.
- `tests/test_*.py` exercise lifecycle, scope, evidence, policy, UI/API boundaries, traces and sharing tools. `tests/ui/buyer_experience.mjs` exercises DOM interactions with mocked HTTP; it is not a real-browser test.
- `tests/fixtures/` retains sanitized trace cases used by regressions. See its [provenance note](../tests/fixtures/README.md).
- `data/` contains runtime synthetic procurement fixtures plus explicit enterprise evaluation assets. See [data inventory](../data/README.md) and the [coverage matrix](ENTERPRISE_EVAL_MATRIX.md).
- `scripts/` contains web bundling, data validation, repository link/known-secret checks and clean export. `repository_files.py` is the shared export inventory policy.
- `skills/` and `AGENTS.md` are repository contribution/review instructions, not runtime product capabilities.
- README and [the documentation index](README.md) define reading paths and document ownership. The walkthrough owns the execution story; the function reference owns source navigation. `PROJECT_REVIEW.md` summarizes the latest recorded evidence and open limitations; concise dated summaries remain there, while regression scenarios and fixtures stay in the acceptance specification and tests. Superseded narrative reports are not maintained separately.
- `DECISION_MODELS_PLAN.md` owns the immediate P0 TypeSafe / Jev or OpenAI Decisions integration plan, task inventory, rollout and performance/quality gates. It is a design/roadmap document; no decision adapter or benchmark corpus is implemented yet.

## Removed, replaced, or deliberately retained

| Item | Decision / rationale |
|---|---|
| Former `agents.py` and `procurement_research.py` aggregate files | Replaced with responsibility-based packages and compatible public exports; obsolete aggregate files removed |
| HTTP loop/transport and trace conversation logic | Extracted into dedicated modules; public entry points retained |
| Research rendering and generic form builder inside `buyer-experience.js` | Extracted into maintained UI modules; generated bundle rebuilt |
| Duplicate shared test-double definitions | Moved to `tests/support/`; importers updated |
| `.DS_Store`, source/test bytecode caches | Removed as reproducible machine-generated files; excluded from sharing |
| `.venv/`, `.data/` | Kept locally to preserve environment and buyer state; excluded from export/Git |
| Generated `web/index.html` | Retained because the HTTP server serves it; parity is checked |
| Disabled prototypes and enterprise fixture-only cases | Retained because catalog/tests/coverage documents reference them; explicitly labelled as prototypes or gaps |
| Historical trace fixtures | Sanitized regression inputs retained in `tests/fixtures/`; acceptance cases explain their purpose. Superseded narrative reports were removed after consolidating useful verification summaries in `PROJECT_REVIEW.md` |

No buyer checkpoints, saved approvals, model configuration or real supplier messages were edited for cleanup. Unknown files are not assumed useless merely because static import analysis cannot find a reference. The clean export uses explicit maintained directories rather than copying the entire working folder.
