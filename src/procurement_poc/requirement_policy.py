"""Category-independent requirement purpose and solicitation-readiness boundaries."""
import json


def requirement_kind(item):
    return item.get('kind', 'unclassified')


def applicability_gap(item):
    return (requirement_kind(item) in {'legal_requirement', 'unclassified'}
            and item.get('verification') == 'needs_review')


def validate_buyer_basis(item, specifications, *, confirmed=True):
    if requirement_kind(item) != 'buyer_requirement':
        return
    fields = item.get('buyer_field_ids', [])
    if not fields or any(field not in specifications for field in fields):
        raise ValueError('A buyer requirement references an unavailable specification field.')
    if confirmed and any(specifications[field] is None or specifications[field] == '' or specifications[field] == [] for field in fields):
        raise ValueError('A buyer requirement needs a confirmed value for every referenced field.')


def confirmed_requirement(item, specifications):
    """Buyer authority comes from confirmed values, never model paraphrases."""
    validate_buyer_basis(item, specifications)
    if requirement_kind(item) != 'buyer_requirement':
        return item
    texts = buyer_condition_texts(specifications)
    actual = '; '.join(texts[field] for field in item['buyer_field_ids'])
    return {**item, 'proposed_wording': item.get('proposed_wording', item['requirement']), 'requirement': actual}


def buyer_condition_texts(specifications):
    return {field: value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            for field, value in specifications.items()}


def issue_disposition(issues, obligations):
    """Deferred notes cannot hide unknown applicability or impersonate an advisory."""
    blocking, deferred = [], []
    for issue in issues:
        indexes = issue.obligation_indexes
        if any(index < 0 or index >= len(obligations) for index in indexes):
            raise ValueError('An RFP issue references an unavailable obligation.')
        if issue.stage == 'before_rfp':
            blocking.append(issue.detail)
            continue
        if not indexes:
            raise ValueError('A deferred RFP issue must identify its obligation indexes.')
        referenced = [obligations[index] for index in indexes]
        if any(applicability_gap(item) for item in referenced):
            raise ValueError('Unresolved legal applicability cannot be deferred to supplier responses.')
        if issue.stage == 'recommendation' and any(requirement_kind(item) != 'recommendation' for item in referenced):
            raise ValueError('A recommendation note cannot downgrade a mandatory requirement.')
        deferred.append(issue.model_dump())
    return blocking, deferred
