"""Public candidate discovery, role evidence and demo recipients."""
from __future__ import annotations

from copy import deepcopy
import hashlib
from procurement_poc.integrations.model_runtime import model_envelope, buyer_clarifications
from procurement_poc.domain.research_contracts import SupplierResearch, RESEARCH_VERSION, RECIPIENT_SCHEMA, source_catalog, validate_sources
from procurement_poc.domain.demo_recipients import demo_recipient, DEMO_DELIVERY_NOTICE
from procurement_poc.domain.supplier_fit import supplier_fit
from procurement_poc.procurement_research.base import ResearchCapability, PUBLIC_RESEARCH_RULES


class ProcurementSupplierResearcher(ResearchCapability):
    async def run(self, inputs):
        brief, spans = inputs['brief'], []
        _, research = await self.research(str(inputs['request']), {'confirmed_brief': brief}, 'suppliers', spans)
        sources = source_catalog(research)
        def validate_candidates(value):
            for candidate in value.candidates:
                try:
                    validate_sources([candidate.website_source_id], sources)
                except ValueError as error:
                    raise ValueError(f'Candidate {candidate.name}, website_source_id: {error}. Copy an exact allowed_supplier_source_id; do not invent or approximate IDs.') from error
            return value
        answer = await self.draft(SupplierResearch, PUBLIC_RESEARCH_RULES + """
Identify potential invitation recipients relevant to the confirmed requirements from retrieved sources.
Return only cited organizations. These are unqualified candidates, not a compliant shortlist. List requirements
that need quotation/document evidence. Include an email only if its exact address appears in the source excerpt;
otherwise return null. Do not infer email patterns from company names. The PoC assigns separate demo delivery
addresses automatically; never describe those addresses as researched or verified supplier contacts.
Assess service_role against the complete confirmed scope: a telemetry/product specialist alone is not a
primary logistics provider, just as a material supplier alone is not an integrated service provider.
Use primary_provider only with an exact retrieved quote showing delivery of the requested core service.
Use specialist_component for partial coverage and unconfirmed when evidence is missing. Keep discovery
leads visible, but never imply that role evidence verifies certifications, capacity or service-level commitments.
Use only allowed_supplier_source_ids for candidate websites. Copy each ID exactly from supplier evidence.
""", {'confirmed_brief': self.model_brief(brief), 'buyer_clarifications': buyer_clarifications(),
       'evidence': self.model_evidence(research), 'allowed_supplier_source_ids': list(sources)}, spans, validate_candidates, sources=sources)
        candidates, recipients = [], []
        for candidate in answer.candidates:
            email = candidate.email or ''
            if email and not candidate.email_source_id:
                email = ''
            if email:
                excerpt = (sources.get(candidate.email_source_id) or {}).get('excerpt', '')
                if email.casefold() not in excerpt.casefold():
                    email = ''  # Never invent a transmission address from a model synthesis.
            identity = 'candidate_' + hashlib.sha256((candidate.name + sources[candidate.website_source_id]['url']).encode()).hexdigest()[:12]
            candidates.append({**candidate.model_dump(), 'vendor_id': identity, 'email': email or None,
                               'email_source_id': candidate.email_source_id if email else None,
                               'source_url': sources[candidate.website_source_id]['url'], 'qualification_status': 'not_verified',
                               **supplier_fit(candidate, sources[candidate.website_source_id])})
            if candidates[-1]['suggested_for_invitation']:
                recipients.append(demo_recipient({'vendor_id': identity, 'name': candidate.name}))
        result = {'policy_version': RESEARCH_VERSION, 'candidates': candidates,
                  'proposed_recipients': recipients, 'confirmation_schema': deepcopy(RECIPIENT_SCHEMA),
                  'missing_requirements': ['invitation_recipients'] if not candidates else [],
                  'recipient_mode': 'demo', 'delivery_notice': DEMO_DELIVERY_NOTICE,
                  'summary': f'{len(candidates)} potential suppliers found. Select the vendors for your invitation shortlist. Demo addresses are provided; no contact email is needed.',
                  'research_sources': list(sources.values()), 'limitations': answer.limitations}
        return model_envelope(result, spans)
