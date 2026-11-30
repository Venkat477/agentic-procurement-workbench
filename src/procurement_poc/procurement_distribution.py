"""Approved recipient boundaries and receipt-backed RFP distribution outcomes."""
from __future__ import annotations

import hashlib
import json
from typing import Any


DISTRIBUTION_SCOPE = (
    "Final RFP review and approved-recipient distribution. Local dispatch is simulated; "
    "this is not a purchase order, contract award, or confirmation of goods delivery or service performance."
)


def recipient_key(recipient: dict[str, Any]) -> tuple[str, str]:
    if not isinstance(recipient, dict):
        raise ValueError("An approved recipient must be a supplier record")
    identity = str(recipient.get("vendor_id") or "").strip()
    email = str(recipient.get("email") or "").strip().casefold()
    if not identity or not email:
        raise ValueError("Approved recipients need a vendor ID and delivery address")
    return identity, email


def approved_recipients(rfp: dict[str, Any], supplied: list[Any]) -> list[dict[str, Any]]:
    if rfp.get("buyer_approved") is not True:
        raise ValueError("Supplier distribution requires the buyer-approved final RFP checkpoint.")
    if not isinstance(rfp.get("document"), dict) or not rfp["document"]:
        raise ValueError("Supplier distribution requires the approved RFP document.")
    approved = rfp.get("selected_suppliers")
    if not isinstance(approved, list) or not approved:
        raise ValueError("Supplier distribution requires a non-empty approved shortlist carried by the final RFP.")
    expected = [recipient_key(item) for item in approved]
    actual = [recipient_key(item) for item in supplied]
    if len(set(expected)) != len(expected) or len(set(actual)) != len(actual):
        raise ValueError("Duplicate recipients cannot be used to confirm full distribution")
    if set(expected) != set(actual):
        raise ValueError("Supplier distribution must match the exact buyer-approved vendor IDs and delivery addresses.")
    # Transport receives the approved records, never a caller's altered fields.
    return approved


def rfp_digest(rfp: dict[str, Any]) -> str:
    document = {"document": rfp.get("document"), "selected_suppliers": rfp.get("selected_suppliers")}
    return hashlib.sha256(json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def distribution_outcome(rfp: dict[str, Any], recipients: list[dict[str, Any]], receipt: dict[str, Any]) -> dict[str, Any]:
    expected = {recipient_key(recipient) for recipient in recipients}
    mode = receipt.get("dispatch_status")
    entries = receipt.get("recipient_results")
    entries = entries if isinstance(entries, list) else []
    issues = []
    if mode not in {"simulated_not_sent", "sent", "delivered"}:
        issues.append("The dispatch is not confirmed complete")
    if not receipt.get("dispatch_id") or receipt.get("rfp_digest") != rfp_digest(rfp):
        issues.append("The receipt is missing or does not identify the approved RFP")
    actual = []
    receipt_ids = []
    successful = set()
    for entry in entries:
        try:
            key = recipient_key(entry)
        except ValueError:
            issues.append("A recipient receipt lacks its approved identity/address")
            continue
        actual.append(key)
        token = entry.get("receipt_id")
        if token:
            receipt_ids.append(str(token))
        if key in expected and entry.get("status") == mode and token and mode in {"simulated_not_sent", "sent", "delivered"}:
            successful.add(key)
        else:
            issues.append("A recipient is unapproved, pending, failed, or missing a delivery receipt")
    if set(actual) != expected or len(actual) != len(expected) or len(set(actual)) != len(actual):
        issues.append("Receipts must cover every approved recipient exactly once")
    if len(receipt_ids) != len(expected) or len(set(receipt_ids)) != len(receipt_ids):
        issues.append("Each approved recipient needs its own receipt identifier")
    if receipt.get("supplier_count") != len(expected):
        issues.append("The reported recipient count does not match the approved RFP")
    complete = bool(expected) and not issues
    summary = {
        "stage": "rfp_distribution", "scope": DISTRIBUTION_SCOPE,
        "complete": complete, "dispatch_status": mode,
        "rfp_title": rfp.get("title"), "rfp_digest": rfp_digest(rfp),
        "approved_recipient_count": len(expected), "confirmed_recipient_count": len(successful),
        "recipient_results": entries, "issues": list(dict.fromkeys(issues)),
    }
    if complete:
        action = "simulated for" if mode == "simulated_not_sent" else "sent to" if mode == "sent" else "delivered to"
        report = f"The final RFP was reviewed and approved. Distribution was {action} all {len(expected)} approved recipients. This sourcing workflow is complete."
        if rfp.get('document', {}).get('recipient_mode') == 'demo':
            report += "\n\nFinal invitation shortlist — supplier qualification remains pending:"
        report += "\n\n" + "\n".join(
            f"- {entry.get('name') or entry['vendor_id']}"
            for entry in entries
        )
        if mode == "simulated_not_sent":
            report += "\n\nThis was a local PoC simulation. No email or vendor portal was contacted."
        report += " No purchase order was placed and goods delivery or service performance has not been confirmed."
    else:
        report = "RFP distribution remains incomplete. " + "; ".join(summary["issues"]) + "."
    return {
        **receipt, "distribution_complete": complete, "distribution_summary": summary, "buyer_report": report,
        "workflow_control": None if complete else {
            "status": "needs_buyer_input", "reason": report,
            "question": "Distribution is not confirmed for every approved recipient. Please reconcile the receipts before deciding whether to retry or stop.",
            "resolvable_by_agent_ids": [], "resolves_step_ids": [], "may_be_resolved_by_approval": False,
        },
    }
