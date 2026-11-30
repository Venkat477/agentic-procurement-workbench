# Usage and demonstration guide

Use [Setup](SETUP.md) first. Screens are Chat, Agent Hub, Settings and History. Settings contains an OpenAI API-key password field, workflow model configuration and Web research setup/status. Save an OpenAI key and use **Save and test**, or rely on the server environment/`.env` fallback. Missing OpenAI configuration blocks new requests before planning and retains the draft with a Settings action. Agent Hub descriptions/guidance are editable local profiles; schemas, lifecycle eligibility, tool grants and approval gates remain catalog-controlled.

Start a **New conversation** to see three example requests: developer laptops, custom shipping boxes and clinical sample logistics. Clicking a card submits its exact requirement and starts planning; agents still wait for plan approval. You can instead type your own requirement, with quantities, locations and constraints in ordinary language. Missing details are collected in the workflow's confirmation forms. The chat composer has no advanced JSON field.

The navigation arrow collapses or expands the sidebar and remembers your preference in this browser. Navigation stays in place while the content scrolls. On narrow screens, expanded navigation overlays the content; select a page, press Escape within navigation, or click outside to close it.

## Sample laptop journey

1. Click the developer-laptops example on the welcome screen or enter the request from the [README](../README.md).
2. Review the actual plan: selected agents, dependencies, parallel waves and declared outcomes. Rejecting it stops execution.
3. Confirm the SOP-derived form. Specify CPU/OS/GPU requirements explicitly; a bare CPU number is ambiguous. Confirm quantities, locations, delivery, warranty and rubric weights. An example or source claim is not a buyer answer.
4. Discovery selects matching records from the synthetic vendor corpus. File extraction can fan out. Evaluation waits for all required results and checks each quote independently.
5. Inspect Pass/Fail/Review findings, price normalization, optional warranty extensions, exclusions, history and ranking. A RAM match alone does not qualify a vendor. Unknown technical/commercial/history values stay unknown.
6. Approve the shortlist if appropriate, then the final RFP and exact recipients. There is no actual contract award despite the historical `award_advisor` identifier.
7. Completion requires one simulated receipt per approved recipient for the approved document. No email is sent. Fewer than a requested top-N is acceptable when the evidence supports fewer candidates.

If no supplier qualifies, review the exclusions and available input-revision action. Do not lower a requirement merely to make the demo pass. The application's lexical matching and synthetic history are not a procurement professional's assessment of real offers.

## Generic research journey

```mermaid
flowchart LR
    Need[Category and buyer request] --> Research[Requirements research]
    Research --> Scope[Buyer confirms scope]
    Scope --> Candidates[Find invitation candidates]
    Candidates --> Select[Buyer selects recipients]
    Select --> RFP[Research final applicability and draft RFP]
    RFP -->|Evidence unresolved| Retry[Saved-details research retry or stop]
    Retry -->|Retry and approve plan| RFP
    RFP -->|Ready| Approve[Buyer reviews exact RFP and recipients]
    Approve --> Simulate[Simulated distribution receipts]
```

The graph can be different when the request is explicitly research-only/draft-only, scope is missing, or permitted capabilities differ. Generic candidates are not the sample laptop corpus and do not receive laptop bid scores.

Yes/No questions use the form's built-in choices. Inventory suggestions are shown only when they match a supplied asset name or identifier; unsupported suggestions are omitted with an explanation. Enter your actual requirements when a field remains unanswered. Omitting a suggestion does not confirm an answer or resolve missing compliance evidence.

### Clinical logistics example

The fixed profile has ten fields. The README request supplies India, telemetry, GDP certification and a strict less-than-24-hour replacement commitment. Those are proposed for buyer confirmation. Five required fields remain:

| Missing input | Synthetic demonstration value only |
|---|---|
| Sample types | Plasma samples |
| Transport temperature | 2–8 °C **only if specified by the actual study protocol** |
| Sites and routes | Fictional Hospital A → Fictional Central Lab B |
| Volume / pickup frequency | 500 samples/month; weekday pickups |
| Contract duration | 12 months |

Handling/commercial notes are optional. The examples are not recommended clinical conditions, known sites or defaults. Do not use patient data. The system preserves units, strict comparators and confirmed values. Other categories derive questions dynamically and have less constrained model behavior.

Supplier research distinguishes potential full-service providers, specialists and unclear coverage. Only a full-service claim with an exact retrieved supporting quote is preselected; buyers can deliberately include other leads. Role evidence does not establish certifications, capacity, price or service performance.

Recipients receive stable fictional `@suppliers.example.test` delivery addresses. Buyers do not need to find real emails. A researched real contact, when supported, stays separate from demo delivery. An email placeholder cannot resolve a compliance gap.

### Understanding RFP conditions

| Classification | Meaning at solicitation time |
|---|---|
| Legal requirement | Applicability needs sufficient research for the confirmed scope; unresolved applicability blocks final approval |
| Buyer requirement | Binding text is projected from actual confirmed specification fields |
| Recommendation | Explicitly optional; unverified advice must not become a mandatory certificate |
| Unclassified | Conservative legacy/uncertain condition; unresolved applicability remains blocking |

Supplier certificates, operating procedures and calibration records are usually requested **with proposals**, not treated as documents the buyer must supply before issuing an RFP. Source availability, legal applicability and supplier qualification are different questions.

An invalid intake citation no longer discards usable buyer fields. Its claim remains locked, visible and unresolved. Final RFP assessment cannot silently omit it. A tentative legal classification can be corrected only through an explicit same-jurisdiction audit link with rationale and exact quoted evidence; final review shows both versions. Established obligations cannot be downgraded. A valid quote proves provenance, not that the model's legal interpretation is correct.

## Clarification, retry and saved history

- A missing/conflicting buyer fact leads to a focused question or typed form. Confirmed values remain available and should not be requested again without a new conflict.
- Malformed model output gets a bounded repair. Exhaustion offers retry with saved details or stop; it is not a business question about relaxing requirements.
- Unresolved RFP applicability gets one focused research pass, then retry/stop with the invitation shortlist retained. A research failure must not be shown as completed agent work.
- Retry/replanning invalidates failed work and its affected descendants, retains current valid context, and returns through plan approval. Repeating a side effect is not automatically assumed safe.
- History reopens current saved approvals and developer traces. Browser reconnect does not automatically replay a resume POST. Use the current gate after a lost connection.
- Reopening a saved run differs from starting a fresh request. A prior completed conversation result does not satisfy a new run's required endpoint/approvals.
- Stopping a run means the requested goal remains incomplete. Approval in this unauthenticated demo is not a legally signed or corporate authorization record.

## Copy a conversation's full trace

Open **History**, select a conversation, and click **Copy entire conversation trace**. The **Conversation ID** field shows the selected ID; paste another conversation ID there to export a conversation outside the recent list. Use the conversation ID, not an individual run ID.

After updating from an older app version, restart the local Python server and reload the page to enable the new export endpoint.

The copied JSON contains every saved run in that conversation, ordered by creation time, and every event in stored event order. It includes full saved prompts, model/tool responses, approvals, errors, usage metadata and workflow results, even when those events have not been loaded or expanded in History. This is a snapshot of persisted data at export time; an active run can add more events afterward. It does not reconstruct activity that was never recorded.

If clipboard access is unavailable, the app shows the complete JSON selected in a read-only text box. Press **Ctrl+C** or **Command+C** to copy it. Review the contents before sharing externally: traces can contain buyer details and source text. Copying does not upload the trace anywhere.

The same read-only export is available at `/api/traces/export?conversation_id=YOUR_CONVERSATION_ID`. Unknown IDs return an error rather than an empty export.

## Structured context through API or CLI

Chat uses ordinary requirement text and the workflow's typed confirmation forms. API callers can pass a JSON object in `context`; CLI callers can use `--context-file` as described in [Setup](SETUP.md#cli-and-api). A relevant supplied inventory can inform site options:

```json
{
  "organization_name": "Example Organization",
  "organization_assets": [
    {"id": "SITE-01", "name": "Example warehouse", "type": "warehouse", "country": "India"}
  ]
}
```

At most 100 relevant inventory records are accepted. The list may be incomplete; no enterprise directory or live availability service is connected. A city or a public hospital list is not proof of the buyer's sites. Editable tenant fields do not authenticate the buyer or authorize data access.

## Planned faster decisions

The immediate P0 plan is to integrate **TypeSafe / Jev or OpenAI Decisions** for suitable routing, classification and workflow-decision tasks. It is not available in the current UI. The intended buyer journey keeps the same requirement confirmation, evidence review and approvals, while evaluated decision tasks use a faster path with fallback when uncertain or unavailable. Latency improvement is an objective awaiting measurement. See [the integration plan](DECISION_MODELS_PLAN.md) for scope and future acceptance.

## What a reviewer should inspect

Review the declared plan, confirmed requirements, evidence gaps, exclusions, proposed recipients, exact final document and simulation notice. Open traces to inspect model/tool behavior when necessary, remembering they can contain full input data. Use the [current review](PROJECT_REVIEW.md) and [acceptance matrix](E2E_ACCEPTANCE_SPEC.md) to separate deterministic evidence from unexecuted live/browser journeys.
