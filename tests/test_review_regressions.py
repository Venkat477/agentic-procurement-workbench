"""Contract and real procurement journeys that escaped the original harness."""
from __future__ import annotations

import asyncio
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from procurement_poc.dynamic_graph import DynamicWorkflowGraph, OutcomeAssessment, PlannedInput, FinalResponse
from procurement_poc.registry import AgentHub, AgentRegistration, build_demo_hub
from procurement_poc.quote_repository import SampleVendorQuoteRepository
from procurement_poc.supervisor import ProcurementSupervisor
from procurement_poc.runtime_identity import BUILD_ID
from procurement_poc.tools import DemoTools
from types import SimpleNamespace
from support.workflow import _Harness, _HubDouble, _ModelDouble, _agent, _plan, _result, _step, _trace_names


def ref(name, path):
    return PlannedInput(name=name, source="reference", reference=path, literal_value=None)


class ReviewRegressionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="procurement-review-")
        self.addCleanup(self.temp.cleanup)
        self.env = patch.dict("os.environ", {"PROCUREMENT_QUOTE_DB": str(Path(self.temp.name) / "quotes.sqlite")})
        self.env.start()
        self.addCleanup(self.env.stop)

    async def collect(self, stream):
        return [event async for event in stream]

    async def test_invalid_output_path_and_binding_type_rejected_before_approval(self):
        producer = _agent(agent_id="source")
        consumer = _agent(agent_id="consumer", input_schema={
            "type": "object", "required": ["value"], "properties": {"value": {"type": "string"}}})
        graph = _Harness(_HubDouble([producer, consumer]), _ModelDouble([]), self.temp.name)
        for path in ("steps.source.result.missing", "steps.source.result"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                graph._validate_plan([
                    _step("source", "source"),
                    _step("consume", "consumer", depends_on=["source"], inputs=[ref("value", path)]),
                ], (producer, consumer))
        with self.assertRaises(ValueError):
            graph._validate_plan([_step("consume", "consumer", inputs=[ref("value", "context.value")])],
                                 (consumer,), context={"value": 42})

    async def test_malformed_structured_plan_gets_one_repair(self):
        for repair_fails in (False, True):
            with self.subTest(repair_fails=repair_fails):
                folder = Path(self.temp.name) / str(repair_fails)
                folder.mkdir()
                model = _ModelDouble([_plan(_step("work"))])
                original = model.with_structured_output
                calls = 0
                def structured(schema, **kwargs):
                    base = original(schema, **kwargs)
                    async def invoke(messages):
                        nonlocal calls
                        calls += 1
                        if calls == 1 or repair_fails:
                            return {"raw": None, "parsed": None, "parsing_error": ValueError("steps must be an array")}
                        return await base.ainvoke(messages)
                    return SimpleNamespace(ainvoke=invoke)
                model.with_structured_output = structured
                hub = _HubDouble([_agent()])
                graph = _Harness(hub, model, str(folder))
                events = await self.collect(graph.stream("Do work", run_id="malformed"))
                result = _result(events)
                self.assertEqual(calls, 2)
                self.assertFalse(hub.invocations)
                self.assertIn("planner_validation_retry", _trace_names(events))
                self.assertEqual(result["status"], "awaiting_clarification" if repair_fails else "awaiting_plan_approval")
                if repair_fails:
                    self.assertEqual(result["approval"]["origin"], "planner_validation")

    async def test_failed_model_nodes_retry_from_checkpoint_without_repeating_agent(self):
        for failed_schema in (OutcomeAssessment, FinalResponse):
            with self.subTest(node=failed_schema.__name__):
                folder = Path(self.temp.name) / failed_schema.__name__
                folder.mkdir()
                model = _ModelDouble([_plan(_step("work"))], [OutcomeAssessment(decision="complete", reason="Done.")])
                original = model.with_structured_output
                failed = False
                def structured(schema, **kwargs):
                    base = original(schema, **kwargs)
                    async def invoke(messages):
                        nonlocal failed
                        if schema is failed_schema and not failed:
                            failed = True
                            raise ConnectionError("simulated model outage")
                        return await base.ainvoke(messages)
                    return SimpleNamespace(ainvoke=invoke)
                model.with_structured_output = structured
                hub = _HubDouble([_agent()])
                graph = _Harness(hub, model, str(folder))
                await self.collect(graph.stream("Do work", run_id="retry"))
                with self.assertRaises(ConnectionError):
                    await self.collect(graph.stream_resume("retry", True))
                graph = _Harness(hub, model, str(folder))
                result = _result(await self.collect(graph.stream_resume("retry", {"retry_failed_task": True})))
                self.assertEqual(result["status"], "completed")
                self.assertEqual(len(hub.invocations), 1)

    async def test_invalid_first_confirmation_stays_open_and_survives_restart(self):
        gate = replace(_agent(agent_id="gate", output_schema={"type": "object"}),
                       input_gate="requirements", input_gate_schema={
                           "confirmation_required": True, "policy_version": "p1",
                           "schema_from_result": "schema", "proposed_value_from_result": "proposed"})
        hub = _HubDouble([gate, _agent()], responses={"gate": {
            "policy_version": "p1", "proposed": {"capacity": 32},
            "schema": {"type": "object", "required": ["capacity"],
                       "properties": {"capacity": {"type": "integer", "minimum": 32}}},
        }})
        model = _ModelDouble([_plan(_step("gate", "gate"), _step("work", depends_on=["gate"]))],
                            [OutcomeAssessment(decision="complete", reason="Evidence returned.") for _ in range(2)])
        graph = _Harness(hub, model, self.temp.name)
        await self.collect(graph.stream("Review capacity", run_id="confirmation"))
        form = _result(await self.collect(graph.stream_resume("confirmation", True)))
        self.assertEqual(form["status"], "awaiting_external_input")
        invalid = _result(await self.collect(graph.stream_resume("confirmation", {
            "approved": True, "context_patch": {"requirements": {"capacity": 16}}})))
        self.assertEqual(invalid["status"], "awaiting_external_input")
        self.assertIn("32", invalid["approval"]["validation_error"])
        self.assertEqual(len(hub.invocations), 1)
        graph = _Harness(hub, model, self.temp.name)
        final = _result(await self.collect(graph.stream_resume("confirmation", {
            "approved": True, "context_patch": {"requirements": {"capacity": 64}}})))
        self.assertEqual(final["status"], "completed")
        self.assertEqual(sum(aid == "gate" for aid, _ in hub.invocations), 1)

    async def test_terminal_confirmation_gate_is_not_skipped(self):
        gate = replace(_agent(output_schema={"type": "object"}), input_gate="values",
                       approval_after=True, approval_after_condition={"field": "ready", "equals": True},
                       input_gate_schema={"confirmation_required": True, "policy_version": "p1",
                                          "schema_from_result": "schema"})
        hub = _HubDouble([gate], responses={"worker": {"ready": False, "policy_version": "p1", "schema": {"type": "object"}}})
        graph = _Harness(hub, _ModelDouble([_plan(_step("gate"), _step("second"))],
                        [OutcomeAssessment(decision="complete", reason="Result exists.")]), self.temp.name)
        await self.collect(graph.stream("Confirm values", run_id="terminal"))
        result = _result(await self.collect(graph.stream_resume("terminal", True)))
        self.assertEqual(result["status"], "awaiting_external_input")
        result = _result(await self.collect(graph.stream_resume("terminal", {
            "approved": True, "context_patch": {"values": {}}})))
        self.assertEqual(result["status"], "awaiting_external_input")
        self.assertEqual(result["approval"]["step_id"], "second")

    async def test_custom_agents_do_not_inherit_retry_permission(self):
        hub = AgentHub([AgentRegistration(_agent(agent_id="custom_write"), object())])
        self.assertFalse(hub.get("custom_write").retry_safe)
        demo = build_demo_hub()
        self.assertTrue(demo.get("vendor_quote_file_extractor").retry_safe)
        self.assertFalse(demo.get("supplier_outreach_coordinator").retry_safe)

    async def test_array_result_can_be_reviewed_at_terminal_approval(self):
        agent = _agent(approval_after=True, output_schema={"type": "array", "items": {"type": "string"}})
        hub = _HubDouble([agent])
        async def invoke(*args):
            hub.invocations.append(args)
            return ["evidence"]
        hub.invoke_versioned = invoke
        model = _ModelDouble([_plan(_step("work"))], [OutcomeAssessment(decision="complete", reason="Reviewed.")])
        graph = _Harness(hub, model, self.temp.name)
        await self.collect(graph.stream("Review evidence", run_id="array-gate"))
        paused = _result(await self.collect(graph.stream_resume("array-gate", True)))
        self.assertEqual(paused["status"], "awaiting_agent_approval")
        self.assertEqual(paused["approval"]["result"], ["evidence"])
        result = _result(await self.collect(graph.stream_resume("array-gate", True)))
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(hub.invocations), 1)

    async def test_unrelated_completion_cannot_resolve_future_fanout_early(self):
        for first in ("source", "independent"):
            with self.subTest(first=first):
                folder = Path(self.temp.name) / first
                folder.mkdir()
                agents = [
                    _agent(agent_id="source", output_schema={"type": "object", "properties": {
                        "items": {"type": "array", "items": {"type": "string"}}}}),
                    _agent(agent_id="independent"),
                    _agent(input_schema={"type": "object", "properties": {"item": {"type": "string"}}}),
                    _agent(agent_id="consumer", input_schema={"type": "object", "properties": {
                        "values": {"type": "array", "items": {"type": "object"}}}}),
                ]
                steps = [
                    _step("source", "source"), _step("independent", "independent"),
                    _step("mapped", depends_on=["source"], for_each="$ref:steps.source.result.items",
                          inputs=[PlannedInput(name="item", source="fan_out_item", reference=None, literal_value=None)]),
                    _step("consume", "consumer", depends_on=["mapped"], inputs=[ref("values", "steps.mapped.result")]),
                ]
                hub = _HubDouble(agents)
                first_finished, roots_release, fast_finished, workers_release = (asyncio.Event() for _ in range(4))
                async def invoke(agent_id, inputs, *args):
                    hub.invocations.append((agent_id, inputs))
                    if agent_id in {"source", "independent"}:
                        if agent_id != first:
                            await roots_release.wait()
                        else:
                            first_finished.set()
                        return {"items": ["slow", "fast"]} if agent_id == "source" else {"value": "independent"}
                    if agent_id == "worker":
                        if inputs["item"] == "slow":
                            await workers_release.wait()
                        else:
                            fast_finished.set()
                        return {"value": inputs["item"]}
                    self.assertEqual([item["value"] for item in inputs["values"]], ["slow", "fast"])
                    return {"value": "consumed"}
                hub.invoke_versioned = invoke
                model = _ModelDouble([_plan(*steps)], [
                    OutcomeAssessment(decision="continue", reason="More approved work."),
                    OutcomeAssessment(decision="continue", reason="Review joined evidence."),
                    OutcomeAssessment(decision="complete", reason="All work accounted for."),
                ])
                graph = _Harness(hub, model, str(folder))
                await self.collect(graph.stream("Process source evidence", run_id=first))
                task = asyncio.create_task(self.collect(graph.stream_resume(first, True)))
                try:
                    await asyncio.wait_for(first_finished.wait(), timeout=5)
                    self.assertFalse(any(aid == "worker" for aid, _ in hub.invocations))
                    roots_release.set()
                    await asyncio.wait_for(fast_finished.wait(), timeout=5)
                    self.assertFalse(any(aid == "consumer" for aid, _ in hub.invocations))
                finally:
                    roots_release.set()
                    workers_release.set()
                    events = await asyncio.wait_for(task, timeout=5)
                self.assertEqual(_result(events)["status"], "completed")
                self.assertEqual(len(hub.invocations), 5)

    async def test_agent_with_side_effect_is_not_automatically_retried(self):
        class FailingHub(_HubDouble):
            async def invoke_versioned(self, agent_id, inputs, *versions):
                self.invocations.append((agent_id, inputs))
                raise TimeoutError("Response lost after the remote action may have completed")
        hub = FailingHub([_agent()])
        model = _ModelDouble([_plan(_step("work"))], [OutcomeAssessment(
            decision="complete", reason="Model incorrectly assumes success.")])
        graph = _Harness(hub, model, self.temp.name)
        await self.collect(graph.stream("Do the approved work", run_id="side-effect"))
        final = _result(await self.collect(graph.stream_resume("side-effect", True)))
        self.assertEqual(final["status"], "awaiting_clarification")
        self.assertEqual(len(hub.invocations), 1)

    async def test_safe_transient_retry_and_fanout_failure_do_not_dispatch_consumer(self):
        class FailingHub(_HubDouble):
            async def invoke_versioned(self, agent_id, inputs, *versions):
                self.invocations.append((agent_id, inputs))
                if agent_id == "extract" and inputs["item"] == "bad":
                    raise ConnectionError("temporary fixture failure")
                if agent_id == "source":
                    return {"items": ["ok", "bad", "last"]}
                return {"value": inputs.get("item", "done")}
        source = _agent(agent_id="source", output_schema={"type": "object", "properties": {
            "items": {"type": "array", "items": {"type": "string"}}}})
        extract = replace(_agent(agent_id="extract", input_schema={"type": "object", "properties": {
            "item": {"type": "string"}}, "required": ["item"]}), retry_safe=True)
        hub = FailingHub([source, extract, _agent()])
        plan = _plan(_step("source", "source"), _step("independent"),
                     _step("extract", "extract", depends_on=["source"], for_each="$ref:steps.source.result.items",
                           inputs=[PlannedInput(name="item", source="fan_out_item", reference=None, literal_value=None)]),
                     _step("consumer", depends_on=["extract"]))
        model = _ModelDouble([plan], [OutcomeAssessment(decision="continue", reason="Extract next."),
            OutcomeAssessment(decision="ask_user", reason="One quote failed.", question="Provide the missing quote?")])
        graph = _Harness(hub, model, self.temp.name)
        await self.collect(graph.stream("Extract quotes", run_id="failed-fanout"))
        events = await self.collect(graph.stream_resume("failed-fanout", True))
        result = _result(events)
        self.assertEqual(result["status"], "awaiting_clarification")
        joined = result["outputs"]["extract"]["result"]
        self.assertEqual([joined[0]["value"], joined[2]["value"]], ["ok", "last"])
        self.assertEqual(joined[1]["__execution_status__"], "failed")
        self.assertEqual(joined[1]["attempts"], 2)
        self.assertEqual(sum(aid == "worker" for aid, _ in hub.invocations), 1)
        self.assertIn("agent_retrying", _trace_names(events))
        self.assertNotIn("consumer", result["outputs"])

    async def test_empty_producer_fanout_is_failed_evidence_not_completion(self):
        source = _agent(agent_id="source", output_schema={"type": "object", "properties": {
            "items": {"type": "array", "items": {"type": "string"}}}})
        hub = _HubDouble([source, _agent(input_schema={"type": "object"})], responses={"source": {"items": []}})
        plan = _plan(_step("source", "source"), _step("mapped", depends_on=["source"],
            for_each="$ref:steps.source.result.items", inputs=[PlannedInput(name="item", source="fan_out_item", reference=None, literal_value=None)]))
        model = _ModelDouble([plan], [OutcomeAssessment(decision="continue", reason="Check results."),
            OutcomeAssessment(decision="ask_user", reason="No quote records.", question="Supply quote evidence?")])
        graph = _Harness(hub, model, self.temp.name)
        await self.collect(graph.stream("Extract", run_id="empty"))
        result = _result(await self.collect(graph.stream_resume("empty", True)))
        self.assertEqual(result["status"], "awaiting_clarification")
        self.assertEqual(result["outputs"]["mapped"]["result"]["__execution_status__"], "failed")
        self.assertEqual(len(hub.invocations), 1)

    async def test_fanout_control_signal_cannot_be_overridden_into_completion(self):
        signal = {"status": "needs_buyer_input", "reason": "Quote evidence is incomplete.",
                  "question": "Provide the missing terms?", "resolvable_by_agent_ids": []}
        worker = _agent(input_schema={"type": "object", "properties": {"item": {"type": "string"}}},
                        output_schema={"type": "object", "properties": {"workflow_control": {"type": "object"}}})
        hub = _HubDouble([worker], responses={"worker": {"workflow_control": signal}})
        step = _step("mapped", for_each="$ref:context.items", inputs=[
            PlannedInput(name="item", source="fan_out_item", reference=None, literal_value=None)])
        graph = _Harness(hub, _ModelDouble([_plan(step)], [OutcomeAssessment(decision="complete", reason="Model misses gaps.")]), self.temp.name)
        await self.collect(graph.stream("Inspect terms", context={"items": ["first", "second"]}, run_id="control"))
        result = _result(await self.collect(graph.stream_resume("control", True)))
        self.assertEqual(result["status"], "awaiting_clarification")
        self.assertEqual(len(hub.invocations), 2)
        with self.assertRaisesRegex(ValueError, "human gate"):
            graph._validate_plan([step], (replace(worker, approval_after=True),), context={"items": ["a"]})

    async def test_competing_and_stale_resumes_cannot_consume_next_approval(self):
        agent = _agent(approval_after=True)
        hub = _HubDouble([agent], barrier_count=1, slow_item="")
        # A controlled barrier holds the first invocation while a competing
        # resume tries to mutate the same saved run through a second graph object.
        original = hub.invoke_versioned
        entered, release = asyncio.Event(), asyncio.Event()
        async def held(*args):
            entered.set()
            await release.wait()
            return await original(*args)
        hub.invoke_versioned = held
        graph = _Harness(hub, _ModelDouble([_plan(_step("work"))],
            [OutcomeAssessment(decision="complete", reason="Approved evidence exists.")]), self.temp.name)
        draft = _result(await self.collect(graph.stream("Do work", run_id="race")))
        decision = {"approved": True, "expected_interrupt_id": draft["interrupt_id"]}
        running = asyncio.create_task(self.collect(graph.stream_resume("race", decision)))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            other = _Harness(hub, graph.model_double, self.temp.name)
            with self.assertRaisesRegex(ValueError, "already running"):
                await self.collect(other.stream_resume("race", decision))
        finally:
            release.set()
        approved = _result(await asyncio.wait_for(running, 5))
        self.assertEqual(approved["approval"]["type"], "agent_approval")
        with self.assertRaisesRegex(ValueError, "out of date"):
            await self.collect(graph.stream_resume("race", decision))
        final = _result(await self.collect(graph.stream_resume("race", {
            "approved": True, "expected_interrupt_id": approved["interrupt_id"]})))
        self.assertEqual(final["status"], "completed")
        self.assertEqual(len(hub.invocations), 1)
        with self.assertRaisesRegex(ValueError, "no pending"):
            await self.collect(graph.stream_resume("race", True))
        with self.assertRaisesRegex(ValueError, "already exists"):
            await self.collect(graph.stream("Do work", run_id="race"))

    async def test_build_identity_and_usage_survive_checkpoint_resume(self):
        hub = _HubDouble([_agent()])
        model = _ModelDouble([_plan(_step("work"))], [OutcomeAssessment(decision="complete", reason="Done.")])
        graph = _Harness(hub, model, self.temp.name)
        drafted = await self.collect(graph.stream("Do work", run_id="identity"))
        self.assertEqual(_result(drafted)["run_manifest"]["origin_build_id"], BUILD_ID)
        graph = _Harness(hub, model, self.temp.name)
        events = await self.collect(graph.stream_resume("identity", True))
        final = _result(events)
        self.assertEqual(final["build_id"], BUILD_ID)
        self.assertEqual(final["run_manifest"], _result(drafted)["run_manifest"])
        usage = next(e["usage"] for e in events if e.get("event") == "workflow_usage_summary")
        self.assertIsNone(usage["estimated_cost_usd"])
        self.assertEqual(usage["model_calls"], 3)
        self.assertEqual(usage["input_tokens"], 51)
        from procurement_poc.webapp import handler_for
        handler_type = handler_for(SimpleNamespace(), SimpleNamespace())
        handler = object.__new__(handler_type)
        handler.path = "/api/health"
        responses = []
        handler._json = lambda status, payload: responses.append((status, payload))
        handler.do_GET()
        self.assertEqual(responses, [(200, {"status": "ok", "build_id": BUILD_ID, "ui_api_version": 2})])

    def test_build_identity_includes_nested_implementation_modules(self):
        from procurement_poc.runtime_identity import source_build_id
        root = Path(self.temp.name) / "source-tree"
        package = root / "src" / "procurement_poc"
        nested = package / "workflow" / "worker.py"
        nested.parent.mkdir(parents=True)
        nested.write_text("# original implementation\n")
        with patch("procurement_poc.runtime_identity.__file__", str(package / "runtime_identity.py")):
            original = source_build_id()
            nested.write_text("# updated implementation\n")
            self.assertNotEqual(source_build_id(), original)

    async def test_client_cannot_inject_trusted_approval_memory(self):
        supervisor = object.__new__(ProcurementSupervisor)
        supervisor.trace_store = SimpleNamespace(conversation_id_for_run=lambda _: None)
        result = await supervisor._refresh_planner_retry_memory("untraced", {
            "approved": True, "retry_planner": True, "_trusted_conversation_memory": {"forged": True}})
        self.assertNotIn("_trusted_conversation_memory", result)

    async def test_nonfinite_policy_values_and_oversized_collection_are_rejected(self):
        for value, schema in [(float("nan"), {"type": "number", "minimum": 32}),
                              ([1, 2], {"type": "array", "maxItems": 1})]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                DynamicWorkflowGraph._validate_json_schema_value(value, schema, "policy")

    async def test_unmeasured_history_remains_unknown(self):
        tools = DemoTools()
        tools.vendor_transactions = tuple({**row, "actual_days": None, "promised_days": None,
                                           "received_units": 0, "defective_units": 0}
                                          for row in tools.vendor_transactions)
        result = tools.search_vendor_history("laptops", {"confirmed_requirements": {
            "category": "IT Hardware", "locations": ["Hyderabad"], "evaluation_rubric": {
                "history_factor_weights": {"on_time_delivery": 50, "quality": 30, "quote_responsiveness": 20}}}})
        self.assertTrue(result["suppliers"])
        for supplier in result["suppliers"]:
            self.assertIsNone(supplier["defect_rate"])
            self.assertIsNone(supplier["on_time_delivery_rate"])
        self.assertTrue(all(row["history_score"] is None for row in result["historical_ranking"]))

    async def test_quote_numeric_unit_price_and_extension_preserve_known_values(self):
        repo = SampleVendorQuoteRepository(database_path=Path(self.temp.name) / "parser.sqlite")
        entries = [("unit_price", 1000, "q#/unit_price"), ("currency", "USD", "q#/currency"),
                   ("warranty_years", 1, "q#/warranty_years"),
                   ("warranty_extension_total_years", 3, "q#/warranty_extension_total_years")]
        result = repo._normalize(entries, {"quote_file_id": "q", "vendor_name": "Fixture"}, "q.json", "{}", "hash")
        self.assertEqual(result["unit_price"], 1000)
        self.assertEqual(result["pack_size"], 1)
        self.assertEqual(result["warranty_extension_total_years"], 3)
        invalid_pack = repo._normalize([*entries, ("pack_size", 0, "q#/pack_size")],
                                      {"quote_file_id": "q", "vendor_name": "Fixture"}, "q.json", "{}", "hash")
        self.assertIsNone(invalid_pack["unit_price"])
        for pack in (0, -2, 1.5, "2-4", "2 to 4"):
            with self.subTest(pack=pack):
                self.assertIsNone(repo._parse_pack_size(pack, "USD 1000 per 1 laptop"))
        for raw, semantic in [("30-45 days", "delivery"), ("2 months", "delivery"), ("90 days", "warranty")]:
            with self.subTest(raw=raw):
                self.assertIsNone(repo._parse_duration(raw, [], semantic))
        self.assertFalse(repo._is_included_or_free("Freight not included; ask supplier"))

    async def test_real_procurement_happy_and_no_match_journeys(self):
        for ram in (64, 512):
            with self.subTest(ram=ram):
                folder = Path(self.temp.name) / str(ram)
                folder.mkdir()
                hub = build_demo_hub()
                plan = _plan(
                    _step("sop", "sop_requirements_analyst"),
                    _step("discover", "vendor_discovery_history_analyst", depends_on=["sop"]),
                    _step("extract", "vendor_quote_file_extractor", depends_on=["discover"],
                          for_each="$ref:steps.discover.result.quote_file_ids", inputs=[PlannedInput(
                              name="quote_file_id", source="fan_out_item", reference=None, literal_value=None)]),
                    _step("evaluate", "compliance_tco_evaluator", depends_on=["extract", "discover", "sop"], inputs=[
                        ref("bids", "steps.extract.result"), ref("supplier_history", "steps.discover.result.suppliers"),
                        PlannedInput(name="shortlist_size", source="literal", reference=None, literal_value=5)]),
                    _step("award", "award_advisor", depends_on=["evaluate"], inputs=[ref("evaluation", "steps.evaluate.result")]),
                    _step("rfp", "rfp_policy_architect", depends_on=["award", "sop"]),
                    _step("outreach", "supplier_outreach_coordinator", depends_on=["rfp"], inputs=[
                        ref("rfp", "steps.rfp.result"), ref("suppliers", "steps.rfp.result.selected_suppliers")]),
                )
                model = _ModelDouble([plan], [OutcomeAssessment(decision="complete", reason="Review returned evidence.") for _ in range(8)])
                graph = _Harness(hub, model, str(folder))
                rid = f"procurement-{ram}"
                request = "Source 500 developer laptops for Hyderabad and Bangalore; shortlist top 5 and distribute the final RFP."
                events = await self.collect(graph.stream(request, run_id=rid))
                self.assertEqual(_result(events)["status"], "awaiting_plan_approval")
                self.assertNotIn("agent_started", _trace_names(events))
                form = _result(await self.collect(graph.stream_resume(rid, True)))
                confirmed = {**form["approval"]["proposed_value"], "minimum_ram_gb": ram,
                             "machine_profile": "standard developer", "cpu_requirement": "16 cores",
                             "operating_system": "Linux or Unix or Ubuntu", "gpu_requirement": "yes"}
                graph = _Harness(hub, model, str(folder))
                events = await self.collect(graph.stream_resume(rid, {"approved": True,
                    "context_patch": {"confirmed_requirements": confirmed}}))
                result = _result(events)
                self.assertNotIn("agent_failed", _trace_names(events))
                self.assertEqual(len(result["outputs"]["extract"]["result"]), 15)
                self.assertTrue(all(bid["field_citations"] and bid["record_id"] for bid in result["outputs"]["extract"]["result"]))
                award = result["outputs"]["award"]["result"]
                if ram == 512:
                    self.assertEqual(result["status"], "awaiting_clarification")
                    self.assertEqual(award["qualified_count"], 0)
                    self.assertNotIn("outreach", result["outputs"])
                    stopped = _result(await self.collect(graph.stream_resume(rid, False)))
                    self.assertEqual(stopped["status"], "cancelled")
                else:
                    self.assertEqual(result["approval"]["step_id"], "award")
                    # Kestrel and BlueOak do not establish laptop form factor;
                    # broader OS acceptance still admits the three explicit laptops.
                    self.assertEqual(award["shortlisted_count"], 3)
                    self.assertNotIn("rfp", result["outputs"])
                    rfp = _result(await self.collect(graph.stream_resume(rid, True)))
                    self.assertEqual(rfp["approval"]["step_id"], "rfp")
                    self.assertNotIn("outreach", rfp["outputs"])
                    graph = _Harness(hub, model, str(folder))
                    final = _result(await self.collect(graph.stream_resume(rid, True)))
                    self.assertEqual(final["status"], "completed")
                    self.assertEqual(final["outputs"]["outreach"]["result"]["dispatch_status"], "simulated_not_sent")
                    self.assertEqual(final["outputs"]["outreach"]["result"]["supplier_count"], 3)
