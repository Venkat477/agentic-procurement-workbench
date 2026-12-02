"""Versioned buyer intake definitions; examples never become confirmed values."""
from __future__ import annotations

from copy import deepcopy
import re
from typing import Literal
from pydantic import Field, create_model

from procurement_poc.domain.research_contracts import ProcurementBrief, RequirementField, compile_brief


def _field(key, title, description, *, kind='string', required=True, scope='general', examples=(), options=(), group='scope', minimum=None):
    return {'field_id': key, 'question': title, 'explanation': description, 'value_type': kind,
            'required': required, 'scope': scope, 'examples': list(examples), 'options': list(options),
            'group': group, 'minimum': minimum}


CLINICAL_LOGISTICS = {
    'id': 'clinical-sample-logistics-v1',
    'title': 'Clinical sample logistics',
    'match_all': [r'\b(?:clinical|trials?|biological|biospecimens?)\b', r'\b(?:samples?|specimens?|biospecimens?)\b',
                  r'\b(?:logistics|transport\w*|shipping|couriers?)\b'],
    'groups': [
        {'id': 'scope', 'title': 'Service scope'},
        {'id': 'commitments', 'title': 'Service commitments', 'collapse_when_complete': True},
        {'id': 'details', 'title': 'Additional details (optional)', 'collapse_when_empty': True},
    ],
    'fields': [
        _field('country', 'Service country / region', 'Use the actual jurisdiction for this request.', examples=['India — illustrative location']),
        _field('sample_types', 'Types of samples', 'Specify the sample types covered by the study protocol.', kind='string_list',
               options=['Blood samples', 'Plasma samples', 'Tissue samples']),
        _field('temperature', 'Required transport temperature range(s)',
               'Use the approved study protocol and include units. Examples are not recommended handling conditions.',
               examples=['2–8 °C, only if specified by your study protocol'], options=['2–8 °C', '-20 °C']),
        _field('sites', 'Pickup sites and destination labs',
               'List the actual sites and routes. Public hospital lists do not establish your sites or their availability.',
               kind='string_list', scope='organization_asset', examples=[['Hospital A → Central lab B (fictional names)']]),
        _field('volume', 'Expected volume and pickup frequency', 'Include the unit and frequency so suppliers can quote the scope.',
               examples=['500 samples/month; weekday pickups (illustrative)']),
        _field('term', 'Contract duration (months)', 'Enter the requested service period.', kind='integer', examples=[12], minimum=1),
        _field('telemetry', 'Temperature monitoring and alerts', 'Keep the requested monitoring commitment; add integration details in the optional notes.',
               examples=['Live temperature readings and excursion alerts (illustrative)'], group='commitments'),
        _field('certification', 'Requested supplier certifications',
               'Keep certifications explicitly requested. Researched mandatory obligations are shown separately and cannot be removed here.',
               required=False, examples=['GDP certification evidence (illustrative)'], group='commitments'),
        _field('replacement', 'Excursion response / replacement commitment',
               'Keep the exact time limit and comparator. Define response or replacement arrangements against the study protocol.',
               examples=['Less than 24 hours (illustrative commitment)'], group='commitments'),
        _field('handling_notes', 'Other handling or commercial requirements',
               'Optional: packaging, chain of custody, alert recipients, telemetry integration, excursion procedures or other stated constraints.',
               required=False, group='details'),
    ],
}

PROFILES = (CLINICAL_LOGISTICS,)


def select_intake_profile(request):
    return next((deepcopy(profile) for profile in PROFILES
                 if all(re.search(pattern, request, re.I) for pattern in profile['match_all'])), None)


def intake_response_schema(profile):
    if not profile:
        return ProcurementBrief
    identifiers = tuple(field['field_id'] for field in profile['fields'])
    answer = create_model('ProfileRequirementField', __base__=RequirementField, field_id=(Literal[identifiers], ...))
    return create_model('ProfileProcurementBrief', __base__=ProcurementBrief,
                        fields=(list[answer], Field(min_length=1, max_length=len(identifiers))))


def profile_instructions(profile):
    if not profile:
        return ''
    return """Use the supplied intake_profile as the fixed form contract. Return only its field IDs and declared
value types, in the supplied order. Extract answers already present in the request or buyer context; leave
other answers null. Examples are illustrative suggestions, never evidence or default answers. Do not add,
duplicate, rename or split questions. Keep any additional explicitly stated constraints in handling_notes
and keep researched legal obligations in obligations, not in extra questions asking the buyer to select laws.
Preserve the exact meaning of limits, including less-than versus at-most. Never invent telemetry features,
site ownership, sample types, temperature, volume or duration from web sources. The buyer can enter custom values.
"""


def compile_profiled_brief(request, context, brief, research, *, profile=None, missing_organization_identity=False):
    if not profile:
        return compile_brief(request, context, brief, research, missing_organization_identity=missing_organization_identity)
    definitions = {field['field_id']: field for field in profile['fields']}
    supplied = {field.field_id: field for field in brief.fields}
    if len(supplied) != len(brief.fields):
        raise ValueError('The intake contains duplicate field IDs; return each fixed field only once.')
    unknown = set(supplied) - set(definitions)
    if unknown:
        raise ValueError('Use only the fixed intake field IDs; move additional stated constraints to handling_notes. Unknown fields: ' + ', '.join(sorted(unknown)))
    fields = []
    for key, definition in definitions.items():
        current = supplied.get(key)
        if current and current.value_type != definition['value_type']:
            raise ValueError(f'Field {key} must use {definition["value_type"]}; preserve units and limit comparators.')
        value = current.model_dump() if current else {
            'field_id': key, 'value': None, 'origin': 'missing', 'provided_evidence': '', 'source_ids': [], 'options': [],
        }
        # A public page cannot decide the buyer's protocol, service scope or commercial preferences.
        if value['origin'] == 'web':
            value.update(value=None, origin='missing', provided_evidence='', source_ids=[])
        value.update({name: definition[name] for name in ('question', 'explanation', 'value_type', 'required', 'scope')})
        value['options'] = [{'value': option, 'basis': 'illustrative', 'source_ids': []} for option in definition['options']]
        if definition['scope'] == 'organization_asset':
            names = list(dict.fromkeys(str(asset.get('name') or asset.get('id')) for asset in context.get('organization_assets', [])
                                      if isinstance(asset, dict) and (asset.get('name') or asset.get('id'))))
            value['options'] = [{'value': name, 'basis': 'organization_inventory', 'source_ids': []} for name in names[:30]]
            if len(names) > 30:
                value['explanation'] += ' Showing the first 30 supplied assets; enter other supplied sites as needed.'
        if key == 'replacement':
            # Preserve this explicit request phrase losslessly, including its strict comparator.
            limit = re.search(r'(?:<=?|less than|under|at most|within|no more than)\s*\d+(?:\.\d+)?[ -]*hours?\s+(?:temperature\s+)?excursion\s+replacement', request, re.I)
            evidence = value.get('provided_evidence') or ''
            prefix = re.split(r'[.;!?]', request[:limit.start()])[-1] if limit else ''
            if (limit and value['origin'] == 'request' and value['value'] is not None and evidence
                    and (evidence.casefold() in limit.group(0).casefold() or limit.group(0).casefold() in evidence.casefold())
                    and not re.search(r"\b(?:not|never|don't|no longer)\b", prefix, re.I)):
                value.update(value=limit.group(0), origin='request', provided_evidence=limit.group(0), source_ids=[])
        fields.append(RequirementField.model_validate(value))
    normalized = brief.model_copy(update={'fields': fields})
    result = compile_brief(request, context, normalized, research, missing_organization_identity=missing_organization_identity)
    schema = result['confirmation_schema']
    specs = schema['properties']['specifications']
    specs['description'] = 'Suggested values are examples only. Confirm the actual study requirements and sites.'
    specs['x-field-groups'] = [{**group, 'fields': [f['field_id'] for f in profile['fields'] if f['group'] == group['id']]} for group in profile['groups']]
    for key, definition in definitions.items():
        field_schema = specs['properties'][key]
        if definition['examples']:
            field_schema['examples'] = deepcopy(definition['examples'])
        if definition['minimum'] is not None:
            field_schema['minimum'] = definition['minimum']
            value = result['proposed_requirements']['specifications'].get(key)
            if value is not None and value < definition['minimum']:
                raise ValueError(f'Field {key} must be at least {definition["minimum"]}.')
    schema['x-intake-profile'] = profile['id']
    result['intake_profile_id'] = profile['id']
    count = len(result['missing_requirements'])
    result['summary'] = f'Review the clinical sample logistics brief. {count} required details still need your answer. Examples are suggestions only.'
    return result
