# Immediate plan: TypeSafe / Jev or OpenAI decision models

**Priority: P0 — next implementation workstream. Status: planned, not integrated.** The objective is to reduce the time spent on decision and classification tasks throughout procurement workflows. Review every such task, integrate a provider-neutral decision interface, and route suitable bounded judgments to **TypeSafe / Jev or OpenAI Decisions**. Select the provider per task from measured quality, latency and cost; neither is currently connected as a decision provider. Existing OpenAI workflow-model and search configuration is separate.

This is a project-wide task inventory, not a proposal to turn every deterministic branch into a model call. Exact calculations and application controls stay in code. The existing planner/research model remains available for open-ended reasoning, structured content generation and cases the decision model cannot resolve. No speedup has been measured in this PoC yet.

## Provider candidates

- **TypeSafe / Jev:** accepts state and typed questions, including choices, scores and truth estimates, returning structured results. [Official introduction](https://docs.typesafe.ai/introduction).
- **OpenAI Decisions:** supports predicate, choice and score answers for bounded questions. Its guide distinguishes these from custom structured output generation and tool calls, which use other model interfaces. [Official Decisions guide](https://developers.openai.com/api/docs/guides/decisions).

The two official references were rechecked on 1 December 2026 during the documentation audit. Confirm supported model versions, SDK/API contracts, account access and pricing when implementing. Vendor latency claims are not procurement-workflow benchmarks.

## Scope: inventory all decisions and classifications

The first deliverable is a call-site inventory assigning each decision to deterministic code, a decision-model candidate, general-model reasoning, or a buyer decision. Record the reason for each assignment; do not leave unexamined classification tasks outside the inventory.

| Task family | Candidate bounded judgment | Existing owner / constraint |
|---|---|---|
| Request understanding and routing | Procurement category, sourcing versus research/draft intent, scope ambiguity and candidate capability relevance | `catalog/scope.py`, catalog metadata and workflow planning. Labels may inform selection only among permitted agents; fixed scope/grant checks still decide eligibility. |
| Requirement intake and clarification | Missing versus conflicting information, requirement type, whether a focused question is needed | `procurement_research/requirements.py`, intake profiles and typed forms. Preserve confirmed values and explicit units/comparators; field presence and schema validation stay deterministic. |
| Evidence triage | Relevance of retrieved text, whether evidence addresses a specific question, whether more research is needed | Research/evidence helpers. Source membership, exact quotations, provenance and unresolved-gap checks remain mandatory. A positive judgment does not verify a certificate or establish legal truth. |
| Supplier categorization | Primary provider, specialist component or unconfirmed service role | `domain/research_contracts.py`, `domain/supplier_fit.py`, supplier research. Retain supporting evidence, deliberate recipient selection and buyer review; this is not automated supplier qualification. |
| Requirement purpose and review stage | Legal requirement, buyer requirement, recommendation or unclassified; before-RFP versus supplier-response evidence | `domain/requirement_policy.py`, RFP evidence/reconciliation. Models cannot waive unresolved applicability, invent buyer commitments or downgrade established mandatory requirements. |
| Workflow outcome and recovery | `continue`, `complete`, `replan` or `ask_user`; technical recovery versus missing buyer facts | `workflow/outcomes.py` and recovery paths. Completion barriers, retry-safe metadata, approved work and changed-plan approval remain enforced. |
| Other semantic decision sites | Additional boolean, enum, relevance, rubric or routing judgments found during the inventory | Assign a task contract and evaluation owner before migration. Do not replace deterministic arithmetic, TCO/eligibility scoring, schema checks, scheduling or human approval with probabilistic decisions. |

Full DAG generation, binding generation, RFP text, explanations and buyer questions are not bounded-label outputs. In particular, `OutcomeAssessment` also needs a reason, optional question and step references: a decision label alone cannot replace that contract. Keep those fields on the existing validated path or assemble them from registered evidence/templates, using the general model when generation is needed. Measure whether this decomposition actually removes latency rather than adding another model round trip.

## Planned integration and rollout

1. **Inventory and baseline.** Record task IDs, current owner/call count, input/output contract, representative examples, accuracy/error severity and p50/p95 latency. Include laptop, packaging and clinical-logistics examples, ambiguity, unsupported categories and failures. Separate model time from buyer waiting time and external search time.
2. **Common adapter and configuration.** Add provider adapters behind one typed decision interface. Define allowed labels, evidence references, task/prompt version, provider/model version, optional probability/confidence fields, abstention and fallback reason. Do not assume confidence values are calibrated or equivalent across providers. Planned Settings controls must distinguish the decision provider from the workflow model and search provider; no such controls exist today.
3. **Safe decision handling.** Validate results against the task contract and current evidence. Calibrate per-task thresholds on held-out examples. Unknown labels, ambiguous evidence, refusal, missing credentials, provider errors and timeouts take a bounded fallback to the existing model path or explicit buyer clarification. Never auto-approve, silently complete, waive policy or repeat an unsafe action to hide a failed decision call.
4. **Shadow evaluation.** Compare decisions against reviewed labels and the existing path without allowing shadow output to change workflow state or approvals. Batch independent questions over shared evidence where supported; dependent questions wait for their prerequisites. Set a latency budget so fallback cannot create an unbounded retry chain.
5. **Measured activation.** Enable only task/provider combinations that meet their quality and latency criteria, behind per-task switches with immediate rollback. Keep unqualified tasks on their current path. Roll out all eligible decision/classification tasks after evidence supports each migration.

Version task contracts and provider/model selection for reproducible traces and resume. Persist validated decisions with the relevant step generation/evidence identity; do not recompute an already applied routing choice just because a process resumes or Settings changed. Re-evaluate only on explicit invalidation/new evidence, preserving approval and side-effect rules.

## Credentials, data and observability

OpenAI integration should use the existing credential resolver, subject to a separate Decisions capability/connection check. TypeSafe needs its own explicitly configured credential; an OpenAI key must never be sent to TypeSafe. Keep credentials outside prompts, checkpoints, trace payloads and Git. Add only non-secret provider/task settings to run metadata. Review the additional provider data flow before enabling it, and send the minimum request/evidence needed for each judgment.

Trace task ID, provider/model/task version, validated output, available probability/confidence, evidence references, elapsed time, token/cost availability, abstention and fallback. Distinguish shadow, decision and general-model calls, including failures, without double-counting usage. Missing usage/cost values stay unknown. This instrumentation and the provider controls are planned work, not current trace fields or UI features.

## Acceptance and completion

- Publish the complete decision inventory, labelled benchmark and per-task provider comparison. Threshold tuning and final evaluation use separate data; include negative, ambiguous, adversarial and abstention cases.
- Run existing regressions plus adapter, fallback, credential-isolation, batching and checkpoint/resume cases. No model output may weaken contracts, evidence requirements, deterministic calculations or buyer approval.
- Benchmark p50/p95 decision latency, model-call count, total active workflow time, fallback rate, classification quality by class, severe false decisions and cost where available. Compare the same inputs/concurrency and include fallback overhead. Agree numerical promotion thresholds before evaluating the held-out set; enable a task only when it meets those thresholds and shows a measured latency benefit.
- Exercise affected browser and live-provider journeys separately. Confirm disabled/unavailable provider behavior, same-run recovery, changed-plan approval and rollback. The existing runtime checks summarized in [Project Review](PROJECT_REVIEW.md) do not cover this future integration.

Detailed future checks are tracked as [E2E-18](E2E_ACCEPTANCE_SPEC.md#e2e-18--decision-model-routing-planned). No adapter, decision-provider configuration, benchmark dataset or live decision-model acceptance is delivered by this documentation change.
