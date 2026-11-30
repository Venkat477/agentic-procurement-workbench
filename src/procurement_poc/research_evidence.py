"""Source provenance and requirement identity, independent of procurement category."""
from copy import deepcopy

from pydantic import BaseModel


def source_catalog(research, previous_sources=()):
    """A lookup without page text cannot erase text already retrieved for the same URL."""
    sources = {}
    for source in [*previous_sources, *(source for result in research for source in result['sources'])]:
        identity = source['source_id']
        previous = sources.get(identity)
        if previous and previous.get('url') != source.get('url'):
            raise ValueError('The same research source ID cannot identify different URLs.')
        if previous and str(previous.get('excerpt') or '').strip() and not str(source.get('excerpt') or '').strip():
            retained = deepcopy(previous)
            retained['refresh_without_text'] = {
                'retrieved_at': source.get('retrieved_at'),
                'retrieval_status': source.get('retrieval_status') or 'no_source_text',
            }
            sources[identity] = retained
        else:
            sources[identity] = deepcopy(source)
    return sources


def validate_sources(ids, sources):
    missing = sorted(set(ids) - set(sources))
    if missing:
        raise ValueError('Research cited a source that was not returned by the search tool: ' + ', '.join(missing))


def grounded_obligation(obligation, sources):
    """A URL or generated search summary alone cannot substantiate an obligation."""
    value = obligation.model_dump() if isinstance(obligation, BaseModel) else dict(obligation)
    validate_sources(value['source_ids'], sources)
    if not value['source_ids'] or not all(str(sources[source_id].get('excerpt') or '').strip() for source_id in value['source_ids']):
        value['verification'] = 'needs_review'
    return value


def intake_obligation(obligation, sources):
    """Retain a tentative claim without trusting or guessing its invalid citations.

    Buyer fields are validated independently. This record remains in the immutable
    brief and must be resolved at the final RFP gate, including after checkpoint resume.
    """
    value = obligation.model_dump()
    missing = sorted(set(value['source_ids']) - set(sources))
    if missing:
        value.update(reported_source_ids=list(value['source_ids']), invalid_source_ids=missing,
                     source_ids=[sid for sid in value['source_ids'] if sid in sources],
                     verification='needs_review',
                     evidence_issue='The research draft cited unavailable source references. Applicability remains unresolved.')
    return grounded_obligation(value, sources)


def text_key(value):
    return ' '.join(value.split()).rstrip('.;').casefold()


def obligation_key(value):
    return text_key(value['requirement']), text_key(value['jurisdiction'])


def unique_issues(values):
    result = {}
    for value in values:
        result.setdefault(text_key(value), value.strip())
    return list(result.values())
