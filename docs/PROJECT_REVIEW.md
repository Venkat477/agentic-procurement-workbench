# Current project review and validation

**Evidence summary reviewed 2 December 2026.** The browser validation pass found and corrected three defects. **185 Python tests and 39 DOM checks passed** after the fixes. Desktop Chrome exercised the regular laptop journey, no-match/revision, invalid inputs, approvals, history, research failures and stopping. Clinical and packaging research did not complete because compliance evidence remained unresolved. The scenario/build boundaries are recorded below; this is not an all-cases acceptance claim.

Use this file for current coverage, concise dated verification summaries and unresolved limitations. Superseded narrative reports have been removed; regression requirements and sanitized fixtures remain in the acceptance specification and tests. A historical pass applies to the recorded build and exercised scenario, not automatically to all later revisions.

## Latest recorded implementation checks

### Browser validation and fixes — 2 December 2026

The initial desktop Chrome pass used the running build `1db1f19c364fd33e`, verified through `/api/health`, with the existing `gpt-4.1-mini` configuration and OpenAI search. New conversations used only sample or explicitly fictional procurement inputs. Existing buyer records and credentials were not edited. The browser tests added their own local checkpoints/traces and exercised only simulated distribution.

| Browser scenario | Observed outcome |
|---|---|
| Regular laptop request | Completed through plan, requirements, shortlist and final-RFP approvals. All 15 quote tasks ran; Quasar, Alpine and Northstar qualified; exactly one simulated dispatch produced three recipient receipts. Run `de40dbd4-c8fd-42cd-9009-08aa11c41d43`, 165 saved events. |
| No-match and explicit revision | 512 GB RAM produced zero qualified suppliers and no empty shortlist approval. Empty clarification and unchanged revision were blocked. Revising to 32 GB and `standard developer` required changed-plan approval, reused discovery and all 15 extractions, and reran evaluation once. Declining the final RFP stopped without distribution. Run `1bd4e1f6-8ffe-410b-a257-25640b8f1a61`, 216 saved events. |
| Required and invalid input | Empty chat, missing machine profile, bare numeric CPU, quantity zero, delivery beyond 30 days, changed fixed weights, missing clinical sample/site entries, zero contract term and empty invitation selection were rejected. Valid typed values remained usable. Buyer-facing numeric/weight error wording needed the correction below. |
| Submission and saved-state controls | Double Enter created one request/run. Busy submission controls were disabled. Plan reload and saved final-result reopening preserved the current state. Export reported one run/165 events; unknown conversation export showed an error. Native clipboard contents were not read back. |
| Clinical logistics | Correct generic plan and five-field intake; strict buyer requirement remained visible. Four unqualified invitation candidates, none preselected; two deliberately selected. RFP research stopped for unresolved compliance evidence, preserving requirements/recipients and offering recovery. A retry followed by reload reproduced the disconnect defect below. Run `87449bb2-c4d0-4f32-a567-4aa3c558af37`. |
| Custom packaging | Correct generic plan; two million units, two synthetic size/site allocations, FSC and ten-day constraint confirmed; Ecomark was explicitly not selected as an additional buyer requirement. Six unqualified candidates, none preselected; two selected. Unresolved compliance evidence blocked RFP approval/distribution. Stop request returned Stopped with the shortlist retained. Run `547a5e07-560e-44b7-ace2-53739e42c66f`, 112 saved events. |
| Catalog and model setup | Agent Hub displayed 17 entries and three excluded prototypes. Existing model configuration passed Save and test; malformed provider-options JSON was rejected. Key save/remove was not exercised. |

Three defects reproduced in Chrome were fixed, with regressions that failed before the corresponding fix:

1. **High — reload could abandon execution:** `_stream()` closed the workflow iterator after a broken socket. Clinical retry stopped at event 7305 (`user_clarification_required`) without saving its final paused result, leaving History showing running indefinitely. The handler now stops writing to the disconnected observer but consumes the accepted execution through its next gate/result/error. It does not approve another gate or resubmit the action. Header/write/flush disconnect tests use real checkpointed graphs; a separate test verifies failure persistence and iterator cleanup. Historical stranded trace states are not automatically repaired by this change.
2. **Medium — contradictory supplier RFP after revision:** after changing 512 GB to 32 GB, the RFP purpose repeated the original 512 GB request. The laptop RFP now describes its buyer-confirmed specifications; the original text remains separate audit context outside the supplier document. The regression checks that superseded specifications are absent from the document and current requirement summary.
3. **Medium — internal field names in validation:** errors exposed paths such as `confirmed_procurement_requirements.quantity` and `procurement_brief.specifications.term`. Validation now uses the schema's buyer label or the existing field-label formatter while preserving the same constraints. DOM tests cover numeric bounds and fixed policy weights.

Post-fix checks: `PYTHONPATH=src .venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -v` passed **185 tests** in 48.337 seconds; `HAPPY_DOM_PATH=<existing Happy DOM 20.9.0 package> node --test tests/ui/buyer_experience.mjs` passed **39 tests**. The fixture validator retained 16 vendors, 16 quotes, 67 history transactions and 500 spend rows; source/bundle parity passed. Automated checks use temporary stores and controlled model responses. The user restarted the server after the sandbox denied binding an isolated server; Chrome then verified fixed build `cf4234b6f89a7247` through `/api/health`.

**Fixed-build browser rechecks:** run `8881b6f5-8fae-4bdb-8c5f-a5194faa96af` completed with 165 saved events. The initial request specified 512 GB; the buyer explicitly confirmed 32 GB at the input gate. Quantity zero showed “Quantity must be at least 1”; altered cost weight showed “Evaluation weights must match the policy values proposed above.” Reloads during planning, after plan approval, during approved work and immediately after final approval recovered through Check for updates to the correct next gate or completed result. Saved status sequence: plan approval → requirements input → shortlist approval → RFP approval → completed. The trace confirms one discovery, 15 extractions, one evaluation, one RFP and one simulated distribution with three exact approved recipients. The final supplier document contains 32 GB and no `512`; the original request remains in audit context.

Run `e13964f0-ce5f-47e2-812f-56e24063574d` exercised Reject plan on the fixed build: cancelled, 17 saved events, **zero agent invocations**. At a 390 × 844 Chrome responsive viewport, plan text/composer remained readable and the navigation overlay opened/closed; rejection worked there. This is an emulated viewport check, not physical-device, screen-reader or full keyboard accessibility acceptance. DevTools was closed and normal desktop rendering restored afterward.

**Product review:** the corrected error wording and current-specification RFP address demonstrated buyer-facing defects. The research journeys remain blocked, and the packaging supplier notes made a categorical Ecomark applicability claim that this validation did not establish. Treat source interpretation as an open high-priority issue; do not relax the evidence gate merely to obtain a completion.

**Lower-priority usability finding:** the longer no-match prompt included quantity, CPU cores and dedicated-GPU intent, but the conservative laptop parser still requested those fields and retained an overly literal machine-profile phrase. Buyer confirmation prevented guessed values; avoiding this duplicate entry needs focused natural-language parsing examples. This convenience gap was not changed in the three-defect patch.

**Implementation review:** accepted execution stays attached to the server runtime after an observer disconnect and still stops at the next human gate. Tests exercise disconnected plan/agent/final-result boundaries and fresh-graph resume without repeating work. The unchanged dispatch → worker → join → post-wave gate → outcome-review wiring, producer-ready checks and generation markers were inspected; the complete regression suite includes controlled mixed-worker completion, empty/failed fan-out, selective revision and stale/concurrent resumes. OS-process crashes and distributed locking remain unverified. No additional confirmed defect was found in the three fixes.

Final repository checks passed: fixture consistency, generated bundle parity, JavaScript syntax, 222 shareable-file repository checks, and documentation links/anchors with all 593 indexed Python declarations and acceptance-test references resolving. These supplement the runtime results above; they are not extra browser scenarios. Both required review skills were applied after the fixes and rechecked against the final browser/trace evidence.

### Conversational coverage follow-up — 2 December 2026

The user extended browser validation to ordinary conversation. Four fresh conversations on the same running application/configuration exposed an **open high-priority conversational routing gap**. The earlier procurement-focused pass did not cover these cases. These observations do not establish how every possible wording behaves, but they reproduce the architectural limitation directly.

| Request | Chrome result | Run ID |
|---|---|---|
| “Hi! How are you?” | Proposed a seven-step generic procurement workflow, including duplicate research/RFP steps and simulated distribution, instead of greeting the user. Rejected before execution. | `99fc7d2d-6e69-4843-9da2-66d74237e6ee` |
| Explain the Workbench's capabilities and whether it sends real emails; explicitly do not start a workflow | Showed “The plan needs another attempt.” Trace records an invalid literal input on `explain_procurement_workbench.rfp` after the bounded repair. Stopped without execution. | `747d8ae8-e75e-432c-a790-34bfe172592f` |
| Capital of France; explicitly informational, not buying | Requested plan approval for `procurement_requirements_researcher`. The answer appeared inside plan criteria rather than as an ordinary answer. Rejected before execution. | `49cfb915-a725-438f-accb-39ed0551e15f` |
| Difference between RFP and RFQ; explicitly explain only | Requested plan approval for `procurement_requirements_researcher`, instead of directly explaining. Rejected before execution. | `1ca319e6-5ade-47ac-a142-e149d9f3e985` |

**Cause confirmed in source:** `ProcurementSupervisor.handle_stream()` always starts `dynamic_graph.stream()`. `PlanningPipeline.plan()` always requests a `WorkflowPlan`. Its `validate_decision_shape()` accepts executable steps or a clarification question; it has no direct-answer result. Available agents are procurement capabilities, and the planner receives catalog/context projections rather than a maintained project-documentation knowledge source. Limited recent conversation memory helps interpret workflow follow-ups but does not add a general conversation mode.

**Product review:** greeting, help and informational requests should not require a sourcing plan. The explicit “explain only” cases make this a demonstrated experience gap. Recommended design: a conversational entry decision that supports direct answers, grounded project help, read-only questions about saved work, clarification and actual workflow execution. Ordinary discussion must preserve pending approvals and must not silently change confirmed requirements or approve work. Handling unrelated general knowledge is a product-scope choice that should be explicit.

**Implementation review:** the observed plans remained behind approval gates; all four test runs were stopped without agent invocation. The source/trace evidence supports the routing diagnosis. A correct change requires response, persistence, UI and context contracts for conversational turns, not only a planner-prompt tweak. No runtime fix or generic-chat acceptance is claimed. This follow-up changes the evidence report only; the preceding 185-Python/39-DOM results do not test this missing capability. Multi-turn small talk, informational interruptions of pending approvals, topic switching and grounded codebase Q&A remain uncovered.

### Package/planning refactor — 1 December 2026

The 1 December refactor verification recorded these checks against the refactored source:

| Check | Recorded result and boundary |
|---|---|
| Required deterministic Python suite | 182 passed with `-W error::ResourceWarning`; temporary stores and controlled model/search responses at that revision. |
| Happy DOM interactions | 38 passed with the existing Happy DOM 20.9.0 package. Mocked HTTP/DOM execution is not real-browser acceptance. |
| Catalog compatibility | All 17 capability contracts unchanged, including schemas, grants, versions and approval metadata. |
| Saved-run compatibility | Original-source plan, agent-approval and clarification checkpoints resumed in separate old/new Python processes, without repeating already completed work. Normal shutdown/resume, not crash injection. |
| Procurement fixtures | 16 vendors, 16 quotes, 67 history transactions and 500 spend rows passed consistency checks. Synthetic evidence, not enterprise records. |
| Repository/build checks | Bundle parity, JavaScript syntax, source-path/import compatibility, CLI/server help and repository checks passed. |
| Fresh-build HTTP/browser checks | Not established: an isolated server startup was blocked by localhost socket-binding permission. |
| Fresh model/search/remote Hub checks | Not run for this refactor. |

The required command and scenario-to-test map are maintained in [E2E_ACCEPTANCE_SPEC.md](E2E_ACCEPTANCE_SPEC.md). Record runtime check counts here with their dates and boundaries; setup and roadmap documents should link here rather than maintain competing “latest pass” totals.

## Recorded browser and live-model evidence

On 30 November, the intake-recovery pass recorded three completed desktop Chrome journeys using `gpt-4.1-mini`, the local backend and simulated distribution. The final observed process build was `a8c64c883fc9dd07`. That pass corrected unsupported Boolean/inventory suggestions while retaining valid buyer inputs and mandatory approval/evidence checks. The acceptance specification and regression tests retain the relevant cases.

| Journey | Run ID | Recorded scope |
|---|---|---|
| Developer laptops | `c7af4f4a-cabb-48e3-b1e2-90417f248510` | 15 quote extractions, three qualified sample suppliers, shortlist/final-RFP approvals and three simulated receipts. |
| Clinical sample logistics | `0f6b613a-18a7-4643-b9ab-3aa20aaa0d15` | Five missing fields, nine invitation candidates, two selected, saved recipient selection resumed after a user-performed backend restart, final-RFP approval and two simulated receipts. |
| Custom shipping boxes | `56a3dee1-3ee6-4e6c-a354-732b4d106c9c` | Recovery from unsupported intake suggestions; confirmed quantity/FSC/printing/10-day constraint, two synthetic size/site allocations, two of twelve candidates selected, final-RFP approval and two simulated receipts. |

Those earlier checks covered approval ordering, exact document/recipient receipts and one dispatch per run. Raw historical evidence remains local and excluded from exports; it was not re-opened during the 1 December documentation audit. The 2 December browser pass above records newer executions and their different research outcomes.

An earlier laptop journey on 30 November, run `d3158dfb-3732-44df-9696-049588ef6ad2` on build `9d2a41e361f17266`, recorded 165 events, fifteen quote extractions and three simulated recipient receipts. Plan, requirements, shortlist and final-RFP gates resumed the same run; saved review reloads and full conversation export were checked. The stale requirement-confirmation message observed there was fixed afterward and checked by DOM replay, not a second live run for that fix. Native clipboard readback, injected failures, replanning, crashes and mobile/accessibility were outside that run's coverage. Its single-run timing was not a latency benchmark.

These earlier runs establish scoped historical execution evidence. They do not establish legal accuracy, real supplier qualification or real message delivery. The 2 December pass establishes the explicitly listed post-refactor browser cases. Existing configured keys supported live calls; the Settings key save/remove flow still lacks its separate restarted-backend browser acceptance.

## Remaining material limitations

- **High — ordinary conversation:** greeting, project-help, procurement definitions and unrelated factual questions were misrouted in the four browser checks above. Add an explicit conversational response path and grounding for project/run questions; the current workflow-only response contract cannot reliably handle these requests.
- **High — research interpretation and completion:** the earlier clinical RFP added “certification or equivalent evidence” wording to a buyer's GDP certification requirement and made an unsupported accreditation/GDP-equivalence inference. On 2 December both clinical and packaging RFPs remained blocked on compliance evidence; packaging supplier notes asserted Ecomark applicability without this review establishing that claim. Citation membership and quotation checks do not prove semantic or legal correctness. Review explicit buyer commitments and jurisdiction-specific applicability against source evidence, then add focused regressions. No correction to those research interpretations is claimed here.
- **High before wider use — identity and operations:** no sign-in, authenticated tenant boundary, encrypted data store, comprehensive trace redaction/retention, distributed run lock or production external-action idempotency. Local permissions, catalog grants and browser interrupt IDs are partial controls.
- **Coverage — recovery acceptance:** fixed-build Chrome rechecks cover observer disconnects through final simulated distribution; the earlier pass covers no-match revision and research-retry/stop behavior. All gate types across OS-process restarts, crashes during fan-out and additional live failure/replan variants remain open. The old clinical test run stranded before the disconnect fix still has a stale running trace; the fix prevents future observer-disconnect loss but does not migrate historical trace states. Do not treat it as an actively progressing run.
- **Coverage — UI and providers:** credential save/remove on a restarted backend, physical mobile devices, full keyboard/screen-reader accessibility and native clipboard readback remain unverified. The 390 × 844 preview check is limited to plan/navigation/composer. Remote Hub contracts and non-default model-provider compatibility need their own acceptance.
- **Coverage — deployment/reproducibility:** no verified remote CI/branch-protection status, fresh transitive dependency installation or immutable deployment artifact is established by the local reports. Check the actual target checkout and remote before publishing.
- **Scope — integrations and memory:** supplier outreach remains simulated; general document ingestion, enterprise retrieval/ERP, cross-conversation preference memory and a universal token-aware prompt budget are not implemented. The [capability inventory](CAPABILITIES.md) and [architecture](ARCHITECTURE.md) define the boundaries.

The immediate planned decision/classification workstream remains in [BUILD_ROADMAP.md](BUILD_ROADMAP.md) and [DECISION_MODELS_PLAN.md](DECISION_MODELS_PLAN.md). No decision-provider adapter, benchmark result or speedup has been delivered.

## Documentation audit — 1 December 2026

Audited the maintained `docs/` collection against source, test declarations and recorded evidence. Removed the superseded implementation-flow guide after preserving its useful observability contract in Architecture; the detailed walkthrough now owns execution tracing. Removed the historical-report folder after retaining useful verification summaries and unresolved limitations in this document. Acceptance requirements and sanitized regression fixtures remain intact. [The documentation index](README.md) identifies each remaining document's purpose and reading order.

Corrected stale validation totals and omitted browser evidence, overly broad context-bounding claims, CLI resume/history guidance, and assumptions that the exported Git checkout was synchronized. Removed repeated future-feature instructions from current-use guides; the decision-model plan remains explicitly planned. Updated source/Markdown references and checked the declared test/function inventory without invoking buyer workflows.

**Project Manager review:** no remaining material documentation gap found in scope after corrections. The reading paths distinguish current behavior, planned work, historical execution and unresolved user-journey limits. The clinical interpretation limitation remains explicitly open.

**Implementation review:** no remaining material source-correspondence defect found in the audited claims. The review compared graph/state/planning, gates, joins, memory projections, CLI/HTTP entry points, catalog metadata and trace behavior; it did not change lifecycle code. Link/anchor, source-symbol, Markdown/JSON and repository integrity checks are documentation checks, not fresh application acceptance. No buyer database, credential, running server, supplier record or exported checkout was modified.
