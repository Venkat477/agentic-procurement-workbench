"""Check numeric boundary wording against confirmed specifications before RFP review.

This is a lexical consistency check, not a legal or semantic compliance verifier.
It never changes buyer values or silently rewrites a supplier commitment.
"""
import re
from decimal import Decimal
from procurement_poc.domain.requirement_policy import applicability_gap


_OPERATORS = {
    '<': '<', 'less than': '<', 'fewer than': '<', 'under': '<', 'below': '<',
    '<=': '<=', '≤': '<=', 'within': '<=', 'at most': '<=', 'up to': '<=',
    'no more than': '<=', 'maximum': '<=', 'max': '<=',
    '>': '>', 'more than': '>', 'over': '>', 'above': '>',
    '>=': '>=', '≥': '>=', 'at least': '>=', 'no less than': '>=', 'minimum': '>=', 'min': '>=',
    'not less than': '>=', 'no fewer than': '>=', 'not under': '>=', 'not below': '>=',
    'not more than': '<=', 'not over': '<=', 'not above': '<=', 'not within': '>',
}
_UNITS = {
    'hours': ('time', 3600), 'hour': ('time', 3600), 'hrs': ('time', 3600), 'hr': ('time', 3600),
    'minutes': ('time', 60), 'minute': ('time', 60), 'mins': ('time', 60),
    'seconds': ('time', 1), 'second': ('time', 1), 'secs': ('time', 1),
    'days': ('time', 86400), 'day': ('time', 86400),
    '%': ('percent', 1), 'percent': ('percent', 1),
    'gb': ('gb', 1), 'tb': ('gb', 1000), 'kg': ('kg', 1),
    '°c': ('celsius', 1), 'degrees c': ('celsius', 1),
}
_PATTERN = re.compile(
    r'(?<![\w<>≤≥])(?P<operator>' + '|'.join(re.escape(s) for s in sorted(_OPERATORS, key=len, reverse=True))
    + r')\s*(?P<number>\d+(?:\.\d+)?)\s*[-–]?\s*(?P<unit>'
    + '|'.join(re.escape(s) for s in sorted(_UNITS, key=len, reverse=True)) + r')(?!\w)', re.I)
_QUANTITY = re.compile(
    r'(?<![\w.,])(?P<number>\d+(?:\.\d+)?)\s*[-–]?\s*(?P<unit>'
    + '|'.join(re.escape(s) for s in sorted(_UNITS, key=len, reverse=True)) + r')(?!\w)', re.I)


def _bounds(text):
    for match in _PATTERN.finditer(text):
        unit, multiplier = _UNITS[match['unit'].casefold()]
        yield _OPERATORS[match['operator'].casefold()], Decimal(match['number']) * multiplier, unit, match[0]


def _quantities(text):
    for match in _QUANTITY.finditer(text):
        unit, multiplier = _UNITS[match['unit'].casefold()]
        yield Decimal(match['number']) * multiplier, unit


def validate_rfp_constraints(draft, brief, *, obligations=None, sources=None):
    """Reject conflicting operators at the same confirmed numeric boundary.

    If several fields use the same boundary, this lexical check cannot attribute
    prose to one field; it only rejects operators absent from the confirmed set.
    """
    if obligations is None and (not draft.compliance_research_complete
            or any(issue.stage == 'before_rfp' for issue in draft.unresolved_issues)
            or any(applicability_gap(o.model_dump()) for o in draft.obligations)):
        return draft # No document can be approved; retain the more useful evidence-gap prompt.
    confirmed, quantities, untyped_numbers = {}, set(), set()
    for key, value in brief.get('specifications', {}).items():
        for text in value if isinstance(value, list) else [value]:
            if isinstance(text, (int, float)) and not isinstance(text, bool):
                # Typed form answers often carry their unit in the field ID.
                units = {_UNITS[token] for token in re.findall(r'[a-z]+', key.casefold()) if token in _UNITS}
                if len(units) == 1:
                    unit, multiplier = units.pop()
                    quantities.add((Decimal(str(text)) * multiplier, unit))
                else:
                    # Without unit metadata, this lexical guard cannot establish
                    # that a repeated buyer number is an invented commitment.
                    untyped_numbers.add(Decimal(str(text)))
            if not isinstance(text, str):
                continue
            quantities.update(_quantities(text))
            for operator, amount, unit, wording in _bounds(text):
                confirmed.setdefault((amount, unit), []).append((operator, key, wording))
    obligations = obligations if obligations is not None else [o.model_dump() for o in draft.obligations]
    for obligation in obligations:
        if obligation.get('verification') != 'sourced_requirement':
            continue
        cited = set()
        for source_id in obligation.get('source_ids', []):
            cited.update(_quantities(str((sources or {}).get(source_id, {}).get('excerpt') or '')))
        quantities.update(set(_quantities(obligation['requirement'])) & cited)
    texts = [draft.title, draft.compliance_assessment, *(s.text for s in draft.sections),
             *(o['requirement'] for o in obligations), *(o['applicability'] for o in obligations),
             *(o.get('response_evidence', '') for o in obligations), *(issue.detail for issue in draft.unresolved_issues)]
    issues = []
    for text in texts:
        for operator, amount, unit, wording in _bounds(text):
            expectations = confirmed.get((amount, unit), [])
            if expectations and operator not in {item[0] for item in expectations}:
                expected = '; '.join(f'{key}: {value}' for _, key, value in expectations)
                issues.append(f'RFP wording "{wording}" changes a confirmed boundary ({expected}). Preserve the exact confirmed comparison in every section.')
            elif ((amount, unit) not in quantities
                  and Decimal(_QUANTITY.search(wording)['number']) not in untyped_numbers):
                issues.append(f'RFP wording "{wording}" introduces an unconfirmed numeric limit. Remove it unless a confirmed specification or applicable source-supported obligation establishes it.')
    if issues:
        raise ValueError('; '.join(dict.fromkeys(issues))[:3000])
    return draft
