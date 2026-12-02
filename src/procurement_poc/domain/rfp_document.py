"""Render model-authored sections using authoritative confirmed field values."""
import re

from procurement_poc.domain.requirement_policy import buyer_condition_texts, requirement_kind
from procurement_poc.domain.intake_profiles import select_intake_profile


_FIELD = re.compile(r'\{\{specifications\.([a-z][a-z0-9_]*)\}\}')


def rendered_sections(draft, brief):
    values = buyer_condition_texts(brief.get('specifications', {}))

    def substitute(match):
        field = match[1]
        if field not in values:
            raise ValueError(f'RFP section references unavailable confirmed field {field}.')
        return values[field]

    result = []
    for section in draft.sections:
        # Validate tokens before substitution; buyer values are literal data.
        remaining = _FIELD.sub('', section.text)
        if '{{' in remaining or '}}' in remaining:
            raise ValueError('Use only {{specifications.field_id}} references in RFP sections.')
        result.append(section.model_copy(update={'text': _FIELD.sub(substitute, section.text)}))
    return result


def solicitation_sections(brief, obligations, request):
    """Build the issued schedule from authoritative conditions, not paraphrases.

    The researched narrative stays in the model trace. It cannot turn optional
    advice into a requirement or offer an alternative to a confirmed remedy.
    This scaffold does not choose domain rules, values, dates or suppliers.
    """
    profile = select_intake_profile(request)
    labels = {f['field_id']: f['question'] for f in profile['fields']} if profile else {}
    values = buyer_condition_texts(brief.get('specifications', {}))
    required = [o for o in obligations if requirement_kind(o) != 'recommendation']
    optional = [o for o in obligations if requirement_kind(o) == 'recommendation']
    sections = [dict(title='Confirmed scope and service requirements', text='\n'.join(
        f"{labels.get(field, field.replace('_', ' ').capitalize())}: {value}" for field, value in values.items()
    ) or request)]
    if required:
        sections.append(dict(title='Required conditions', text='\n'.join(o['requirement'] for o in required)))
    sections.append(dict(title='Supplier proposal requirements', text=(
        'Respond to each confirmed requirement and required condition. Describe how you will meet it, '
        'including monitoring, incident handling and remedies where relevant. Disclose gaps and exceptions; '
        'an alternative offer does not replace the requested commitment. Provide applicable licenses, '
        'certificates and supporting evidence with your proposal. Supplier qualification remains pending.'
        + ''.join('\n' + o['response_evidence'] for o in required if o.get('response_evidence')))))
    if optional:
        sections.append(dict(title='Optional recommendations', text='\n'.join(
            'Optional: ' + o['requirement'] + ('\nYou may include: ' + o['response_evidence'] if o.get('response_evidence') else '')
            for o in optional)))
    sections.append(dict(title='Pricing and response', text=(
        'Provide itemized pricing against the confirmed scope, including units, currency, applicable taxes, '
        'assumptions and exclusions. State your proposed payment terms and offer validity. '
        'This PoC records simulated invitations only; no real email is sent.')))
    return sections
