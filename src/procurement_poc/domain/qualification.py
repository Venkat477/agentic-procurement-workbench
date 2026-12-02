"""Evidence-based technical matching and buyer-visible qualification checks."""
from __future__ import annotations

import re
from typing import Any

from procurement_poc.domain.requirements import explicit_form_factor
from procurement_poc.domain.gpu import gpu_check


TECHNICAL_FIELDS = (
    ("machine_profile", "machine_profile", "Machine profile"),
    ("cpu_requirement", "cpu_model", "CPU requirement"),
    ("operating_system", "operating_system", "Operating system"),
    ("gpu_requirement", "gpu_model", "GPU requirement"),
)
PROPOSAL_VALUES = {"supplier to propose", "supplier proposal", "vendor to propose",
                   "vendor proposal", "to be proposed by supplier"}
LINUX_DISTRIBUTIONS = (
    r"linux|ubuntu|debian|fedora|red hat enterprise linux|centos|rocky linux|"
    r"almalinux|suse|opensuse|oracle linux|arch linux"
)


def _os_text(value: str) -> str:
    value = re.sub(r"\bgnu\s*/\s*linux\b", "linux", value.casefold())
    value = re.sub(r"\brhel\b", "red hat enterprise linux", value)
    return re.sub(r"\s+", " ", value.strip())


def operating_system_matches(requested: str, quoted: str) -> bool:
    """A broad Linux requirement accepts known distributions, never the reverse.

    More specific distribution, version and edition text must still be evidenced.
    Compatibility claims, negation and unresolved alternatives need human review.
    """
    requirement, evidence = _os_text(requested), _os_text(quoted)
    if not requirement or not evidence:
        return False
    uncertain = r"\b(?:not|no|without|optional|unsupported|compatible|compatibility|supports?|ready|capable|wsl|virtualized)\b|on request|dual[- ]boot"
    if re.search(uncertain, evidence) or re.search(r"\b(?:not|no|without)\b", requirement):
        return False
    if re.search(r"\bor\b|/", evidence):
        return False
    alternatives = [part.strip() for part in re.split(r"\s+or\s+|\s*/\s*", requirement) if part.strip()]
    for option in alternatives:
        if option in {"linux", "linux os", "linux operating system"}:
            if (re.search(rf"\b(?:{LINUX_DISTRIBUTIONS})\b", evidence)
                    and not re.search(r"\b(?:windows|macos|freebsd|android)\b", evidence)):
                return True
        else:
            # A specified release prefix accepts its point releases, but never
            # a different major/minor release (24.04 does not match 24.040).
            parts = re.split(r"(\d+(?:\.\d+)*)", option)
            pattern = "".join(re.escape(part) + (r"(?:\.\d+)*" if index % 2 else "")
                              for index, part in enumerate(parts))
            if re.search(r"(?<![\w.])" + pattern + r"(?![\w.])", evidence):
                return True
    return False


def technical_checks(confirmed: dict[str, Any], bid: dict[str, Any]) -> dict[str, dict[str, Any]]:
    checks = {}
    factor = confirmed.get("form_factor")
    if factor:
        passed = explicit_form_factor(str(bid.get("machine_profile") or "")) == factor
        detail = ("Supplier proposal for device form factor needs buyer technical review" if factor in PROPOSAL_VALUES
                  else f"Quote does not establish the required {factor} form factor; verify device type")
        checks["form_factor"] = {"status": "pass" if passed else "review", "value": bid.get("machine_profile")}
        if not passed:
            checks["form_factor"]["detail"] = detail
    for requirement_key, quote_key, label in TECHNICAL_FIELDS:
        requested, quoted = confirmed.get(requirement_key), bid.get(quote_key)
        if requirement_key == "gpu_requirement":
            checks[requirement_key] = gpu_check(requested, quoted)
            continue
        requirement = re.sub(r"\s+", " ", str(requested or "").strip().casefold())
        evidence = re.sub(r"\s+", " ", str(quoted or "").strip().casefold())
        matches, reason = False, None
        if not requested:
            reason = f"Confirmed {label} is missing"
        elif requirement in PROPOSAL_VALUES:
            reason = f"Supplier proposal for {label} needs buyer technical review"
        elif not quoted:
            reason = f"Quote does not state {label}"
        elif requirement_key == "cpu_requirement":
            if re.fullmatch(r"[+-]?\d+(?:\.\d+)?", requirement):
                reason = "Confirmed CPU requirement is ambiguous; specify a minimum core count with units or a processor model"
            else:
                needed = re.search(r"\b(\d+)\s*[- ]?\s*cores?\b", requirement)
                offered = re.search(r"\b(\d+)\s*[- ]?\s*cores?\b", evidence)
                matches = bool(offered and int(offered[1]) >= int(needed[1])) if needed else requirement in evidence
        elif requirement_key == "operating_system":
            matches = operating_system_matches(requirement, evidence)
        else:
            matches = requirement in evidence
        check = {"status": "pass" if matches else "review", "value": quoted}
        if not matches:
            # Preserve existing finding text for trace/report compatibility.
            finding_label = label if label.startswith(("CPU", "GPU")) else label.lower()
            check["detail"] = (reason or f"Quoted {label} differs from the confirmed requirement; verify equivalence").replace(label, finding_label)
        checks[requirement_key] = check
    return checks


def technical_requirement_findings(confirmed: dict[str, Any], bid: dict[str, Any]) -> list[str]:
    return [check["detail"] for check in technical_checks(confirmed, bid).values() if check["status"] != "pass"]


def qualification_checklist(confirmed, bids, qualified, shortlisted):
    """Show every quote, including independent checks skipped by TCO early exits."""
    numeric = (
        ("ram", "RAM (GB)", "minimum_ram_gb", "ram_gb", False),
        ("ssd", "SSD (TB)", "minimum_ssd_tb", "ssd_tb", False),
        ("delivery", "Delivery (days)", "maximum_delivery_days", "lead_time_days", True),
        ("warranty", "Warranty (years)", "minimum_warranty_years", "effective_warranty_years", False),
    )
    criteria = [{"id": key, "label": label, "required": f"{'At most' if maximum else 'At least'} {confirmed.get(field)}"}
                for key, label, field, _, maximum in numeric if confirmed.get(field) is not None]
    if confirmed.get("form_factor"):
        criteria.append({"id": "form_factor", "label": "Device type", "required": confirmed["form_factor"]})
    criteria.extend({"id": key, "label": label, "required": confirmed.get(key)} for key, _, label in TECHNICAL_FIELDS)
    criteria.extend([{"id": "commercial", "label": "Commercial data", "required": "Complete TCO inputs"},
                     {"id": "history", "label": "Supplier history", "required": "Verified scoring measures"}])
    def identity(bid):
        return bid.get("quote_file_id") or bid.get("citation") or bid.get("vendor_id") or bid.get("vendor")
    qualified_ids, shortlisted_ids = {identity(b) for b in qualified}, {identity(b) for b in shortlisted}
    rows = []
    for bid in bids:
        checks = {}
        for key, _, field, quote_key, maximum in numeric:
            threshold = confirmed.get(field)
            if threshold is None:
                continue
            value = bid.get(quote_key)
            status = "review" if value is None else "pass" if (value <= threshold if maximum else value >= threshold) else "fail"
            checks[key] = {"status": status, "value": value}
            if key == "warranty" and value is not None and value != bid.get("warranty_years"):
                checks[key]["detail"] = "Includes the priced warranty extension in this quote"
        checks.update(technical_checks(confirmed, bid))
        commercial = bid.get("tco_usd") is not None
        checks["commercial"] = {"status": "pass" if commercial else "review", "value": "Complete" if commercial else "Incomplete"}
        if not commercial:
            checks["commercial"]["detail"] = bid.get("reason") or "Required commercial evidence is missing"
        record = bid.get("vendor_history") or {}
        history = (bool(record) and record.get("history_status") != "no_verified_history"
                   and all(isinstance(record.get(key), (int, float))
                           for key in ("on_time_delivery_rate", "defect_rate", "quote_response_rate")))
        checks["history"] = {"status": "pass" if history else "review", "value": "Complete measures" if history else "Incomplete measures"}
        if not history:
            checks["history"]["detail"] = "Verified delivery, quality or quote-response measures are missing"
        elif bid.get("history_status") == "synthetic_demo_history":
            checks["history"]["detail"] = "Local sample history; not live supplier performance"
        eligible = identity(bid) in qualified_ids
        rows.append({"vendor": bid.get("vendor"), "vendor_id": bid.get("vendor_id"),
                     "quote_file_id": bid.get("quote_file_id"), "citation": bid.get("citation"),
                     "qualified": eligible, "shortlisted": identity(bid) in shortlisted_ids,
                     "checks": checks})
    return {"criteria": criteria, "rows": rows,
            "ram_summary": {"minimum_gb": confirmed.get("minimum_ram_gb"),
                            **{status: sum(row["checks"].get("ram", {}).get("status") == status for row in rows)
                               for status in ("pass", "fail", "review")}}}
