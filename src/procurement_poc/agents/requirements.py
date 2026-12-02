"""Local sample policy intake and final RFP composition."""
from __future__ import annotations

from typing import Any
from procurement_poc.tools import RFPPolicyFacade, SOPRequirementsFacade


class RFPPolicyArchitect:
    def __init__(self, tools: RFPPolicyFacade) -> None:
        self.tools = tools

    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        request = str(inputs["request"])
        confirmed = inputs["confirmed_requirements"]
        selected_suppliers = inputs.get("selected_suppliers")
        if selected_suppliers is not None and not selected_suppliers:
            return {
                "status": "blocked_no_qualified_suppliers",
                "requires_buyer_approval": False,
                "selected_suppliers": [],
                "reason": "No quote-verified supplier qualified for the confirmed requirements. No final RFP was prepared for distribution.",
            }
        policies = self.tools.search_policy(request)
        msa = self.tools.lookup_active_msa(str(confirmed["category"]))
        rubric = confirmed["evaluation_rubric"]
        requirements = {
            key: value for key, value in confirmed.items()
            if key not in {"evaluation_rubric", "evidence", "policy_version"}
        }
        # The initial request is audit context; a later confirmation can revise
        # its specifications. Do not repeat superseded terms in the supplier RFP.
        purpose = (
            f"Request proposals for the buyer-confirmed {confirmed['category']} requirement. "
            "Use the current specifications and evaluation criteria below."
        )
        document = {
            "title": "Final policy-compliant RFP",
            "purpose": purpose,
            "confirmed_requirements": requirements,
            "evaluation_rubric": rubric,
            "submission_instructions": [
                "Provide an itemized quotation, including unit price, currency, pack size, tax treatment, freight, and quote validity.",
                "State delivery commitment for each requested location, warranty, and any deviations from the confirmed technical requirements.",
                "Include product specification sheets and identify the proposed manufacturer and material sub-suppliers.",
                "Evaluation will use the disclosed rubric and confirmed policy requirements in this RFP.",
            ],
            "policy_evidence": policies,
            "msa_reference": msa,
            "invited_suppliers": [
                {key: supplier.get(key) for key in ("vendor_id", "name", "email", "regions") if supplier.get(key) is not None}
                for supplier in selected_suppliers or []
                if isinstance(supplier, dict)
            ],
            "status": "awaiting_buyer_approval",
        }
        return {
            "title": document["title"],
            "status": "awaiting_buyer_approval",
            "requires_buyer_approval": True,
            "approval_message": "Review the final requirements, disclosed evaluation rubric, and invited supplier list. Approval authorizes the configured distribution step; the local PoC records a simulated dispatch only.",
            "requirements": purpose,
            "original_request": request,
            "confirmed_requirements": confirmed,
            "policy_evidence": policies,
            "msa_reference": msa,
            "evaluation_rubric": rubric,
            "selected_suppliers": selected_suppliers,
            "document": document,
        }

class SOPRequirementsAnalyst:
    def __init__(self, tools: SOPRequirementsFacade) -> None:
        self.tools = tools

    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        return self.tools.extract_requirements(str(inputs["request"]), inputs.get("context", {}))
