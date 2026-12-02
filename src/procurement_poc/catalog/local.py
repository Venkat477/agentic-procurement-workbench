"""Compose registered runtimes from the fixed local catalog contracts."""
from __future__ import annotations

from procurement_poc.agents import (
    AwardAdvisor,
    ComplianceTCOEvaluator,
    ContextMemoryCompactor,
    ProcurementSpendAnalyst,
    OfflineSOPIngestionAgent,
    RFPPolicyArchitect,
    SOPRequirementsAnalyst,
    VendorDiscoveryHistoryAnalyst,
    SupplierOutreachCoordinator,
    VendorResponseIntake,
    SpendNL2SQLAnalyst,
    VendorBidExtractor,
    VendorQuoteFileExtractor,
)
from procurement_poc.catalog.models import AgentSpec
from procurement_poc.catalog.research import generic_registrations
from procurement_poc.domain.contracts import (
    SUPPLIER_HISTORY_ITEM,
    SUPPLIER_HISTORY_INPUT,
    SHORTLIST_DECISION_SCHEMA,
    SOURCING_COMPLETION,
    LAPTOP_FIXTURE_SCOPE,
)
from procurement_poc.domain.reporting import SHORTLIST_SCOPE
from procurement_poc.domain.distribution import DISTRIBUTION_SCOPE
from procurement_poc.tools import (
    DemoTools,
    EvaluationFacade,
    ProcurementSpendFacade,
    QuoteExtractionFacade,
    RFPPolicyFacade,
    SOPRequirementsFacade,
    SpendAnalyticsFacade,
    SupplierHistoryFacade,
    SupplierOutreachFacade,
)
from procurement_poc.catalog.models import AgentRegistration
from procurement_poc.catalog.contracts import QUOTE_RECORD_SCHEMA, EXTRACTED_BID_SCHEMA, FILE_EXTRACTED_BID_SCHEMA


def local_registrations() -> list[AgentRegistration]:
    """Build the local catalog. Replace this factory with an authenticated hub client in deployment."""
    tools = DemoTools()
    registrations = [
        AgentRegistration(
            AgentSpec(
                agent_id="sop_requirements_analyst",
                retry_safe=True,
                name="SOP Requirements Analyst",
                tool_allowlist=("sop.requirements.extract",),
                description=(
                    "Laptop sample fixture only: retrieves the seeded laptop SOP, extracts values with source evidence, and identifies missing or conflicting fields. Do not select for other procurement categories; use Procurement Requirements & Public Research. "
                    "It pauses for the buyer to confirm or correct the proposed requirement object before dependent drafting or calculations proceed. "
                    "Never fills a missing policy value by guessing."
                ),
                input_schema={"type": "object", "x-request-scope": LAPTOP_FIXTURE_SCOPE, "properties": {"request": {"type": "string"}, "context": {"type": "object"}}, "required": ["request", "context"]},
                output_schema={"type": "object", "x-request-completion": [SOURCING_COMPLETION], "properties": {"policy_version": {"type": "string"}, "proposed_requirements": {"type": "object"}, "requirement_types": {"type": "object"}, "confirmation_schema": {"type": "object"}, "missing_requirements": {"type": "array"}, "clarification_questions": {"type": "array", "items": {"type": "string"}}, "conflicts": {"type": "array"}, "evidence": {"type": "array"}}},
                trust_zone="internal_policy_read",
                input_gate="confirmed_requirements",
                input_gate_schema={
                    "type": "object",
                    "confirmation_required": True,
                    "policy_version": tools.policy_version,
                    "schema_from_result": "confirmation_schema",
                    "unresolved_fields_from_result": "missing_requirements",
                    "clarification_topics": ["technical requirements", "sourcing specifications", "delivery constraints", "SOP requirements"],
                    "proposed_value_from_result": "proposed_requirements",
                    "description": "Review the SOP excerpts, resolve any conflicts or missing values, and confirm or correct the proposed requirements before drafting the RFP.",
                },
                version=tools.policy_version,
                capability_status="available",
                planner_enabled=True,
                status_note="The local policy adapter covers the seeded laptop SOP; missing or conflicting requirements are returned for buyer clarification.",
            ),
            SOPRequirementsAnalyst(SOPRequirementsFacade(tools)),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="rfp_policy_architect",
                retry_safe=True,
                name="RFP & Policy Architect",
                tool_allowlist=("policy.search", "msa.lookup"),
                description="Local laptop sample-policy template: prepares a final RFP from buyer-confirmed laptop requirements, disclosed evaluation criteria, and the approved vendor shortlist. Its buyer approval gate must clear before supplier distribution. For other categories use Research-backed Procurement RFP Author.",
                input_schema={"x-request-scope": LAPTOP_FIXTURE_SCOPE, "type": "object", "properties": {"request": {"type": "string"}, "context": {"type": "object"}, "confirmed_requirements": {"type": "object", "description": "HITL-confirmed requirements and evidence-backed constraints.", "x-input-gate-ref": "confirmed_requirements"}, "selected_suppliers": {"type": "array", "items": {"type": "object"}, "description": "The quote-verified, buyer-approved shortlist from an approval-gated Award Advisor in this workflow, or from a persisted buyer-approved Award Advisor result during a replan of the same sourcing effort. Required whenever Supplier Outreach Coordinator is in the workflow; omit only for an RFP draft-only request. Bind to shortlist_recipients, never to unapproved memory or Vendor Discovery candidates.", "x-approved-agent-ref": "award_advisor", "x-approved-result-path": "shortlist_recipients", "x-required-when-agent-selected": ["supplier_outreach_coordinator"]}}, "required": ["request", "context", "confirmed_requirements"]},
                output_schema={"type": "object", "properties": {"title": {"type": "string"}, "status": {"type": "string"}, "requires_buyer_approval": {"type": "boolean"}, "approval_message": {"type": "string"}, "reason": {"type": "string"}, "requirements": {"type": "string"}, "confirmed_requirements": {"type": "object"}, "policy_evidence": {"type": "array"}, "msa_reference": {"type": "object"}, "evaluation_rubric": {"type": "object"}, "selected_suppliers": {"type": ["array", "null"], "items": {"type": "object"}}, "document": {"type": "object"}}},
                trust_zone="internal",
                approval_after=True,
                approval_after_condition={"field": "requires_buyer_approval", "equals": True},
                capability_status="available",
                planner_enabled=True,
                status_note="Laptop sample-policy template. Use Research-backed Procurement RFP Author for other categories or live jurisdiction research.",
                planner_guidance=(
                    "For a goal that evaluates current quotes, shortlists vendors, and then distributes an RFP, place this agent after Award Advisor and bind selected_suppliers to its approved shortlist_recipients. Only a replan of an existing sourcing effort may use a prior Award Advisor result, and only when the same-conversation trace store confirms the buyer approval event; a new workflow run must include its own approved source. Never treat ordinary conversation memory as approval provenance. Do not bind Vendor Discovery candidates. "
                    "This creates a buyer approval checkpoint after the shortlist and a separate checkpoint after the final RFP, before outreach. "
                    "If the bound shortlist is empty, return the no-qualified-suppliers result and do not prepare an RFP for distribution."
                ),
            ),
            RFPPolicyArchitect(RFPPolicyFacade(tools)),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="vendor_discovery_history_analyst",
                retry_safe=True,
                name="Vendor Discovery & Transaction History Analyst",
                tool_allowlist=("vendor.history.search",),
                description=(
                    "Laptop sample fixture only: searches vendor history and the local sample quote-file catalog for candidates matching the buyer-confirmed category and delivery regions. "
                    "Returns a historical-performance ranking using the buyer-confirmed rubric factors, plus suppliers and quote_file_id descriptors for matching quote files. "
                    "The history ranking is an invitation prescreen only; the quote extractor and compliance evaluator separately establish whether current offers satisfy the confirmed requirements. "
                    "Use this when sourcing from available vendor quotes/history. It does not send an RFP or wait for new supplier responses."
                ),
                input_schema={"type": "object", "x-request-scope": LAPTOP_FIXTURE_SCOPE, "x-context-read-paths": ["confirmed_requirements.category", "confirmed_requirements.locations", "confirmed_requirements.evaluation_rubric.history_factor_weights", "category", "locations"], "properties": {"request": {"type": "string"}, "context": {"type": "object"}, "confirmed_requirements": {"type": "object", "description": "Buyer-confirmed category and delivery scope from the SOP HITL gate.", "x-input-gate-ref": "confirmed_requirements"}}, "required": ["request", "context", "confirmed_requirements"]},
                output_schema={"type": "object", "properties": {"source": {"type": "string"}, "supplier_count": {"type": "integer"}, "suppliers": {"type": "array", "items": SUPPLIER_HISTORY_ITEM}, "historical_ranking": {"type": "array", "items": {"type": "object", "properties": {"vendor_id": {"type": "string"}, "name": {"type": "string"}, "history_rank": {"type": ["integer", "null"]}, "history_score": {"type": ["number", "null"]}, "transaction_count": {"type": "integer"}, "ranking_basis": {"type": "string"}}}}, "candidate_vendor_ids": {"type": "array", "items": {"type": "string"}}, "quote_file_count": {"type": "integer"}, "quote_file_ids": {"type": "array", "items": {"type": "string"}}, "quote_files": {"type": "array", "items": {"type": "object", "required": ["quote_file_id", "vendor_id", "vendor_name", "file_name", "format"], "properties": {"quote_file_id": {"type": "string"}, "vendor_id": {"type": "string"}, "vendor_name": {"type": "string"}, "category": {"type": "string"}, "regions": {"type": "array", "items": {"type": "string"}}, "file_name": {"type": "string"}, "format": {"type": "string"}}}}}},
                trust_zone="tenant_scoped_vendor_analytics",
                capability_status="available",
                planner_enabled=True,
                status_note="Uses synthetic local vendor history and the seeded quote catalog.",
                planner_guidance=(
                    "When the buyer asks to source or shortlist suppliers, use this agent to discover candidates from the available vendor history and matching quote-file catalog; "
                    "do not ask the buyer to provide a supplier list or quote-file IDs. Bind its returned quote_file_ids into Vendor Quote File Extractor fan-out when current offers need evaluation. "
                    "Keep history-based invitation ranking distinct from proof that a current quote satisfies every confirmed requirement."
                ),
            ),
            VendorDiscoveryHistoryAnalyst(SupplierHistoryFacade(tools)),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="supplier_outreach_coordinator",
                version="local-demo-distribution-v2",
                name="Supplier Outreach Coordinator",
                tool_allowlist=("rfp.distribution.simulate",),
                description=(
                    "After the buyer approves the final RFP, records distribution to only the suppliers in the approved shortlist. "
                    "Requires the completed RFP result and shortlisted supplier records; do not bind the full candidate list from vendor discovery. "
                    "The local demo records a simulated dispatch only; a connected Agent Hub can send through real email or vendor-portal tools."
                ),
                input_schema={
                    "x-request-scope": LAPTOP_FIXTURE_SCOPE,
                    "type": "object",
                    "properties": {
                        "rfp": {"type": "object", "description": "Full buyer-approved RFP result envelope from RFP & Policy Architect. Bind to steps.<rfp_step>.result (the root), not result.document; the runtime approval receipt is attached to this envelope.", "x-approved-agent-ref": "rfp_policy_architect", "x-approved-result-path": ""},
                        "suppliers": {"type": "array", "description": "Only the buyer-approved shortlist, from the final RFP result. An empty approved shortlist is handled as a no-dispatch outcome.", "x-approved-agent-ref": "rfp_policy_architect", "x-approved-result-path": "selected_suppliers"},
                    },
                    "required": ["rfp", "suppliers"],
                },
                output_schema={"type": "object", "x-model-evidence": ["distribution_summary"], "x-final-response": "buyer_report", "x-completion-scope": DISTRIBUTION_SCOPE, "required": ["distribution_complete", "distribution_summary", "buyer_report"], "properties": {"distribution_complete": {"type": "boolean"}, "distribution_summary": {"type": "object"}, "buyer_report": {"type": "string"}, "recipient_results": {"type": "array", "items": {"type": "object"}}, "rfp_digest": {"type": "string"}, "workflow_control": {"type": ["object", "null"]},"dispatch_id": {"type": ["string", "null"]}, "dispatch_status": {"type": "string"}, "supplier_count": {"type": "integer"}, "recipients": {"type": "array"}}},
                trust_zone="approved_external_action",
                capability_status="conditional",
                planner_enabled=True,
                status_note="Local PoC records a simulated dispatch only; no email or vendor portal is contacted.",
                planner_guidance=(
                    "For a sourcing/procurement request, include this endpoint after shortlist and final RFP approval unless the buyer explicitly limits the scope to a shortlist or draft. A shortlist is an intermediate result for the default sourcing flow. Also select when the buyer explicitly requests RFP distribution. Depend on RFP & Policy Architect and bind rfp to its full approved result root (steps.<rfp_step>.result) and suppliers to its selected_suppliers; "
                    "never use the broader vendor-discovery suppliers list. The preceding agent approval gate must be granted before this step runs. "
                    "If there are no qualified shortlisted suppliers, record no dispatch. In the local PoC this records a simulated dispatch and does not contact suppliers."
                ),
            ),
            SupplierOutreachCoordinator(SupplierOutreachFacade(tools)),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="vendor_response_intake",
                retry_safe=True,
                name="Vendor Response Intake Coordinator",
                tool_allowlist=(),
                description=(
                    "Optional live-response path: after an actual RFP distribution, pauses until the buyer supplies newly received quote records. "
                    "Do not use this gate for the local sample quote corpus; use Vendor Discovery and Quote File Extraction instead."
                ),
                input_schema={
                    "x-request-scope": LAPTOP_FIXTURE_SCOPE,
                    "type": "object",
                    "properties": {
                        "dispatch": {"type": "object", "description": "Distribution receipt from Supplier Outreach Coordinator."},
                        "vendor_quotes": {
                            "type": "array",
                            "minItems": 1,
                            "items": QUOTE_RECORD_SCHEMA,
                            "description": "Received supplier quote records, one item per vendor. Use null for technical fields absent from the quote; enter 0 freight only when shipping is included or free.",
                        },
                    },
                    "required": ["dispatch"],
                },
                output_schema={"type": "object", "properties": {"status": {"type": "string"}, "dispatch_id": {"type": "string"}, "next_input": {"type": "string"}}},
                trust_zone="buyer_supplied_external_data",
                input_gate="vendor_quotes",
                capability_status="conditional",
                planner_enabled=True,
                status_note="Use only for new supplier responses supplied by the buyer; the seeded quote corpus has its own extraction path.",
                planner_guidance="Select only when the buyer explicitly wants to intake new supplier responses after RFP distribution. Do not use this gate for the local seeded quote corpus; use vendor discovery and quote-file extraction.",
            ),
            VendorResponseIntake(),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="vendor_bid_extractor",
                retry_safe=True,
                name="Vendor Bid Extractor",
                tool_allowlist=("quote.parse",),
                description="Extracts normalized, evidence-backed fields from one buyer-submitted, untrusted vendor quote record.",
                input_schema={"x-request-scope": LAPTOP_FIXTURE_SCOPE, "type": "object", "properties": {"quote": QUOTE_RECORD_SCHEMA}, "required": ["quote"]},
                output_schema=EXTRACTED_BID_SCHEMA,
                trust_zone="untrusted_external",
                capability_status="conditional",
                planner_enabled=True,
                status_note="For newly submitted quote records; sample corpus files use Vendor Quote File Extractor.",
                planner_guidance="Use only for structured quote records newly submitted by the buyer or Vendor Response Intake. For files already in the local quote corpus, use Vendor Quote File Extractor with fan-out over discovered quote_file_ids.",
            ),
            VendorBidExtractor(QuoteExtractionFacade(tools)),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="vendor_quote_file_extractor",
                retry_safe=True,
                name="Vendor Quote File Extractor",
                tool_allowlist=("quote.file.extract",),
                description=(
                    "Reads one allowlisted heterogeneous quote file selected by vendor discovery. "
                    "Extracts and normalizes vendor, price/pack, currency, hardware specifications, delivery, warranty, freight, and field-level source evidence; preserves missing values and persists the canonical record. "
                    "For sourcing, use for_each over the discovered quote_file_ids list to process files concurrently."
                ),
                input_schema={"x-request-scope": LAPTOP_FIXTURE_SCOPE, "type": "object", "x-fan-out-source": {"agent_id": "vendor_discovery_history_analyst", "result_path": "quote_file_ids", "context_alias": "quote_file_ids"}, "properties": {"quote_file_id": {"type": "string"}}, "required": ["quote_file_id"]},
                output_schema=FILE_EXTRACTED_BID_SCHEMA,
                trust_zone="untrusted_external",
                capability_status="available",
                planner_enabled=True,
                status_note="Supports the seeded JSON, CSV, and labelled-text fixtures; it is not a general PDF, spreadsheet, or OCR parser.",
            ),
            VendorQuoteFileExtractor(QuoteExtractionFacade(tools)),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="compliance_tco_evaluator",
                version="local-demo-evaluator-v3",
                retry_safe=True,
                name="Compliance & TCO Evaluator",
                tool_allowlist=("policy.search", "msa.lookup", "supplier_graph.query", "tco.score"),
                description="Applies deterministic compliance gates and calculates total cost, current delivery, and weighted performance scores using prior vendor transaction history and the RFP's disclosed evaluation rubric.",
                input_schema={"x-request-scope": LAPTOP_FIXTURE_SCOPE, "type": "object", "properties": {"bids": {"type": "array", "minItems": 1, "description": "at least one vendor quote to evaluate"}, "request": {"type": "string"}, "context": {"type": "object"}, "confirmed_requirements": {"type": "object", "description": "Requirements and thresholds approved by the buyer after SOP evidence review.", "x-input-gate-ref": "confirmed_requirements"}, "supplier_history": SUPPLIER_HISTORY_INPUT, "shortlist_size": {"type": ["integer", "null"], "minimum": 1, "description": "Optional top-N size explicitly requested by the buyer. Leave unset when the request does not specify a bounded shortlist."}, "historical_spend_analysis": {"type": "object", "description": "Optional prior approved-spend benchmark. Carry into the report as contextual evidence; do not change the score unless the buyer-confirmed rubric explicitly includes it."}}, "required": ["bids", "request", "context", "confirmed_requirements", "supplier_history"]},
                output_schema={"type": "object", "properties": {"qualification_checklist": {"type": "object"}, "analysis_complete": {"type": "boolean"}, "evaluation_status": {"type": "string"}, "quote_count_evaluated": {"type": "integer"}, "requested_shortlist_size": {"type": ["integer", "null"]}, "award_ready_count": {"type": "integer"}, "hard_constraint_eligible_count": {"type": "integer"}, "unresolved_quote_count": {"type": "integer"}, "no_match_reasons": {"type": "object"}, "historical_supplier_ranking": {"type": "array"}, "ranked_bids": {"type": "array"}, "shortlist": {"type": "array"}, "unscored_bids": {"type": "array"}, "technical_review_bids": {"type": "array"}, "incomplete_bids": {"type": "array"}, "ineligible_bids": {"type": "array"}, "supplier_risks": {"type": "array"}, "historical_spend_analysis": {"type": ["object", "null"]}, "policy_checks": {"type": "object"}}},
                trust_zone="internal_restricted",
                capability_status="available",
                planner_enabled=True,
                status_note="Calculations are deterministic; policy, MSA, and supplier-graph evidence comes from local PoC fixtures unless connected services are configured.",
                planner_guidance=(
                    "Apply confirmed hard requirements and buyer-approved weights using deterministic scoring. "
                    "If the buyer explicitly asks for a bounded top-N or shortlist, bind that requested count to shortlist_size; "
                    "otherwise leave it unset. Do not weaken requirements when fewer quotes qualify."
                ),
            ),
            ComplianceTCOEvaluator(EvaluationFacade(tools)),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="award_advisor",
                version="local-demo-award-v3",
                retry_safe=True,
                name="Award Advisor",
                tool_allowlist=(),
                description="Reports how many quotes were evaluated, hard-constraint eligible, fully qualified, and shortlisted; explains exclusions and each shortlisted supplier's offer and rubric-based ranking. Can pause for buyer approval before downstream RFP drafting.",
                input_schema={"x-request-scope": LAPTOP_FIXTURE_SCOPE, "type": "object", "properties": {"evaluation": {"type": "object"}}, "required": ["evaluation"]},
                output_schema={"type": "object", "x-model-evidence": ["decision_summary"], "x-final-response": "buyer_report", "x-completion-scope": SHORTLIST_SCOPE, "required": ["decision_summary", "buyer_report"], "properties": {"qualification_checklist": {"type": ["object", "null"]}, "decision_summary": SHORTLIST_DECISION_SCHEMA, "buyer_report": {"type": "string", "minLength": 1},"recommendation": {"type": "string"}, "evaluation_status": {"type": "string"}, "quote_count_evaluated": {"type": "integer"}, "hard_constraint_eligible_count": {"type": "integer"}, "qualified_count": {"type": "integer"}, "shortlisted_count": {"type": "integer"}, "not_qualified_quote_count": {"type": "integer"}, "count_note": {"type": "string"}, "shortlist_limit": {"type": ["integer", "null"]}, "technical_review_count": {"type": "integer"}, "commercial_incomplete_count": {"type": "integer"}, "history_unverified_count": {"type": "integer"}, "exclusion_reasons": {"type": "object"}, "no_qualification_explanation": {"type": "string"}, "qualified_suppliers": {"type": "array", "items": {"type": "object"}}, "shortlisted_suppliers": {"type": "array", "items": {"type": "object"}}, "shortlist_recipients": {"type": "array", "items": {"type": "object"}}, "citations": {"type": "array"}, "scorecard": {"type": "array"}, "excluded_quotes": {"type": "array", "items": {"type": "object"}}, "requires_buyer_approval": {"type": "boolean"}, "approval_message": {"type": "string"}, "workflow_control": {"type": ["object", "null"], "properties": {"status": {"type": "string", "enum": ["needs_buyer_input", "resolved"]}, "reason": {"type": "string"}, "question": {"type": "string"}, "resolvable_by_agent_ids": {"type": "array", "items": {"type": "string"}}, "resolves_step_ids": {"type": "array", "items": {"type": "string"}}, "may_be_resolved_by_approval": {"type": "boolean"}}, "required": ["status", "reason", "question", "resolvable_by_agent_ids", "resolves_step_ids", "may_be_resolved_by_approval"], "additionalProperties": False}}},
                trust_zone="internal_restricted",
                approval_after=True,
                approval_after_condition={"field": "requires_buyer_approval", "equals": True},
                capability_status="available",
                planner_enabled=True,
                status_note="Synthesizes the evaluation result; it has no independent award authority or ERP write tool.",
                planner_guidance=(
                    "After Compliance & TCO Evaluator, clearly distinguish hard-constraint eligibility from fully qualified offers that also have complete technical/commercial evidence and verified history. "
                    "Report the qualified count, shortlist count, no-qualification reasons when applicable, and each shortlist offer with its ranking rationale and evidence. "
                    "When further RFP work is requested in this workflow, make RFP & Policy Architect depend on this result and bind its shortlist_recipients output. A prior result may be reused only while replanning an existing workflow, through its runtime-verified approval receipt and only for an unchanged sourcing effort; a new initial plan needs a current-workflow Award Advisor result. "
                    "The declared approval_after checkpoint is buyer approval to proceed to final RFP preparation; it is not an award decision."
                ),
            ),
            AwardAdvisor(),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="spend_nl2sql_analyst",
                retry_safe=True,
                name="Spend NL2SQL Prototype",
                tool_allowlist=("schema.prune", "sql.guard", "spend.read"),
                description="Prototype for planning tenant-scoped queries over a wide spend schema. Its current demo executor returns fixed sample output; use Procurement Historical Spend Analyst for analysis of available transactional spend rows.",
                input_schema={"type": "object", "properties": {"question": {"type": "string"}, "context": {"type": "object"}}, "required": ["question", "context"]},
                output_schema={"type": "object", "properties": {"sql_plan": {"type": "string"}, "preview": {"type": "array"}, "row_count_returned": {"type": "integer"}}},
                trust_zone="tenant_scoped_analytics",
                capability_status="prototype",
                planner_enabled=False,
                status_note="Excluded from workflow planning: the executor returns fixed demo output and is not suitable for factual spend queries.",
                planner_guidance="Do not select for procurement tasks. This is an Agent Hub reference prototype with a fixed demo executor, not a factual analytics capability.",
            ),
            SpendNL2SQLAnalyst(SpendAnalyticsFacade(tools)),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="procurement_spend_analyst",
                retry_safe=True,
                name="Procurement Historical Spend Analyst",
                tool_allowlist=("spend.analyze",),
                description=(
                    "Analyzes tenant-scoped approved procurement transactions for historical spend, unit-spend benchmarks, and monthly trends by canonical vendor ID. "
                    "In sourcing, this is an optional specialist: select it when the buyer asks for prior spend/price benchmarking or when confirmed evaluation requirements call for historical spend context. "
                    "It does not score delivery, product quality, or RFx responsiveness; those remain with Vendor Discovery history and deterministic evaluation."
                ),
                planner_guidance=(
                    "Do not add this agent to every sourcing graph. Use it when the request or buyer-confirmed rubric needs historical spend evidence. "
                    "For a candidate-vendor comparison, depend on vendor discovery, bind its candidate_vendor_ids, and allow this analysis to run alongside quote extraction once discovery completes. "
                    "Pass its result to Compliance & TCO Evaluator as historical_spend_analysis only for explanation/benchmark context; it must not alter deterministic scores unless an explicit buyer-confirmed rubric contains a matching criterion. "
                    "Bind tenant_id from trusted context. Never infer a tenant or fall back to another tenant."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "question": {"type": "string"},
                        "tenant_id": {"type": "string", "minLength": 1, "description": "Tenant identifier from trusted authenticated context."},
                        "category": {"type": "string"},
                        "vendor_ids": {"type": "array", "items": {"type": "string"}, "description": "Optional canonical candidate IDs from Vendor Discovery."},
                    },
                    "required": ["question", "tenant_id"],
                },
                output_schema={
                    "type": "object",
                    "properties": {
                        "source": {"type": "string"},
                        "tenant_id": {"type": "string"},
                        "approved_po_count": {"type": "integer"},
                        "approved_quantity": {"type": "integer"},
                        "approved_spend_usd": {"type": "number"},
                        "average_unit_spend_usd": {"type": ["number", "null"]},
                        "monthly_trend": {"type": "array"},
                        "vendor_benchmarks": {"type": "array"},
                        "limitations": {"type": "array", "items": {"type": "string"}},
                    },
                },
                trust_zone="tenant_scoped_analytics",
                capability_status="conditional",
                planner_enabled=True,
                status_note="Reads synthetic local spend data using context.tenant_id; the local UI does not authenticate that tenant. Its benchmark does not alter award scores by default.",
            ),
            ProcurementSpendAnalyst(ProcurementSpendFacade(tools)),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="context_memory_compactor",
                retry_safe=True,
                name="Context & Memory Compactor",
                tool_allowlist=(),
                description="Compacts oversized request context while preserving active task inputs.",
                input_schema={"type": "object", "properties": {"request": {"type": "string"}, "context": {"type": "object"}}, "required": ["request", "context"]},
                output_schema={"type": "object", "properties": {"compacted_request": {"type": "string"}, "compacted_context": {"type": "object"}, "compacted": {"type": "boolean"}}},
                trust_zone="internal",
                capability_status="prototype",
                planner_enabled=False,
                status_note="Excluded from workflow planning: compaction is not wired into the graph as automatic session middleware.",
                planner_guidance="Do not select as a workflow step. This prototype is not integrated as automatic context-management middleware.",
            ),
            ContextMemoryCompactor(),
        ),
        AgentRegistration(
            AgentSpec(
                agent_id="offline_sop_ingestion",
                name="Offline SOP & Entity Ingestion",
                tool_allowlist=(),
                description="Indexes a supplied SOP and its entities through the offline write path.",
                input_schema={"type": "object", "properties": {"document_name": {"type": "string"}, "content": {"type": "string"}, "tenant_id": {"type": "string"}}, "required": ["document_name", "content", "tenant_id"]},
                output_schema={"type": "object", "properties": {"document": {"type": "string"}, "status": {"type": "string"}, "extracted_entity_count": {"type": "integer"}, "targets": {"type": "array"}}},
                trust_zone="internal_write_path",
                capability_status="prototype",
                planner_enabled=False,
                status_note="Excluded from workflow planning: this is a placeholder and does not parse or index uploaded documents.",
                planner_guidance="Do not select for ingestion tasks. The local implementation is a placeholder, not a working document-ingestion pipeline.",
            ),
            OfflineSOPIngestionAgent(),
        ),
    ]
    registrations.extend(generic_registrations(tools))
    return registrations

