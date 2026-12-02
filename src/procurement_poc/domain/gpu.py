"""Buyer GPU intent and conservative quote evidence checks for the laptop adapter."""
from __future__ import annotations

import re
from typing import Any


GPU_QUESTION = (
    "Is a dedicated GPU optional, required, or prohibited? "
    "Optional allows integrated or dedicated graphics; prohibited requires evidence "
    "of integrated-only graphics or no dedicated GPU. You can also specify a GPU model "
    "or ask the supplier to propose one for review."
)
AMBIGUOUS_GPU_VALUES = {"no", "none", "na", "n/a", "n.a.", "not applicable", "unknown", "unspecified", "tbd", "-"}
GPU_OPTIONS = [
    {"value": "GPU optional", "label": "Optional — integrated or dedicated graphics accepted"},
    {"value": "Dedicated GPU required", "label": "Dedicated GPU required"},
    {"value": "Dedicated GPU prohibited", "label": "Dedicated GPU prohibited — integrated graphics accepted"},
    {"value": "supplier to propose", "label": "Supplier to propose — needs technical review"},
]


def _text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().casefold())


def _case_pattern(value: str) -> str:
    # Portable to both Python and JavaScript schema validators, without regex flags.
    return "".join(f"[{char.lower()}{char.upper()}]" if char.isalpha() else r"\s+" if char == " " else re.escape(char)
                   for char in value)


GPU_REQUIREMENT_SCHEMA = {
    "type": "string", "minLength": 1,
    "pattern": r"^(?!\s*(?:" + "|".join(_case_pattern(value) for value in sorted(AMBIGUOUS_GPU_VALUES)) + r")\s*$).*\S.*$",
    "title": "Graphics requirement",
    "description": GPU_QUESTION,
    "x-validation-message": "Clarify the graphics requirement. " + GPU_QUESTION,
    "x-input-options": GPU_OPTIONS,
}


def gpu_intent(value: Any) -> str:
    requirement = _text(value)
    if not requirement or requirement in AMBIGUOUS_GPU_VALUES:
        return "ambiguous"
    if requirement in {"optional", "gpu optional", "not required", "gpu not required", "dedicated gpu not required",
                       "no gpu requirement", "no dedicated gpu requirement", "no preference"}:
        return "optional"
    if requirement in {"dedicated gpu prohibited", "no dedicated gpu", "without a dedicated gpu",
                       "integrated only", "integrated graphics only", "integrated gpu only"}:
        return "prohibited"
    if requirement in {"yes", "required", "gpu required", "dedicated gpu required", "dedicated", "discrete gpu required"}:
        return "required"
    if requirement in {"supplier to propose", "supplier proposal", "vendor to propose", "vendor proposal", "to be proposed by supplier"}:
        return "proposal"
    return "specific"


def gpu_check(requested: Any, quoted: Any) -> dict[str, Any]:
    intent, evidence = gpu_intent(requested), _text(quoted)
    check = {"status": "review", "value": quoted}
    if intent == "ambiguous":
        return {**check, "detail": "GPU requirement is ambiguous; clarify optional, required or prohibited.",
                "clarification_question": GPU_QUESTION}
    if intent == "optional":
        return {"status": "pass", "value": quoted,
                "detail": "GPU is not a selection constraint; this does not verify the supplier's graphics specification."}
    if intent == "proposal":
        return {**check, "detail": "Supplier proposal for GPU requirement needs buyer technical review"}
    if not evidence or evidence in AMBIGUOUS_GPU_VALUES:
        return {**check, "detail": "Quote does not establish the GPU specification"}
    integrated_only = bool(re.fullmatch(r"(?:no|without(?: a)?) (?:dedicated|discrete) (?:gpu|graphics(?: card)?)", evidence)
                           or re.fullmatch(r"integrated (?:graphics|gpu) only", evidence))
    uncertain = bool(re.search(r"\b(?:unknown|unspecified|tbd|tbc|optional|maybe|compatible|supports?|not|without|no|absent|unavailable|unsupported|pending|unverified)\b|on request|\bor\b|/", evidence))
    dedicated = bool(re.search(r"\b(?:dedicated|discrete)\b", evidence))
    integrated = bool(re.search(r"\bintegrated\b", evidence))
    if intent == "prohibited":
        mixed_description = bool(re.search(r"\b(?:and|with|plus)\b|[+,;]", evidence))
        matches = integrated_only or (integrated and not dedicated and not uncertain and not mixed_description)
        detail = "Quote must establish integrated graphics or the absence of a dedicated GPU"
    elif intent == "required":
        matches = dedicated and not integrated_only and not uncertain
        detail = "Quote must explicitly establish a dedicated or discrete GPU"
    else:
        requirement = _text(requested)
        matches = not uncertain and bool(re.search(r"(?<!\w)" + re.escape(requirement) + r"(?!\w)", evidence))
        detail = "Quoted GPU specification does not establish the requested model or specification"
    return {"status": "pass" if matches else "review", "value": quoted, **({} if matches else {"detail": detail})}
