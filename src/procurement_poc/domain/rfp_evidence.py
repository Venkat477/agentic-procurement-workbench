"""Reconcile RFP obligations without using mutable wording as their only identity."""
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json

from procurement_poc.domain.research_evidence import grounded_obligation, obligation_key, text_key, unique_issues, validate_sources
from procurement_poc.domain.requirement_policy import applicability_gap, issue_disposition, requirement_kind, validate_buyer_basis, confirmed_requirement


def requirement_id(obligation):
    value = json.dumps(obligation_key(obligation), ensure_ascii=False)
    return 'requirement_' + hashlib.sha256(value.encode()).hexdigest()[:16]


def brief_with_requirement_ids(brief):
    result = deepcopy(brief)
    result['compliance_requirements'] = [
        {**item, 'requirement_id': requirement_id(item)}
        for item in brief.get('compliance_requirements', [])]
    return result


@dataclass
class RFPEvidence:
    ready: bool
    obligations: list[dict]
    issues: list[str]
    resolutions: list[dict]
    deferred_issues: list[dict]


def research_feedback(draft, brief, sources, assessment):
    """Explain deterministic blockers to the next attempt, without changing evidence."""
    unresolved = {text_key(issue) for issue in assessment.issues}
    requirements = {}
    for item in [*brief.get('compliance_requirements', []), *(o.model_dump() for o in draft.obligations)]:
        if text_key(item['requirement']) not in unresolved:
            continue
        gaps = []
        for source_id in [*item['source_ids'], *item.get('invalid_source_ids', [])]:
            source = sources.get(source_id, {})
            if not str(source.get('excerpt') or '').strip():
                gaps.append({'source_id': source_id,
                    'retrieval_status': source.get('retrieval_status', 'no_source_text'),
                    'reason': source.get('retrieval_reason') or 'No retrieved source text is available for this citation.'})
        requirements[obligation_key(item)] = {
            'requirement_id': requirement_id(item), 'requirement': item['requirement'],
            'jurisdiction': item['jurisdiction'], 'kind': item.get('kind', 'unclassified'),
            'model_verification': item['verification'], 'source_gaps': gaps,
            'required_action': (
                'Reassess this clause against retrieved evidence for the confirmed jurisdiction and service scope. '
                'Every citation used to establish applicability must have supporting source text. '
                'Replace unsupported citations only with relevant retrieved evidence; changing verification alone cannot resolve missing text. '
                'If applicability remains uncertain, retain needs_review, set compliance_research_complete=false, '
                'and explain the remaining gap. Supplier qualification evidence is due with proposals.')}
    return {'ready': assessment.ready,
            'completion_claim_conflicts': bool(draft.compliance_research_complete) and not assessment.ready,
            'blocking_issues': assessment.issues, 'requirements': list(requirements.values())}


def assess_rfp_evidence(draft, brief, sources):
    """Missing applicability evidence wins over prose validation and completion flags.

    Previously unresolved wording may be corrected with an explicit link to its
    original record. A link alone never establishes that the issue is resolved.
    Already established requirements keep their existing preservation rule.
    """
    originals = brief.get('compliance_requirements', [])
    for question in draft.buyer_questions:
        value = brief.get('specifications', {}).get(question.field_id)
        if question.issue == 'missing' and value is not None and value != '' and value != []:
            raise ValueError(f'Buyer scope field {question.field_id} is already confirmed; do not ask for it as missing.')
    previous = [grounded_obligation(item, sources) for item in originals]
    by_id = {requirement_id(item): item for item in originals}
    current = [grounded_obligation(item, sources) for item in draft.obligations]
    contract_errors = []
    for item in current:
        try:
            validate_buyer_basis(item, brief.get('specifications', {}))
        except ValueError as error:
            contract_errors.append(str(error))
    if contract_errors:
        raise ValueError('; '.join(dict.fromkeys(contract_errors)))
    raw_current = current
    current = [confirmed_requirement(item, brief.get('specifications', {})) for item in current]
    previous = [confirmed_requirement(item, brief.get('specifications', {})) for item in previous]
    linked, target_ids, resolutions = {}, set(), []
    for resolution in draft.requirement_resolutions:
        identity, index = resolution.prior_requirement_id, resolution.replacement_index
        if identity not in by_id:
            raise ValueError('RFP resolution references an unknown prior requirement ID.')
        if identity in linked or index in target_ids:
            raise ValueError('Each prior requirement and replacement must have a unique resolution link.')
        if index >= len(current):
            raise ValueError('RFP resolution references an unavailable replacement obligation.')
        prior, replacement = by_id[identity], current[index]
        if prior.get('verification') != 'needs_review':
            raise ValueError('A resolution cannot replace an established mandatory requirement.')
        correction = (requirement_kind(prior) == 'legal_requirement'
                      and requirement_kind(replacement) != 'legal_requirement')
        if correction:
            if requirement_kind(replacement) not in {'buyer_requirement', 'recommendation'} or not resolution.classification_evidence:
                raise ValueError('Correcting a tentative legal classification requires quoted applicability evidence and an explicit buyer or recommendation basis.')
            if not resolution.reason.strip():
                raise ValueError('Explain why the quoted scope evidence supports the classification correction.')
        for evidence in resolution.classification_evidence:
            validate_sources([evidence.source_id], sources)
            excerpt = str(sources[evidence.source_id].get('excerpt') or '')
            if not evidence.quote.strip() or evidence.quote not in excerpt:
                raise ValueError('Classification evidence must quote an exact passage from retrieved source text, not a generated summary.')
        if text_key(prior['jurisdiction']) != text_key(replacement['jurisdiction']):
            raise ValueError('A resolution cannot change the prior requirement jurisdiction.')
        linked[identity] = replacement
        target_ids.add(index)
        resolutions.append({**resolution.model_dump(), 'classification_changed': correction,
                            'original_requirement': deepcopy(prior),
                            'replacement_requirement': deepcopy(replacement)})
    # Same text and jurisdiction already provide an unambiguous identity. Do not
    # ask a model to reconstruct database links for an unchanged legacy advisory.
    for prior in previous:
        identity = requirement_id(prior)
        if identity in linked or requirement_kind(prior) != 'unclassified' or not applicability_gap(prior):
            continue
        matches = [index for index, item in enumerate(raw_current)
                   if obligation_key(item) == obligation_key(prior) and requirement_kind(item) == 'recommendation']
        if (len(matches) != 1 or matches[0] in target_ids
                or sum(obligation_key(item) == obligation_key(prior) for item in previous) != 1):
            continue
        index = matches[0]; replacement = current[index]
        linked[identity] = replacement; target_ids.add(index)
        resolutions.append({'prior_requirement_id': identity, 'replacement_index': index,
            'reason': 'Previously unclassified advice is now explicitly a recommendation; its wording and jurisdiction are unchanged.',
            'link_origin': 'exact_text_and_jurisdiction', 'original_requirement': deepcopy(prior),
            'replacement_requirement': deepcopy(replacement)})
    blocking, deferred = issue_disposition(draft.unresolved_issues, current)
    unresolved = [*(q.question for q in draft.buyer_questions), *blocking,
                  *(item['requirement'] for item in current if applicability_gap(item))]
    established = {obligation_key(item): item for item in current if item['verification'] == 'sourced_requirement'}
    for prior in previous:
        if not applicability_gap(prior):
            continue
        replacement = linked.get(requirement_id(prior))
        if not replacement:
            candidate = established.get(obligation_key(prior))
            if candidate and requirement_kind(candidate) in {'legal_requirement', 'unclassified'}:
                replacement = candidate
        if not replacement:
            unresolved.append(prior['requirement'])
        elif applicability_gap(replacement):
            unresolved.append(replacement['requirement'])
    obligations = {obligation_key(item): item for item in current}
    for prior in previous:
        if not applicability_gap(prior):
            candidate = obligations.get(obligation_key(prior))
            if (candidate and requirement_kind(prior) in {'legal_requirement', 'unclassified'}
                    and requirement_kind(candidate) not in {'legal_requirement', 'unclassified'}):
                raise ValueError('An established mandatory requirement cannot be reclassified as optional.')
            obligations[obligation_key(prior)] = deepcopy(prior)
    issues = unique_issues(unresolved)
    return RFPEvidence(bool(draft.compliance_research_complete) and not issues,
                       list(obligations.values()), issues, resolutions, deferred)
