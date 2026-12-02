"""Import, asset, and independently composed planning compatibility checks."""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class ModuleBoundaryTests(unittest.TestCase):
    def run_python(self, source: str, *, cwd: str | None = None) -> None:
        environment = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
        result = subprocess.run(
            [sys.executable, "-W", "error::ResourceWarning", "-c", source],
            cwd=cwd or ROOT, env=environment, capture_output=True, text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_legacy_and_canonical_imports_share_identity_in_both_orders(self) -> None:
        # Fresh processes matter: a previous import could hide an ordering bug.
        for legacy_first in (True, False):
            with self.subTest(legacy_first=legacy_first):
                self.run_python(f'''
import importlib
from procurement_poc._compat import LEGACY_MODULES
for legacy, canonical in LEGACY_MODULES.items():
    first, second = (legacy, canonical) if {legacy_first!r} else (canonical, legacy)
    a = importlib.import_module(first)
    b = importlib.import_module(second)
    assert a is b, (legacy, canonical)
    assert a.__spec__.name == canonical, (legacy, a.__spec__.name)
''')

    def test_package_import_is_lazy_and_unrelated_imports_are_untouched(self) -> None:
        self.run_python('''
import importlib
import sys
import procurement_poc
assert "langchain" not in sys.modules
assert "procurement_poc.integrations.model_runtime" not in sys.modules
try:
    importlib.import_module("procurement_poc.unknown_module")
except ModuleNotFoundError as error:
    assert error.name == "procurement_poc.unknown_module"
else:
    raise AssertionError("Unknown modules must not be redirected")
from procurement_poc import model_runtime
from procurement_poc.integrations import model_runtime as canonical
assert model_runtime is canonical
assert model_runtime._invocation_config is canonical._invocation_config
''')

    def test_default_quote_assets_resolve_outside_repository_working_directory(self) -> None:
        with tempfile.TemporaryDirectory(prefix="procure-module-assets-") as directory:
            self.run_python(f'''
from pathlib import Path
from procurement_poc.storage.quote_repository import SampleVendorQuoteRepository
repository = SampleVendorQuoteRepository(database_path="quotes.sqlite")
assert repository.corpus_path == Path({str(ROOT / 'data/sample_vendor_quotes')!r})
assert repository.files
assert repository.database_path == Path("quotes.sqlite").resolve()
''', cwd=directory)

    def test_planner_context_uses_explicit_ports_without_a_graph_instance(self) -> None:
        from procurement_poc.catalog.models import AgentSpec
        from procurement_poc.workflow.evidence import WorkflowEvidence
        from procurement_poc.workflow.planning.context import PlanningContextBuilder
        from procurement_poc.workflow.planning.ports import ContextPorts
        from procurement_poc.workflow.validation import WorkflowValidation

        agent = AgentSpec(agent_id="comparison", name="Comparison", tool_allowlist=(),
                          description="Compare supplied evidence.", input_schema={"type": "object"},
                          output_schema={"type": "object"})

        async def catalog():
            return (agent,)

        state = {
            "run_id": "context-only", "request": "Compare supplied evidence",
            "context": {"quantity": 100},
            "conversation_memory": {"latest": None, "previous": [],
                                    "approved_agent_results": [{"old_run": True}]},
        }
        events = []
        builder = PlanningContextBuilder(ContextPorts(
            catalog=catalog, active_plan=lambda state: [],
            agent_record=WorkflowValidation._agent_record,
            completed_step_ids=lambda state: set(),
            context_outline=WorkflowEvidence._context_outline,
            model_outputs=lambda state: {},
            planner_confirmed_context=lambda state, catalog: state["context"].copy(),
            recovered_confirmed_gate_steps=lambda state, catalog: [],
            request_completion_requirements=lambda state, catalog: [],
            trace_event=lambda event, run_id, **fields: {"event": event, "run_id": run_id, **fields},
        ))
        allowlists = {key: "" for key in (
            "AGENT_HUB_ALLOWED_AGENT_IDS", "PROCUREMENT_ALLOWED_AGENT_IDS",
            "AGENT_HUB_ALLOWED_TOOL_IDS", "PROCUREMENT_ALLOWED_TOOL_IDS",
        )}
        with patch.dict(os.environ, allowlists):
            result = asyncio.run(builder._build_planning_context(state, events.append))
        self.assertEqual(result.payload["planning_phase"], "initial_plan")
        self.assertEqual(result.payload["buyer_confirmed_context"], {"quantity": 100})
        self.assertEqual(result.payload["conversation_memory"]["approved_agent_results"], [])
        self.assertEqual(state["conversation_memory"]["approved_agent_results"], [{"old_run": True}])
        self.assertEqual([item["agent_id"] for item in result.catalog], ["comparison"])
        self.assertEqual(events[0]["event"], "catalog_loaded")
