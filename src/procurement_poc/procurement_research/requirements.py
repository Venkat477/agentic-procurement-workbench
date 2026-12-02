"""Buyer intake and research compilation."""
from __future__ import annotations

from copy import deepcopy
from procurement_poc.integrations.model_runtime import model_envelope, buyer_clarifications
from procurement_poc.domain.research_contracts import source_catalog
from procurement_poc.tools import _traced_tool_call
from procurement_poc.domain.intake_profiles import select_intake_profile, profile_instructions, intake_response_schema, compile_profiled_brief
from procurement_poc.procurement_research.base import ResearchCapability, PUBLIC_RESEARCH_RULES


class ProcurementRequirementsResearcher(ResearchCapability):
    async def run(self, inputs):
        request, context, spans = str(inputs['request']), inputs.get('context', {}), []
        # Read only the explicit procurement context, not credentials or arbitrary application state.
        selected_context = {key: deepcopy(context[key]) for key in
                            ('organization_name', 'organization_assets', 'organization_domain', 'procurement_brief', 'buyer_evidence') if key in context}
        selected_context['buyer_clarifications'] = deepcopy(buyer_clarifications())
        assets = selected_context.get('organization_assets', [])
        if not isinstance(assets, list) or len(assets) > 100:
            raise ValueError('Supply a relevant organization inventory of at most 100 assets; larger inventories need a connected directory.')
        _traced_tool_call('organization.assets.read', {'asset_count': len(assets)}, lambda: {
            'assets': assets, 'source': 'buyer-provided inventory', 'complete_directory': False,
            'message': 'No inventory connected' if not assets else 'Only the supplied inventory is known; public search cannot establish ownership.'})
        plan, research = await self.research(request, selected_context, 'requirements', spans)
        profile = select_intake_profile(request)
        result = await self.draft(intake_response_schema(profile), PUBLIC_RESEARCH_RULES + """
Create an evidence-grounded, buyer-friendly intake form. Each field has one question and a typed JSON value.
Use null for missing answers, and explain why the answer matters. Keep supplied quantities, certifications,
service-level limits and other constraints; do not re-ask already answered questions as though they were missing.
Provide relevant options only from the supplied inventory, cited public references, or explicitly illustrative
suggestions. Do not invent 'available' dimensions, sites, warehouses, temperatures, campus area or contract years.
For an organization inventory option use its exact supplied name or identifier. Explain any incomplete coverage.
For boolean fields return options: []; the form supplies Yes/No choices. True and false are not inventory assets.
Never supply a default for a missing clinical/technical safety requirement. Classify each obligation by kind:
legal_requirement needs applicable legal evidence; buyer_requirement comes from identified buyer_field_ids;
recommendation is an optional suggested practice, not an established legal mandate. Use unclassified only
when its purpose is uncertain. Mark uncertain research needs_review; do not invent a statutory certification
to substantiate an optional practice or a requested service. State response_evidence suppliers should submit
with proposals, separately from whether the requirement applies. Mandatory legal obligations are not opt-out
options. Cite only returned source IDs; a commercial blog is not a legal authority.
A location alone does not identify an organization's campus. Ask for its company/site before researching its area.
Public campus area needs explicit buyer confirmation of identity, footprint, units, usable versus built-up area.
For fields provided by the request/context, include the exact supporting excerpt in provided_evidence.
Prefer the shortest exact supporting clause; never join non-adjacent request fragments into a purported quote.
Return each field's actual typed value, not a JSON-encoded string. For multi-select answers use string_list
and an array in value. Use literal null for missing answers. Preserve units in question labels.
Mark the scope organization_asset for any field describing an organization's own campus, site, warehouse or
inventory. If identity is missing, leave public asset facts null and ask for identity instead.
""" + profile_instructions(profile), {'request': request, 'context': selected_context, 'research_plan': plan.model_dump(), 'intake_profile': profile,
       'evidence': self.model_evidence(research)}, spans,
       lambda brief: compile_profiled_brief(request, selected_context, brief, research, profile=profile, missing_organization_identity=plan.missing_organization_identity),
       sources=source_catalog(research))
        return model_envelope(result, spans)
