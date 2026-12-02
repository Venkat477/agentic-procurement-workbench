# End-to-End Regression Acceptance Specification

## Purpose and status

This document defines the end-to-end behaviors that must remain true as the procurement PoC changes. It complements the product requirements in [POC_SPEC.md](POC_SPEC.md) and the dataset coverage in [ENTERPRISE_EVAL_MATRIX.md](ENTERPRISE_EVAL_MATRIX.md).

**Status:** The deterministic `unittest` harness in `tests/test_workflow_regressions.py`, `tests/test_review_regressions.py`, `tests/test_trace_regressions.py`, `tests/test_shortlist_reporting.py`, `tests/test_sourcing_completion.py`, `tests/test_procurement_qualification.py`, `tests/test_ui_history.py`, `tests/test_generic_procurement.py`, `tests/test_web_search.py`, `tests/test_gpu_requirements.py`, `tests/test_research_recovery.py`, `tests/test_public_sources.py`, `tests/test_capability_scope.py`, `tests/test_intake_profiles.py`, `tests/test_research_evidence.py`, `tests/test_outcome_gates.py`, `tests/test_rfp_quality.py`, `tests/test_rfp_reconciliation.py`, `tests/test_rfp_research_recovery.py`, `tests/test_requirement_purpose.py`, `tests/test_trace_research_feedback.py`, `tests/test_evidence_contract.py`, `tests/test_repository_tools.py`, `tests/test_credentials.py`, and `tests/test_module_boundaries.py` contains 185 tests. It exercises planner contracts, memory boundaries, HITL, restart through fresh graph instances, selective replan, ordered/failed/empty fan-out, competing resumes, trace metrics, build identity, SQLite persistence, and complete local procurement happy/no-match paths. Model decisions are deterministic doubles; the procurement paths use the real local agents, tools, and fixtures. This is partial acceptance coverage, not proof of browser, live-model, external Hub, process-crash, or deployment behavior. See [the current project review](PROJECT_REVIEW.md) for evidence and remaining gaps. The GitHub Actions workflow in `.github/workflows/check.yml` defines deterministic and DOM checks; its remote execution and branch protection must be verified after publication. `AGENTS.md` also requires local checks for assistant-authored changes.

The generated workflow may vary with the request, agent catalog, and configured model. Tests must assert contract, safety, and outcome invariants rather than require one fixed graph for every request.

## Test environment requirements

- Use a temporary checkpoint database, trace database, conversation ID, and run ID for each case. Never point regression tests at a buyer's `.data` databases.
- Credential tests use synthetic keys, a temporary credential file and isolated environment/`.env` inputs. Never replace a buyer's saved key or call a real provider from the deterministic suite.
- Use a deterministic structured-output model double and a local/stub Agent Hub for repeatable planner, repair, and failure cases. Keep a separate opt-in live-model smoke evaluation; model wording and graph ordering are not stable test fixtures.
- Use the synthetic quote and vendor-history corpus for procurement journeys. Do not send email, contact suppliers, write ERP records, or call external services during the suite.
- Control worker completion order with barriers so concurrency and join behavior can be asserted without timing-based sleeps.
- Capture graph state and trace events. Report model/provider, token and cost fields when available; an unavailable cost estimate must be represented as unavailable, not zero.

## Required end-to-end cases

| ID | Scenario and setup | Pass criteria |
|---|---|---|
| E2E-01 | **Fresh run after a completed identical request.** Conversation memory contains a completed run and a buyer-approved supplier result for the same request text. Submit a new request. | Planner treats it as `initial_plan`, does not claim the new run is complete, and cannot bind a prior-run approval receipt into an execution input. It selects current permitted work or asks a genuine business question. |
| E2E-02 | **Canonical request/context bindings.** A selected agent contract has required `request: string` and `context: object`; planner output supplies a literal or omits one of these assignments. | Runtime binds `request` to the exact user request and `context` to the actual context object, including `{}`. No empty-string context reaches the agent and no buyer clarification is requested for this binding error. |
| E2E-03 | **Retry after invalid initial plan.** Planner returns an invalid plan; validation repair also fails; buyer selects Retry planning with no approved graph in the checkpoint. | Retry runs as a fresh `initial_plan`, keeps saved request/context/clarifications, excludes prior-run approval receipts, and returns to buyer plan approval before dispatch. No agent call or supplier action occurs before approval. |
| E2E-04 | **Contract repair and safe recovery.** Planner returns malformed structured output, an unsupported producer field, unavailable agent, or schema-incompatible binding; the repair model receives the exact validation reason. | A corrected plan is fully revalidated before display. A missing context alias may bind directly to a catalog-declared array path only when exactly one selected dependency supplies it; existing buyer data, empty inputs, unknown aliases and ambiguous producers are not silently replaced. If the repair remains invalid, the run preserves inputs and presents a planner-retry/stop action in buyer language; it does not disguise an implementation error as a request for procurement information. |
| E2E-05 | **Real missing requirements and buyer confirmation.** Submit “source 500 developer laptops” without machine profile, CPU, OS, or GPU; applicable SOP evidence supplies only its documented thresholds. | The workflow presents evidence-backed SOP requirements and explicit missing fields. Buyer-entered values survive checkpoint resume, override stale memory, and are used downstream. Already confirmed fields are not asked again. The workflow does not draft or score against guessed values. Invalid first submissions stay at the saved form with validation feedback. Bare numeric CPU entries require units or a processor model; model-number digits cannot satisfy an ambiguous requirement. Preserve explicit device form factor separately from tier/profile: `standard` cannot qualify a workstation-only or unspecified device as a laptop. Expose the device type in the confirmation form and require technical review where the quote does not establish it. A terminal input gate still requires confirmation. |
| E2E-06 | **Plan approval boundary.** Submit a request that produces a valid multi-agent graph. | The UI shows the exact graph and parallel waves that will execute. Before approval, there are no agent/tool invocation events. Rejection stops the run; approval resumes the same run ID and dispatches only the displayed graph. |
| E2E-07 | **Local procurement happy path.** Use the default synthetic laptop quote/history corpus, an unstructured buyer request, required SOP clarification, and buyer responses at the registered gates. | The selected agents discover matching suppliers from current fixtures/history, extract every selected quote, preserve missing values and citations, normalize supported formats, evaluate eligibility/TCO deterministically, and report qualified/shortlisted counts with reasons. A non-empty shortlist pauses for buyer approval before final RFP preparation. Final RFP approval precedes the simulated distribution step. Default sourcing closes only after confirmation for every approved recipient (E2E-14), even if the initial plan stopped at shortlisting. No live supplier contact is claimed. |
| E2E-08 | **Parallel fan-out and complete join.** Seed several selected quote IDs and delay one extractor while other independent work completes. Include one extractor failure variant. | Trace events identify parallel group/task indices. Every expected quote task is accounted for before evaluation begins. A partial/failed set is evidence for outcome review and cannot be mistaken for a complete evaluation or silently skipped. Successful joined results retain stable input order and citations. Empty sources, invalid worker indices, and schema-declared unresolved signals cannot become successful completion. Transient retries require catalog-controlled `retry_safe`; uncertain actions require buyer direction before replay. |
| E2E-09 | **No eligible suppliers.** All candidates fail a confirmed hard requirement or lack decision-critical evidence. | The response distinguishes ineligible bids from unresolved bids, reports why none qualify, and does not invent a winner or request approval for an empty shortlist. No RFP distribution occurs. If the approved goal still requires downstream work that depends on a buyer-approved shortlist, that agent is recorded as blocked without invocation. Award Advisor reports zero qualified suppliers through `workflow_control`, including when every rejection is determinate. The buyer can revise saved inputs, provide evidence, or stop; an empty shortlist is never offered for approval. Choosing revision or saying “let me update the requirements” reopens the saved typed form with pinned policy constraints. Invalid submissions stay at the form; unchanged values do not trigger recomputation. A valid revision invalidates consumers and their descendants, retains unrelated results, and requires workflow approval before re-execution. Catalog-declared context read paths preserve discovery/extraction for CPU or RAM changes; category or delivery-region changes invalidate the search. A clear request to edit saved requirements opens the form without a planner call. |
| E2E-10 | **Replanning an existing workflow.** A completed wave misses a stated goal criterion; the same checkpoint contains completed results and a verified approval receipt. Include same-request and changed-request variants (for example, quantity or delivery locations differ). | Outcome review either continues, asks one focused question, or replans from the pinned catalog. A prior receipt is reusable only when its registered source, approval proof, and normalized request match. A mismatched receipt is rejected or replaced with a current in-graph producer. Unaffected results remain available; a changed graph returns for approval; completed side effects are not repeated. |
| E2E-11 | **Restart and resume.** Pause at plan approval, an agent approval, and a clarification in separate runs; restart the app and reopen each from Trace History. | Each run resumes from its saved checkpoint with the same run ID, plan/policy manifest, buyer answers, and current status. Retry does not repeat completed side effects or consume a business-input retry. A failed initial plan with no graph resumes as initial planning. In the local single-process server, competing resumes are rejected; a decision carrying an outdated interrupt ID cannot consume a later gate. Completed run IDs cannot be silently restarted. |
| E2E-12 | **Trace and user recovery.** Exercise planner success, validation repair, parallel extraction, HITL pause, and a safe planner failure. | Trace History persists the events by conversation/run and shows model, prompt/response where configured, latency, token counts, cost status, parallel task metadata, and failures. Model evidence compaction preserves confirmed inputs, the goal, criteria, pending-step IDs, and control signals exactly; omissions must not masquerade as null facts. Preserve registered decision summaries, including every shortlisted offer, prices, scores, technical fields, delivery/warranty, citations and exclusions. Completion language identifies the achieved stage: shortlist approval cannot imply an order, distribution or delivery. A catalog-declared terminal report may bypass final model rewriting only after current-generation work and all approvals are complete. User-facing copy identifies the next action without exposing raw contract exceptions or asking for values already saved. |
| E2E-13 | **Running build identity.** Change planner/runtime code, start the app, then submit and resume a workflow. | Startup/health and run traces expose the active build identifier. The run can be tied to the build that handled it, so testing an old server process is detected before treating the source change as validated. |
| E2E-14 | **Sourcing endpoint and distribution proof.** Replay trace `5b542eef` with a shortlist-only model plan, then with the full RFP/distribution plan. Include explicit shortlist-only/draft-only requests, declined RFP approval, unavailable outreach, and malformed or partial receipts. | Default sourcing pins a catalog-declared endpoint independently of model-authored criteria. The initial graph must include the endpoint and its registered input/approval prerequisites. An intermediate-only draft is repaired before buyer approval. A failed repair or unavailable endpoint offers saved-input recovery without invoking agents. Replans must also retain complete endpoint coverage while reusing valid completed work; changed graphs require approval. The final RFP requires its own approval. The dispatch uses exactly the approved vendor IDs and addresses and returns distinct per-recipient receipts for that approved document. Missing, duplicate, failed, pending, mismatched or unapproved receipts prevent closure even after warning acknowledgement. An uncertain action is not automatically replayed. Explicitly narrowed requests may finish at their requested stage. Local success clearly states simulation and does not claim supplier contact, purchase order or delivery. |
| E2E-15 | **Technical normalization and qualification transparency.** Replay trace `80952010` with 32 GB minimum RAM, 16 cores, Linux, GPU and laptop form factor. Include broad versus specific OS requests, point releases, negation/compatibility claims, missing fields and incomplete history. | Linux accepts evidenced Linux distributions; specific distributions, versions and editions are not silently broadened. Unknown, negative, optional or compatibility-only claims require review. All 15 quotes appear once in the qualification checklist, including independent technical checks for commercially incomplete bids. RAM shows 13 pass, 1 fail and 1 missing; Quasar, Alpine and Northstar qualify. Each check shows the confirmed requirement, quoted value and Pass/Fail/Review status. Priced warranty extensions are identified. The shortlist approval card and completed-run view expose the checklist; qualified, shortlisted and unresolved counts remain distinct. No supplier fixture or saved buyer requirement is changed to obtain that result. |

| E2E-16 | **Buyer chat, progressive results, and loading.** Approve an initial plan, stream parallel quote extraction, pause at requirements/shortlist/RFP review, approve a changed plan, refresh, interrupt a resume, and switch history selections with out-of-order responses. | Initial/changed plans open for review and collapse on approval. Actual counts and offer facts appear during work without implying qualification or distribution prematurely. Current forms/actions precede optional technical detail. No overlapping keyboard submissions or automatic approval replay. Saved reviews retain the current interrupt token; failures offer saved-state refresh and only safe recorded retries. History is loaded on navigation, paginated, and payload-lazy; stale responses cannot overwrite selection. Chat scroll position is retained while reading earlier results. Typed response forms preserve numbers, booleans and missing values. Desktop/mobile rendering and keyboard navigation require real-browser checks in addition to DOM tests. |

## E2E-18 — Decision-model routing (planned)

**Immediate P0 planned acceptance for TypeSafe / Jev or OpenAI Decisions; no implementation, new automated cases or live benchmark exists yet.** Covers FR-19/NFR-19 and the [decision-model plan](DECISION_MODELS_PLAN.md). It does not add implemented tests to the current suite.

| Planned case | Required result before enabling a task |
|---|---|
| Inventory and task contract | Every decision/classification call site has an owner and a documented assignment to deterministic code, decision-model evaluation, general-model reasoning or buyer review. Allowed outputs and authoritative evidence are explicit. |
| Adapter/provider selection | The selected TypeSafe/Jev or OpenAI adapter maps typed results without assuming equivalent confidence calibration. Unsupported labels, missing fields and refused/ambiguous answers cannot become valid workflow actions. |
| Provider configuration and fallback | Disabled providers, missing/wrong credentials, timeouts and service failures produce a bounded fallback or explicit recovery. TypeSafe never receives an OpenAI credential; secrets do not enter prompts, snapshots, traces or export. Settings must disclose which provider is used and distinguish a save from a successful capability test. |
| Decision/classification quality | Reviewed held-out cases cover request/category routing, requirements, evidence, supplier roles and outcome/recovery. Measure class-specific errors, abstention and severe false decisions; use separate data to tune thresholds. Include contradictory and adversarial source text. |
| Controller and procurement invariants | No call starts before required plan approval; classifications cannot grant tools, broaden scope, change confirmed values, waive evidence, replace deterministic scoring, declare unsupported completion or remove shortlist/RFP/recipient approval. Legal-purpose correction still requires its existing audit/evidence checks. |
| Dependencies and batching | Only independent judgments with available evidence are batched. Upstream/unrelated completions and held/failed/empty fan-out retain complete joins, error routing and ordered downstream results. |
| Checkpoint, retry and rollback | Fresh graph restore preserves applied decisions and pinned task/provider versions for the current generation; changed evidence invalidates affected work. Retry and provider rollback cannot repeat completed side effects or bypass changed-plan approval. |
| Observability | Separate decision, shadow and fallback calls; record provider/model/task version, validated result, evidence references, available confidence/usage/cost, timing and fallback reason. Totals do not double-count calls; unavailable metrics stay unknown. |
| Performance and rollout | Compare the same task data/concurrency with the existing path. Report p50/p95 decision latency, model calls, total active workflow time, fallback overhead/rate and quality. Set numerical promotion thresholds before final evaluation and require measured latency improvement plus quality acceptance. Shadow output cannot alter state; task switches support rollback. |
| Browser and live-provider acceptance | Exercise provider setup/status, failure recovery and representative laptop, packaging and clinical journeys with the chosen provider. Confirm the same approval/evidence boundaries; report provider-by-provider results rather than treating deterministic doubles as service acceptance. |

Run the existing deterministic suite and affected DOM/data checks after implementation, then the authorized live-provider benchmarks. Existing passing tests and recorded laptop traces certify neither future decision accuracy nor a latency gain.

## Automated coverage today

### Repository handoff and module boundaries

The GitHub-preparation refactor affects capability imports, HTTP transport, trace memory, shared test support and UI script loading across the existing E2E journeys. All existing lifecycle/procurement regressions must pass with the new module layout; public capability imports, catalog schemas/grants and approval metadata must remain compatible. Run the same checks from a clean exported directory to catch paths that accidentally depend on the original checkout. This relocation check uses installed dependencies and does not establish fresh-install reproducibility.

`tests/test_repository_tools.py` adds four deterministic checks: source-preserving export with nested local-state exclusions and exact ZIP inventory; symlink rejection; known-credential rejection without echoing values; and missing/nonportable Markdown links. These packaging checks do not prove a complete sensitive-data or licensing audit. The affected DOM acceptance remains `tests/ui/buyer_experience.mjs`; if its dependency or browser services are unavailable, report that explicitly rather than treating Python checks as UI acceptance.

### Deterministic workflow and procurement checks

Run the deterministic suite with:

```sh
PYTHONPATH=src .venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -v
```

It creates all model-config, checkpoint, and trace databases in per-test temporary directories and uses a structured-output model double with either a stub Agent Hub or the real local demo Hub. Quote persistence is also isolated in temporary databases. It makes no live model, browser, supplier, ERP, or external-service calls.

| Automated invariant | Test |
|---|---|
| New planning excludes prior-run approval receipts | `test_initial_plan_strips_old_approval_receipts` (E2E-01) |
| Required request/context fields are canonically bound, optional null literal inputs are omitted, and saved context reaches the agent after retry | `test_request_context_contracts_bind_canonically`, `test_optional_null_literal_is_omitted_and_required_null_is_rejected`, `test_llm_optional_null_input_is_normalized_in_the_real_graph`, `test_invalid_plan_retry_is_fresh_and_preserves_saved_buyer_inputs` (E2E-02, partial E2E-03) |
| Invalid agent selection is repaired and revalidated before the draft plan is shown | `test_invalid_plan_is_repaired_and_revalidated_before_approval` (partial E2E-04, E2E-06) |
| Retry after repeated planner validation failure is fresh, preserves inputs, and does not dispatch before plan approval | `test_invalid_plan_retry_is_fresh_and_preserves_saved_buyer_inputs` (E2E-03) |
| Buyer approval gates execution and resumes the same run | `test_plan_approval_precedes_execution_and_same_run_resumes` (partial E2E-06, E2E-11) |
| A missing buyer-approved prerequisite blocks downstream invocation and prevents false completion | `test_blocked_approved_input_cannot_be_invoked_or_marked_complete` (E2E-09) |
| A schema-declared unresolved result requires buyer direction unless an approved pending agent can resolve it | `test_agent_declared_unresolved_evidence_requires_buyer_direction`, `test_award_advisor_declares_unresolved_supplier_evidence` (E2E-09) |
| No-match revision via button or conversational planner proposal reopens saved inputs, preserves policy bounds across checkpoint restore, invalidates only dependent results, and requires plan approval; invalid, unchanged and stop responses remain recoverable | `test_no_match_revision_reopens_saved_form_and_replans_dependents`, `test_input_revision_does_not_reuse_downstream_confirmation`, `test_all_hard_failures_offer_revision_instead_of_empty_shortlist_approval` (E2E-05, E2E-09, E2E-10, E2E-11) |
| A declared resolver must run as an approved downstream step and explicitly mark the source signal resolved | `test_pending_declared_resolver_must_mark_control_resolved` (E2E-09) |
| A changed outcome-driven graph returns for buyer approval; prior completed work is retained | `test_outcome_replan_is_approved_before_new_work_runs` (partial E2E-10) |
| Parallel fan-out starts all workers, waits at the join, and preserves source order | `test_parallel_fanout_joins_all_items_before_outcome_review` (partial E2E-08) |
| Concurrent trace writes persist without leaked SQLite connections | `test_trace_store_closes_connections_and_keeps_concurrent_events` (partial E2E-12) |
| Model-config, profile, and quote persistence commit cleanly and close connections | `test_other_local_sqlite_stores_commit_and_close` |
| Invalid producer fields, incompatible types, malformed structured output, and nonfinite/out-of-bound input values are rejected or repaired before dispatch | `test_invalid_output_path_and_binding_type_rejected_before_approval`, `test_malformed_structured_plan_gets_one_repair`, `test_nonfinite_policy_values_and_oversized_collection_are_rejected` (E2E-04) |
| First invalid confirmation remains editable across checkpoint restore; terminal object-input and array-result gates are honored | `test_invalid_first_confirmation_stays_open_and_survives_restart`, `test_terminal_confirmation_gate_is_not_skipped`, `test_array_result_can_be_reviewed_at_terminal_approval` (E2E-05, E2E-06, E2E-11) |
| Real SOP, discovery, extraction, scoring, Award Advisor, RFP and simulated distribution path; a 512 GB no-match variant stops before outreach | `test_real_procurement_happy_and_no_match_journeys` (E2E-05, E2E-07, E2E-09) |
| Upstream and unrelated root finish in either order; one held fan-out worker prevents the consumer from starting | `test_unrelated_completion_cannot_resolve_future_fanout_early` (E2E-08) |
| Safe transient retry, worker failure, empty sources, and unresolved fan-out signals cannot dispatch blocked consumers or complete falsely | `test_safe_transient_retry_and_fanout_failure_do_not_dispatch_consumer`, `test_empty_producer_fanout_is_failed_evidence_not_completion`, `test_fanout_control_signal_cannot_be_overridden_into_completion` (E2E-08, E2E-09) |
| Unknown/custom action agents do not inherit retry permission and uncertain invoked actions are not automatically repeated | `test_custom_agents_do_not_inherit_retry_permission`, `test_agent_with_side_effect_is_not_automatically_retried` (E2E-08, E2E-10) |
| Concurrent resumes, outdated interrupt tokens, completed-run resumes, and reused run IDs are rejected | `test_competing_and_stale_resumes_cannot_consume_next_approval` (E2E-06, E2E-11) |
| Failed outcome/final model nodes resume from a fresh graph without repeating successful agents | `test_failed_model_nodes_retry_from_checkpoint_without_repeating_agent` (E2E-11, E2E-12) |
| Client-supplied trusted-memory fields cannot bypass server receipt construction | `test_client_cannot_inject_trusted_approval_memory` (E2E-01, E2E-10) |
| Build IDs, pinned manifest, token metrics and unavailable-cost semantics survive restore; the health handler exposes the process build | `test_build_identity_and_usage_survive_checkpoint_resume` (E2E-11, E2E-12, E2E-13) |
| Numeric unit price/extension years, invalid pack quantities, unsupported duration units, excluded freight, and unmeasured history preserve uncertainty | `test_quote_numeric_unit_price_and_extension_preserve_known_values`, `test_unmeasured_history_remains_unknown` (E2E-07, E2E-09) |
| The recorded planner's ranking-summary binding is rejected and repaired before approval; missing metrics differ from explicit unknown rates | `test_recorded_wrong_history_binding_is_repaired_before_approval` (E2E-04, E2E-07) |
| Bare CPU numbers cannot match digits in processor model names; explicit core counts use the minimum-core comparison | `test_cpu_units_are_required_and_model_digits_do_not_match` (E2E-05, E2E-07) |
| Large evidence cannot displace confirmed context, goal, criteria or control signals; oversized essential context fails explicitly | `test_compaction_keeps_control_contract_exact_and_does_not_fabricate_nulls` (E2E-05, E2E-12) |
| The real fixture no-match path opens its form from the recorded conversational message, restores it, retains 15 quote records after a RAM edit, reapproves evaluation and produces a one-supplier laptop shortlist | `test_real_revision_reuses_quotes_and_preserves_confirmed_prompt_values` (E2E-05, E2E-07, E2E-09–12) |
| Catalog-declared read paths distinguish CPU/RAM edits from category/location changes without weakening conservative defaults | `test_catalog_dependencies_keep_discovery_only_for_unrelated_edits` (E2E-09, E2E-10) |
| Recorded fan-out alias binds to its unique declared dependency before approval without a repair call; real/empty context and ambiguous sources retain validation | `test_recorded_fanout_alias_is_bound_before_approval_without_model_repair`, `test_fanout_alias_does_not_guess_or_replace_real_context` (E2E-04, E2E-06) |
| Every recorded shortlist offer and caveat survives evidence compaction; oversized essential evidence fails explicitly | `test_recorded_shortlist_evidence_survives_large_payload_and_report_preserves_caveats` (E2E-07, E2E-12) |
| Laptop form factor is independent of profile; only quote-evidenced laptops enter the shortlist and explicit buyer corrections prevail | `test_laptop_requirement_is_separate_from_profile_and_cannot_be_cleared_by_model_digits`, `test_real_trace_finishes_with_approved_stage_report_and_one_verified_laptop` (E2E-05, E2E-07, E2E-09) |
| Final report preserves stage scope despite a model fulfillment overclaim; restored approvals, pending downstream work and stale generations remain barriers | `test_real_trace_finishes_with_approved_stage_report_and_one_verified_laptop`, `test_report_cannot_bypass_pending_work_approval_or_stale_generation` (E2E-06, E2E-10–12) |
| Recorded shortlist-only plan is repaired to the full lifecycle before approval; each step then runs once and restored RFP approval precedes all recipient receipts | `test_recorded_shortlist_plan_is_repaired_before_approval_and_finishes_after_all_receipts` (E2E-06, E2E-07, E2E-10–12, E2E-14) |
| A full initial plan cannot dispatch without final RFP approval; declining cancels | `test_full_initial_plan_requires_final_rfp_approval_and_decline_never_dispatches` (E2E-06, E2E-14) |
| Partial distribution stays open even after its workflow-control signal is acknowledged, without an automatic resend | `test_partial_distribution_remains_open_even_after_signal_acknowledgement` (E2E-09–12, E2E-14) |
| Request endpoint remains pinned, explicit narrow scope is respected, and an unavailable capability cannot become completion | `test_scope_is_catalog_pinned_and_explicit_shortlist_or_draft_only_is_respected`, `test_unavailable_endpoint_never_becomes_shortlist_completion` (E2E-10, E2E-14) |
| Receipt validation rejects incomplete coverage, duplicates, wrong identity/document, failures and pending status; agent and tool boundaries reject changed recipients or an unapproved RFP | `test_receipts_require_exact_coverage_status_identity_and_approved_document`, `test_changed_address_duplicate_or_unapproved_recipient_is_rejected_before_transport` (E2E-07, E2E-09, E2E-14) |
| Broad/specific OS matching preserves release/edition constraints and uncertainty | `test_os_family_matching_preserves_distribution_version_and_uncertainty` (E2E-07, E2E-09, E2E-15) |
| Recorded 32 GB/Linux corpus qualifies three suppliers; every independent check is reported, including missing history and commercially incomplete quotes; compact model evidence preserves RAM counts and exclusions | `test_recorded_32gb_linux_quotes_qualify_three_and_explain_every_independent_check`, `test_checklist_never_marks_missing_history_or_technical_data_as_pass` (E2E-07, E2E-09, E2E-12, E2E-15) |
| The full recorded seven-step plan retains 32 GB and the checklist through approval and three dispatch receipts after restore | `test_full_recorded_plan_retains_32gb_checklist_through_approval_and_three_receipts` (E2E-06, E2E-07, E2E-11, E2E-14, E2E-15) |
| Incomplete plans and failed repairs never reach approval/execution; unavailable endpoints name the missing capability and preserve recovery | `test_incomplete_initial_plan_and_failed_repair_never_reach_approval`, `test_unavailable_endpoint_blocks_initial_plan_with_specific_recovery` (E2E-03, E2E-04, E2E-06, E2E-14) |

Recorded desktop coverage includes the laptop happy path, selected clinical/packaging completion and recovery, saved-gate/history restoration, layout/navigation and example-to-plan rejection; see [Project Review](PROJECT_REVIEW.md) for run/build boundaries and the unresolved clinical wording issue. The refactor also recorded isolated cross-process plan/agent/clarification checkpoint resumes. These are normal restore observations, not crash-durability or latest-build browser certification.

Remaining acceptance includes additional live failure/replan/disconnect variants beyond the cases recorded in Project Review; latest-build browser/backend restart at every gate type; crash during fan-out with partial durable results; multi-process resume coordination and external-action idempotency; exhaustive receipt same/mismatched-request reuse; continue/stop at the replan budget; remaining no-match revision branches over the complete corpus; plan/answer quality across live models; remote Hub behavior; mobile/accessibility and credential save/remove. A direct-handler health test is not a real HTTP deployment check. Raw invalid worker-index and duplicate-result handling have static review but no dedicated injected-checkpoint test. A fan-out agent with a human gate is deliberately rejected before approval; use individual gated steps or a separate collector with approval.

## Browser-discovered regressions — 2 December 2026

Affected acceptance: **E2E-05–07, E2E-09–12, E2E-14 and E2E-16**.

- Closing/reloading the SSE observer must not cancel an already accepted execution. Continue to the next human gate, result or failure; persist the current outcome, release the run lock and close the iterator. Do not replay a submitted decision or bypass the next approval. Cover disconnects while writing headers, a frame and a flush. This does not guarantee recovery from a terminated server process or repair an older stranded trace.
- A laptop RFP must use the latest buyer-confirmed requirements. If the original request said 512 GB and the buyer confirms 32 GB, the supplier document and current requirement summary must not repeat the superseded specification. Retain the original request only as audit context outside the document.
- Invalid typed input must use the field's buyer label in feedback. Quantity zero, delivery above the policy maximum, modified fixed weights and zero contract duration remain blocked; no resume request is submitted.

Automation: `test_disconnected_browser_keeps_checkpoint_gates_and_saved_results` and `test_disconnected_browser_still_records_execution_failure_and_closes_iterator` in `tests/test_ui_history.py`; `test_laptop_rfp_does_not_restate_superseded_request_specifications` in `tests/test_rfp_quality.py`; and `Form validation uses buyer labels for numeric limits and fixed policy weights` in the DOM harness. The disconnect tests use the real async server runtime, graph and temporary checkpoints with controlled agents. Browser reproduction, corrected-build rechecks and live research limitations are recorded in [Project Review](PROJECT_REVIEW.md#browser-validation-and-fixes--2-december-2026).

## GPU intent and focused no-match recovery

E2E-05, E2E-07, E2E-09, E2E-11 and E2E-15 also cover trace `f41f8aea-df21-4c8f-a5d9-e4fd52427103`:

- GPU optional, dedicated GPU required and dedicated GPU prohibited are distinct buyer choices. Custom models and supplier proposals remain possible. Ambiguous `NO`, `NA`, `N/A`, `none` and unknown answers cannot pass a new requirement confirmation form.
- Optional means GPU is not a selection constraint; a pass does not claim the quoted GPU was verified. Required/prohibited choices require affirmative supporting evidence. Unknown, negated, optional or conflicting GPU descriptions cannot pass by substring coincidence. A brand alone does not establish dedicated graphics.
- Older saved values are handled conservatively: evaluation raises a focused clarification rather than guessing their meaning or marking an unknown quote compliant. Existing traces and approvals are not rewritten.
- No-qualified-supplier recovery names the closest offers and unresolved checks, or the ambiguous buyer input that must be clarified. Legacy results without a checklist retain their technical/commercial/history and hard-rule explanations. Requirements are changed only by explicit buyer confirmation within policy bounds.
- The recorded seven-step graph rejects an ambiguous form submission before discovery, accepts an explicit prohibited policy, pauses without a shortlist, reopens the saved form, requires approval after revision to optional, reuses discovery/extraction and finishes with one approved RFP recipient after checkpoint restoration. RAM, CPU, OS, delivery and warranty remain unchanged. Model decisions are doubles; local agents and fixture calculations are real.

`tests/test_gpu_requirements.py` covers these cases. The DOM harness exercises the backend-generated GPU schema, ambiguous saved values, all selector modes and the submitted canonical value. Compact JSON encoding for planner, repair, review and final-response prompts preserves the parsed payload; it does not reduce model-call count or remove approvals.

## Structural refactor compatibility

The 1 December 2026 package/planning refactor adds four module-boundary tests. Legacy and canonical imports must share module/class/context-variable identity in either import order; package import must stay lazy; source-checkout quote assets must resolve outside the repository working directory; the planner context phase must run through explicit dependencies without inheriting the graph. Existing public runner imports, CLI commands, node identities and state fields remain unchanged. See [refactor review](PROJECT_REVIEW.md#latest-recorded-implementation-checks) for the 182-test/38-DOM results, unchanged catalog comparison, original-source plan/agent/clarification checkpoint probes and blocked localhost HTTP check.

A move across packages must retain catalog schemas, grants, approval metadata, public runner imports, graph node identities and persisted state fields. Compare the pre/post catalog and resume a workflow saved before the refactor using isolated storage. These additional compatibility probes passed for the current cleanup; they are separate from OS-process crash acceptance.

`test_build_identity_includes_nested_implementation_modules` checks that edits below the top-level Python package change the build identity (E2E-13). Static-asset coverage loads every JavaScript source declared in `web/shell.html` (E2E-12, E2E-16); the DOM harness follows the same order. `make check` also checks generated bundle parity and syntax for every script.

## Change-specific regression gate

Before changing code, identify the affected E2E IDs and the invariant being changed. When a defect escapes, add or strengthen the case that would have caught it before considering the fix complete.

- **Planner, schema, input binding, or Agent Hub changes:** run E2E-01 through E2E-04 and the affected domain path.
- **HITL, clarification, memory, checkpoint, or retry changes:** run E2E-03, E2E-05, E2E-10, and E2E-11.
- **Scheduling, fan-out, join, or execution changes:** run E2E-06 through E2E-10, including the controlled worker-order case.
- **Trace or UI changes:** run E2E-06, E2E-11, and E2E-12 in the browser for affected screens.
- **Runtime startup/deployment changes:** run E2E-11 and E2E-13.
- **Agent, quote, vendor-history, scoring, or sourcing-completion changes:** run E2E-07, E2E-09, E2E-14, and E2E-15 plus the related cases in the Enterprise Evaluation Matrix.

Every code change must run the deterministic suite above. Also run the affected domain, browser, or live-model checks listed for its change type when available; the deterministic suite does not substitute for those checks. A change is validated only after its affected automated checks pass in an authorized local run or CI and both the Procurement PoC Review and Project Manager reviews have no unresolved in-scope findings. If checks were not run, state that explicitly and do not describe the E2E behavior as verified. Keep live-model smoke results separate from deterministic regression results.

## Required test report

Record the changed behavior, affected E2E IDs, command and result for each executed check, whether a live model or browser was used, and any known limitations. For a failure, include the run ID, failing trace event, expected behavior, observed behavior, and sanitized inputs. Never include API keys or supplier-sensitive data in the report.

## Buyer UI interaction checks

### Chat input and retry feedback

Affected acceptance: **E2E-03, E2E-04, E2E-11, E2E-12 and E2E-16**.

- Chat has no advanced JSON/context control. Custom requests submit their exact text with empty initial context; registered confirmation forms and API context support remain intact. Enter submits once, Shift+Enter preserves multiline entry, and busy/restoring states block keyboard and sample submissions.
- Planner validation, planner connection and agent failures use consistent retry wording in the chat introduction and card status, including after restoring saved progress. They must not ask for an answer when only retry actions are available. Genuine business clarifications still present a question and answer field.

`tests/ui/buyer_experience.mjs` covers these interactions. The old malformed-context UI test was replaced when the user requested removal of that control; the server's structured-context contract remains unchanged.

### Welcome, navigation and research setup

Affected acceptance: **E2E-06, E2E-11, E2E-12 and E2E-16**.

- Fresh/new conversations show laptop, custom packaging and clinical-logistics examples. Clicking submits exactly that request once through the normal chat path and returns to plan review without auto-approval. Starting a new conversation returns to the top of the welcome content. Restored conversations retain their saved results instead of welcome examples.
- Welcome cards, messages, review cards and composer use the same centered width and scrollbar spacing. The sidebar stays in place as chat/settings/history content scrolls. Collapse/expand preserves labeled navigation and stores the preference locally; narrow screens use a closable overlay.
- Settings separates the OpenAI key control, workflow model configuration and Web research. Research status shows provider and credential source, Tavily environment/`.env` setup, restart requirements and the absence of a search connection test. Refresh reads configuration only, guards duplicate requests, preserves unsaved model edits, and remains retryable after failure. Research refresh/setup controls do not save keys; the dedicated OpenAI control is covered below.

DOM checks cover exact sample/custom submissions, initial plan approval, busy guards, new-conversation scroll reset, sidebar persistence/accessibility labels, research refresh and failure recovery. Real-browser layout and sample routing are reported separately in [PROJECT_REVIEW.md](PROJECT_REVIEW.md); DOM checks do not prove viewport layout or service connectivity.

### OpenAI credential configuration and fallback

Affected acceptance: **E2E-03, E2E-11, E2E-12, E2E-13 and E2E-16**, plus FR-16/NFR-09.

- Settings offers a write-only password field, explicit save/remove, presence/source status and model connection test. Blank input preserves the key. Saving clears the input, guards duplicate submission and preserves unsaved model edits; failed saves allow re-entry/retry. A credential change invalidates the old connection-status message. Older backends disable the key controls with a restart instruction.
- Resolve saved OpenAI key before environment, then literal working-directory `.env`; removing the saved key restores fallback. Other providers cannot consume the saved key. Default OpenAI search shares it; explicit Tavily selection still requires its own credential. Runtime `.env` changes and key replacement apply on subsequent calls without modifying pinned model settings.
- With no key, both new-chat routes return HTTP 409 and `model_configuration_required` before starting planning. The chat retains the draft and offers Settings without an automatic workflow retry. Model authentication failures identify configuration recovery without exposing provider key echoes. Unreadable/malformed credential configuration must not prevent Settings from opening for repair.
- Saved keys use a separate atomically written owner-only file; public responses, model snapshots, checkpoints and trace exports contain no key values. Credential state is isolated across concurrent invocations and context resets after completion. Fresh graph restore after approval uses a replacement key without bypassing approval or repeating completed work. Git/export excludes saved and temporary credential files.

Automation: ten tests in `tests/test_credentials.py` cover resolver/API/model/search boundaries and a fresh-graph approval/resume with rotated synthetic keys. Three new DOM cases cover save/remove, old-server/failed-save recovery and missing-key draft retention; existing research checks include invalid configuration. Export tests cover credential-file exclusions. These are deterministic adapters and temporary storage, not a live provider authentication test. Desktop Chrome confirmed placement and the disabled/restart state against the older running backend; fresh-server save/remove, invalid-key recovery with OpenAI, and full live procurement acceptance remain unexecuted because the environment denied binding a test server.

### Confirmed requirement progress

Affected acceptance: **E2E-05, E2E-11 and E2E-16**. After an accepted input event, the existing requirements progress row must acknowledge saved confirmation instead of continuing to ask for the original missing fields. Preserve unresolved compliance warnings, ignore explicitly stale step generations, retain confirmation across duplicate completion events, and reset it when a new generation requests review. Do not mutate the original result or create completed rows for unknown steps.

The DOM regression reproduces the stale message observed during live run `d3158dfb-3732-44df-9696-049588ef6ad2`. The [recorded browser summary](PROJECT_REVIEW.md#recorded-browser-and-live-model-evidence) retains the run/build identity, gate/export observations, post-fix replay and coverage limitations.

### Full conversation trace export

Affected acceptance: **E2E-12 and E2E-16**. Export is read-only and must not resume a run or alter approval/checkpoint state.

- History can copy the selected conversation or an explicitly entered conversation ID, including IDs outside the recent conversation list.
- Export every run and complete stored event payload in a single database snapshot, without History's summary/pagination limits. Preserve chronological run order, stored event order, original payloads, IDs and counts. Exclude other conversations.
- Fetch full export data only on explicit copy. Prevent duplicate copy requests, ignore a stale response after changing the target, and show errors for missing IDs or network failure without leaving an older trace visible.
- If clipboard access is denied/unavailable, expose the full JSON in a read-only, selected text box for manual copy. Render source text as text. Identify that the export contains saved prompts/responses and can include sensitive buyer details.

Automated coverage: two conversation-export API/store checks in `tests/test_ui_history.py` and three copy/selection/fallback interactions in `tests/ui/buyer_experience.mjs`. Browser clipboard permissions and desktop/mobile layout need real-browser checks separately; deterministic checks do not prove those behaviors.

### Running the DOM checks

`tests/test_ui_history.py` runs with the required Python suite and checks summary pagination, per-run event boundaries, current approval restoration, stale/failed resume handling, retry allowlisting, and static assets. `tests/ui/buyer_experience.mjs` checks the served frontend source with a DOM implementation and mocked HTTP responses:

```sh
HAPPY_DOM_PATH=/absolute/path/to/installed/happy-dom node --test tests/ui/buyer_experience.mjs
```

Happy DOM 20.9.0 was used for the recorded checks. Alternatively, make `happy-dom` resolvable by Node. Set `PROCUREMENT_REPLAY_TRACE` to a local trace JSON export to exercise its saved stages as an additional read-only replay. These checks do not prove real-browser layout or live-model behavior. See `PROJECT_REVIEW.md` for the current report.

## Citation repair and explicit research feedback — trace 34433588

Affected acceptance: E2E-04, E2E-09–12, E2E-14, E2E-16 and E2E-17.

- A supplier website source-ID typo gets one correction against the same evidence, with the candidate and exact invalid/allowed IDs identified. Do not infer a replacement or repeat search. Exhausted repair requires saved-details retry/stop.
- RFP completion claims cannot override missing text for cited obligations. The next focused research plan and draft receive the exact source IDs, retrieval failures and clause-level actions. Changing a verification flag alone cannot establish evidence. A controlled resolution still requires final buyer approval; persistent missing text remains blocked with no issued document.
- The research explanation survives outcome review and checkpoint restoration. Only a current failed result's catalog-declared buyer reason is used; raw exception text and stale results do not become recovery copy.
- A returned result marked failed emits `agent_failed`, with its result/evidence retained. It must not appear as successfully completed work. Retry retains requirements and recipients, reapproves the plan and never distributes before final RFP approval.

Automation: four tests in `tests/test_trace_research_feedback.py`, plus extended trace/message assertions in the restored research retry journey in `tests/test_rfp_research_recovery.py`. That historical review ran 154 deterministic tests; its live-model, DOM and browser attempts were blocked by environment access. Current counts and subsequent desktop/live evidence are in `PROJECT_REVIEW.md`. Passing deterministic tests does not prove a live retry will find sufficient evidence.

## E2E-17 — Category-independent research and sourcing

Use the clinical logistics, custom packaging and facilities/security requests described in `PROJECT_REVIEW.md`, plus an unrelated category and jurisdiction. The workflow controller must remain category-independent; registered requirements capabilities may use versioned intake profiles.

- The plan uses applicable registered capabilities and includes requirements confirmation, recipient review, final RFP approval and distribution for default sourcing/quote-request goals. Research-only/draft-only requests can end earlier.
- Use fixed typed fields for a matched intake profile and generate relevant questions for other categories. Label sourced/illustrative options. Preserve given quantity, certification and service limits. Never default a missing safety specification or present public sites as owned inventory.
- Unknown organization/site identity prompts clarification before researching private asset facts. The answer survives planning and reaches research. When identity is supplied, research cited public facts and ask the buyer to confirm the applicable footprint and units.
- Query current compliance by jurisdiction without requiring the buyer to list laws. Preserve researched obligations and citations against removal through the ordinary requirements form. Resolve prior uncertainty with sourced evidence; unresolved applicability prevents RFP approval/distribution.
- Search credentials, outages, no sources, invented citations, fabricated inventory and unsupported contact emails remain unknown as evidence; separate demo addresses allow the PoC recipient review to proceed. Provider synthesis is not a verbatim source excerpt or proof of supplier qualification.
- Reopen the same saved input gate, retain confirmed values, approve exact recipients and document, and require every distribution receipt. Declining review or unresolved compliance cannot contact a supplier or close sourcing successfully.
- UI uses ordinary fields, read-only evidence, safe source links, editable suggestions and clear simulation labels; no generated JSON Schema is dumped into the buyer review.

Automation: `tests/test_generic_procurement.py` exercises real local graph/approval/receipt code using deterministic research-model and search doubles across four categories, including persisted gate restoration, company clarification, blocked compliance and decline. `tests/test_web_search.py` tests provider request/response boundaries with stub transports. `tests/ui/buyer_experience.mjs` covers the new form/review interactions in Happy DOM. These do **not** validate live LLM question quality, current legal accuracy, live source grounding or browser layout.

Opt-in live acceptance: configure the provider, run each example with a live model, inspect query/source traces and extracted facts, change category/city, provide an identified organization and inventory, verify completeness of relevant options and obligations against original official sources, then approve only local simulation. Include unavailable/incomplete sources and conflicting regulations. Record model/provider, retrieval dates and the same-run reviews. Live acceptance remains outstanding when external services cannot be reached.

## Research failure recovery — trace 767bf4b3

Affected acceptance: E2E-04, E2E-09–12, E2E-16 and E2E-17.

- Typed values accept ordinary strings, arrays, numbers, booleans and null without a second JSON decode. Wrong types, fabricated defaults and malformed legacy values fail with field-specific feedback.
- A malformed research answer gets one repair against the same retrieved evidence; no repeated searches occur inside that repair. Temperature and site gaps stay missing while GDP, telemetry and replacement constraints remain supplied.
- Exhausted repairs pause with saved-details retry/stop. Restoring the checkpoint and choosing retry requires plan approval before the agent runs again. Failed calls retain raw responses and usage; concurrent runs cannot share their model records. Identical failures count across distinct generations, not multiple workers in the same wave. Unsafe actions cannot acquire safe-retry permission.
- Intermediate failures keep the recovering run open; terminal model-node failures retain the existing checkpoint retry behavior.
- Source-page retrieval is bounded, excludes private DNS targets and redirects, preserves hostname TLS checks, closes responses/connections, and sends no credentials. Generated summaries are never substituted for retrieved excerpts. Citation-only obligations and old unsupported sourced claims cannot unlock RFP approval.

Automation: `test_research_recovery.py`, `test_public_sources.py`, the extended `test_web_search.py`, and the failed-research DOM interaction. These use temporary storage and controlled model/DNS/HTTP responses. Current legal accuracy, live provider schema support/source quality, actual browser rendering, and OS-process crash recovery remain separate acceptance work.

## Request scope and form selection — trace 4ceb5766

Affected acceptance: E2E-03–06, E2E-10–12 and E2E-17. Replay the recorded clinical-logistics request and incorrect seven-step laptop plan in `tests/fixtures/trace_4ceb5766.json`.

- Current-request scope excludes the fixed laptop SOP and quote-discovery agents despite previous laptop conversation history or stale hardware context. Generic registered capabilities remain available. No clinical/packaging/facilities question list is encoded in the controller.
- An out-of-scope selection is repaired before any approval or agent invocation. Repeated wrong selection reaches saved-input retry/stop with no executable plan and no laptop form. A planner-authored hardware literal cannot broaden the original request at validation or worker preflight, and the SOP tool rejects unrelated requests directly.
- The corrected clinical form asks for temperature ranges and hospital sites while preserving telemetry, GDP and the under-24-hour replacement limit. It contains no RAM, SSD, CPU, GPU, machine profile, OS or warranty fields. Missing safety values remain blank and required.
- Confirmed clinical values survive checkpoint restoration, recipient selection, final RFP review and exact simulated distribution. Existing laptop happy/no-match tests continue to pass.

Automation: `tests/test_capability_scope.py` replays the rejected plan with controlled repair/research responses through the real graph and local tools. The clinical-form DOM test renders the backend-compiled schema and submits explicit missing values. Live LLM routing/question quality and real-browser rendering are not established by these tests. Saved historical runs keep their prior catalog/form state; this change does not rewrite them.

## Complete capability families and saved planning recovery — trace 324f3a67

Affected acceptance: E2E-03–06, E2E-10–12, E2E-14 and E2E-17. `tests/fixtures/trace_324f3a67.json` records four failed drafts that mix generic research with laptop evaluation/RFP agents.

- The serialized planner catalog for clinical logistics, packaging, facilities and unrelated service categories excludes every hardware-specific agent, including downstream scoring, shortlist, RFP and distribution. Filtering only SOP/discovery is insufficient.
- Required completion exposes the compatible generic distribution option while retaining the original endpoint criterion. Missing compatible capabilities must remain explicit gaps, not silently drop completion requirements. Laptop requests retain their applicable local and generic alternatives.
- All four recorded invalid drafts are rejected before approval and undergo bounded repair. The repaired plan uses registered generic gates and their exact context keys. No agent executes before plan approval.
- A saved initial-plan failure created with the previous partial catalog can be reopened with a fresh runner, retry against the current catalog, return to plan approval, and then reach clinical requirements confirmation on the same run. Confirmed or supplied request details remain saved. Existing approved workflows retain their pinned contracts.

Automation: the extended `tests/test_capability_scope.py` checks actual serialized model payloads, the recorded rejected drafts, completion requirements and a fresh-instance checkpoint retry. It also retains the complete clinical confirmation-to-simulated-distribution test. Model/research responses are controlled; live routing and real-browser acceptance remain separate.

## Consistent clinical intake — trace 307784e4

Affected acceptance: E2E-03–06, E2E-11–12, E2E-16 and E2E-17. The saved form in `tests/fixtures/trace_307784e4.json` contains 14 questions, including duplicate site/replacement requests and a replacement limit reduced to the number 24. Its model-generated regulatory claims are recorded input, not validated legal facts.

- Enforce the clinical profile's ten field IDs, order, types and required flags. Changed model wording/order cannot alter the buyer form. Reject duplicates, unknown IDs and incompatible types; one repair reuses the same research.
- Prefill only evidenced buyer answers. For the recorded request, preserve India, IoT telemetry, GDP and the strict under-24-hour commitment; ask for the five missing scope details. Optional notes do not create another required question. Later confirmed changes override original values.
- Keep sample values separate from submitted answers. Accept custom requirements and actual supplied site inventory; never choose a study protocol or private site from a public page. A different country must remain that country, and an unknown location stays blank.
- Complete commitments collapse; empty optional notes collapse; supplied notes remain open for review. Validation opens a collapsed group if its required answer is missing. Submissions retain exact confirmed values through the existing research → recipient review → RFP approval → simulated distribution journey.
- Existing saved gates retain their original schema. Restart the backend and start a new clinical request to adopt this profile; do not rewrite a buyer's paused run.

Automation: six tests in `tests/test_intake_profiles.py` cover schema stability, recorded-output repair, provenance, custom values, invalid duration and unchanged dynamic behavior for three other categories. `tests/test_generic_procurement.py` and `tests/test_capability_scope.py` exercise the profile through the real local graph with controlled models/search. The clinical DOM check renders the backend schema and verifies examples, groups, validation and collected answers. Live extraction accuracy, source/legal grounding and real-browser layout remain separate acceptance checks.

## Required list entry recovery

Affected acceptance: E2E-05, E2E-11–12, E2E-16 and E2E-17. Reproduce the buyer error `procurement_brief.specifications.sites needs at least 1 item(s).` by removing the last site row in the old UI, or restoring a required list saved as `[]`.

- Restoring a list shorter than `minItems` shows the missing blank entry rows and preserves existing answers. Blank rows are prompts, never fabricated values.
- Disable removal at the declared minimum and adding at the maximum. Lists with a zero minimum remain removable to empty; do not impose a minimum just because the list property is required.
- Blank entries prevent submission locally, open any collapsed enclosing group, focus the field and show a labelled inline error with accessible invalid state. Editing the field clears stale feedback. Avoid internal object paths in list validation messages.
- After correction, the actual Submit and continue action sends the exact typed site list and preserves other answers. Server validation must still reject an empty clinical site list if client checks are bypassed.

Automation: the new DOM submission regression fails against the previous UI and passes against the fix. It covers restored empty/partial lists, minimum/maximum controls, added blank rows, optional lists, focus/error recovery, no HTTP submission on invalid input and the corrected context patch. `tests/test_intake_profiles.py` explicitly checks server rejection of an empty clinical site list. The full suite retains saved-gate restoration and downstream clinical/RFP approval coverage. Real-browser layout remains unverified when browser access is unavailable.

## Demo recipient selection — trace e1ae4b39

Affected acceptance: E2E-05–06, E2E-11–12, E2E-15–17. The recorded run found eight candidate suppliers with blank emails; the buyer selected Akuratemp and ColdBox. It subsequently stopped on unresolved RFP research, a separate issue from email entry. `tests/fixtures/trace_e1ae4b39.json` preserves the candidate gate and selected vendor IDs, omitting buyer-entered addresses and full source text. Candidate claims are unverified recorded model output.

- Provide stable fictional demo addresses automatically for every candidate. Missing/unsubstantiated real addresses remain unknown evidence and do not block this simulated invitation review. Do not invent suppliers when none are found.
- Present checkboxes with vendor names, relevance, sources, evidence gaps and a selected count. No email text field is required. Preserve saved selections, allow deselection, reject an empty selection and keep source-coverage limitations visible.
- New and legacy saved gates show explicit demo wording. Frontend-generated addresses must match the backend and pass the recipient schema. Never silently mutate a previously approved RFP or receipt.
- Persist the selected vendor subset through restored checkpoints, final RFP review and exact per-recipient simulated receipts. Neither unchecked vendors nor real delivery addresses enter new demo RFPs. Final RFP approval remains mandatory.
- Show the selected invitation shortlist while an RFP is blocked and after completion. Keep supplier qualification pending; mocked emails cannot satisfy compliance evidence or trigger a blocked distribution.

Automation: `tests/test_generic_procurement.py` replays the eight recorded candidates through the real graph, restores the recipient checkpoint, rejects an empty selection, approves the two selected vendors and final RFP, and checks exactly two simulated receipts. Other tests preserve real-contact provenance, reject real addresses in the new demo schema, cover no candidates and prove unresolved compliance/decline cannot distribute. The DOM regression uses the saved old schema, submits two selected vendors with no email entry, compares addresses with Python output and tests empty candidates and the blocked-RFP shortlist. Models/search are controlled; live source relevance, legal grounding and real-browser layout remain separate acceptance checks.

## RFP evidence retention — trace 50b9cb8c

Affected acceptance: E2E-05–06, E2E-11–12 and E2E-15–17. The recorded model returned six sourced requirements, no unresolved issues and `compliance_research_complete=true`. The confirmed brief contained 1,800 characters of source text for `web_24690ebe8edf`; a final lookup returned the same URL without text. The old merge erased the earlier excerpt and then listed the two resulting false blockers twice.

- Keep previously retrieved text when a repeated query or final RFP refresh returns no excerpt for the same source ID and URL. Preserve the original retrieval date and disclose the empty refresh. A successful refresh replaces prior text; an ID associated with a different URL is rejected.
- Deduplicate unresolved issues across the draft and earlier brief, allowing case/spacing/punctuation differences without changing the requirements. Resolution identity includes jurisdiction, so evidence for a different jurisdiction cannot resolve the original issue.
- Preserve all confirmed obligations in the final RFP. Do not bypass a genuine missing-source condition, an explicit scope/applicability gap or a required final approval. An old unsupported `sourced_requirement` flag still cannot satisfy grounding.
- Replay the captured draft and evidence through requirements confirmation, recipient selection, RFP review, restored final approval and simulated receipts. A premature completion assessment must not skip the RFP gate.

Automation: six tests in `tests/test_research_evidence.py` cover the recorded failure, repeated queries, successful refresh, conflicting source identity, normalized/jurisdiction-aware resolution, deduplication and genuine gaps, plus the complete graph journey. The five focused pre-fix checks failed and passed after the fix. The existing DOM RFP check verifies the retained retrieval date and explanatory note. The recorded source/model claims are test evidence, not validated clinical or legal guidance. Live source relevance/current applicability, live-model decisions and real-browser layout remain separate checks.

## Pending supplier-selection handoff: trace 6d3b709d

Affected acceptance: E2E-05–06, E2E-09–12, E2E-14 and E2E-17. After requirements confirmation, the outcome reviewer asked for an invitation shortlist before the pending supplier researcher had run. The recorded assessment is retained in `tests/fixtures/trace_6d3b709d.json`, without buyer specifications or supplier contact details.

- Show dependency readiness and registered confirmation-gate ownership in the outcome payload. Pending step success criteria are expected outputs, not buyer prerequisites.
- Route an `ask_user` assessment to a pending gate only when the approved, dependency-ready step owns that decision through its structured step ID or pinned catalog clarification topics. Unknown, completed, non-gate and dependency-blocked step IDs must not qualify. Keep failures, unresolved control signals, pending approvals, missing approval provenance and explicit revisits as barriers.
- Replay the recorded question across clinical logistics, packaging, facilities and laundry. Reach supplier choices before requesting a selection; reject an empty selection; restore the gate in a fresh graph; preserve confirmed requirements and final RFP approval before simulated distribution.
- Restore an older pinned catalog without topic metadata and honor a valid structured gate owner. Restore an already-paused premature question, accept “Find potential suppliers and show me the options to choose from,” and reach the supplier form without inventing a selection or repeating requirements research. Reapprove any changed plan.
- Keep unrelated evidence-conflict questions open. The graph must not suppress all questions merely because another input form is pending.

Automated by four tests in `tests/test_outcome_gates.py`, using isolated checkpoint databases and controlled model/search responses. Full-suite fan-out, failure and approval cases remain required. Browser layout and live-model routing are separate acceptance checks; deterministic replay does not prove either.

## RFP quality and research efficiency: trace 6cc3bb02

Affected acceptance: E2E-05–07, E2E-09–12, E2E-14 and E2E-17. The recorded run completed approved distribution, but weakened a strict replacement limit in one section, mixed service providers with specialists, exposed technical receipt fields in its answer, and made twelve separate OpenAI search requests. `tests/fixtures/trace_6cc3bb02.json` retains the clauses, public candidate claims and queries as regression inputs, not validated supplier/legal evidence.

- Repair the recorded “within 24 hours” contradiction against confirmed “< 24-hour” requirements once without repeating search or changing the brief. Persistent contradictory output cannot reach approval. Explicit unresolved evidence still produces its focused gap message. The older trace 50b9cb8c replay also exercises wording repair followed by restored RFP approval and simulated distribution.
- Exercise strict/inclusive operators across time, percentage and storage requirements, including equivalent time units. Do not describe this bounded check as complete semantic validation.
- Keep full-service, specialist and unconfirmed roles distinct. Unsupported quotations cannot establish scope fit. Only source-supported full-service candidates are preselected; all remain unqualified and selectable. Preserve a manually chosen subset after restore.
- Replay the twelve recorded public queries as three bounded OpenAI requests. Split oversized combinations; coalesce identical queries; leave distinct Tavily queries separate. Retain original topics, page-read budgets, source provenance and actual-request usage accounting. No cross-buyer cache is introduced.
- Keep repeated source text once with stable source IDs and retained retrieval provenance. Confirmed values stay unchanged and all full source records remain in saved outputs.
- Show a concise completion message, and retain exact addresses and receipt identifiers in collapsed details. Reformat old saved completions too. An incomplete run must not gain completion wording.

Automated: eight tests in `tests/test_rfp_quality.py`, updated generic/source-retention graph cases, and two added Happy DOM interactions (24 total). Recorded request-count reduction is deterministic; live token cost, search quality, native-model output and browser layout require separate connected acceptance checks.


## Evidence reconciliation and numeric commitments: trace db1d6c68

Affected acceptance: E2E-05–07, E2E-09–12, E2E-14 and E2E-17. The cancelled run retained four `needs_review` obligations while claiming research complete. The prior exact-wording reconciliation instruction conflicted with the new strict numeric comparator check, causing repeated draft failures; the second attempt also introduced 99.9% uptime. `tests/fixtures/trace_db1d6c68.json` retains the relevant recorded inputs and drafts, not verified legal conclusions.

- Recorded unresolved obligations must remain blocking despite contradictory completion flags or prose. The later trace 91491fa2 recovery case adds one focused research pass and saved-details retry when no concrete buyer scope question exists; no unresolved document reaches approval or distribution.
- A corrected uncertain clause can resolve through an explicit original requirement ID and replacement index, retaining the jurisdiction and audit provenance. Missing/unknown sources, missing links and unresolved replacements must remain blocking; unknown/duplicate links or attempts to replace established requirements must fail validation.
- Reject an unsupported bounded 99.9% uptime commitment. Permit supported buyer/source-backed values and standard identifiers. Typed numeric answers such as `max_delivery_days: 10` must permit equivalent day/hour wording without authorizing an unrelated percentage. Keep native strict schema compatibility and legacy responses without links.
- Exercise both blocked and resolved paths through the real graph, requirements confirmation and recipient selection. Only a resolved draft reaches final RFP review; restore that gate in a fresh graph and distribute to exactly the approved recipients using the simulated transport. Preserve the confirmed brief and make the corrected active clause visible in the document.

Automated by seven tests in `tests/test_rfp_reconciliation.py`, plus existing bounded-repair, source-retention, four-category, laptop, failure/fan-out and checkpoint regressions. The original failing responses were checked before implementation. Controlled resolutions do not establish live legal applicability or demonstrate that a live model will resolve every gap. Full-suite and DOM results are recorded in `PROJECT_REVIEW.md`; browser layout and live-model acceptance remain separate.


## Research ownership and actionable recovery: trace 91491fa2

Affected acceptance: E2E-05–07, E2E-09–12, E2E-14, E2E-16 and E2E-17. Two obligations cited pages without retrieved text. The RFP model retained `needs_review` but claimed completion with no explicit gaps. The runtime safely blocked approval but incorrectly presented the obligation sentences as a buyer question, without saying what answer was needed. The trace fixture preserves this contradiction; its legal statements are not accepted as verified conclusions.

- A missing source or unresolved applicability belongs to research. Run one focused recovery pass with independent gap searches; do not repeat supplier discovery or invent buyer facts. Reconcile with merged evidence, then enforce numeric consistency before final approval. The recorded within-24-hours wording must still be repaired to match the strict confirmed limit.
- If research remains incomplete, retain the invitation shortlist, return no approvable document and expose saved-details retry/stop. No supplier license/certificate input is requested. Preserve the precise research gaps as evidence for review; do not silently promote them to sourced requirements.
- Explicit missing/conflicting buyer scope questions remain blocking and skip futile public research. Require a field, question and reason; a populated confirmed field cannot be labelled missing. Old model responses without typed questions remain readable and default to research recovery.
- Restore a failed research step, retry it with saved requirements and recipients, reapprove the plan, and verify that requirements/supplier discovery do not repeat. Restore final RFP approval and require the exact simulated recipient receipts. A model completion claim cannot override either failure or approval. Restore an older saved obligation-question state, accept a direction to repeat RFP research, and validate a planner revisit of the RFP without repeating requirements or supplier selection.

Automation: five tests in `tests/test_rfp_research_recovery.py`, updated earlier evidence-gap assertions, and one added DOM interaction (25 total). The new recorded recovery assertion fails against an isolated copy of the pre-change source. Controlled source/model responses exercise both resolution and persistent failure; they do not prove live legal applicability or guarantee that a retry finds usable sources. Live model/browser availability is reported separately in `PROJECT_REVIEW.md`.


## Requirement purpose and proposal readiness: trace 38fa54e0

Affected acceptance: E2E-05–07, E2E-09–12, E2E-14, E2E-16 and E2E-17. Both cited pages had retrieved text. The only remaining uncertain clause described calibrated/validated IoT telemetry as recommended, while both RFP drafts claimed research complete. The old contract treated every `needs_review` item and every unresolved note as a mandatory applicability gap, so focused research repeated the same blocker. The preceding recovery-message fix did not address this missing distinction.

- Classify legal applicability, buyer requirements and optional advice separately. Keep proposal evidence pending without demanding supplier certificates from the buyer. Unverified advice stays explicitly optional and unverified; it does not prevent solicitation.
- Legacy unclassified gaps remain conservative. A unique unchanged advisory can be reconciled by exact normalized text and jurisdiction with an audit record. Changed wording needs an explicit resolution; established mandatory requirements cannot be downgraded. Tentative legal classifications require the explicit quoted-evidence correction described below. Missing legal evidence, unknown fields and invalid issue links still block approval.

### Trace 6cd54a6c: evidence contract and usable intake

Affected acceptance: E2E-04–06, E2E-09, E2E-11–12, E2E-14–17.

- Intake, supplier and RFP wire schemas enumerate the exact returned source IDs, including nested field/options, website/contact references and classification quotations. Empty catalogs cannot produce candidate references or sourced legal claims.
- Replay both recorded intake drafts containing `web_legaldev.in`. Preserve the provided India, telemetry, GDP and strict replacement values, ask the five missing required questions, and retain the offending claim as immutable `needs_review` with its original references. Do not guess the ID or discard the claim. Invalid buyer-field evidence still fails validation.
- Reclassifying a tentative legal claim requires an explicit identity link, unchanged jurisdiction, rationale and exact nonblank retrieved quotation. Reject invented/unknown quotations, citation-only text, an established prior rule, an unknown buyer field, an unclassified escape and missing links. Project binding buyer conditions from confirmed values.
- Restore the recipient and final-RFP gates against temporary SQLite checkpoints. The unresolved variant stops without an RFP or dispatch; the controlled evidence variant retains the exact brief and recipients, requires final approval and produces one simulated dispatch covering every approved recipient. Do not repeat intake or claim supplier qualification.
- The buyer UI labels intake confirmation separately from unfinished research and displays the correction's original/replacement clauses, rationale, quote and source at final approval. Render source text as text, including HTML-like content.

Automation: five tests in `tests/test_evidence_contract.py`, an actual structured-adapter wire-schema assertion in `test_research_recovery.py`, and the correction/progress DOM cases in `tests/ui/buyer_experience.mjs`. Controlled quotations are synthetic boundary-test evidence, not legal conclusions. Live-model and browser acceptance are reported separately in `PROJECT_REVIEW.md`.
- Bind buyer conditions to actual confirmed fields, retaining any model paraphrase only for audit. Numeric guards continue to run when optional advice is unresolved. Preserve strict under-24-hour limits and exact temperature symbols, including when reading older model drafts.
- Compose the issued requirement schedule from confirmed values and classified conditions. Do not ship duplicate model prose that substitutes corrective action for replacement or demands optional calibration evidence as mandatory. Preserve optional evidence requests in their own section and keep supplier qualification pending.
- A malformed buyer evidence quote reports its specific field and asks for an exact contiguous quote. Do not accept ellipses as evidence or fabricate missing intake answers to complete a repair.
- Reach final RFP review, restore that gate in a fresh graph instance, require buyer approval, and distribute only to the exact selected demo recipients. Genuine research failures retain the existing bounded retry/stop path.

Automation: eight tests in `tests/test_requirement_purpose.py` use recorded initial/follow-up drafts, a captured native-model narrative, controlled research/planning and temporary graph storage. That review recorded 150 tests and 26 DOM checks, including separate buyer/optional condition labels and proposal-evidence wording. Current counts are listed at the top of this document. A live `gpt-4.1-mini` strict-schema RFP call using recorded evidence reached approval; live intake reached the five missing fields after one targeted quote repair. These are live capability probes, not a fresh-search, live-planner end-to-end acceptance run. Current legal applicability, supplier capability verification and real-browser layout remain unverified.


## Boolean intake suggestions: trace 207f5589

Affected acceptance: E2E-04–06, E2E-09, E2E-11–12 and E2E-17. Run `207f5589-ab2c-4b8c-a9f5-1a75b8cae7fc` failed twice because the packaging model labeled the FSC boolean's `true`/`false` suggestions as `organization_inventory`, despite no inventory being supplied (events 6382–6384). The warehouse field itself had no invented choices. The minimal recorded field is retained in `tests/fixtures/trace_207f5589.json`; its explanatory legal claim was removed because it is not verified policy.

- Boolean controls already provide Yes/No. Ignore model-supplied option metadata for booleans; never use it as evidence, an inventory asset, a default, or a restriction. Instruct intake generation to return an empty options list for these fields.
- Keep field type, provided-evidence and source validation unchanged. Preserve the requested FSC answer; an unanswered boolean stays missing. Non-boolean inventory options require an exact supplied asset name or ID; omit unsupported options, without changing their basis or filling a missing answer, and show an explanatory limitation. Public-reference citation checks remain unchanged.
- Replay the recorded output through the requirements agent without a repair call. Restore requirement confirmation and final RFP approval in fresh graph instances; carry the confirmed boolean to the approved document, and distribute exactly once through the simulated tool.

The two original recorded-failure tests in `tests/test_generic_procurement.py` failed before the fix and pass afterward. A third test verifies exact inventory membership, rejects partial/name-metadata matches, and keeps missing answers unset. Browser retry exposed the same mislabeled options on printing and material fields (events 6678–6679); both follow-up drafts now compile with unsupported suggestions omitted. The existing four-category graph test and evidence rejection tests remain required, as do the full deterministic suite and DOM checks. Full local replays of both original drafts compiled successfully and retained unresolved research status. Live browser results and any model/research failures are recorded separately in [Project Review](PROJECT_REVIEW.md); these contract tests do not establish legal applicability or guarantee live model output.
