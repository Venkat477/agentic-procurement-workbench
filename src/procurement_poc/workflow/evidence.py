"""Bounded model evidence views, kept separate from full checkpointed outputs."""
from __future__ import annotations

import json
from copy import deepcopy
from typing import Any


class WorkflowEvidence:
    MAX_SYNTHESIS_INPUT_CHARS = 100_000

    PROMPT_COMPACTION_TARGET_CHARS = 24_000

    PROMPT_ARRAY_SAMPLE_SIZE = 16

    PROMPT_COMPACTION_PRIORITY_KEYS = {
        "buyer_request", "request", "end_goal", "completion_criteria", "approved_plan",
        "pending_steps", "failed_step_ids", "completed_step_results", "agent_results",
        "goal_statement", "buyer_context", "buyer_clarifications", "prior_outcome_assessment",
        "status", "decision", "summary", "result", "results", "success", "success_criteria",
        "count", "total", "id", "name", "rank", "score", "eligible", "reason", "error",
        "warning", "failure", "failures", "findings", "citation", "citations", "source", "evidence",
    }

    @classmethod
    def _context_outline(cls, context: Any, depth: int = 0) -> Any:
        if depth > 3:
            return {"type": type(context).__name__}
        if isinstance(context, dict):
            return {
                "type": "object",
                "fields": {str(key): cls._context_outline(value, depth + 1) for key, value in list(context.items())[:80]},
            }
        if isinstance(context, list):
            return {
                "type": "array",
                "length": len(context),
                "item_shape": cls._context_outline(context[0], depth + 1) if context else None,
            }
        if isinstance(context, str):
            return {"type": "string"}
        if context is None or isinstance(context, (int, float, bool)):
            return {"type": type(context).__name__}
        return {"type": type(context).__name__}

    @classmethod
    def _compact_prompt_value(cls, value: Any, max_chars: int, depth: int = 0) -> Any:
        """Build a bounded evidence view without mutating the checkpointed agent result."""
        serialized = json.dumps(value, ensure_ascii=False, default=str)
        original_chars = len(serialized)
        if original_chars <= max_chars:
            return value
        if max_chars < 96:
            return "[omitted]"
        if isinstance(value, str):
            suffix = f" …[truncated; original length {len(value)} characters]"
            if len(json.dumps(suffix, ensure_ascii=False)) > max_chars:
                return "[omitted]"
            low, high = 0, len(value)
            best = suffix
            while low <= high:
                middle = (low + high) // 2
                candidate = value[:middle] + suffix
                if len(json.dumps(candidate, ensure_ascii=False)) <= max_chars:
                    best = candidate
                    low = middle + 1
                else:
                    high = middle - 1
            return best
        if not isinstance(value, (dict, list)) or depth >= 8:
            return "[omitted]"

        if isinstance(value, dict):
            entries = list(value.items())

            def entry_order(item: tuple[Any, Any]) -> tuple[int, int, str]:
                key, child = item
                key_text = str(key)
                return (
                    0 if key_text.casefold() in cls.PROMPT_COMPACTION_PRIORITY_KEYS else 1,
                    -len(json.dumps(child, ensure_ascii=False, default=str)),
                    key_text,
                )

            entries.sort(key=entry_order)
            selected = list(entries)
            while selected:
                omitted_fields = len(entries) - len(selected)
                placeholder = {
                    "_compacted": True,
                    "original_characters": original_chars,
                    "omitted_field_count": omitted_fields,
                    "fields": {key: None for key, _ in selected},
                }
                available = max_chars - len(json.dumps(placeholder, ensure_ascii=False, default=str)) + 4 * len(selected)
                if available >= 4 * len(selected):
                    break
                selected.pop()
            if not selected:
                return "[omitted]"
            sizes = [max(1, len(json.dumps(child, ensure_ascii=False, default=str))) for _, child in selected]
            budgets = cls._allocate_prompt_budgets(sizes, available)
            fields = {
                key: cls._compact_prompt_value(child, budget, depth + 1)
                for (key, child), budget in zip(selected, budgets)
            }
            result = {
                "_compacted": True,
                "original_characters": original_chars,
                "omitted_field_count": len(entries) - len(selected),
                "fields": fields,
            }
            if len(json.dumps(result, ensure_ascii=False, default=str)) <= max_chars:
                return result
            return "[omitted]"

        indices = list(range(len(value)))
        if len(indices) > cls.PROMPT_ARRAY_SAMPLE_SIZE:
            sample_count = min(cls.PROMPT_ARRAY_SAMPLE_SIZE, len(indices))
            indices = sorted({round(index * (len(value) - 1) / (sample_count - 1)) for index in range(sample_count)})
        while indices:
            placeholder = {
                "_compacted": True,
                "original_characters": original_chars,
                "item_count": len(value),
                "sampled_indices": indices,
                "omitted_item_count": len(value) - len(indices),
                "items": [None for _ in indices],
            }
            available = max_chars - len(json.dumps(placeholder, ensure_ascii=False, default=str)) + 4 * len(indices)
            if available >= 4 * len(indices):
                break
            indices.pop()
        if not indices:
            return "[omitted]"
        sizes = [max(1, len(json.dumps(value[index], ensure_ascii=False, default=str))) for index in indices]
        budgets = cls._allocate_prompt_budgets(sizes, available)
        items = [
            cls._compact_prompt_value(value[index], budget, depth + 1)
            for index, budget in zip(indices, budgets)
        ]
        result = {
            "_compacted": True,
            "original_characters": original_chars,
            "item_count": len(value),
            "sampled_indices": indices,
            "omitted_item_count": len(value) - len(indices),
            "items": items,
        }
        if len(json.dumps(result, ensure_ascii=False, default=str)) <= max_chars:
            return result
        return "[omitted]"

    @staticmethod
    def _allocate_prompt_budgets(sizes: list[int], total: int) -> list[int]:
        """Keep short facts whole; share the remainder across bulky evidence."""
        budgets = [0] * len(sizes)
        remaining = max(0, total)
        for position, index in enumerate(sorted(range(len(sizes)), key=sizes.__getitem__)):
            share = remaining // (len(sizes) - position)
            budgets[index] = min(sizes[index], share)
            remaining -= budgets[index]
        return budgets

    @classmethod
    def _project_evidence(cls, value: Any) -> Any:
        if isinstance(value, list):
            return [cls._project_evidence(item) for item in value]
        if not isinstance(value, dict):
            return value
        # Keep normalized facts, rates, citations and record IDs. Full documents
        # and transactions remain in the checkpoint; they are not repeated in
        # every outcome-review prompt.
        verbose = {"verbatim_quote", "verbatim_text", "raw_text", "source_text",
                   "transaction_history", "confirmation_schema", "requirement_types"}
        omitted = sorted(set(value) & verbose)
        return {**{key: cls._project_evidence(child) for key, child in value.items() if key not in verbose},
                **({"_omitted_fields": omitted} if omitted else {})}

    def _model_outputs(self, state: dict[str, Any]) -> dict[str, Any]:
        outputs = deepcopy(self._current_outputs(state))
        for key, record in self._confirmed_gate_records(state).items():
            step_id = record["step_id"]
            if step_id in outputs:
                outputs[step_id]["result"] = {
                    "buyer_confirmed": True, "input_key": key,
                    "confirmed_value": deepcopy(state["context"][key]),
                    "policy_version": record["policy_version"],
                    "evidence": record["result"].get("evidence", []),
                }
        return self._project_evidence(outputs)

    @classmethod
    def _bound_model_payload(cls, payload: dict[str, Any]) -> tuple[Any, int, int]:
        """Reserve the control contract first; compact only supporting evidence."""
        size = lambda value: len(json.dumps(value, ensure_ascii=False, default=str))
        original_chars = size(payload)
        protected_keys = {
            "buyer_request", "requirement", "request", "buyer_context", "end_goal",
            "goal_statement", "completion_criteria", "approved_plan", "pending_steps",
            "failed_step_ids", "blocked_step_ids", "workflow_control_requests",
            "outcome_assessment", "workflow_resolution",
            "decision_evidence",
            "completion_requirements",
        }
        protected = {key: value for key, value in payload.items() if key in protected_keys}
        supporting = {key: cls._project_evidence(value) for key, value in payload.items() if key not in protected_keys}
        protected_chars = size(protected)
        if protected_chars > cls.MAX_SYNTHESIS_INPUT_CHARS - 1024:
            raise ValueError("The confirmed inputs and workflow control contract exceed the model input limit; reduce the supplied context before retrying. No confirmed values were discarded.")
        target = min(cls.MAX_SYNTHESIS_INPUT_CHARS, max(cls.PROMPT_COMPACTION_TARGET_CHARS, protected_chars + 1024))
        bounded = {**protected, **supporting}
        if size(bounded) > target:
            overhead = size({**protected, **{key: None for key in supporting}})
            budgets = cls._allocate_prompt_budgets([size(value) for value in supporting.values()],
                                                   max(0, target - overhead - 256))
            bounded = {**protected, **{key: cls._compact_prompt_value(value, budget)
                                      for (key, value), budget in zip(supporting.items(), budgets)}}
        if size(bounded) > target:
            # The protected contract is never shrunk to make room for evidence.
            bounded = {**protected, **{key: "[omitted]" for key in supporting}}
        return bounded, original_chars, size(bounded)
