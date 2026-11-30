# Usage and demonstration guide

Use [Setup](SETUP.md) first. Screens are Chat, Agent Hub, Model settings and History. Agent Hub descriptions/guidance are editable local profiles; schemas, lifecycle eligibility, tool grants and approval gates remain catalog-controlled.

## Sample laptop journey

1. Enter the laptop request from the [README](../README.md).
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

## Structured context

The advanced chat input accepts a JSON object, not file uploads. A relevant supplied inventory can inform site options:

```json
{
  "organization_name": "Example Organization",
  "organization_assets": [
    {"id": "SITE-01", "name": "Example warehouse", "type": "warehouse", "country": "India"}
  ]
}
```

At most 100 relevant inventory records are accepted. The list may be incomplete; no enterprise directory or live availability service is connected. A city or a public hospital list is not proof of the buyer's sites. Editable tenant fields do not authenticate the buyer or authorize data access.

## What a reviewer should inspect

Review the declared plan, confirmed requirements, evidence gaps, exclusions, proposed recipients, exact final document and simulation notice. Open traces to inspect model/tool behavior when necessary, remembering they can contain full input data. Use the [current review](PROJECT_REVIEW.md) and [acceptance matrix](E2E_ACCEPTANCE_SPEC.md) to separate deterministic evidence from unexecuted live/browser journeys.
