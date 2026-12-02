"""Explicit PoC delivery addresses, separate from researched supplier contact evidence."""

DEMO_EMAIL_DOMAIN = 'suppliers.example.test'
DEMO_DELIVERY_NOTICE = 'Demo addresses are generated for this PoC. No email will be sent. Supplier capabilities still need verification.'


def demo_recipient(recipient):
    identity = str(recipient.get('vendor_id') or '').strip()
    name = str(recipient.get('name') or '').strip()
    if not identity or not name:
        raise ValueError('Select a supplier with a name and reference before preparing the demo RFP.')
    return {'vendor_id': identity, 'name': name,
            'email': f'demo-{identity.encode("utf-8").hex()}@{DEMO_EMAIL_DOMAIN}'}
