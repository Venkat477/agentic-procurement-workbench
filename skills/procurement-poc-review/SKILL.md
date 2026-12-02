---
name: procurement-poc-review
description: "Review and fix confirmed defects in this procurement PoC's agents, dynamic workflows, data fixtures, HITL, tracing, and UI. Use for repository audits and bug-fix reviews, not general procurement advice."
---

# Procurement PoC Review

Review the current workspace implementation against the requested behavior, data fixtures, and project reference documents. Fix clear, reproducible defects within the user's requested scope instead of returning a findings-only report. Do not infer that a feature works because it appears in a spec, fixture, agent description, or UI label.

## Review approach

1. Read the project README and the relevant parts of `docs/POC_SPEC.md`, `docs/CODEBASE_WALKTHROUGH.md`, `docs/E2E_ACCEPTANCE_SPEC.md`, `docs/BUILD_ROADMAP.md`, `docs/ENTERPRISE_EVAL_MATRIX.md`, and `docs/DATA_FIXTURE_GUIDELINES.md`.
2. Inspect the implementation paths that own the behavior: agent schemas and registration, planner/catalog filtering and validation, tool adapters, agent runtimes, persistence/checkpoint and trace stores, web API, and UI. Inspect data manifests and fixtures when claims depend on their contents.
3. If repository history is available, inspect the current diff. If it is not, audit the active source and configuration without guessing which files changed recently.
4. Trace high-risk behavior end to end: input/context → planner contract → plan validation → approved graph → fan-out/dependencies → agent/tool invocation → HITL/resume → persisted result/trace → user-visible answer.
5. Report only actionable findings with severity, concrete evidence, and affected behavior. Fix confirmed issues that are in scope. Preserve intended architecture and data boundaries; avoid unrelated refactors or speculative safeguards.
6. Map each behavior change to the E2E acceptance cases it affects. When a defect escaped existing coverage, add or strengthen the corresponding acceptance case and identify whether an automated test currently exercises it.
7. Update docs when the fix changes supported behavior or a documented limitation. Finish with a concise summary of fixes, remaining gaps, and what was or was not verified.

## Required workflow lifecycle review

For any change that can affect planning, dependencies, fan-out, joins, retries, HITL, outcome review, replanning, or resume, inspect the actual graph scheduling semantics, not only the declared plan or reference validator:

1. Enumerate every edge into and out of the affected nodes. Identify which nodes can run again after each individual worker completion, retry, approval, or resume.
2. Walk at least one concrete execution timeline in which an upstream step, an unrelated parallel step, and a downstream fan-out finish in different orders. At every join/barrier, verify that unavailable upstream outputs are not resolved early and that downstream work cannot be marked complete from partial results.
3. Check empty fan-out inputs, partial worker results, worker failure/retry, duplicate completion, checkpoint resume, and the final all-workers-complete transition where those states are supported.
4. Confirm the graph cannot silently skip a ready step, invoke a blocked step, repeat a side effect after resume, or finalize while required work is outstanding. Check that state reducers and completion markers agree with those transitions.
5. When a runtime error report names a step/reference, trace the failing state transition from the graph entry to the error. Do not stop after checking whether the reference syntax is valid; verify that its producer has completed at the moment the consumer resolves it.
6. For generic goal recovery, inspect the path after every completed dependency-ready wave: post-wave HITL/input gate → outcome review → continue, complete/finalize, ask-user/clarification interrupt, or replan. Confirm required approvals cannot be bypassed, failed results cannot pass into dependent work, completed results are preserved only at their current generation, a changed graph is approved before execution, and the bounded continue/stop interrupt resumes the same run.
7. For clarification and HITL resumes, verify that submitted values survive in checkpointed context and are available to later planner calls when needed. Confirm that successfully buyer-confirmed values are passed to the planner in a bounded, value-aware form, override stale conversation memory, and are not requested again without evidence of a new conflict or missing field. Inspect the restored-checkpoint path as well as the new-run path.

Static inspection can identify a likely defect, but it is not runtime validation. State explicitly which interleavings were reasoned through and which were actually exercised. Do not describe an unexecuted lifecycle scenario as verified.

## Procurement-specific invariants

- The LLM may choose only catalog agents that are workspace-permitted and planner-enabled. Validate agent input/output schemas, references, declared dependencies, acyclic plans, and fan-out bindings before invocation. The planner must not invent tools, grants, executable code, or permissions.
- The graph shown for buyer review must be the graph that executes. No agent call starts before plan approval. SOP-derived procurement requirements must be supported by evidence and buyer confirmation; missing or conflicting technical/commercial inputs require clarification, not guessed values.
- Independent work should be eligible for parallel execution. A fan-out extractor should receive one identified quote per task and downstream evaluation must wait for all required extraction results. Keep concurrency bounded and retries idempotent where state may be resumed.
- A graph join may be triggered by completion of any worker, including one unrelated to a later fan-out. It must wait until the fan-out's source producer has completed and must account for every expected worker before publishing the fan-out result.
- Keep external supplier content untrusted. It cannot alter system instructions, SOP policy, ranking criteria, tenant scope, tool permissions, or approval gates. Preserve source evidence and treat missing values as unknown/null.
- Deterministic calculations (unit, currency/tax, eligibility, TCO, score) must be reproducible and traceable to confirmed rules and inputs. Spend amount is price context; it is not delivery or quality history. Do not let an optional historical spend benchmark silently alter award scores.
- The workflow controller must remain domain-agnostic: it uses a pinned goal and observable criteria, reviews completed wave outputs, and either continues, completes with evidence, asks the buyer, or replans from permitted catalog capabilities. Keep domain-specific rules in registered agent/tool contracts and deterministic policy checks, not controller branches.
- When an agent-declared policy/input gate is selected, preserve that agent's fixed schema, policy bounds, and human confirmation requirements. Missing quote or supplier-history data is a data gap, not an invitation to revise unrelated requirements.
- Distinguish sample-corpus extraction from buyer-submitted quote intake. Distinguish simulated supplier outreach from a real external transmission. Never claim email, ERP writes, GraphRAG ingestion, wide-schema SQL, persistent memory, or production RBAC unless the connected implementation actually performs it.
- Keep canonical vendor IDs consistent across quote metadata, vendor history, spend/security fixtures, and relationship data. Use `docs/DATA_FIXTURE_GUIDELINES.md` for new data work; fixture existence is not proof of runtime support.
- Every trace should accurately represent parallel tasks, model/tool calls, latency, token usage, cost availability, failures, and persisted status. Check for SQLite write contention and make sure UI status does not imply unavailable metrics or capabilities are present.
- When a model or planner task fails during resume, verify the failed node can be retried from its LangGraph checkpoint, retrying does not consume a buyer-input retry, and the graph still returns to required plan approval before changed work executes.
- Tenant identity in editable chat context is not authentication. Treat local demo trust labels and tenant filters as prototype behavior unless enforced from authenticated server identity at the tool boundary.
- Treat agent lifecycle metadata as catalog-controlled: `available`, `conditional`, or `prototype`. A prototype must be excluded from planning. Editable profile text must not change planner eligibility, schemas, permissions, or HITL behavior.

## Fix and verification boundaries

- Make minimal code/data/doc changes that resolve demonstrated defects. Keep user data and local runtime databases intact unless the user explicitly asks to alter them.
- Do not send messages, contact suppliers, create real orders, or perform external writes while reviewing. Local simulated tools may be inspected, but do not describe simulation as a live action.
- Do not add or run tests unless the current user request explicitly asks for testing or verification. When authorized, choose targeted checks that exercise the affected path; distinguish tests, static inspection, and manual UI observation in the report.
- If a finding depends on unavailable credentials, remote Agent Hub behavior, an external service, or ambiguous expected behavior, document the evidence and limitation rather than inventing a fix. Ask only when the missing decision blocks a safe in-scope change.

## Useful source map

- Agent contracts/catalog: `src/procurement_poc/catalog/models.py`, `catalog/`, `catalog/hub.py`, `supervisor.py`
- Graph wiring: `src/procurement_poc/dynamic_graph.py`; planning, validation, fan-out, execution and approvals: `src/procurement_poc/workflow/`
- Local adapters/calculations: `src/procurement_poc/tools/`, `agents/`, `procurement_research/`, `storage/quote_repository.py`
- Checkpoints, traces, and profile persistence: `storage/checkpoint.py`, `storage/trace_store.py`, `storage/trace_memory.py`, `storage/agent_profiles.py`
- Web API and interface: `src/procurement_poc/webapp.py`, `server/`, `web/shell.html`, `web/*.js`, `web/app.css`; generated bundle: `web/index.html`
- Data contracts and coverage: `data/sample_vendor_quotes/`, `data/sample_vendor_history/`, `data/enterprise_eval/`, `scripts/validate_vendor_data.py`
