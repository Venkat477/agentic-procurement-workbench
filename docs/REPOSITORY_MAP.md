# Repository map and cleanup decisions

The public project name is **Agentic Procurement Workbench** (`agentic-procurement-workbench`). The import namespace stays `procurement_poc` for compatibility. Modules are separated by responsibility; cohesive validators and tests are not split merely to meet an arbitrary line count.

## Runtime source

| Location | Ownership |
|---|---|
| `__main__.py`, `webapp.py`, `supervisor.py` | CLI/server entry points and thin application boundary |
| `server/runtime.py`, `server/http.py` | Async-loop lifetime versus JSON/SSE/routes/assets |
| `models.py`, `registry.py`, `catalog/`, `generic_catalog.py` | Capability metadata, local/remote Hub and fixed tool/capability registrations |
| `dynamic_graph.py` | Topology, initial state and route selection |
| `workflow/planning*.py`, `prompts.py` | Planning context, model calls, validation/review and commitment phases |
| `workflow/validation.py`, `bindings.py`, `contracts.py` | Plan/input/result schema subset, references and typed state contracts |
| `workflow/dispatch.py`, `worker.py`, `state.py` | Ready tasks, bounded execution, joins, generations and failure state |
| `workflow/approvals.py`, `gate_context.py`, `clarification.py`, `revision.py` | Human gates, retained context, clarification and saved-form revision |
| `workflow/outcomes.py`, `completion.py`, `evidence.py`, `presentation.py` | Evidence shaping, outcome decisions, deterministic endpoint barriers and buyer response |
| `workflow/streaming.py`, `observability.py` | Checkpoint-backed streams and model/tool/event observability |
| `agents/requirements.py`, `suppliers.py`, `evaluation.py`, `award.py`, `spend.py` | Local sample capability implementations |
| `agents/prototypes.py` | Three planner-disabled demonstrations, explicitly not connected integrations |
| `procurement_research/base.py` | Shared query planning, bounded repair and evidence shaping |
| `procurement_research/requirements.py`, `suppliers.py`, `rfp.py` | Generic intake, invitation discovery and final RFP stages |
| `research_contracts.py`, `intake_profiles.py`, `evidence_contract.py` | Typed research/form contracts, clinical profile and source-bound wire schema |
| `research_evidence.py`, `requirement_policy.py`, `rfp_evidence.py` | Source merging/grounding, condition purpose, correction audit and readiness |
| `rfp_document.py`, `rfp_constraints.py`, `demo_recipients.py`, `supplier_fit.py` | Issued sections, numeric guard, fictional delivery addresses and candidate role evidence |
| `procurement_contracts.py`, `procurement_distribution.py` | Sourcing endpoint contracts and receipt/recipient checks |
| `procurement_requirements.py`, `procurement_gpu.py`, `procurement_qualification.py`, `procurement_reporting.py` | Sample requirements, technical matching, GPU intent and shortlist explanations |
| `tools/requirements.py`, `suppliers.py`, `evaluation.py`, `spend.py` | Deterministic/local data adapters |
| `tools/facades.py`, `runtime.py`, `tracing.py` | Restricted agent interfaces, sample-data loading and tool trace wrappers |
| `quote_repository.py` | Supported corpus formats, normalization/evidence and persisted normalized records |
| `credentials.py`, `model_config.py`, `model_runtime.py`, `web_search.py`, `public_sources.py` | Separate local credential resolution/storage, model settings/calls, public search and bounded page reads |
| `checkpoint.py`, `sqlite_utils.py`, `runtime_identity.py` | SQLite lifecycle, process build identity and local resume ownership |
| `trace_store.py`, `trace_memory.py`, `agent_profiles.py` | Event/history persistence, bounded conversation projection and local role overrides |

All paths in this table are relative to `src/procurement_poc/`. `agents/__init__.py` and `procurement_research/__init__.py` preserve the prior public class imports. `webapp.py` preserves the server command and test/client imports while delegating transport/runtime ownership.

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
- README is the entry point. Setup, usage, requirements, capabilities, architecture, implementation detail, security and acceptance have dedicated owners. `PROJECT_REVIEW.md` is current evidence; `history/TRACE_INVESTIGATIONS.md` preserves historical investigations without claiming they are current passes.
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
| Historical trace fixtures/reports | Retained for defect provenance; old counts/paths are historical, not current proof |

No buyer checkpoints, saved approvals, model configuration or real supplier messages were edited for cleanup. Unknown files are not assumed useless merely because static import analysis cannot find a reference. The clean export uses explicit maintained directories rather than copying the entire working folder.
