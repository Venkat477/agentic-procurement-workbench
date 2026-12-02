"""Schema checks, reference resolution and typed input binding."""
from __future__ import annotations

import re
import math
from typing import Any

from procurement_poc.catalog.models import AgentSpec
from procurement_poc.workflow.contracts import MissingPlanInputError, PlannedInput, PlannedStep


class WorkflowBindings:
    def _canonical_fanout_reference(self, reference, step, agents, steps_by_id, context):
        """Resolve a catalog-declared alias only to one explicitly selected dependency."""
        binding = agents[step.agent_id].input_schema.get("x-fan-out-source")
        if not isinstance(binding, dict) or reference != "context." + str(binding.get("context_alias", "")):
            return reference
        alias = binding["context_alias"]
        # Existing data or an input gate owns this path, even when empty. Never
        # substitute a producer for a real buyer-provided value.
        if alias in context or any(agent.input_gate == alias for agent in agents.values()):
            return reference
        candidates = []
        for dependency in step.depends_on:
            producer = steps_by_id.get(dependency)
            if producer is None:
                continue
            agent_id = producer.get("agent_id") if isinstance(producer, dict) else producer.agent_id
            fanout = producer.get("for_each") if isinstance(producer, dict) else producer.for_each
            if agent_id == binding.get("agent_id") and not fanout:
                candidates.append(dependency)
        path = binding.get("result_path")
        if len(candidates) != 1 or not isinstance(path, str) or not path:
            return reference
        # The existing output-schema, dependency, item-type and DAG checks still
        # validate this canonical path before the buyer sees or approves it.
        return f"steps.{candidates[0]}.result.{path}"

    def _validate_binding_contracts(self, proposed, agents, steps_by_id, inputs_by_step,
                                    for_each_by_step, context, memory, request):
        """Reject impossible bindings before the buyer approves a graph.

        Dynamic gate values and open schemas remain runtime-validated. A fan-out
        output is an array of agent results, not the per-worker result schema.
        """
        gate_keys = {agents[step.agent_id].input_gate for step in proposed if agents[step.agent_id].input_gate}
        runtime_data = {"context": context, "memory": memory, "request": request, "outputs": {}}

        def path_schema(schema, path, reference):
            for segment in path:
                types = schema.get("type")
                types = types if isinstance(types, list) else [types]
                if "array" in types:
                    if not segment.isdigit():
                        raise ValueError(f"{reference} must index an array before reading a field")
                    schema = schema.get("items", {})
                elif segment in (schema.get("properties") or {}):
                    schema = schema["properties"][segment]
                elif isinstance(schema.get("additionalProperties"), dict):
                    schema = schema["additionalProperties"]
                elif not schema or ("object" in types and not schema.get("properties") and schema.get("additionalProperties") is not False):
                    return {}  # A deliberately open result needs runtime checking.
                else:
                    raise ValueError(f"Reference {reference} has no registered output field {segment}")
            return schema

        def reference_schema(reference):
            if reference.startswith("steps."):
                parts = reference.split(".")
                producer = steps_by_id[parts[1]]
                if isinstance(producer, dict):
                    schema = (producer.get("agent") or {}).get("output_schema", {})
                    fanout = producer.get("for_each")
                else:
                    schema = agents[producer.agent_id].output_schema
                    fanout = producer.for_each
                if fanout:
                    schema = {"type": "array", "items": schema}
                return path_schema(schema, parts[3:], reference)
            return None

        def compatible(source, target, label):
            def types(schema):
                value = schema.get("type")
                return set(value if isinstance(value, list) else [value]) - {None, "null"}
            source_types, target_types = types(source), types(target)
            if "integer" in source_types:
                source_types.add("number")
            if source_types and target_types and not source_types.intersection(target_types):
                raise ValueError(f"{label} binds incompatible types: {source.get('type')} to {target.get('type')}")
            if "array" in source_types & target_types:
                compatible(source.get("items", {}), target.get("items", {}), label + "[]")
            if "object" in source_types & target_types:
                missing = set(target.get("required", [])) - set(source.get("properties", {}))
                if missing and source.get("properties"):
                    raise ValueError(f"{label} requires fields not declared by the producer: {', '.join(sorted(missing))}. {target.get('description', '')}")
                for key, child in (target.get("properties") or {}).items():
                    if key in (source.get("properties") or {}):
                        compatible(source["properties"][key], child, label + "." + key)

        def gated(reference):
            return reference.startswith("context.") and reference.split(".")[1] in gate_keys

        for step in proposed:
            source_item_schema = {}
            fanout = for_each_by_step.get(step.step_id, step.for_each)
            if fanout:
                reference = fanout[5:]
                schema = reference_schema(reference)
                if schema is not None:
                    compatible(schema, {"type": "array"}, f"{step.step_id}.for_each")
                    source_item_schema = schema.get("items", {})
                elif not gated(reference):
                    items = self._resolve_reference(reference, runtime_data)
                    self._validate_json_schema_value(items, {"type": "array"}, f"{step.step_id}.for_each")
            properties = agents[step.agent_id].input_schema.get("properties", {})
            for field, binding in inputs_by_step[step.step_id].items():
                target = properties.get(field, {})
                label = f"{step.step_id}.{field}"
                if binding == {"$item": True}:
                    compatible(source_item_schema, target, label)
                    if fanout and reference_schema(fanout[5:]) is None and not gated(fanout[5:]):
                        for item in self._resolve_reference(fanout[5:], runtime_data):
                            self._validate_json_schema_value(item, target, label)
                elif isinstance(binding, dict) and set(binding) == {"$ref"}:
                    reference = binding["$ref"]
                    schema = reference_schema(reference)
                    if schema is not None:
                        compatible(schema, target, label)
                    elif not gated(reference):
                        self._validate_json_schema_value(self._resolve_reference(reference, runtime_data), target, label)
                else:
                    self._validate_json_schema_value(binding, target, label)

    @staticmethod
    def _planned_inputs_to_dict(
        inputs: list[PlannedInput],
        step_id: str,
        explicit_buyer_texts: list[str] | None = None,
        input_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Translate schema-constrained assignments into runtime bindings."""
        resolved: dict[str, Any] = {}
        properties = (input_schema or {}).get("properties", {}) or {}
        required = set((input_schema or {}).get("required", []) or [])

        def canonical_common_input(name: str) -> dict[str, str] | None:
            schema = properties.get(name, {})
            if not isinstance(schema, dict):
                return None
            schema_types = schema.get("type")
            schema_types = set(schema_types) if isinstance(schema_types, list) else {schema_types}
            if name == "request" and "string" in schema_types:
                return {"$ref": "request"}
            if name == "context" and "object" in schema_types:
                return {"$ref": "context"}
            return None

        for binding in inputs:
            if binding.name in resolved:
                raise ValueError(f"Step {step_id} contains duplicate input assignment {binding.name}")
            common_binding = canonical_common_input(binding.name)
            if common_binding is not None:
                # These conventional fields are runtime state, not model-authored
                # literals. Canonicalizing them avoids invalid values such as an
                # empty string passed where the registered contract requires the
                # context object (which may legitimately be {}).
                resolved[binding.name] = common_binding
                continue
            if (
                binding.source == "literal"
                and binding.literal_value is None
                and binding.reference is None
                and binding.name in properties
                and binding.name not in required
            ):
                # Structured planners commonly serialize an optional field as
                # a null literal. Null is not a valid literal assignment; for
                # optional registered inputs, omission is the safe equivalent
                # and avoids spending the single repair attempt on a no-op.
                continue
            binding.validate_binding_shape()
            if binding.source == "reference":
                resolved[binding.name] = {"$ref": binding.reference}
            elif binding.source == "fan_out_item":
                resolved[binding.name] = {"$item": True}
            elif binding.source == "literal":
                if not WorkflowBindings._buyer_literal_is_explicit(
                    binding.literal_value,
                    explicit_buyer_texts or [],
                ):
                    raise ValueError(
                        f"Step {step_id}.{binding.name} uses a literal not found in the buyer's request or clarification; bind it to source data or ask for clarification."
                    )
                resolved[binding.name] = binding.literal_value
            else:
                raise ValueError(f"Step {step_id}.{binding.name} uses unsupported binding source {binding.source}")
        for name in ("request", "context"):
            if name in required and name not in resolved:
                common_binding = canonical_common_input(name)
                if common_binding is not None:
                    resolved[name] = common_binding
        return resolved

    @staticmethod
    def _buyer_literal_is_explicit(value: Any, buyer_texts: list[str]) -> bool:
        """Allow only scalar literals that are explicitly present in buyer text."""
        texts = [str(text).casefold() for text in buyer_texts if text]

        def tokens(text: str) -> list[str]:
            found = re.findall(r"[a-z]+|\d[\d,]*(?:\.\d+)?", text.casefold())
            return [token.replace(",", "") if token[0].isdigit() else token for token in found]

        if isinstance(value, str):
            wanted = tokens(value)
            if not wanted:
                return False
            for text in texts:
                available = tokens(text)
                if any(
                    available[index:index + len(wanted)] == wanted
                    for index in range(len(available) - len(wanted) + 1)
                ):
                    return True
            return False
        if isinstance(value, bool):
            return False
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            try:
                wanted = float(value)
            except (TypeError, ValueError):
                return False
            for text in texts:
                for token in re.findall(r"(?<![\w.])[-+]?\d[\d,]*(?:\.\d+)?", text):
                    try:
                        if float(token.replace(",", "")) == wanted:
                            return True
                    except ValueError:
                        continue
        return False

    @classmethod
    def _normalize_request_field_references(cls, value: Any) -> Any:
        """Route structured request.<field> bindings to their context.<field> source.

        The workflow request is stored as plain text. Older or imprecise model plans
        sometimes treat it as an object; normalize those references to the structured
        context namespace so missing data follows the normal clarification path.
        """
        if isinstance(value, dict):
            if set(value) == {"$ref"} and isinstance(value["$ref"], str):
                return {"$ref": cls._normalize_request_field_reference(value["$ref"])}
            return {key: cls._normalize_request_field_references(child) for key, child in value.items()}
        if isinstance(value, list):
            return [cls._normalize_request_field_references(child) for child in value]
        return value

    @staticmethod
    def _normalize_request_field_reference(reference: str) -> str:
        if reference.startswith("request."):
            return "context." + reference[len("request."):]
        return reference

    @staticmethod
    def _validate_input_schema(step_id: str, inputs: dict[str, Any], agent: AgentSpec) -> None:
        schema = agent.input_schema or {}
        properties = schema.get("properties", {})
        required = schema.get("required", [])
        missing = set(required) - set(inputs)
        if missing:
            raise ValueError(f"Step {step_id} is missing required agent inputs: {', '.join(sorted(missing))}")
        if schema.get("additionalProperties") is False:
            extra = set(inputs) - set(properties)
            if extra:
                raise ValueError(f"Step {step_id} has unsupported agent inputs: {', '.join(sorted(extra))}")
        for field_name, field_schema in properties.items():
            if not isinstance(field_schema, dict) or not isinstance(inputs.get(field_name), list):
                continue
            minimum_items = int(field_schema.get("minItems", 0) or 0)
            if minimum_items and len(inputs[field_name]) < minimum_items:
                description = str(field_schema.get("description") or f"{minimum_items} or more {field_name.replace('_', ' ')}")
                raise MissingPlanInputError(f"Please provide {description} so {agent.name} can continue.")

    @staticmethod
    def _references(value: Any) -> list[str]:
        found: list[str] = []
        if isinstance(value, dict):
            if set(value) == {"$ref"} and isinstance(value["$ref"], str):
                found.append(value["$ref"])
            else:
                for child in value.values():
                    found.extend(WorkflowBindings._references(child))
        elif isinstance(value, list):
            for child in value:
                found.extend(WorkflowBindings._references(child))
        return found

    @staticmethod
    def _contains_item_binding(value: Any) -> bool:
        if isinstance(value, dict):
            if value == {"$item": True}:
                return True
            return any(WorkflowBindings._contains_item_binding(child) for child in value.values())
        if isinstance(value, list):
            return any(WorkflowBindings._contains_item_binding(child) for child in value)
        return False

    @staticmethod
    def _validate_reference(reference: str, step: PlannedStep, steps_by_id: dict[str, PlannedStep]) -> None:
        if (
            reference in {"request", "context", "memory"}
            or reference.startswith("context.")
            or reference.startswith("memory.")
        ):
            return
        parts = reference.split(".")
        if len(parts) >= 3 and parts[0] == "steps" and parts[2] == "result":
            referenced_step = parts[1]
            if referenced_step not in steps_by_id:
                raise ValueError(f"Step {step.step_id} refers to unknown step {referenced_step}")
            if referenced_step not in step.depends_on:
                raise ValueError(f"Step {step.step_id} must declare {referenced_step} as a dependency")
            return
        raise ValueError(f"Unsupported input reference in step {step.step_id}: {reference}")

    @staticmethod
    def _assert_acyclic(steps: list[PlannedStep]) -> None:
        by_id = {step.step_id: step for step in steps}
        visited: set[str] = set()
        visiting: set[str] = set()

        def visit(step_id: str) -> None:
            if step_id in visiting:
                raise ValueError("The planner returned a cyclic workflow")
            if step_id in visited:
                return
            visiting.add(step_id)
            for dependency in by_id[step_id].depends_on:
                if dependency in by_id:
                    visit(dependency)
            visiting.remove(step_id)
            visited.add(step_id)

        for step in steps:
            visit(step.step_id)

    @classmethod
    def _validate_json_schema_value(cls, value: Any, schema: dict[str, Any], path: str) -> None:
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"{path} must be finite")
        expected = schema.get("type")
        valid_types = {
            "object": isinstance(value, dict),
            "array": isinstance(value, list),
            "string": isinstance(value, str),
            "integer": isinstance(value, int) and not isinstance(value, bool),
            "number": isinstance(value, (int, float)) and not isinstance(value, bool),
            "boolean": isinstance(value, bool),
            "null": value is None,
        }
        if isinstance(expected, list):
            if not any(candidate in valid_types and valid_types[candidate] for candidate in expected):
                raise ValueError(f"{path} must be one of {', '.join(map(str, expected))}")
        elif expected in valid_types and not valid_types[expected]:
            raise ValueError(f"{path} must be {expected}")
        if "enum" in schema and value not in schema["enum"]:
            raise ValueError(f"{path} must match one of the registered enum values")
        if isinstance(value, dict):
            properties = schema.get("properties", {}) or {}
            missing = set(schema.get("required", [])) - set(value)
            if missing:
                raise ValueError(f"{path} is missing: {', '.join(sorted(missing))}")
            if schema.get("additionalProperties") is False:
                extra = set(value) - set(properties)
                if extra:
                    raise ValueError(f"{path} has unsupported field(s): {', '.join(sorted(extra))}")
            for key, child in value.items():
                if key in properties:
                    cls._validate_json_schema_value(child, properties[key], f"{path}.{key}")
                elif isinstance(schema.get("additionalProperties"), dict):
                    cls._validate_json_schema_value(child, schema["additionalProperties"], f"{path}.{key}")
            sum_rule = schema.get("x-property-sum")
            if sum_rule:
                total = sum(float(value[key]) for key in sum_rule.get("properties", []) if key in value and isinstance(value[key], (int, float)))
                if abs(total - float(sum_rule.get("equals", 100))) > 0.001:
                    raise ValueError(f"{path} weights must sum to {sum_rule.get('equals', 100)}")
        if isinstance(value, list):
            minimum = int(schema.get("minItems", 0) or 0)
            if len(value) < minimum:
                raise ValueError(f"{path} needs at least {minimum} item(s)")
            if schema.get("maxItems") is not None and len(value) > schema["maxItems"]:
                raise ValueError(f"{path} allows at most {schema['maxItems']} item(s)")
            item_schema = schema.get("items")
            if isinstance(item_schema, dict):
                for index, item in enumerate(value):
                    cls._validate_json_schema_value(item, item_schema, f"{path}[{index}]")
        if isinstance(value, str) and len(value) < int(schema.get("minLength", 0) or 0):
            raise ValueError(f"{path} is too short")
        if isinstance(value, str) and schema.get("pattern") and not re.search(schema["pattern"], value):
            raise ValueError(schema.get("x-validation-message") or f"{path} does not match its required pattern")
        if isinstance(value, str) and schema.get("maxLength") is not None and len(value) > int(schema["maxLength"]):
            raise ValueError(f"{path} exceeds its maximum length of {schema['maxLength']}")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if schema.get("minimum") is not None and value < schema["minimum"]:
                raise ValueError(f"{path} must be at least {schema['minimum']}")
            if schema.get("maximum") is not None and value > schema["maximum"]:
                raise ValueError(f"{path} must be at most {schema['maximum']}")

    @classmethod
    def _resolve_bindings(cls, value: Any, graph_data: dict[str, Any], item: Any = None) -> Any:
        if isinstance(value, dict):
            if set(value) == {"$ref"}:
                return cls._resolve_reference(value["$ref"], graph_data)
            if value == {"$item": True}:
                return item
            return {key: cls._resolve_bindings(child, graph_data, item) for key, child in value.items()}
        if isinstance(value, list):
            return [cls._resolve_bindings(child, graph_data, item) for child in value]
        return value

    @staticmethod
    def _resolve_reference(reference: str, graph_data: dict[str, Any]) -> Any:
        if reference == "request":
            return graph_data["request"]
        if reference == "context":
            return graph_data["context"]
        if reference == "memory":
            return graph_data.get("memory", {"latest": None, "previous": []})
        if reference.startswith("context."):
            value: Any = graph_data["context"]
            path = reference.split(".")[1:]
        elif reference.startswith("memory."):
            value = graph_data.get("memory", {"latest": None, "previous": []})
            path = reference.split(".")[1:]
        elif reference.startswith("steps."):
            parts = reference.split(".")
            step_result = graph_data["outputs"].get(parts[1], {}).get("result")
            value = step_result
            path = parts[3:]
        else:
            raise ValueError(f"Unsupported workflow data reference: {reference}")
        for segment in path:
            if isinstance(value, dict):
                value = value[segment]
            elif isinstance(value, list):
                value = value[int(segment)]
            else:
                raise ValueError(f"Cannot resolve {reference}: {segment} is not addressable")
        return value

