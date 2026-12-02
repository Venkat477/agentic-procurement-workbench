"""Final RFP evidence recovery, reconciliation and approval result."""
from __future__ import annotations

from copy import deepcopy
from procurement_poc.integrations.model_runtime import model_envelope, buyer_clarifications
from procurement_poc.domain.research_contracts import ResearchedRFP, source_catalog
from procurement_poc.domain.demo_recipients import demo_recipient, DEMO_DELIVERY_NOTICE
from procurement_poc.domain.rfp_constraints import validate_rfp_constraints
from procurement_poc.domain.rfp_evidence import assess_rfp_evidence, brief_with_requirement_ids, research_feedback
from procurement_poc.domain.requirement_policy import requirement_kind, buyer_condition_texts
from procurement_poc.domain.rfp_document import rendered_sections, solicitation_sections
from procurement_poc.procurement_research.base import ResearchCapability, PUBLIC_RESEARCH_RULES


class ProcurementRFPAuthor(ResearchCapability):
    async def run(self, inputs):
        brief, recipients, spans = inputs['brief'], [demo_recipient(r) for r in inputs['recipients']], []
        if not recipients:
            raise ValueError('An RFP needs buyer-confirmed recipients.')
        identities = {(r['vendor_id'], r['email'].casefold()) for r in recipients}
        if len(identities) != len(recipients):
            raise ValueError('Remove duplicate recipients before preparing the RFP.')
        shortlist = {'invitation_shortlist': deepcopy(recipients), 'recipient_mode': 'demo',
                     'delivery_notice': DEMO_DELIVERY_NOTICE, 'qualification_status': 'not_verified'}
        _, research = await self.research(str(inputs['request']), {'confirmed_brief': brief}, 'final RFP compliance', spans)
        sources = source_catalog(research, previous_sources=brief.get('research_sources', []))
        def validate_draft(value):
            assessment = assess_rfp_evidence(value, brief, sources)
            if assessment.ready:
                rendered = value.model_copy(update={'sections': rendered_sections(value, brief)})
                validate_rfp_constraints(rendered, brief, obligations=assessment.obligations, sources=sources)
            return value
        instruction = PUBLIC_RESEARCH_RULES + """
Prepare a request for proposals/quotes for the confirmed procurement category and jurisdiction.
Recipient addresses are fictional PoC delivery placeholders. No real contact address is needed or verified.
Research obligations against the confirmed site identity, service scope, dates, staffing/volumes and contract term.
Use applicable current legal requirements by default, even when not named in the request. Do not certify the
buyer or suppliers compliant. Separate mandatory documentary/compliance evidence from commercial evaluation.
Return sections as an empty list. The application composes the issued requirement schedule and proposal
instructions from confirmed buyer values and your classified obligations. Do not write duplicate narrative
that could alter a service level, invent an alternative remedy, or make an optional practice mandatory.
Never silently drop a confirmed condition. Do not invent legal rates, site area, term, certifications,
telemetry integration, suppliers' available capacity, or deadlines. Keep strict comparisons: less-than and
greater-than exclude equality. The confirmed specification values remain binding in the issued document.
compliance_research_complete means enough sourced applicability information to issue an RFP, not supplier
compliance verification. If missing facts, conflicting sources, outdated rules or unsupported claims prevent
responsible drafting, set it false and describe focused unresolved_issues. Use only supplied source IDs.
Previously unresolved obligations have requirement_id values. Their wording is a research hypothesis, not
an immutable buyer instruction. Correct inaccurate wording or buyer-constraint paraphrases when needed,
and link each wording or classification correction through requirement_resolutions to its replacement_index
in obligations, even if its wording is unchanged. Keep the
same jurisdiction. A correction is not proof: retain needs_review until source evidence supports applicability.
Unchanged wording can still be resolved by its existing text and jurisdiction. Do not omit unresolved issues,
clear them merely to finish, or replace an already established mandatory obligation. Distinguish buyer-required
service levels and certificates from legal mandates; a buyer preference is not evidence of a statutory requirement.
Only legal_requirement or unclassified needs_review applicability is a pre-RFP blocker. A recommendation
may remain unverified and be shown explicitly as optional; lack of a specific statutory standard does not
prevent asking suppliers for their proposed validation evidence. Buyer requirements must reference actual
confirmed specification fields and stay binding independently of whether a law mandates them. For a
buyer_requirement, copy its exact requirement text from buyer_condition_texts using buyer_field_ids; join
multiple values with "; ". Do not add calibration, validation or other practices to a buyer's stated condition;
put additional suggested practices in a separate recommendation. Preserve
all confirmed specifications. Never downgrade an established obligation. An earlier legal_requirement marked
needs_review is a tentative classification. Correct it to buyer_requirement or recommendation only through
an explicit requirement_resolution with classification_evidence: exact quotes from returned source text
supporting the actual scope/applicability correction, plus a reason explaining the inference. Missing text,
a supplier's marketing claim, or the buyer requesting a feature is not proof a law is inapplicable. If that
evidence is unavailable, keep the legal applicability gap blocking. A buyer replacement must identify actual
confirmed fields; their exact values remain binding. Both versions and the quoted correction evidence are
presented for final human approval. Unclassified is not an escape from a tentative legal classification.
Use structured unresolved_issues: before_rfp for actual legal/scope gaps; supplier_response for evidence
due with proposals; recommendation for unresolved optional practices. Link deferred notes to obligation_indexes.
The completion flag means solicitation readiness, not completed supplier qualification or exhaustive research
into optional practices. Write recommendations as optional in sections and response instructions too.
Do not invent new numerical service levels
such as uptime targets: use confirmed specifications or applicable obligations supported by retrieved evidence.
Earlier source text remains evidence at its original retrieval date if a new lookup returns only a citation.
Assess its applicability against the current scope; do not treat a missing refresh as proof the requirement is invalid.
Supplier certificates, calibration records and operating procedures are response requirements to include in the
RFP, not proof the buyer must supply before inviting proposals. Missing scope or applicability evidence still blocks drafting.
Use buyer_questions ONLY for specific missing or conflicting facts the buyer controls, such as the material
being transported, sites or service scope. Identify the specification field and explain why the answer matters.
Never turn a supplier obligation into a buyer question. Source retrieval and legal applicability research are
the agent's responsibility. If those remain unresolved, leave buyer_questions empty and describe the research
gap in unresolved_issues. Reassess earlier uncertain clauses against the actual confirmed scope; do not assume
that a rule for an adjacent product or activity automatically applies. Cite only sources needed to support each
clause; a citation without retrieved text cannot establish applicability. A supplier's unverified compliance
does not make a researched solicitation requirement needs_review. Keep qualification explicitly pending.
When evidence_review is supplied, address each reported source gap explicitly. It is the application's
assessment of the previous draft, even if that draft claimed completion. Do not copy stale citations or mark
them sourced without retrieved supporting text. Keep the completion flag false while any applicability gap remains.
"""
        payload = {'request': inputs['request'], 'confirmed_brief': brief_with_requirement_ids(self.model_brief(brief)),
       'buyer_condition_texts': buyer_condition_texts(brief.get('specifications', {})),
       'recipients': recipients, 'buyer_clarifications': buyer_clarifications(),
       'evidence': self.model_evidence(research)}
        draft = await self.draft(ResearchedRFP, instruction, payload, spans, validate_draft, sources=sources)
        assessment = assess_rfp_evidence(draft, brief, sources)
        if not assessment.ready and not draft.buyer_questions:
            feedback = research_feedback(draft, brief, sources, assessment)
            # One targeted recovery pass. Search gaps separately so one broad topic
            # cannot consume the combined source-reading budget for all gaps.
            _, followup = await self.research(str(inputs['request']),
                {'confirmed_brief': brief, 'research_gaps': assessment.issues or [draft.compliance_assessment],
                 'evidence_review': feedback},
                'RFP evidence gaps', spans, separate_queries=True)
            research = [*research, *followup]
            sources = source_catalog(research, previous_sources=brief.get('research_sources', []))
            draft = await self.draft(ResearchedRFP, instruction,
                {**payload, 'evidence': self.model_evidence(research), 'research_gaps': assessment.issues,
                 'evidence_review': feedback,
                 'previous_draft': draft.model_dump()}, spans, validate_draft, sources=sources)
            assessment = assess_rfp_evidence(draft, brief, sources)
        if not assessment.ready:
            buyer_questions = list(dict.fromkeys(q.question.strip() for q in draft.buyer_questions))
            question = ('Please confirm the following scope details: ' + '; '.join(buyer_questions) if buyer_questions else
                'I could not verify which compliance conditions apply to this request after a focused research attempt. '
                'Your requirements and selected suppliers are saved. Retry research or stop this request. '
                'You do not need to provide supplier licenses or certificates; those will be requested in the RFP.')
            recovery = {} if buyer_questions else {
                '__execution_status__': 'failed', 'requires_buyer_retry': True,
                'error_type': 'ResearchEvidenceIncomplete', 'error_message': question}
            return model_envelope({**shortlist, 'status': 'blocked_pending_evidence', 'requires_buyer_approval': False,
                **recovery, 'research_gaps': assessment.issues,
                'research_feedback': research_feedback(draft, brief, sources, assessment),
                'reason': question, 'research_sources': list(sources.values()), 'selected_suppliers': [], 'document': {},
                'workflow_control': {'status': 'needs_buyer_input', 'reason': question, 'question': question,
                    'resolvable_by_agent_ids': [], 'resolves_step_ids': [], 'may_be_resolved_by_approval': False} if buyer_questions else None}, spans)
        document = {'title': draft.title, 'purpose': inputs['request'], 'confirmed_requirements': deepcopy(brief),
            'mandatory_compliance_requirements': [o for o in assessment.obligations if requirement_kind(o) in {'legal_requirement', 'unclassified'}],
            'buyer_service_requirements': [o for o in assessment.obligations if requirement_kind(o) == 'buyer_requirement'],
            'recommended_practices': [o for o in assessment.obligations if requirement_kind(o) == 'recommendation'],
            'supplier_response_followups': assessment.deferred_issues,
            'sections': solicitation_sections(brief, assessment.obligations, str(inputs['request'])),
            'requirement_resolutions': assessment.resolutions,
            'compliance_assessment': draft.compliance_assessment,
            'invited_suppliers': deepcopy(recipients), 'research_sources': list(sources.values()),
            'recipient_mode': 'demo', 'delivery_notice': DEMO_DELIVERY_NOTICE,
            'supplier_verification': 'Candidates must provide current certificates, licenses and evidence against every mandatory requirement before qualification or award.',
            'status': 'awaiting_buyer_approval'}
        return model_envelope({**shortlist, 'title': draft.title, 'status': 'awaiting_buyer_approval', 'requires_buyer_approval': True,
            'approval_message': 'Review the complete requirements, mandatory compliance conditions, sources and recipients. Approval permits simulated distribution only.',
            'selected_suppliers': deepcopy(recipients), 'document': document, 'research_sources': list(sources.values()),
            'workflow_control': None}, spans)
