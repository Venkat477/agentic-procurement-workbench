"""Interpret explicit device form factors without treating a tier as a device type."""
from __future__ import annotations

import re
from typing import Any


FORM_FACTOR_SCHEMA = {
    "type": "string", "enum": ["laptop", "desktop", "supplier to propose"],
    "title": "Device form factor",
    "description": "Enter laptop, desktop, or supplier to propose. Laptop includes notebooks and explicitly mobile workstations. A tier such as standard does not establish the device type.",
}


def explicit_form_factor(text: str) -> str | None:
    text = text.casefold()
    portable = bool(re.search(r"\b(?:laptops?|notebooks?|mobile workstations?)\b", text))
    desktop = bool(re.search(r"\b(?:desktops?|desktop workstations?)\b", text))
    # Negations and alternatives need confirmation, not a positive substring match.
    if re.search(r"\b(?:not|no|without|except|excluding)\s+(?:a\s+|any\s+)?(?:laptops?|notebooks?|mobile workstations?|desktops?)\b", text) or portable == desktop:
        return None
    return "laptop" if portable else "desktop"


def evaluation_requirements(confirmed: dict[str, Any], request: str) -> dict[str, Any]:
    result = dict(confirmed)
    if not result.get("form_factor"):
        # Legacy saved forms have no separate form-factor field. Only retain a
        # device type explicitly stated in the request; never infer it from CPU.
        factor = explicit_form_factor(request)
        if factor:
            result["form_factor"] = factor
    return result


def form_factor_findings(confirmed: dict[str, Any], bid: dict[str, Any]) -> list[str]:
    requirement = confirmed.get("form_factor")
    if not requirement:
        return []
    if requirement == "supplier to propose":
        return ["Supplier proposal for device form factor needs buyer technical review"]
    quoted = explicit_form_factor(str(bid.get("machine_profile") or ""))
    if quoted != requirement:
        return [f"Quote does not establish the required {requirement} form factor; verify device type"]
    return []
