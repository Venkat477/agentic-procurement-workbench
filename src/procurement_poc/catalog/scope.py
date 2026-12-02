"""Catalog-owned request boundaries, independent of any procurement category."""
from __future__ import annotations

import re


def request_in_scope(schema, request):
    scope = schema.get('x-request-scope') or {}
    patterns = scope.get('match_any', [])
    return not patterns or any(re.search(pattern, str(request), re.I) for pattern in patterns)


def validate_request_scope(schema, request, name):
    if not request_in_scope(schema, request):
        scope = schema['x-request-scope']
        raise ValueError(f"{name} is outside the current request scope. {scope['description']} {scope.get('alternative', '')}")
