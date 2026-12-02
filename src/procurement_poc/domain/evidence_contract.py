"""Bind research citations to the authoritative source catalog for each model call."""
from langchain_core.utils.function_calling import convert_to_openai_function


def evidence_response_schema(model, source_ids):
    """Keep the domain model for parsing, with finite source choices on the wire.

    This constrains provenance, not whether a source actually supports a claim.
    Empty catalogs permit empty collections and null optional references only.
    """
    schema = convert_to_openai_function(model, strict=True)['parameters']
    schema['title'] = model.__name__
    ids = sorted(set(source_ids))

    def visit(node):
        if isinstance(node, list):
            for item in node:
                visit(item)
        elif isinstance(node, dict):
            for name, field in node.get('properties', {}).items():
                if name == 'source_ids':
                    field['items'] = {'type': 'string', 'enum': ids or ['NO_SOURCE_AVAILABLE']}
                    if not ids:
                        field['maxItems'] = 0
                elif name in {'source_id', 'website_source_id', 'email_source_id'}:
                    nullable = any(option.get('type') == 'null' for option in field.get('anyOf', []))
                    reference = {'type': 'string', 'enum': ids or ['NO_SOURCE_AVAILABLE']}
                    field.pop('type', None)
                    field.pop('anyOf', None)
                    field.update({'anyOf': [reference, {'type': 'null'}]} if nullable and ids
                                 else {'type': 'null'} if nullable else reference)
                elif not ids and name in {'candidates', 'classification_evidence'}:
                    field['maxItems'] = 0
            for value in node.values():
                visit(value)
    visit(schema)
    return schema
