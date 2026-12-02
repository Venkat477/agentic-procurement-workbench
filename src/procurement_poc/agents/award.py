"""Explain the evaluated shortlist and prepare its buyer approval."""
from __future__ import annotations

import json
from typing import Any
from procurement_poc.domain.reporting import shortlist_decision_summary, shortlist_buyer_report, no_qualified_supplier_recovery


class AwardAdvisor:
    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        evaluation = inputs["evaluation"]
        qualified = evaluation.get("ranked_bids", [])
        ranked = evaluation.get("shortlist") or qualified
        technical_review = evaluation.get("technical_review_bids", [])
        incomplete = evaluation.get("incomplete_bids", [])
        ineligible = evaluation.get("ineligible_bids", [])
        unscored = evaluation.get("unscored_bids", [])
        historical = [
            item for item in evaluation.get("historical_supplier_ranking", [])
            if isinstance(item, dict) and item.get("history_score") is not None
        ]
        requested_shortlist_size = evaluation.get("requested_shortlist_size")
        if requested_shortlist_size is not None:
            historical = historical[:max(0, int(requested_shortlist_size))]
        rubric = evaluation.get("rubric_weights", {})
        qualified_count = int(evaluation.get("award_ready_count", len(qualified)) or 0)
        hard_eligible_count = int(evaluation.get("hard_constraint_eligible_count", 0) or 0)
        shortlist_count = len(ranked)

        def offer_summary(bid: dict[str, Any], position: int | None = None) -> dict[str, Any]:
            history = bid.get("vendor_history") if isinstance(bid.get("vendor_history"), dict) else {}
            record = {
                "vendor_id": bid.get("vendor_id"),
                "vendor": bid.get("vendor"),
                "quote_file_id": bid.get("quote_file_id"),
                "citation": bid.get("citation"),
                "rank": position,
                "weighted_score": bid.get("weighted_score"),
                "score_components": bid.get("score_components", {}),
                "currency": bid.get("currency"),
                "unit_price": bid.get("unit_price"),
                "effective_unit_price": bid.get("effective_unit_price", bid.get("unit_price")),
                "pack_size": bid.get("pack_size", 1),
                "tco_local": bid.get("tco_local"),
                "tco_usd": bid.get("tco_usd"),
                "freight_usd": bid.get("freight_usd"),
                "tax_included": bid.get("tax_included"),
                "tax_rate_applied_pct": bid.get("tax_rate_applied_pct"),
                "delivery_days": bid.get("lead_time_days"),
                "warranty_years": bid.get("effective_warranty_years", bid.get("warranty_years")),
                "ram_gb": bid.get("ram_gb"),
                "ssd_tb": bid.get("ssd_tb"),
                "machine_profile": bid.get("machine_profile"),
                "cpu_model": bid.get("cpu_model"),
                "operating_system": bid.get("operating_system"),
                "gpu_model": bid.get("gpu_model"),
                "sub_supplier": bid.get("sub_supplier"),
                "historical_performance_score": bid.get("history_score"),
                "history_status": bid.get("history_status"),
                "on_time_delivery_rate": history.get("on_time_delivery_rate"),
                "defect_rate": history.get("defect_rate"),
                "quote_response_rate": history.get("quote_response_rate"),
                "historical_transaction_count": history.get("transaction_count"),
                "qualification_reason": (
                    "Passed confirmed hard requirements; quote includes the commercial and technical fields needed for comparison; "
                    "supplier history supports a complete weighted score."
                ),
            }
            return {key: value for key, value in record.items() if value is not None}

        qualified_suppliers = [offer_summary(bid, index) for index, bid in enumerate(qualified, start=1)]
        shortlisted_suppliers = []
        shortlist_recipients = []
        for index, bid in enumerate(ranked, start=1):
            offer = offer_summary(bid, index)
            components = bid.get("score_components", {})
            offer["shortlisting_reason"] = (
                f"Ranked #{index} of the qualified offers using the buyer-approved weighted score "
                f"(cost {rubric.get('total_cost', 'n/a')}%, delivery {rubric.get('delivery', 'n/a')}%, "
                f"historical performance {rubric.get('historical_performance', 'n/a')}%); "
                f"component scores: {json.dumps(components, sort_keys=True)}."
            )
            history = bid.get("vendor_history") if isinstance(bid.get("vendor_history"), dict) else {}
            offer["email"] = history.get("email")
            offer["regions"] = history.get("regions", [])
            shortlisted_suppliers.append(offer)
            recipient = {
                key: value for key, value in {
                    "vendor_id": bid.get("vendor_id"),
                    "name": bid.get("vendor"),
                    "email": history.get("email"),
                    "regions": history.get("regions", []),
                }.items()
                if value is not None
            }
            shortlist_recipients.append(recipient)

        no_match_reasons = evaluation.get("no_match_reasons", {})
        top_reasons = sorted(
            ((str(reason), int(count)) for reason, count in no_match_reasons.items() if count),
            key=lambda item: (-item[1], item[0]),
        )[:6] if isinstance(no_match_reasons, dict) else []
        reason_text = "; ".join(f"{reason} ({count})" for reason, count in top_reasons)
        evidence_gaps = bool(technical_review or incomplete or unscored)
        if not ranked and evaluation.get("evaluation_status") == "no_eligible_candidates":
            quote_count = int(evaluation.get("quote_count_evaluated", 0) or 0)
            recommendation = (
                f"No qualified supplier can be recommended from the {quote_count} evaluated quote(s); "
                "the confirmed requirements remain unchanged."
            )
            if reason_text:
                recommendation += f" Recorded gaps: {reason_text}."
            invite_candidates = historical
            if invite_candidates:
                invite_names = ", ".join(
                    f"{item.get('name', 'Unknown vendor')} ({item.get('history_score')}/100)"
                    for item in invite_candidates
                )
                recommendation += (
                    f" Historical-performance invite prescreen only (not verified as meeting current specifications): {invite_names}."
                )
        elif not ranked and (technical_review or incomplete):
            review_vendors = ", ".join(str(bid.get("vendor", "Unknown vendor")) for bid in technical_review)
            incomplete_vendors = ", ".join(str(bid.get("vendor", "Unknown vendor")) for bid in incomplete)
            reasons = []
            if technical_review:
                reasons.append(f"technical review is required for {review_vendors}")
            if incomplete:
                reasons.append(f"commercial quote data is missing for {incomplete_vendors}")
            excluded_count = len(evaluation.get("ineligible_bids", []) or [])
            if excluded_count:
                reasons.append(f"{excluded_count} quote record(s) fail confirmed hard requirements")
            recommendation = "No supplier is fully qualified for award yet; " + "; ".join(reasons) + ". Resolve these evidence or compliance gaps before ranking."
            invite_candidates = historical
            if invite_candidates:
                invite_names = ", ".join(
                    f"{item.get('name', 'Unknown vendor')} ({item.get('history_score')}/100)"
                    for item in invite_candidates
                )
                recommendation += (
                    f" Historical-performance invite prescreen only (not verified as meeting current specifications): {invite_names}."
                )
        elif not ranked and evaluation.get("unscored_bids"):
            vendors = ", ".join(str(bid.get("vendor", "Unknown vendor")) for bid in evaluation["unscored_bids"])
            recommendation = f"No supplier is fully qualified for weighted ranking because supplier-history measures are incomplete for: {vendors}. Resolve those records before comparing scores."
        elif not ranked:
            invite_candidates = historical
            recommendation = "No supplier is fully qualified for award; resolve the recorded hard-rule, quote-completeness, or history gaps before proceeding."
            if invite_candidates:
                invite_names = ", ".join(
                    f"{item.get('name', 'Unknown vendor')} ({item.get('history_score')}/100)"
                    for item in invite_candidates
                )
                recommendation += (
                    f" Historical-performance invite prescreen only (not an award list): {invite_names}."
                )
        else:
            first = ranked[0]
            if first.get("currency") == "INR" and first.get("tco_local") is not None:
                cost = f"INR ₹{first['tco_local']:,.0f}"
            else:
                cost = f"USD {first['tco_usd']:,.2f}"
            recommendation = (
                f"{qualified_count} supplier(s) qualified for award; {shortlist_count} supplier(s) are shortlisted. "
                f"Shortlist leader: {first['vendor']} scored {first.get('weighted_score', 0):.1f}/100 "
                f"under the disclosed cost, delivery, and historical-performance rubric; TCO is {cost}. "
                f"Historical record: {first.get('history_status', 'unavailable')}."
            )
            if len(ranked) > 1:
                shortlist_rows = []
                for index, bid in enumerate(ranked, start=1):
                    bid_currency = str(bid.get("currency") or "")
                    bid_tco = bid.get("tco_local")
                    tco_label = f", TCO {bid_currency} {float(bid_tco):,.2f}" if bid_tco is not None else ""
                    shortlist_rows.append(
                        f"{index}. {bid.get('vendor', 'Unknown vendor')} ({bid.get('weighted_score', 0):.1f}/100{tco_label})"
                    )
                recommendation += (
                    f" Quote-verified shortlist ({len(ranked)} supplier(s)): "
                    + "; ".join(shortlist_rows)
                    + "."
                )
            if technical_review:
                count = len(technical_review)
                recommendation += f" This is provisional: {count} other eligible bid{'s' if count != 1 else ''} {'remain' if count != 1 else 'remains'} on technical review and {'are' if count != 1 else 'is'} excluded from the award ranking."
            if incomplete:
                count = len(incomplete)
                recommendation += f" This is provisional: {count} quote{'s' if count != 1 else ''} {'are' if count != 1 else 'is'} missing required commercial values and {'were' if count != 1 else 'was'} excluded from TCO ranking."
            spend_analysis = evaluation.get("historical_spend_analysis")
            if isinstance(spend_analysis, dict):
                vendor_benchmark = next(
                    (item for item in spend_analysis.get("vendor_benchmarks", []) if item.get("vendor_id") == first.get("vendor_id")),
                    None,
                )
                if vendor_benchmark and vendor_benchmark.get("average_unit_spend_usd") is not None:
                    recommendation += (
                        " Historical spend context (not included in the award score): "
                        f"{vendor_benchmark['approved_po_count']} approved POs across "
                        f"{vendor_benchmark['approved_quantity']} units averaged "
                        f"USD {vendor_benchmark['average_unit_spend_usd']:,.2f} net spend per unit."
                    )
                    evidence_ids = vendor_benchmark.get("evidence_po_ids", [])
                    if evidence_ids:
                        recommendation += " Example spend records: " + ", ".join(str(value) for value in evidence_ids[:3]) + "."
                elif vendor_benchmark:
                    recommendation += " No approved spend benchmark is available for the recommended vendor."
        workflow_control = None
        if evidence_gaps or not qualified_count:
            gap_details = []
            if technical_review:
                gap_details.append(f"{len(technical_review)} quote(s) need technical review")
            if incomplete:
                gap_details.append(f"{len(incomplete)} quote(s) are missing commercial data")
            if unscored:
                gap_details.append(f"{len(unscored)} supplier record(s) lack verified history")
            gap_summary = "; ".join(gap_details)
            outcome_detail = recommendation
            if reason_text and reason_text not in outcome_detail:
                outcome_detail += f" Evidence gaps: {reason_text}."
            workflow_control = {
                "status": "needs_buyer_input",
                "reason": (
                    f"{outcome_detail} Additional decision-relevant evidence remains unresolved: {gap_summary}."
                    if gap_summary else outcome_detail
                ),
                "question": (
                    "No suppliers qualify under the current confirmed requirements and available evidence. "
                    "Would you like to update your requirements within policy limits, provide new supplier evidence, or stop this request?"
                    if not qualified_count else
                    "Some supplier evidence remains unresolved. Would you like to provide updated evidence, "
                    "or proceed using only the currently qualified shortlist?"
                ),
                "resolvable_by_agent_ids": [],
                "resolves_step_ids": [],
                "may_be_resolved_by_approval": bool(shortlist_count),
            }
            if not qualified_count:
                workflow_control.update(no_qualified_supplier_recovery(evaluation))
        citations = [bid["citation"] for bid in ranked if bid.get("citation")]
        excluded = []
        seen_exclusions = set()
        for status, group in (
            ("hard_requirement_failed", ineligible),
            ("technical_review_required", technical_review),
            ("commercial_data_incomplete", incomplete),
            ("history_unverified", unscored),
        ):
            for bid in group:
                key = str(bid.get("quote_file_id") or bid.get("citation") or bid.get("vendor_id") or bid.get("vendor") or id(bid))
                if key in seen_exclusions:
                    continue
                seen_exclusions.add(key)
                excluded.append({
                    "vendor": bid.get("vendor"),
                    "vendor_id": bid.get("vendor_id"),
                    "status": status,
                    "reason": bid.get("reason"),
                    "hard_rule_failures": bid.get("hard_rule_failures", []),
                    "technical_review_findings": bid.get("technical_review_findings", []),
                    "citation": bid.get("citation"),
                })
        result = {
            "recommendation": recommendation,
            "quantity": evaluation.get("quantity"),
            "qualification_checklist": evaluation.get("qualification_checklist"),
            "rubric_weights": rubric,
            "evaluation_status": evaluation.get("evaluation_status"),
            "quote_count_evaluated": int(evaluation.get("quote_count_evaluated", 0) or 0),
            "hard_constraint_eligible_count": hard_eligible_count,
            "qualified_count": qualified_count,
            "shortlisted_count": shortlist_count,
            "not_qualified_quote_count": len(excluded),
            "count_note": "Technical-review, commercial-incomplete, and hard-failure categories can overlap; the not-qualified quote count is deduplicated by quote evidence.",
            "shortlist_limit": requested_shortlist_size,
            "technical_review_count": len(technical_review),
            "commercial_incomplete_count": len(incomplete),
            "history_unverified_count": len(unscored),
            "exclusion_reasons": dict(top_reasons),
            "no_qualification_explanation": (reason_text or recommendation) if qualified_count == 0 else "",
            "qualified_suppliers": qualified_suppliers,
            "shortlisted_suppliers": shortlisted_suppliers,
            "shortlist_recipients": shortlist_recipients,
            "citations": citations,
            "scorecard": ranked,
            "excluded_quotes": excluded,
            "requires_buyer_approval": bool(shortlist_count),
            "workflow_control": workflow_control,
            "approval_message": (
                "Review the qualification counts, vendor offers, and ranking reasons. Some supplier evidence remains unresolved; approval proceeds only with the fully qualified shortlist and does not waive any requirement. It does not award a contract."
                if evidence_gaps and shortlist_count else
                "Review the qualification counts, vendor offers, and ranking reasons. Approval confirms this shortlist for any dependent workflow stage; it does not award a contract."
            ),
        }
        result["decision_summary"] = shortlist_decision_summary(result)
        result["buyer_report"] = shortlist_buyer_report(result["decision_summary"])
        return result
