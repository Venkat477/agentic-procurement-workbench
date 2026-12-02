"""Evaluation adapters for the local synthetic procurement corpus."""
from __future__ import annotations

from typing import Any

from procurement_poc.domain.qualification import (
    technical_requirement_findings as _technical_requirement_findings,
    qualification_checklist,
)
from procurement_poc.tools.tracing import _traced_tool_call
from procurement_poc.tools.suppliers import _rank_supplier_history


class EvaluationTools:
    shared_subsuppliers = {"Northwind Components": ["Acme Circuits"], "Contoso Systems": ["Acme Circuits"], "Xenon Systems": ["Micron Singapore"], "Ypsilon Devices": ["Micron Singapore"]}


    fx_to_usd = {"USD": 1.0, "EUR": 1.08, "INR": 0.012, "GBP": 1.27}

    def score_bids(
        self,
        bids: list[dict[str, Any]],
        confirmed_requirements: dict[str, Any],
        supplier_history: list[dict[str, Any]],
        shortlist_size: int | None = None,
    ) -> dict[str, Any]:
        def score() -> dict[str, Any]:
            if shortlist_size is not None and shortlist_size < 1:
                raise ValueError("shortlist_size must be at least 1 when supplied")
            quantity = int(confirmed_requirements["quantity"])
            min_ram = int(confirmed_requirements["minimum_ram_gb"])
            min_ssd = float(confirmed_requirements["minimum_ssd_tb"]) if confirmed_requirements.get("minimum_ssd_tb") is not None else None
            max_delivery = int(confirmed_requirements["maximum_delivery_days"])
            min_warranty = int(confirmed_requirements["minimum_warranty_years"])
            rubric = confirmed_requirements["evaluation_rubric"]
            rubric_weights = {
                "total_cost": float(rubric["total_cost"]),
                "delivery": float(rubric["delivery"]),
                "historical_performance": float(rubric["historical_performance"]),
            }
            history_factor_weights = {key: float(value) for key, value in rubric["history_factor_weights"].items()}
            if abs(sum(rubric_weights.values()) - 100.0) > 0.001:
                raise ValueError("Confirmed evaluation rubric weights must sum to 100")
            if abs(sum(history_factor_weights.values()) - 100.0) > 0.001:
                raise ValueError("Confirmed supplier-history factor weights must sum to 100")

            history_by_id: dict[str, dict[str, Any]] = {}
            history_by_name: dict[str, dict[str, Any]] = {}
            for supplier in supplier_history:
                if not isinstance(supplier, dict):
                    continue
                if supplier.get("vendor_id"):
                    history_by_id[str(supplier["vendor_id"]).casefold()] = supplier
                for name in [supplier.get("name"), *(supplier.get("aliases") or [])]:
                    if name:
                        history_by_name[str(name).strip().casefold()] = supplier

            scored = []
            incomplete_bids = []
            for bid in bids:
                history_record = history_by_id.get(str(bid.get("vendor_id", "")).casefold()) or history_by_name.get(str(bid.get("vendor", "")).strip().casefold())
                history_status = (history_record or {}).get("history_status") or (
                    "synthetic_demo_history" if int((history_record or {}).get("transaction_count", 0)) > 0 else "no_verified_history"
                )
                missing_commercial = [field for field in ("unit_price", "currency", "freight_usd") if bid.get(field) is None or bid.get(field) == ""]
                if bid.get("tax_included") is None:
                    missing_commercial.append("tax_included")
                elif bid.get("tax_included") is False and bid.get("tax_rate_pct") is None:
                    missing_commercial.append("tax_rate_pct")
                base_warranty = float(bid["warranty_years"]) if bid.get("warranty_years") is not None else None
                extension_years = float(bid["warranty_extension_total_years"]) if bid.get("warranty_extension_total_years") is not None else None
                effective_warranty = max(value for value in (base_warranty, extension_years) if value is not None) if base_warranty is not None or extension_years is not None else None
                effective_unit_price = float(bid["unit_price"]) if bid.get("unit_price") is not None else None
                warranty_extension_cost = bid.get("warranty_extension_cost_per_unit")
                # An extension offer is an optional extra when the quoted base
                # warranty is below policy. Include its price in TCO even though
                # the extension itself would satisfy the warranty requirement.
                needs_extension = (base_warranty is None or base_warranty < min_warranty) and extension_years is not None and extension_years >= min_warranty
                if needs_extension:
                    if warranty_extension_cost is None:
                        missing_commercial.append("warranty_extension_cost_per_unit")
                    elif effective_unit_price is not None:
                        effective_unit_price += float(warranty_extension_cost)
                        effective_warranty = extension_years
                hard_rule_failures = []
                if bid.get("ram_gb") is not None and int(bid["ram_gb"]) < min_ram:
                    hard_rule_failures.append(f"RAM below {min_ram} GB")
                if min_ssd is not None and bid.get("ssd_tb") is not None and float(bid["ssd_tb"]) < min_ssd:
                    hard_rule_failures.append(f"SSD below {min_ssd:g} TB")
                if bid.get("lead_time_days") is not None and int(bid["lead_time_days"]) > max_delivery:
                    hard_rule_failures.append(f"Delivery exceeds {max_delivery} days")
                if effective_warranty is not None and effective_warranty < min_warranty:
                    hard_rule_failures.append(f"Warranty below {min_warranty} years")
                if missing_commercial:
                    incomplete_bids.append({
                        **bid,
                        "eligible": False,
                        "reason": f"Cannot calculate TCO; quote is missing {', '.join(missing_commercial)}",
                        "hard_rule_failures": hard_rule_failures,
                        "effective_warranty_years": effective_warranty,
                        "vendor_history": history_record,
                        "history_status": history_status,
                    })
                    continue
                currency = str(bid["currency"]).upper()
                fx = self.fx_to_usd.get(currency)
                if fx is None:
                    scored.append({**bid, "eligible": False, "reason": f"Unsupported currency {currency}", "tco_usd": None, "vendor_history": history_record, "history_status": history_status})
                    continue
                tax_multiplier = 1.0 if bid.get("tax_included") is True else 1.0 + float(bid["tax_rate_pct"]) / 100.0
                goods_and_tax_local = round(float(effective_unit_price) * quantity * tax_multiplier, 2)
                freight_usd = float(bid["freight_usd"])
                tco_local = round(goods_and_tax_local + freight_usd / fx, 2)
                tco_usd = round(goods_and_tax_local * fx + freight_usd, 2)
                technical_review_findings = []
                for field, label in (("ram_gb", "RAM"), ("ssd_tb", "SSD capacity"), ("lead_time_days", "delivery commitment")):
                    if bid.get(field) is None:
                        technical_review_findings.append(f"Quote does not state {label}")
                if effective_warranty is None:
                    technical_review_findings.append("Quote does not state warranty")
                technical_review_findings.extend(
                    _technical_requirement_findings(confirmed_requirements, bid)
                )
                scored.append({
                    **bid,
                    "eligible": not hard_rule_failures,
                    "hard_rule_failures": hard_rule_failures,
                    "technical_review_required": bool(technical_review_findings),
                    "technical_review_findings": technical_review_findings,
                    "effective_unit_price": float(effective_unit_price),
                    "effective_warranty_years": effective_warranty,
                    "tax_rate_applied_pct": 0.0 if bid.get("tax_included") is True else float(bid["tax_rate_pct"]),
                    "tax_included": bool(bid["tax_included"]),
                    "tco_usd": tco_usd,
                    "tco_local": tco_local,
                    "vendor_history": history_record,
                    "history_status": history_status,
                })

            eligible_candidates = [bid for bid in scored if bid["eligible"]]
            technically_cleared = [bid for bid in eligible_candidates if not bid.get("technical_review_required")]
            baseline_tco = min((bid["tco_usd"] for bid in technically_cleared if bid.get("tco_usd") is not None), default=None)
            for bid in eligible_candidates:
                tco = bid.get("tco_usd")
                cost_score = round((baseline_tco / tco) * 100, 2) if baseline_tco and tco else 0.0
                delivery_value = bid.get("lead_time_days")
                delivery_score = round(max(0.0, min(100.0, (max_delivery - delivery_value) * 100 / max(1, max_delivery))), 2) if delivery_value is not None else 0.0
                history = bid.get("vendor_history")
                history_score = None
                if history:
                    factor_data = (
                        ("on_time_delivery", history.get("on_time_delivery_rate")),
                        ("quality", 1.0 - float(history["defect_rate"]) if isinstance(history.get("defect_rate"), (int, float)) else None),
                        ("quote_responsiveness", history.get("quote_response_rate")),
                    )
                    if all(isinstance(value, (int, float)) for _, value in factor_data):
                        history_score = round(sum(float(value) * history_factor_weights[key] for key, value in factor_data), 2)
                components = {"total_cost": cost_score, "delivery": delivery_score}
                weighted_score = None
                if history_score is not None:
                    components["historical_performance"] = history_score
                    weighted_score = round(sum(components[key] * rubric_weights[key] for key in rubric_weights) / 100.0, 2)
                bid["score_components"] = components
                bid["weighted_score"] = weighted_score
                bid["history_score"] = history_score
                bid["score_status"] = "complete" if history_score is not None else "incomplete_missing_verified_history"

            ranked = sorted(
                (bid for bid in eligible_candidates if bid.get("weighted_score") is not None and not bid.get("technical_review_required")),
                key=lambda item: (-item["weighted_score"], item.get("tco_usd", float("inf"))),
            )
            technical_review = [bid for bid in eligible_candidates if bid.get("technical_review_required")]
            unscored = [bid for bid in eligible_candidates if bid.get("weighted_score") is None and not bid.get("technical_review_required")]
            shortlist = ranked[:shortlist_size] if shortlist_size is not None else ranked
            unresolved_quotes = [*technical_review, *unscored, *incomplete_bids]
            evaluation_status = (
                "shortlist_available" if shortlist else
                "technical_review_required" if technical_review else
                "commercial_data_incomplete" if incomplete_bids else
                "no_eligible_candidates"
            )
            no_match_reasons: dict[str, int] = {}
            for bid in [*scored, *incomplete_bids]:
                for reason in bid.get("hard_rule_failures", []) or []:
                    no_match_reasons[reason] = no_match_reasons.get(reason, 0) + 1
            for bid in unresolved_quotes:
                for reason in bid.get("technical_review_findings", []) or []:
                    no_match_reasons[reason] = no_match_reasons.get(reason, 0) + 1
                reason = bid.get("reason")
                if reason:
                    no_match_reasons[str(reason)] = no_match_reasons.get(str(reason), 0) + 1
            quote_status_by_vendor: dict[str, list[dict[str, Any]]] = {}
            status_groups = (
                ("award_ready", ranked),
                ("technical_review_required", technical_review),
                ("history_unverified", unscored),
                ("commercial_data_incomplete", incomplete_bids),
                ("hard_requirement_failed", [bid for bid in scored if not bid.get("eligible")]),
            )
            for status, group in status_groups:
                for bid in group:
                    vendor_id = str(bid.get("vendor_id") or "").strip()
                    if not vendor_id:
                        continue
                    quote_status_by_vendor.setdefault(vendor_id, []).append({
                        "status": status,
                        "findings": [
                            *(bid.get("hard_rule_failures") or []),
                            *(bid.get("technical_review_findings") or []),
                            *([str(bid["reason"])] if bid.get("reason") else []),
                        ],
                    })
            historical_supplier_ranking = _rank_supplier_history(supplier_history, history_factor_weights)
            status_priority = {
                "award_ready": 0,
                "technical_review_required": 1,
                "commercial_data_incomplete": 2,
                "history_unverified": 3,
                "hard_requirement_failed": 4,
            }
            for supplier in historical_supplier_ranking:
                statuses = quote_status_by_vendor.get(str(supplier.get("vendor_id") or ""), [])
                if statuses:
                    best_status = min(statuses, key=lambda row: status_priority.get(row["status"], 99))["status"]
                    supplier["current_quote_status"] = best_status
                    supplier["current_quote_findings"] = list(dict.fromkeys(
                        finding for row in statuses for finding in row["findings"]
                    ))
                else:
                    supplier["current_quote_status"] = "no_quote_evidence"
                    supplier["current_quote_findings"] = []
            return {
                "quantity": quantity,
                "qualification_checklist": qualification_checklist(confirmed_requirements, [*scored, *incomplete_bids], ranked, shortlist),
                "analysis_complete": True,
                "evaluation_status": evaluation_status,
                "quote_count_evaluated": len(bids),
                "requested_shortlist_size": shortlist_size,
                "award_ready_count": len(ranked),
                "hard_constraint_eligible_count": len(eligible_candidates),
                "unresolved_quote_count": len(unresolved_quotes),
                "no_match_reasons": no_match_reasons,
                "historical_supplier_ranking": historical_supplier_ranking,
                "ranked_bids": ranked,
                "shortlist": shortlist,
                "unscored_bids": unscored,
                "technical_review_bids": technical_review,
                "incomplete_bids": incomplete_bids,
                "ineligible_bids": [bid for bid in scored if not bid["eligible"]] + [
                    bid for bid in incomplete_bids if bid.get("hard_rule_failures")
                ],
                "rubric_weights": rubric_weights,
                "history_factor_weights": history_factor_weights,
                "method": "Apply confirmed hard constraints, normalize quote TCO with the configured FX table, and score only bids with complete supplier-history measures and no unresolved technical review against the confirmed rubric.",
            }
        return _traced_tool_call(
            "tco.score",
            {"bids": bids, "confirmed_requirements": confirmed_requirements, "supplier_history": supplier_history, "shortlist_size": shortlist_size},
            score,
        )

    def supplier_risks(self, supplier_names: list[str]) -> list[dict[str, Any]]:
        def find_risks() -> list[dict[str, Any]]:
            observed: dict[str, list[str]] = {}
            for vendor in supplier_names:
                for sub_supplier in self.shared_subsuppliers.get(vendor, []):
                    observed.setdefault(sub_supplier, []).append(vendor)
            return [
                {"sub_supplier": name, "vendors": vendors, "risk": "shared_tier_2_dependency"}
                for name, vendors in observed.items()
                if len(vendors) > 1
            ]
        return _traced_tool_call("supplier_graph.query", {"supplier_names": supplier_names}, find_risks)

