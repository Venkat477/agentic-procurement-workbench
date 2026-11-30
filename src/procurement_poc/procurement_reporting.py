"""Compact procurement decision evidence and deterministic buyer-facing reports."""
from __future__ import annotations

from typing import Any


def no_qualified_supplier_recovery(evaluation: dict[str, Any]) -> dict[str, str]:
    """Point to buyer ambiguity or the fewest unresolved checks, without waiving policy."""
    checklist = evaluation.get("qualification_checklist") or {}
    rows = checklist.get("rows", [])
    criteria = {item["id"]: item for item in checklist.get("criteria", [])}
    for row in rows:
        for key, check in row.get("checks", {}).items():
            if check.get("clarification_question"):
                criterion = criteria.get(key, {})
                detail = f"Clarify {criterion.get('label', key)}: {criterion.get('required')!r} does not establish the intended constraint."
                return {"reason": "No suppliers can be confirmed yet. " + detail,
                        "question": detail + " " + check["clarification_question"]
                        + " Choose Update confirmed requirements to save the answer, or stop this request."}
    candidates = []
    for row in rows:
        issues = [(key, check) for key, check in row.get("checks", {}).items() if check.get("status") != "pass"]
        if issues:
            candidates.append((len(issues), str(row.get("vendor") or "Supplier"), issues))
    nearest = []
    for _, vendor, issues in sorted(candidates, key=lambda item: (item[0], item[1]))[:2]:
        descriptions = [
            f"{criteria.get(key, {}).get('label', key)}: {check.get('detail') or ('does not meet the confirmed requirement' if check.get('status') == 'fail' else 'needs supporting quote evidence')}"
            for key, check in issues[:3]
        ]
        if len(issues) > 3:
            descriptions.append(f"{len(issues) - 3} more checks need attention in the comparison")
        nearest.append(f"{vendor} — " + "; ".join(descriptions))
    detail = " Closest offers still needing resolution: " + " | ".join(nearest) + "." if nearest else ""
    if not nearest:
        gaps = [f"{len(evaluation.get(key) or [])} {label}" for key, label in (
            ("technical_review_bids", "quotes need technical review"),
            ("incomplete_bids", "quotes lack commercial data"),
            ("unscored_bids", "supplier records lack verified history"),
        ) if evaluation.get(key)]
        gaps.extend(f"{reason} ({count})" for reason, count in sorted(
            (evaluation.get("no_match_reasons") or {}).items(), key=lambda item: (-item[1], item[0]))[:3])
        if gaps:
            detail = " Recorded gaps: " + "; ".join(gaps) + "."
    return {
        "reason": "No suppliers qualify under the confirmed requirements and available evidence." + detail,
        "question": "No suppliers qualify yet." + detail
        + " Provide the missing supplier evidence, update your requirements only if your need has changed and policy permits it, or stop this request.",
    }


SHORTLIST_SCOPE = (
    "Supplier evaluation and shortlist review only. Shortlist approval is not a contract award, "
    "RFP distribution, purchase order, or delivery confirmation."
)

OFFER_FIELDS = (
    "vendor", "vendor_id", "rank", "weighted_score", "currency", "unit_price", "tco_local", "tco_usd",
    "delivery_days", "warranty_years", "ram_gb", "ssd_tb", "machine_profile", "cpu_model",
    "operating_system", "gpu_model", "history_status", "historical_performance_score",
    "on_time_delivery_rate", "defect_rate", "quote_response_rate", "score_components", "citation",
)


def shortlist_decision_summary(award: dict[str, Any]) -> dict[str, Any]:
    """Keep every shortlisted offer; omit duplicate scorecards and raw documents."""
    return {
        "stage": "supplier_shortlist", "scope": SHORTLIST_SCOPE,
        "quantity": award.get("quantity"), "rubric_weights": award.get("rubric_weights", {}),
        "counts": {key: award[key] for key in (
            "quote_count_evaluated", "hard_constraint_eligible_count", "qualified_count",
            "shortlisted_count", "not_qualified_quote_count", "technical_review_count",
            "commercial_incomplete_count", "history_unverified_count")},
        "offers": [{key: offer.get(key) for key in OFFER_FIELDS}
                   for offer in award["shortlisted_suppliers"]],
        "exclusions": award["excluded_quotes"],
        "ram_summary": (award.get("qualification_checklist") or {}).get("ram_summary"),
        "count_note": award["count_note"],
    }


def shortlist_buyer_report(summary: dict[str, Any]) -> str:
    """Describe achieved work without claiming any downstream procurement action."""
    counts = summary["counts"]
    paragraphs = [
        "Supplier evaluation and shortlist review are complete. " + SHORTLIST_SCOPE,
        f"Evaluated {counts['quote_count_evaluated']} quotes: "
        f"{counts['hard_constraint_eligible_count']} passed the hard-constraint checks, "
        f"{counts['qualified_count']} fully qualified and {counts['shortlisted_count']} were shortlisted.",
    ]
    ram = summary.get("ram_summary")
    if ram and ram.get("minimum_gb") is not None:
        paragraphs.append(f"RAM minimum: {ram['minimum_gb']} GB. {ram['pass']} quotes meet it, "
                          f"{ram['fail']} are below it and {ram['review']} do not state RAM. "
                          "RAM compliance alone does not establish overall qualification.")
    if summary.get("quantity") is not None:
        paragraphs.append(f"TCO is calculated for the confirmed quantity of {summary['quantity']} units.")
    weights = summary.get("rubric_weights") or {}
    if weights:
        paragraphs.append(f"Buyer-confirmed ranking weights: cost {weights.get('total_cost')}%, "
                          f"delivery {weights.get('delivery')}%, historical performance {weights.get('historical_performance')}%.")
    def value(offer: dict[str, Any], key: str) -> Any:
        result = offer.get(key)
        return "not stated" if result is None else result

    def money(offer: dict[str, Any], key: str) -> str:
        amount = offer.get(key)
        return "not stated" if amount is None else f"{amount:,.2f}"

    for offer in summary["offers"]:
        components = offer.get("score_components") or {}
        paragraphs.append(
            f"{offer['rank']}. {offer['vendor']} — score {value(offer, 'weighted_score')}/100; "
            f"unit price {value(offer, 'currency')} {money(offer, 'unit_price')}; "
            f"TCO {value(offer, 'currency')} {money(offer, 'tco_local')} "
            f"(USD {money(offer, 'tco_usd')}). "
            f"Quoted delivery: {value(offer, 'delivery_days')} days; warranty: {value(offer, 'warranty_years')} years. "
            f"Offer: {value(offer, 'machine_profile')}; {value(offer, 'ram_gb')} GB RAM; "
            f"{value(offer, 'ssd_tb')} TB SSD; {value(offer, 'cpu_model')}; "
            f"{value(offer, 'operating_system')}; {value(offer, 'gpu_model')}. "
            f"Ranking components: cost {components.get('total_cost', 'not stated')}, "
            f"delivery {components.get('delivery', 'not stated')}, "
            f"history {components.get('historical_performance', 'not stated')}. "
            f"History rates: on-time delivery {value(offer, 'on_time_delivery_rate')}, "
            f"defects {value(offer, 'defect_rate')}, quote response {value(offer, 'quote_response_rate')}. "
            f"Evidence: {value(offer, 'citation')}."
        )
    if any(offer.get("history_status") == "synthetic_demo_history" for offer in summary["offers"]):
        paragraphs.append("These comparisons use local sample quotes and synthetic supplier history; they are not live supplier commitments.")
    if any(counts[key] for key in ("technical_review_count", "commercial_incomplete_count", "history_unverified_count")):
        paragraphs.append(
            f"The comparison remains provisional: {counts['technical_review_count']} quotes need technical review, "
            f"{counts['commercial_incomplete_count']} lack commercial data and "
            f"{counts['history_unverified_count']} lack verified history. "
            "Proceeding with the shortlist does not resolve or waive those exclusions. " + summary["count_note"]
        )
    if summary["exclusions"]:
        reasons = []
        for excluded in summary["exclusions"]:
            findings = [*excluded.get("hard_rule_failures", []), *excluded.get("technical_review_findings", [])]
            if excluded.get("reason"):
                findings.append(excluded["reason"])
            reasons.append(f"{excluded.get('vendor', 'Unknown vendor')}: " + "; ".join(dict.fromkeys(findings)))
        paragraphs.append("Excluded offers: " + ". ".join(reasons) + ".")
    paragraphs.append("No supplier was contacted and no order was placed by this shortlist stage. "
                      "To continue sourcing, request the next procurement stage, such as RFP preparation for review.")
    return "\n\n".join(paragraphs)
