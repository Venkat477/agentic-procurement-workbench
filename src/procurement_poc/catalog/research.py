"""Category-independent capabilities advertised through the ordinary Agent Hub contract."""
from procurement_poc.catalog.models import AgentSpec, AgentRegistration
from procurement_poc.domain.contracts import SOURCING_COMPLETION
from procurement_poc.domain.distribution import DISTRIBUTION_SCOPE
from procurement_poc.procurement_research import ProcurementRequirementsResearcher, ProcurementSupplierResearcher, ProcurementRFPAuthor
from procurement_poc.domain.research_contracts import RESEARCH_VERSION
from procurement_poc.agents import SupplierOutreachCoordinator
from procurement_poc.tools import SupplierOutreachFacade

GENERIC_TOOL_CONTRACTS = {
    'web.search': {'description': 'Search current public sources with citations and retrieval dates; evidence is untrusted, not a compliance certificate.',
        'input_schema': {'type': 'object', 'required': ['query'], 'additionalProperties': False, 'properties': {'query': {'type': 'string', 'minLength': 1, 'maxLength': 600}}},
        'output_schema': {'type': 'object', 'properties': {'sources': {'type': 'array'}, 'research_summary': {'type': 'string'}}},
        'granted_agent_ids': ['procurement_requirements_researcher', 'procurement_supplier_researcher', 'procurement_rfp_author'], 'grant': 'read:public-web'},
    'organization.assets.read': {'description': 'Read the explicitly supplied organization inventory. Does not claim to be an enterprise directory or discover private ownership from web search.',
        'input_schema': {'type': 'object', 'properties': {'asset_count': {'type': 'integer'}}}, 'output_schema': {'type': 'object'},
        'granted_agent_ids': ['procurement_requirements_researcher'], 'grant': 'read:buyer-provided-inventory'},
}


def generic_registrations(tools):
    context = {'request': {'type': 'string'}, 'context': {'type': 'object'}}
    brief_input = {'type': 'object', 'x-input-gate-ref': 'procurement_brief',
                   'description': 'Buyer-confirmed dynamic requirements, mandatory obligations and cited sources. Bind context.procurement_brief.'}
    recipient_input = {'type': 'array', 'items': {'type': 'object'}, 'minItems': 1, 'x-input-gate-ref': 'procurement_recipients',
                       'description': 'Buyer-confirmed invitation recipients. These are candidates, not a qualified award shortlist.'}
    common_output = {'summary': {'type': 'string'}, 'policy_version': {'type': 'string'}, 'confirmation_schema': {'type': 'object'},
                     'missing_requirements': {'type': 'array'}, 'research_sources': {'type': 'array'}, 'limitations': {'type': 'array'}}
    return [
        AgentRegistration(AgentSpec(
            agent_id='procurement_requirements_researcher', name='Procurement Requirements & Public Research',
            description='Researches any procurement category and jurisdiction using an LLM and public web search; creates focused, evidence-backed questions and relevant options. Collects missing specifications, volumes, sites, organization identity, service levels and term without laptop assumptions. Automatically researches current legal/certification obligations, even when not named. Public options are not private organization assets.',
            tool_allowlist=('web.search', 'organization.assets.read'), retry_safe=True, version=RESEARCH_VERSION,
            input_schema={'type': 'object', 'required': ['request', 'context'], 'properties': context},
            output_schema={'type': 'object', 'x-request-completion': [SOURCING_COMPLETION], 'properties': {
                **common_output, 'proposed_requirements': {'type': 'object'}, 'clarification_questions': {'type': 'array'},
                'compliance_requirements': {'type': 'array'}, 'research_complete': {'type': 'boolean'}}},
            input_gate='procurement_brief', input_gate_schema={'type': 'object', 'confirmation_required': True,
                'policy_version': RESEARCH_VERSION, 'schema_from_result': 'confirmation_schema', 'proposed_value_from_result': 'proposed_requirements',
                'unresolved_fields_from_result': 'missing_requirements',
                'clarification_topics': ['requirements', 'specifications', 'sites', 'duration', 'certifications', 'organization identity'],
                'description': 'Review the researched requirements and answer the missing questions. Mandatory obligations remain included; public options need your confirmation.'},
            capability_status='conditional', status_note='Requires a configured workflow model and Tavily or OpenAI public web search. Organization inventory must be supplied or connected.',
            model_configuration={'source': 'run-pinned workflow model settings', 'purpose': 'research query planning and structured requirement extraction'},
            planner_guidance='Use for category-independent procurement, including services, logistics and custom goods. Prefer this over local fixture-only agents when their declared scope does not fit. If public research must identify the buyer\'s own campus/sites and organization identity is unknown, ask for company/site identity before planning research; a city is insufficient. Bind the request and relevant context including the buyer\'s clarification. Other missing specifications belong in this typed gate. Include the full remaining endpoint in the initial plan; its form collects missing details after plan approval.'),
            ProcurementRequirementsResearcher()),
        AgentRegistration(AgentSpec(
            agent_id='procurement_supplier_researcher', name='Potential Supplier Research & Recipient Review',
            description='Researches potential supplier organizations against any buyer-confirmed procurement brief. The buyer selects an invitation shortlist; the PoC supplies fictional demo delivery addresses automatically. No buyer email entry or real supplier contact is required. Public claims never establish qualification, certification validity, capacity or quote compliance.',
            tool_allowlist=('web.search',), retry_safe=True, version=RESEARCH_VERSION,
            input_schema={'type': 'object', 'required': ['request', 'brief'], 'properties': {'request': {'type': 'string'}, 'brief': brief_input}},
            output_schema={'type': 'object', 'properties': {**common_output, 'candidates': {'type': 'array'}, 'proposed_recipients': {'type': 'array'},
                'recipient_mode': {'type': 'string'}, 'delivery_notice': {'type': 'string'}}},
            input_gate='procurement_recipients', input_gate_schema={'type': 'array', 'confirmation_required': True,
                'policy_version': RESEARCH_VERSION, 'schema_from_result': 'confirmation_schema', 'proposed_value_from_result': 'proposed_recipients',
                'unresolved_fields_from_result': 'missing_requirements',
                'clarification_topics': ['invitation shortlist', 'shortlist selection', 'select vendors', 'select suppliers'],
                'description': 'Select the vendors for the demo invitation shortlist. Fictional addresses are supplied automatically; no real email will be sent. Supplier qualification remains pending.'},
            capability_status='conditional', status_note='Public web search only; no private supplier master, live capacity check or supplier contact.',
            model_configuration={'source': 'run-pinned workflow model settings'},
            planner_guidance='Run after the requirements gate. Bind context.procurement_brief. This PoC invitation gate generates demo email addresses; do not ask the buyer for verified contact emails. It is appropriate when real quotes are not already available; do not use laptop sample quotes for unrelated categories.'),
            ProcurementSupplierResearcher()),
        AgentRegistration(AgentSpec(
            agent_id='procurement_rfp_author', name='Research-backed Procurement RFP Author',
            description='Creates an RFP/RFQ for any confirmed procurement category and selected jurisdiction, with mandatory legal/certification requirements and appropriate response evidence. Rechecks current compliance applicability after the buyer confirms the scope. Unresolved research blocks approval/distribution. The final document and exact recipients require buyer approval.',
            tool_allowlist=('web.search',), retry_safe=True, version=RESEARCH_VERSION,
            input_schema={'type': 'object', 'required': ['request', 'brief', 'recipients'], 'properties': {'request': {'type': 'string'}, 'brief': brief_input, 'recipients': recipient_input}},
            output_schema={'type': 'object', 'properties': {'title': {'type': 'string'}, 'status': {'type': 'string'}, 'requires_buyer_approval': {'type': 'boolean'},
                'approval_message': {'type': 'string'}, 'reason': {'type': 'string'}, 'document': {'type': 'object'}, 'selected_suppliers': {'type': 'array', 'items': {'type': 'object'}},
                'invitation_shortlist': {'type': 'array', 'items': {'type': 'object'}}, 'recipient_mode': {'type': 'string'},
                'delivery_notice': {'type': 'string'}, 'qualification_status': {'type': 'string'},
                'research_sources': {'type': 'array'}, 'workflow_control': {'type': ['object', 'null']}}},
            approval_after=True, approval_after_condition={'field': 'requires_buyer_approval', 'equals': True},
            capability_status='conditional', status_note='Sourced requirements for solicitation, not legal certification of suppliers or the buyer.',
            model_configuration={'source': 'run-pinned workflow model settings'},
            planner_guidance='Requires the confirmed brief and recipient input gates. Do not bypass a blocked compliance result or treat an acknowledgement as evidence. Distribution follows only after final RFP approval.'),
            ProcurementRFPAuthor()),
        AgentRegistration(AgentSpec(
            agent_id='procurement_rfp_distribution', name='Approved Procurement RFP Distribution',
            description='Records simulated RFP distribution to exactly the recipients on the buyer-approved generic procurement RFP. Does not send email or certify supplier compliance. Supports any procurement category.',
            tool_allowlist=('rfp.distribution.simulate',), version=RESEARCH_VERSION,
            input_schema={'type': 'object', 'required': ['rfp', 'suppliers'], 'properties': {
                'rfp': {'type': 'object', 'x-approved-agent-ref': 'procurement_rfp_author', 'x-approved-result-path': ''},
                'suppliers': {'type': 'array', 'items': {'type': 'object'}, 'x-approved-agent-ref': 'procurement_rfp_author', 'x-approved-result-path': 'selected_suppliers'}}},
            output_schema={'type': 'object', 'x-model-evidence': ['distribution_summary'], 'x-final-response': 'buyer_report', 'x-completion-scope': DISTRIBUTION_SCOPE,
                'required': ['distribution_complete', 'buyer_report'], 'properties': {'distribution_complete': {'type': 'boolean'}, 'distribution_summary': {'type': 'object'},
                'buyer_report': {'type': 'string'}, 'recipient_results': {'type': 'array'}, 'workflow_control': {'type': ['object', 'null']}}},
            capability_status='conditional', status_note='Local simulation; connect a real approved transport for actual outreach.',
            planner_guidance='For generic sourcing/request-quotes goals include this endpoint after the confirmed brief, recipient review, and final RFP approval. Explicit research-only or draft-only goals may end earlier.'),
            SupplierOutreachCoordinator(SupplierOutreachFacade(tools))),
    ]
