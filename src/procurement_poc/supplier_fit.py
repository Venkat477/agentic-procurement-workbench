"""Separate supplier role evidence from certification and award qualification."""


def supplier_fit(candidate, source):
    role = candidate.service_role
    quote = candidate.service_role_evidence.strip()
    excerpt = str(source.get('excerpt') or '')
    supported = bool(quote) and ' '.join(quote.casefold().split()) in ' '.join(excerpt.casefold().split())
    # A model-generated search summary or a URL alone cannot establish scope fit.
    if not supported:
        role = 'unconfirmed'
    return {
        'service_role': role,
        'service_role_reason': candidate.service_role_reason if supported else 'Full-service capability has not been established from retrieved source text.',
        'service_role_evidence': quote if supported else '',
        'service_role_evidence_status': 'source_supported' if supported else 'not_established',
        'suggested_for_invitation': role == 'primary_provider' and supported,
    }
