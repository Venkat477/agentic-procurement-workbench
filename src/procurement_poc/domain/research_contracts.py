"""Category-independent model contracts and deterministic buyer-form compilation."""
from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr, StrictInt, StrictFloat, StrictBool, model_validator

from procurement_poc.workflow.validation import WorkflowValidation
from procurement_poc.domain.research_evidence import source_catalog, validate_sources, intake_obligation
from procurement_poc.domain.requirement_policy import validate_buyer_basis, confirmed_requirement, applicability_gap

RESEARCH_VERSION = 'procurement-research-v1'


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class SearchQuestion(StrictModel):
    query: str = Field(min_length=1, max_length=600)
    purpose: Literal['specifications', 'compliance', 'organization_identity', 'suppliers']


class ResearchPlan(StrictModel):
    category: str = Field(min_length=1, max_length=160)
    jurisdiction: str = Field(max_length=300)
    queries: list[SearchQuestion] = Field(min_length=1, max_length=4)
    missing_organization_identity: bool


class SuggestedOption(StrictModel):
    value: str = Field(min_length=1, max_length=300)
    basis: Literal['organization_inventory', 'public_reference', 'illustrative']
    source_ids: list[str] = Field(max_length=6)


class RequirementField(StrictModel):
    field_id: str = Field(pattern=r'^[a-z][a-z0-9_]{0,63}$')
    question: str = Field(min_length=1, max_length=300)
    explanation: str = Field(max_length=1000)
    value_type: Literal['string', 'number', 'integer', 'boolean', 'string_list']
    value: StrictStr | StrictInt | StrictFloat | StrictBool | list[StrictStr] | None = Field(
        description='The actual typed value matching value_type, or null when missing. Do not encode JSON inside a string or invent facts.')
    origin: Literal['request', 'context', 'web', 'missing']
    scope: Literal['general', 'organization_identity', 'organization_asset']
    provided_evidence: str = Field(max_length=1500, description='Exact supporting request quote, context value, or sourced fact; blank when missing.')
    source_ids: list[str] = Field(max_length=8)
    required: bool
    options: list[SuggestedOption] = Field(max_length=30)

    @model_validator(mode='before')
    @classmethod
    def read_legacy_value(cls, data):
        if isinstance(data, dict) and 'value_json' in data:
            data = dict(data)
            if 'value' in data:
                raise ValueError('Provide value only; do not supply both value and legacy value_json.')
            raw = data.pop('value_json')
            try:
                data['value'] = json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Non-finite value')))
            except (ValueError, TypeError):
                raise ValueError(f"Field {data.get('field_id', 'unknown')}: invalid legacy value_json; return the actual typed value or null.") from None
        return data

    @model_validator(mode='after')
    def validate_typed_value(self):
        if len(json.dumps(self.value, ensure_ascii=False, allow_nan=False)) > 6000:
            raise ValueError(f'Field {self.field_id}: value exceeds the size limit.')
        if self.value is not None:
            kind = 'array' if self.value_type == 'string_list' else self.value_type
            schema = {'type': kind, **({'items': {'type': 'string'}} if kind == 'array' else {})}
            WorkflowValidation._validate_json_schema_value(self.value, schema, f'Field {self.field_id}.value')
        if self.origin == 'missing' and self.value is not None:
            raise ValueError(f'Field {self.field_id}: a missing answer must be null.')
        return self


class ComplianceObligation(StrictModel):
    requirement: str = Field(min_length=1, max_length=1200)
    jurisdiction: str = Field(min_length=1, max_length=300)
    applicability: str = Field(min_length=1, max_length=1000)
    source_ids: list[str] = Field(max_length=8)
    verification: Literal['sourced_requirement', 'needs_review']
    kind: Literal['legal_requirement', 'buyer_requirement', 'recommendation', 'unclassified'] = Field(
        description='Why this condition exists. Legal applicability is distinct from a buyer service requirement or an optional recommendation. Unclassified remains conservative pending review.')
    buyer_field_ids: list[str] = Field(max_length=12,
        description='Confirmed specification fields establishing a buyer requirement; empty for legal requirements and recommendations.')
    response_evidence: str = Field(max_length=1500,
        description='Evidence the supplier should provide WITH ITS PROPOSAL. Supplier qualification is not established at RFP preparation.')

    @model_validator(mode='before')
    @classmethod
    def read_legacy_kind(cls, data):
        if isinstance(data, dict) and not {'kind', 'buyer_field_ids', 'response_evidence'} & data.keys():
            return {**data, 'kind': 'unclassified', 'buyer_field_ids': [], 'response_evidence': ''}
        return data

    @model_validator(mode='after')
    def validate_kind(self):
        if self.kind in {'legal_requirement', 'unclassified'} and not self.source_ids and self.verification != 'needs_review':
            raise ValueError('Sourced legal or unclassified obligations require research source references; missing evidence must remain needs_review.')
        if self.kind == 'buyer_requirement' and not self.buyer_field_ids:
            raise ValueError('A buyer requirement must identify its specification fields.')
        if self.kind in {'buyer_requirement', 'recommendation'} and not self.response_evidence.strip():
            raise ValueError('State the proposal evidence for a buyer requirement or recommendation.')
        return self


class ProcurementBrief(StrictModel):
    category: str = Field(min_length=1, max_length=160)
    summary: str = Field(min_length=1, max_length=1500)
    fields: list[RequirementField] = Field(min_length=1, max_length=24)
    obligations: list[ComplianceObligation] = Field(max_length=20)
    limitations: list[str] = Field(max_length=12)


class CandidateSupplier(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    website_source_id: str
    email: str | None
    email_source_id: str | None
    relevance: str = Field(min_length=1, max_length=1000)
    unverified_requirements: list[str] = Field(min_length=1, max_length=20)
    service_role: Literal['primary_provider', 'specialist_component', 'unconfirmed'] = Field(
        description='Does retrieved evidence describe delivery of the complete requested service, only a component, or an unclear role? This is not supplier qualification.')
    service_role_reason: str = Field(max_length=1000)
    service_role_evidence: str = Field(max_length=1500,
        description='Exact supporting quote from website_source_id excerpt; empty when full-service scope cannot be established. Never quote a generated search summary.')

    @model_validator(mode='before')
    @classmethod
    def read_legacy_role(cls, data):
        # Keep older recorded outputs readable without emitting schema defaults
        # into the strict model API contract. New responses must supply all fields.
        if isinstance(data, dict) and not {'service_role', 'service_role_reason', 'service_role_evidence'} & data.keys():
            return {**data, 'service_role':'unconfirmed', 'service_role_reason':'', 'service_role_evidence':''}
        return data


class SupplierResearch(StrictModel):
    candidates: list[CandidateSupplier] = Field(max_length=12)
    limitations: list[str] = Field(max_length=12)


class RFPSection(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=5000)


class ClassificationEvidence(StrictModel):
    source_id: str = Field(min_length=1, description='Exact returned source ID supporting the classification correction.')
    quote: str = Field(min_length=1, max_length=1500,
        description='Exact retrieved passage explaining why the earlier tentative legal classification does not apply to this scope. Never quote a generated summary.')


class RequirementResolution(StrictModel):
    prior_requirement_id: str = Field(min_length=1, max_length=80,
        description='Exact requirement_id from an earlier needs_review obligation; never an invented ID.')
    replacement_index: StrictInt = Field(ge=0, le=23, description='Zero-based index of its replacement in this response obligations list.')
    reason: str = Field(min_length=1, max_length=1000,
        description='Explain the correction and its evidence or confirmed buyer constraint. A link does not remove missing-evidence status.')
    classification_evidence: list[ClassificationEvidence] = Field(default_factory=list, max_length=4,
        description='Required to correct a needs_review legal claim into a buyer requirement or optional recommendation. Cite scope/applicability evidence and explain the inference in reason. Never reclassify an established obligation.')


class BuyerScopeQuestion(StrictModel):
    field_id: str = Field(min_length=1, max_length=80)
    issue: Literal['missing', 'conflicting']
    question: str = Field(min_length=1, max_length=600)
    reason: str = Field(min_length=1, max_length=1000,
        description='The missing buyer-owned scope fact or actual conflict. Not missing public research or supplier certificates.')


class RFPReviewIssue(StrictModel):
    detail: str = Field(min_length=1, max_length=1500)
    stage: Literal['before_rfp', 'supplier_response', 'recommendation']
    obligation_indexes: list[StrictInt] = Field(max_length=24,
        description='Zero-based obligation indexes. Deferred issues must identify their conditions; unlinked issues block RFP preparation.')


class ResearchedRFP(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    sections: list[RFPSection] = Field(max_length=12,
        description='Return an empty list for new drafts. The application composes the issued requirement schedule from confirmed specifications and classified obligations. Older draft narratives remain readable.')
    obligations: list[ComplianceObligation] = Field(max_length=24)
    unresolved_issues: list[RFPReviewIssue] = Field(max_length=12,
        description='Distinguish gaps preventing solicitation from evidence due with supplier proposals or optional recommendations. Do not require supplier qualification before issuing the RFP.')
    compliance_research_complete: bool
    compliance_assessment: str = Field(min_length=1, max_length=2000)
    requirement_resolutions: list[RequirementResolution] = Field(default_factory=list, max_length=24,
        description='Explicit links when correcting the wording of prior needs_review obligations. Empty if none; preserve jurisdiction and unresolved status until supported.')
    buyer_questions: list[BuyerScopeQuestion] = Field(default_factory=list, max_length=6,
        description='Only questions about missing/conflicting buyer scope facts. Empty for source retrieval, legal research or supplier evidence gaps. Supplier documents belong in the RFP response requirements.')

    @model_validator(mode='before')
    @classmethod
    def read_legacy_issues(cls, data):
        if isinstance(data, dict) and isinstance(data.get('unresolved_issues'), list):
            return {**data, 'unresolved_issues': [
                {'detail': item, 'stage': 'before_rfp', 'obligation_indexes': []} if isinstance(item, str) else item
                for item in data['unresolved_issues']]}
        return data

    @model_validator(mode='after')
    def reject_corrupted_text(self):
        for text in [self.title, self.compliance_assessment, *(s.text for s in self.sections)]:
            if any(ord(character) < 32 and character not in '\n\r\t' for character in text):
                raise ValueError('RFP text contains corrupted control characters. Copy the supplied Unicode values and units exactly; do not encode them as control codes.')
        return self


def compile_brief(request, context, brief: ProcurementBrief, research, *, missing_organization_identity=False):
    sources = source_catalog(research)
    inventory = context.get('organization_assets', [])
    inventory_names = {str(asset[key]).casefold() for asset in inventory if isinstance(asset, dict)
                       for key in ('name', 'id') if asset.get(key)}
    context_text = json.dumps(context, ensure_ascii=False).casefold()
    properties, values, questions, omitted_options = {}, {}, [], []
    for field in brief.fields:
        if field.field_id in properties:
            raise ValueError('Research generated duplicate requirement identifiers.')
        value = field.value
        validate_sources(field.source_ids, sources)
        if field.origin == 'missing' and value is not None:
            raise ValueError('A missing requirement cannot have a fabricated default.')
        if value is not None and field.origin == 'request' and (not field.provided_evidence or field.provided_evidence.casefold() not in request.casefold()):
            raise ValueError(f'Field {field.field_id}: provided_evidence must be an exact contiguous quote from the request. '
                             'Do not abbreviate with ellipses or paraphrase. Keep the value null if the request does not support it.')
        if value is not None and field.origin == 'context' and (not field.provided_evidence or field.provided_evidence.casefold() not in context_text):
            raise ValueError('A proposed organization value has no supporting context.')
        if value is not None and field.origin == 'web' and not field.source_ids:
            raise ValueError('A proposed web fact requires a retrieved source.')
        if value is not None and field.origin == 'web' and field.scope == 'organization_asset' and missing_organization_identity:
            raise ValueError('Confirm the organization and site identity before using public facts about its assets.')
        kind = 'array' if field.value_type == 'string_list' else field.value_type
        schema = {'type': kind, 'title': field.question, 'description': field.explanation, 'x-source-ids': field.source_ids}
        if kind == 'array':
            schema.update(items={'type': 'string', 'minLength': 1}, minItems=1 if field.required else 0, maxItems=100)
        elif kind == 'string':
            schema.update(minLength=1 if field.required else 0, maxLength=6000)
        if value is not None:
            WorkflowValidation._validate_json_schema_value(value, schema, field.question)
        elif field.required:
            questions.append(field.question)
        options = []
        # Boolean controls already offer true/false. Model-supplied suggestions
        # cannot add choices or establish evidence and are never rendered. Ignore
        # this redundant metadata without weakening validation of the field itself
        # or of inventory/citation-backed choices for other field types.
        for option in ([] if field.value_type == 'boolean' else field.options):
            if option.basis == 'organization_inventory' and option.value.casefold() not in inventory_names:
                # Optional UI suggestions are not buyer answers. Discard unsupported
                # choices without inventing a different provenance or blocking intake.
                if field.field_id not in omitted_options:
                    omitted_options.append(field.field_id)
                continue
            validate_sources(option.source_ids, sources)
            if option.basis == 'public_reference' and not option.source_ids:
                raise ValueError('A public option requires a retrieved citation.')
            options.append({'value': option.value, 'basis': option.basis, 'source_ids': option.source_ids})
        if options:
            target = schema['items'] if kind == 'array' else schema
            target['x-options'] = options  # Suggestions, not an exhaustive catalog or a forced business default.
        if field.origin == 'web':
            schema['description'] += ' Proposed from public research; confirm that it applies to your organization.'
        properties[field.field_id] = schema
        if value is not None:
            values[field.field_id] = value
    citations = [{key: source.get(key) for key in ('source_id', 'title', 'url', 'retrieved_at', 'excerpt', 'retrieval_status', 'excerpt_origin', 'refresh_without_text')} for source in sources.values()]
    for citation in citations:
        excerpt = citation.get('excerpt') or ''
        citation.update(excerpt=excerpt[:1800], excerpt_truncated=len(excerpt) > 1800)
    obligations = [intake_obligation(o, sources) for o in brief.obligations]
    for obligation in obligations:
        validate_buyer_basis(obligation, properties, confirmed=False)
        if obligation.get('kind') == 'buyer_requirement' and all(field in values for field in obligation['buyer_field_ids']):
            obligation.update(confirmed_requirement(obligation, values))
    evidence_gaps = ['Some sources have citations only. Their contents could not be retrieved; compliance claims using them still need review.'] if any(not s.get('excerpt') for s in sources.values()) else []
    if omitted_options:
        evidence_gaps.append('Unverified inventory suggestions were omitted for: ' +
                             '; '.join(properties[key]['title'] for key in omitted_options) +
                             ' Confirm your actual requirements; no matching asset was supplied.')
    unresolved = [o for o in obligations if applicability_gap(o)]
    if unresolved:
        evidence_gaps.append('Confirm your scope now. Some researched compliance claims remain unresolved; final RFP approval is blocked until their applicability is resolved.')
    fixed = {'original_request': request, 'compliance_requirements': obligations, 'research_sources': citations}
    schema = {'type': 'object', 'additionalProperties': False, 'required': ['category', 'specifications', *fixed], 'properties': {
        'category': {'type': 'string', 'minLength': 1, 'title': 'What are you sourcing?'},
        'specifications': {'type': 'object', 'title': 'Confirm your requirements', 'additionalProperties': False,
                           'properties': properties, 'required': [field.field_id for field in brief.fields if field.required]},
        **{key: {'type': 'string' if isinstance(value, str) else 'array', 'enum': [value], 'readOnly': True,
                 'title': key.replace('_', ' ').capitalize()} for key, value in fixed.items()},
    }}
    proposed = {'category': brief.category, 'specifications': values, **fixed}
    return {'policy_version': RESEARCH_VERSION, 'summary': brief.summary, 'proposed_requirements': proposed,
            'confirmation_schema': schema, 'missing_requirements': [f.field_id for f in brief.fields if f.required and f.field_id not in values],
            'clarification_questions': questions, 'research_sources': citations, 'compliance_requirements': obligations,
            'limitations': [*brief.limitations, *evidence_gaps, 'Public options do not establish private site ownership, live availability, or supplier compliance.'],
            'research_complete': not unresolved}


RECIPIENT_ITEM = {'type': 'object', 'additionalProperties': False, 'required': ['vendor_id', 'name', 'email'], 'properties': {
    'vendor_id': {'type': 'string', 'minLength': 1, 'title': 'Supplier reference'},
    'name': {'type': 'string', 'minLength': 1, 'title': 'Supplier name'},
    'email': {'type': 'string', 'pattern': r'^demo-[0-9a-f]+@suppliers\.example\.test$',
              'title': 'Demo delivery address', 'description': 'Automatically generated PoC address. No real email is sent.', 'readOnly': True},
}}
RECIPIENT_SCHEMA = {'type': 'array', 'minItems': 1, 'maxItems': 30, 'items': RECIPIENT_ITEM, 'x-recipient-mode': 'demo'}
