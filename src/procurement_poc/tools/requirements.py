"""Requirements adapters for the local synthetic procurement corpus."""
from __future__ import annotations

import json
import re
from typing import Any

from procurement_poc.domain.contracts import CPU_REQUIREMENT_SCHEMA, LAPTOP_FIXTURE_SCOPE
from procurement_poc.catalog.scope import validate_request_scope
from procurement_poc.domain.gpu import GPU_REQUIREMENT_SCHEMA, GPU_QUESTION
from procurement_poc.domain.requirements import FORM_FACTOR_SCHEMA, explicit_form_factor
from procurement_poc.tools.tracing import _traced_tool_call


class RequirementsTools:
    policies = (
        "Require at least three competitive bids where the market permits.",
        "Evaluation criteria and weights must be disclosed in the RFP.",
        "Security review is mandatory for suppliers processing company data.",
    )


    policy_version = "local-demo-sop-v1"


    sop_rule_records = (
        {"category": "IT Hardware", "field": "minimum_ram_gb", "value": 32, "schema_constraint": {"minimum": 32}, "source": "IT-HW-01", "evidence": "Developer laptops must include at least 32 GB RAM."},
        {"category": "IT Hardware", "field": "minimum_ssd_tb", "value": 1, "schema_constraint": {"minimum": 1}, "source": "IT-HW-01", "evidence": "Developer laptops must include at least 1 TB SSD storage."},
        {"category": "IT Hardware", "field": "maximum_delivery_days", "value": 30, "schema_constraint": {"maximum": 30}, "source": "OPS-SLA-02", "evidence": "Standard laptop orders must be delivered within 30 calendar days."},
        {"category": "IT Hardware", "field": "minimum_warranty_years", "value": 3, "schema_constraint": {"minimum": 3}, "source": "IT-WAR-03", "evidence": "Endpoint hardware must include a minimum three-year manufacturer warranty."},
        {"category": "IT Hardware", "field": "evaluation_rubric", "value": {"total_cost": 50, "delivery": 25, "historical_performance": 25, "history_factor_weights": {"on_time_delivery": 50, "quality": 30, "quote_responsiveness": 20}}, "schema_constraint": {"enum": [{"total_cost": 50, "delivery": 25, "historical_performance": 25, "history_factor_weights": {"on_time_delivery": 50, "quality": 30, "quote_responsiveness": 20}}]}, "source": "PROC-EVAL-01", "evidence": "For IT hardware, score total cost at 50%, delivery at 25%, and verified supplier performance at 25%. Within supplier performance, weight on-time delivery at 50%, quality at 30%, and quote responsiveness at 20%."},
    )

    def search_policy(self, query: str) -> list[str]:
        def search() -> list[str]:
            # All three snippets are the synthetic result set for this demo.
            return list(self.policies)
        return _traced_tool_call("policy.search", {"query": query}, search)

    def extract_sop_requirements(self, request: str, context: dict[str, Any]) -> dict[str, Any]:
        """Resolve the local SOP fixture and user-stated values without filling unknowns."""
        validate_request_scope({'x-request-scope': LAPTOP_FIXTURE_SCOPE}, request, 'Local laptop SOP')
        def extract() -> dict[str, Any]:
            query = request.casefold()
            category = context.get("category") or ("IT Hardware" if any(term in query for term in ("laptop", "notebook", "computer")) else None)
            rules = [rule for rule in self.sop_rule_records if category and rule["category"].casefold() == str(category).casefold()]
            by_field: dict[str, list[dict[str, Any]]] = {}
            for rule in rules:
                by_field.setdefault(rule["field"], []).append(rule)

            quantity_match = re.search(r"\b(\d+)\s+(?:(?:developer|business|employee)\s+)?(?:laptops?|notebooks?|computers?|devices?|units|licenses|seats)\b", request, re.I)
            locations_context = context.get("locations")
            if isinstance(locations_context, str):
                locations_context = [locations_context]
            if locations_context == []:
                locations_context = None
            known_locations = ["Hyderabad", "Bangalore", "Bengaluru", "Chennai", "Mumbai", "Pune", "Delhi"]
            locations_in_request = [location for location in known_locations if re.search(rf"\b{re.escape(location)}\b", request, re.I)]
            request_ram = re.search(r"\b(\d+)\s*GB\s*(?:RAM|memory)\b", request, re.I)
            request_ssd = re.search(r"\b(\d+(?:\.\d+)?)\s*TB\s*(?:SSD|storage)\b", request, re.I)
            request_delivery = re.search(r"(?:within|deliver(?:ed)?\s+(?:in|within))\s+(\d+)\s+days?\b", request, re.I)
            request_warranty = re.search(r"\b(\d+)\s*[- ]?year\s+warranty\b", request, re.I)
            request_profile = re.search(r"\b((?:standard|performance|gpu|ml|ai)[\w -]{0,32}?(?:developer|workstation)?\s+laptops?)\b", request, re.I)
            known_os = ("Windows 11", "Ubuntu", "macOS", "Linux")
            request_os = next((value for value in known_os if re.search(rf"\b{re.escape(value)}\b", request, re.I)), None)

            proposed = {
                "category": str(category) if category else None,
                "quantity": context.get("quantity") if context.get("quantity") is not None else (int(quantity_match.group(1)) if quantity_match else None),
                "locations": locations_context if locations_context is not None else (locations_in_request or None),
                "machine_profile": context.get("machine_profile") or (request_profile.group(1).strip() if request_profile else None),
                "cpu_requirement": context.get("cpu_requirement"),
                "operating_system": context.get("operating_system") or request_os,
                "gpu_requirement": context.get("gpu_requirement"),
                "minimum_ram_gb": context.get("minimum_ram_gb") if context.get("minimum_ram_gb") is not None else (int(request_ram.group(1)) if request_ram else None),
                "minimum_ssd_tb": context.get("minimum_ssd_tb") if context.get("minimum_ssd_tb") is not None else (float(request_ssd.group(1)) if request_ssd else None),
                "maximum_delivery_days": context.get("maximum_lead_time_days") if context.get("maximum_lead_time_days") is not None else (int(request_delivery.group(1)) if request_delivery else None),
                "minimum_warranty_years": context.get("minimum_warranty_years") if context.get("minimum_warranty_years") is not None else (int(request_warranty.group(1)) if request_warranty else None),
                "evaluation_rubric": context.get("rubric"),
            }
            types = {"category": "string", "quantity": "integer", "locations": "array", "machine_profile": "string", "cpu_requirement": "string", "operating_system": "string", "gpu_requirement": "string", "minimum_ram_gb": "integer", "minimum_ssd_tb": "number", "maximum_delivery_days": "integer", "minimum_warranty_years": "integer", "evaluation_rubric": "object"}
            evidence: list[dict[str, Any]] = []
            conflicts: list[dict[str, Any]] = []
            user_sources = {
                "category": ("context.category" if context.get("category") else "request", str(category) if category else None, "IT hardware inferred from laptop requirement" if not context.get("category") and category else None),
                "quantity": ("context.quantity" if context.get("quantity") is not None else "request", proposed["quantity"], quantity_match.group(0) if quantity_match else None),
                "locations": ("context.locations" if locations_context is not None else "request", proposed["locations"], ", ".join(locations_in_request) if locations_in_request else None),
                "machine_profile": ("context.machine_profile" if context.get("machine_profile") else "request", proposed["machine_profile"], request_profile.group(0) if request_profile else None),
                "cpu_requirement": ("context.cpu_requirement" if context.get("cpu_requirement") else "request", proposed["cpu_requirement"], None),
                "operating_system": ("context.operating_system" if context.get("operating_system") else "request", proposed["operating_system"], request_os),
                "gpu_requirement": ("context.gpu_requirement" if context.get("gpu_requirement") else "request", proposed["gpu_requirement"], None),
                "minimum_ram_gb": ("context.minimum_ram_gb" if context.get("minimum_ram_gb") is not None else "request", proposed["minimum_ram_gb"], request_ram.group(0) if request_ram else None),
                "minimum_ssd_tb": ("context.minimum_ssd_tb" if context.get("minimum_ssd_tb") is not None else "request", proposed["minimum_ssd_tb"], request_ssd.group(0) if request_ssd else None),
                "maximum_delivery_days": ("context.maximum_lead_time_days" if context.get("maximum_lead_time_days") is not None else "request", proposed["maximum_delivery_days"], request_delivery.group(0) if request_delivery else None),
                "minimum_warranty_years": ("context.minimum_warranty_years" if context.get("minimum_warranty_years") is not None else "request", proposed["minimum_warranty_years"], request_warranty.group(0) if request_warranty else None),
            }
            if context.get("quantity") is not None and quantity_match and int(context["quantity"]) != int(quantity_match.group(1)):
                conflicts.append({"field": "quantity", "context_value": context["quantity"], "request_value": int(quantity_match.group(1)), "evidence": quantity_match.group(0)})
                proposed["quantity"] = None
            if locations_context is not None and locations_in_request and {str(value).casefold() for value in locations_context} != {value.casefold() for value in locations_in_request}:
                conflicts.append({"field": "locations", "context_value": locations_context, "request_value": locations_in_request})
                proposed["locations"] = None
            if proposed["evaluation_rubric"] is None:
                rubric_rules = by_field.get("evaluation_rubric", [])
                if len(rubric_rules) == 1:
                    proposed["evaluation_rubric"] = dict(rubric_rules[0]["value"])

            for field in ("minimum_ram_gb", "minimum_ssd_tb", "maximum_delivery_days", "minimum_warranty_years", "evaluation_rubric"):
                field_rules = by_field.get(field, [])
                if len(field_rules) > 1 and len({json.dumps(rule["value"], sort_keys=True) for rule in field_rules}) > 1:
                    proposed[field] = None
                    conflicts.append({"field": field, "values": [{"value": rule["value"], "source": rule["source"], "evidence": rule["evidence"]} for rule in field_rules]})
                    continue
                if not field_rules:
                    continue
                rule = field_rules[0]
                user_value = proposed.get(field)
                if field == "evaluation_rubric" and user_value is not None:
                    if user_value != rule["value"]:
                        conflicts.append({"field": field, "user_value": user_value, "policy_value": rule["value"], "source": rule["source"], "evidence": rule["evidence"]})
                        proposed[field] = None
                elif user_value is not None:
                    is_conflict = (field in {"minimum_ram_gb", "minimum_ssd_tb", "minimum_warranty_years"} and user_value < rule["value"]) or (field == "maximum_delivery_days" and user_value > rule["value"])
                    if is_conflict:
                        conflicts.append({"field": field, "user_value": user_value, "policy_value": rule["value"], "source": rule["source"], "evidence": rule["evidence"]})
                        proposed[field] = None
                    elif field in {"minimum_ram_gb", "minimum_ssd_tb", "minimum_warranty_years"}:
                        proposed[field] = max(user_value, rule["value"])
                    else:
                        proposed[field] = min(user_value, rule["value"])
                elif user_value is None:
                    proposed[field] = rule["value"]
                evidence.append({"field": field, "value": rule["value"], "schema_constraint": rule.get("schema_constraint"), "source": rule["source"], "excerpt": rule["evidence"]})

            for field in ("machine_profile", "cpu_requirement", "operating_system", "gpu_requirement"):
                field_rules = by_field.get(field, [])
                if len(field_rules) > 1 and len({json.dumps(rule["value"], sort_keys=True) for rule in field_rules}) > 1:
                    proposed[field] = None
                    conflicts.append({"field": field, "values": [{"value": rule["value"], "source": rule["source"], "evidence": rule["evidence"]} for rule in field_rules]})
                    continue
                if not field_rules:
                    continue
                rule = field_rules[0]
                user_value = proposed.get(field)
                if user_value is not None and str(user_value).strip().casefold() != str(rule["value"]).strip().casefold():
                    proposed[field] = None
                    conflicts.append({"field": field, "user_value": user_value, "policy_value": rule["value"], "source": rule["source"], "evidence": rule["evidence"]})
                elif user_value is None:
                    proposed[field] = rule["value"]
                evidence.append({"field": field, "value": rule["value"], "schema_constraint": rule.get("schema_constraint"), "source": rule["source"], "excerpt": rule["evidence"]})

            for field, (source, value, excerpt) in user_sources.items():
                if value is not None:
                    evidence.append({"field": field, "value": value, "source": source, "excerpt": excerpt or f"Provided in {source}."})
            if context.get("rubric") is not None:
                evidence.append({"field": "evaluation_rubric", "value": context["rubric"], "source": "context.rubric", "excerpt": "Evaluation rubric supplied by the buyer."})
            form_factor = context.get("form_factor") or explicit_form_factor(request)
            if form_factor:
                proposed["form_factor"] = form_factor
                types["form_factor"] = "string"
                evidence.append({"field": "form_factor", "value": form_factor,
                                 "source": "context.form_factor" if context.get("form_factor") else "request",
                                 "excerpt": request})
            missing = [field for field, value in proposed.items() if value is None]
            property_schemas = {
                "category": {"type": "string", "minLength": 1},
                "quantity": {"type": "integer", "minimum": 1},
                "locations": {"type": "array", "minItems": 1, "items": {"type": "string", "minLength": 1}},
                "machine_profile": {"type": "string", "minLength": 1},
                "form_factor": dict(FORM_FACTOR_SCHEMA),
                "cpu_requirement": dict(CPU_REQUIREMENT_SCHEMA),
                "operating_system": {"type": "string", "minLength": 1},
                "gpu_requirement": dict(GPU_REQUIREMENT_SCHEMA),
                "minimum_ram_gb": {"type": "integer", "minimum": 1},
                "minimum_ssd_tb": {"type": "number", "minimum": 0.1},
                "maximum_delivery_days": {"type": "integer", "minimum": 1},
                "minimum_warranty_years": {"type": "integer", "minimum": 0},
                "evaluation_rubric": {
                    "type": "object",
                    "required": ["total_cost", "delivery", "historical_performance", "history_factor_weights"],
                    "additionalProperties": False,
                    "x-property-sum": {"properties": ["total_cost", "delivery", "historical_performance"], "equals": 100},
                    "properties": {
                        "total_cost": {"type": "number", "minimum": 0},
                        "delivery": {"type": "number", "minimum": 0},
                        "historical_performance": {"type": "number", "minimum": 0},
                        "history_factor_weights": {
                            "type": "object",
                            "required": ["on_time_delivery", "quality", "quote_responsiveness"],
                            "additionalProperties": False,
                            "x-property-sum": {"properties": ["on_time_delivery", "quality", "quote_responsiveness"], "equals": 100},
                            "properties": {
                                "on_time_delivery": {"type": "number", "minimum": 0},
                                "quality": {"type": "number", "minimum": 0},
                                "quote_responsiveness": {"type": "number", "minimum": 0},
                            },
                        },
                    },
                },
            }
            confirmation_schema = {
                "type": "object",
                "required": [field for field in proposed if field != "form_factor"],
                "additionalProperties": False,
                "properties": {field: property_schemas[field] for field in proposed},
            }
            clarification_questions = []
            question_text = {
                "machine_profile": "Which machine profile should suppliers quote (for example, standard developer, performance developer, or GPU workstation)?",
                "cpu_requirement": "What CPU/processor class is required, or should suppliers propose one for technical review?",
                "operating_system": "Which operating system is required, or should suppliers propose supported options?",
                "gpu_requirement": GPU_QUESTION,
                "minimum_ssd_tb": "What minimum SSD capacity is required?",
                "quantity": "How many units are required?",
                "locations": "Which delivery locations are in scope?",
                "maximum_delivery_days": "What is the maximum acceptable delivery time?",
            }
            for field in missing:
                clarification_questions.append(question_text.get(field, f"Please specify {field.replace('_', ' ')}."))
            for conflict in conflicts:
                clarification_questions.append(f"Resolve the conflicting {conflict['field'].replace('_', ' ')} values against the cited policy evidence.")
            return {
                "policy_version": self.policy_version,
                "proposed_requirements": proposed,
                "requirement_types": types,
                "confirmation_schema": confirmation_schema,
                "missing_requirements": missing,
                "conflicts": conflicts,
                "clarification_questions": clarification_questions,
                "evidence": evidence,
                "message": "Review the extracted values and supporting evidence. Answer the clarification questions and resolve conflicts before the RFP and scoring steps can run.",
            }
        return _traced_tool_call("sop.requirements.extract", {"request": request, "context": context}, extract)

    def lookup_active_msa(self, category: str) -> dict[str, str]:
        return _traced_tool_call(
            "msa.lookup",
            {"category": category},
            lambda: {"category": category or "general", "status": "demo_match", "clause": "Standard data protection addendum required."},
        )

