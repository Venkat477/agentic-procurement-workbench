# Live laptop sourcing journey — 30 November 2026

**Outcome: the desktop Chrome journey completed through approved, simulated RFP distribution.** This used the configured OpenAI `gpt-4.1-mini` model and real local workflow, checkpoint, quote/history and trace implementations. Suppliers and procurement evidence came from the sample corpus. No supplier email, portal submission, purchase order or fulfillment occurred.

| Reference | Value |
|---|---|
| Request | Source 500 developer laptops for Hyderabad & Bangalore delivered within 30 days |
| Run | `d3158dfb-3732-44df-9696-049588ef6ad2` |
| Conversation | `3c451706-2e9f-4232-981e-4c30eed78460` |
| Local application | `http://127.0.0.1:8000/` |
| Process build / UI API | `9d2a41e361f17266` / `2` |
| Start → finish, India time | 13:19:12 → 13:22:25, 30 November 2026 |
| Elapsed | 192.97 seconds, including human review and browser inspection |
| Stored activity | 165 events, IDs 5912–6076; 21 agent invocations; 24 tool calls |
| Model usage | 8 calls: one planner call and seven outcome reviews; 54,929 input + 2,333 output = 57,262 tokens |
| Model timing / cost | 37.74 seconds cumulative model latency; cost unavailable because the trace has no configured estimates |

These timings describe this run, not a performance benchmark. The last `workflow_completed.duration_ms` measures only the final resumed segment, not the entire journey. The process build identifies the running backend; static UI files can change without restarting it. The exact pre-fix UI bundle hash is recorded in local `metadata.json`.

## Journey and evidence

| Stage | Browser observation and action | Stored evidence |
|---|---|---|
| Request and plan | Started a new conversation, submitted the example, inspected the seven-step graph, reloaded the pending review, then approved the restored plan | Plan paused at 5921; approval 5924 precedes every agent/tool invocation |
| Confirm requirements | Required fields were visible. Submitting them empty showed inline feedback and focused the missing field without advancing. Supplied standard profile, 8 cores, Linux and GPU optional; confirmed 32 GB RAM, 1 TB SSD, 3-year warranty, 500 laptops and 30-day delivery | Input gate at 5934; accepted input at 5938. All values and the 50/25/25 cost/delivery/history rubric survive into the final RFP |
| Discover and extract | Progress distinguished 15 discovered suppliers/quotes from qualified suppliers; quote facts appeared during processing | 15 distinct extraction workers completed; join 6012 precedes evaluator start 6018 |
| Compare and shortlist | Opened the all-15-quote checklist with requirements, quoted values, Pass/Fail/Review and citations. Reviewed three qualified offers. Opened History and returned to the same saved shortlist gate | Shortlist gate at 6038; approval 6041 precedes RFP drafting 6047. Missing evidence remains distinct from failed requirements |
| Review final RFP | Inspected requirements, rubric, policy references and three demo recipients. Reloaded the pending final review and approved simulated distribution | RFP gate at 6056; approval 6059 precedes outreach start 6065 |
| Complete | Opened Distribution details; saw one receipt per approved recipient and explicit no-email/no-order wording | Three unique simulated receipts; approved document digest and exact vendor IDs/addresses match. Completion at 6075 and final result at 6076 |
| History and export | History showed Completed and 165 events. Copy entire conversation trace reported one run and 165 events. Reopened saved progress in Chat and reloaded; completed result restored | Read-only HTTP export exactly equals the captured SQLite run metadata and all stored event payloads. Native clipboard contents were not independently read back |

All four pauses resumed the same run. Each non-fan-out agent executed once; the quote extractor executed once per each of the 15 items. No recorded failure, repair or replan occurred. The final response uses the deterministic distribution report; this run did not require a separate model synthesis call.

The seven selected capabilities, in dependency order, were purchasing requirements, supplier/history discovery, parallel quote extraction, compliance and cost evaluation, shortlist advice, RFP drafting, and supplier outreach. The planner selected the graph; deterministic checks and buyer approval controlled execution.

| Approved sample recipient | Vendor ID | Simulated receipt suffix |
|---|---|---|
| Quasar Computing | VND-301 | `:0` |
| Alpine Systems | VND-302 | `:1` |
| Northstar Compute | VND-304 | `:2` |

All receipt IDs have prefix `05d17683-72c9-4add-b564-827e793c7728`. Their status is `simulated_not_sent`. Qualification here means passing this example's confirmed rules against synthetic evidence; it is not real supplier qualification.

## Review finding and fix

**Medium — stale requirement guidance after confirmation, fixed.** Immediately after accepted input event 5938, the completed requirements row still said “4 details need your confirmation.” Its summary reused the original agent response even though the saved buyer input had been accepted. This could make a buyer think confirmation failed.

`web/buyer-experience.js` now updates that row on accepted input. Confirmation survives a repeated completion event, resets with a new step generation, ignores explicitly older generations, and creates no row for an unknown step. Generic requirements research retains its unresolved-compliance warning. Original result payloads and backend state are not changed.

The regression test failed on the old message and passes after the fix. The live journey above ran before this presentation fix; the updated frontend was checked with the actual recorded event stream in the DOM harness. A second fresh live journey was not run solely for this copy change.

Both [Procurement PoC Project Manager](../skills/procurement-poc-project-manager/SKILL.md) and [Procurement PoC Review](../skills/procurement-poc-review/SKILL.md) were applied again after the fix. Product review found no further material gap in the exercised laptop happy path. Implementation review checked summary state, generation handling, duplicate events, preservation of research warnings, unchanged result payloads, approval ordering, exact receipts, and full-export parity. No confirmed in-scope defect remains in those inspected paths. This frontend change does not alter graph edges, scheduling, gates or checkpoint contents.

## Verification and coverage

| Check | Result |
|---|---|
| `PYTHONPATH=src .venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -v` | 165 passed |
| `HAPPY_DOM_PATH=… node --test tests/ui/buyer_experience.mjs` | 32 passed, including the new confirmation-progress regression |
| `PROCUREMENT_REPLAY_TRACE=… HAPPY_DOM_PATH=… node --test --test-name-pattern='Recorded' tests/ui/buyer_experience.mjs` | Both selected cases passed, including all five saved stages of this 165-event live trace |
| Captured trace assertions | 16 passed: ordering, complete fan-out, same-run resumes, no duplicate execution, preserved requirements/rubric, approved document/recipient receipts, completion and exact HTTP export parity |
| `scripts/build_web.py --check`, `scripts/check_repository.py`, `node --check` for the 12 served scripts | Passed: bundle parity, syntax, local Markdown links and known credential signatures |
| `PYTHONPATH=src .venv/bin/python scripts/validate_vendor_data.py` | Passed: 16 vendors, 16 quote records, 67 history transactions and 500 spend rows |

This run exercises the happy-path portions of E2E-05–08, E2E-11–12 and E2E-14–16. It does **not** establish full acceptance of every variant under those IDs. Not exercised live: rejected approvals, model/network failures, dropped streams, changed-plan approval/replanning, no-match recovery, stop/retry, concurrent resumes, OS-process restart/crash, mobile/zoom/screen-reader behavior, or clipboard-denial fallback. Several have deterministic coverage; that is separate evidence. Packaging, clinical logistics, public-source/legal accuracy, real supplier integrations and production authentication remain outside this laptop run.

## Local evidence and how to inspect it

Raw records remain outside Git under `.data/live_e2e/d3158dfb-3732-44df-9696-049588ef6ad2/`:

- `full-trace.json`: full captured SQLite run with unabridged ordered event payloads.
- `conversation-export.json`: response from the UI's full conversation export endpoint.
- `01-plan-review.json`, `02-requirements.json`, `03-comparison-running.json`, `04-rfp-review.json`, `05-completed.json`: saved review stages. Despite its filename, stage 03 is the paused shortlist review.
- `metadata.json`: test request, model/browser scope and pre-fix bundle fingerprint.
- `replay-events.json`: the same event payloads in the DOM replay harness format.
- `verify_evidence.py` and `trace-verification.json`: repeatable read-only assertions and their results.

To follow the flow, read `runs[0].events` in event-ID order. Start with each `workflow_result` to see the five buyer-visible stages, then inspect the `plan_approval_granted`, `external_input_received`, `approval_granted`, `agent_started/completed` and `tool_started/completed` events between them. The final result's `data.outputs` contains each capability's result, the approved RFP and receipt details. Export includes saved prompts and responses; share only after reviewing the content.

In the application, open **History**, select this conversation or paste its ID, and choose **Copy entire conversation trace**. The export action reads saved data; it does not resume or approve the workflow.
