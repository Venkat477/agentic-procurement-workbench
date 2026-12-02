"""Buyer recovery and lazy trace API boundaries, with isolated trace stores."""
import io
import json
import re
import runpy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from procurement_poc.trace_store import WorkflowTraceStore
from procurement_poc.webapp import handler_for
from procurement_poc.server.runtime import AsyncLoopRuntime
from procurement_poc.dynamic_graph import OutcomeAssessment
from support.workflow import _Harness, _HubDouble, _ModelDouble, _agent, _plan, _step


class UIHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='procurement-ui-')
        self.addCleanup(self.temp.cleanup)
        self.store = WorkflowTraceStore(Path(self.temp.name) / 'traces.sqlite')

    def event(self, name, **extra):
        return self.store.record_event({'kind': 'trace_event', 'event': name, 'run_id': 'run', **extra}, 'conversation')

    def saved(self, interrupt='review-1', status='awaiting_plan_approval'):
        return self.store.record_event({'kind': 'workflow_result', 'data': {
            'run_id': 'run', 'status': status, 'approval_required': True,
            'interrupt_id': interrupt, 'approval': {'type': 'plan_approval'},
            'plan': [{'step_id': 'one', 'agent': {'name': 'Buyer review', 'input_schema': {'large': 'contract'}}}],
            'outputs': {'evidence': {'result': {'confirmed_ram_gb': 32}}},
            'events': ['diagnostic'], 'selected_agent_details': ['diagnostic'],
        }}, 'conversation')

    def test_paged_trace_has_no_prompt_or_output_and_detail_is_scoped_to_run(self):
        for i in range(35):
            self.event('agent_completed', response={'verbatim_quote': 'x' * 10000}, prompt='private', message='x' * 10000)
        page = self.store.get_event_page('run')
        self.assertEqual(len(page['events']), 30)
        self.assertLess(len(json.dumps(page)), 15000)
        for event in page['events']:
            self.assertNotIn('response', event)
            self.assertNotIn('prompt', event)
            self.assertNotIn('message', event)
        last = self.store.get_event_page('run', page['next_after'])
        self.assertEqual(len(last['events']), 5)
        self.assertIsNone(last['next_after'])
        self.assertEqual(len({e['event_id'] for e in page['events'] + last['events']}), 35)
        event_id = page['events'][0]['event_id']
        self.assertIn('response', self.store.get_event('run', event_id))
        self.assertIsNone(self.store.get_event('another-run', event_id))

    def test_snapshot_keeps_decision_evidence_and_current_interrupt_without_trace_duplication(self):
        self.saved()
        snapshot = self.store.get_run_snapshot('run')
        self.assertEqual(snapshot['result']['interrupt_id'], 'review-1')
        self.assertEqual(snapshot['result']['outputs']['evidence']['result']['confirmed_ram_gb'], 32)
        self.assertNotIn('events', snapshot['result'])
        self.assertNotIn('selected_agent_details', snapshot['result'])
        self.assertNotIn('input_schema', snapshot['result']['plan'][0]['agent'])
        self.assertFalse(snapshot['retryable'])

    def test_running_or_failed_resume_never_exposes_previous_approval(self):
        self.saved()
        self.event('workflow_resumed')
        self.assertIsNone(self.store.get_run_snapshot('run')['result'])
        self.event('workflow_node_failed', retryable_nodes=['plan'])
        failed = self.store.get_run_snapshot('run')
        self.assertIsNone(failed['result'])
        self.assertTrue(failed['retryable'])
        self.saved('review-2')
        latest = self.store.get_run_snapshot('run')
        self.assertEqual(latest['result']['interrupt_id'], 'review-2')
        self.assertFalse(latest['retryable'])

    def test_uncertain_action_and_unknown_failure_never_offer_safe_retry(self):
        self.event('workflow_node_failed', retryable_nodes=['supplier_outreach_coordinator'])
        self.assertFalse(self.store.get_run_snapshot('run')['retryable'])
        self.event('workflow_node_failed', retryable_nodes=[])
        self.assertFalse(self.store.get_run_snapshot('run')['retryable'])
        self.assertIsNone(self.store.get_run_snapshot('missing'))

    def request(self, url):
        handler = object.__new__(handler_for(SimpleNamespace(trace_store=self.store), SimpleNamespace()))
        handler.path = url
        responses = []
        handler._json = lambda status, body: responses.append((status, body))
        handler.do_GET()
        return responses[0]

    def disconnected_handler(self, stage, runtime):
        handler = object.__new__(handler_for(SimpleNamespace(trace_store=self.store), runtime))
        handler.send_response = lambda *_: None
        handler.send_header = lambda *_: None
        attempts = []

        def disconnect(where):
            attempts.append(where)
            if where == stage:
                raise {"headers": ConnectionAbortedError, "write": BrokenPipeError,
                       "flush": ConnectionResetError}[stage]("browser left the page")

        handler.end_headers = lambda: disconnect("headers")
        handler.wfile = SimpleNamespace(write=lambda _: disconnect("write"),
                                        flush=lambda: disconnect("flush"))
        return handler, attempts

    def test_disconnected_browser_keeps_checkpoint_gates_and_saved_results(self):
        runtime = AsyncLoopRuntime()
        self.addCleanup(runtime.close)
        for stage in ("headers", "write", "flush"):
            with self.subTest(disconnect=stage):
                folder = Path(self.temp.name) / stage
                folder.mkdir()
                hub = _HubDouble([_agent(approval_after=True)])
                model = _ModelDouble([_plan(_step("work"))], [
                    OutcomeAssessment(decision="complete", reason="Approved work is complete.")])
                graph = _Harness(hub, model, str(folder))
                run_id = "disconnected-" + stage

                def disconnected_stream(events):
                    handler, attempts = self.disconnected_handler(stage, runtime)
                    handler._stream(events, "conversation")
                    self.assertEqual(attempts.count(stage), 1)
                    return self.store.get_run_snapshot(run_id)["result"]

                plan = disconnected_stream(graph.stream("Review work", run_id=run_id))
                self.assertEqual(plan["status"], "awaiting_plan_approval")
                self.assertFalse(hub.invocations)
                review = disconnected_stream(graph.stream_resume(run_id, {
                    "approved": True, "expected_interrupt_id": plan["interrupt_id"]}))
                self.assertEqual(review["status"], "awaiting_agent_approval")
                self.assertEqual(len(hub.invocations), 1)
                # A fresh graph resumes the current gate, without repeating the worker.
                restored = _Harness(hub, model, str(folder))
                final = disconnected_stream(restored.stream_resume(run_id, {
                    "approved": True, "expected_interrupt_id": review["interrupt_id"]}))
                self.assertEqual(final["status"], "completed")
                self.assertEqual(len(hub.invocations), 1)
                self.assertEqual(self.store.get_run_snapshot(run_id)["run"]["status"], "completed")

    def test_disconnected_browser_still_records_execution_failure_and_closes_iterator(self):
        runtime = AsyncLoopRuntime()
        self.addCleanup(runtime.close)
        closed = []

        async def events():
            try:
                yield {"kind": "trace_event", "event": "workflow_started", "run_id": "run"}
                raise RuntimeError("controlled failure after disconnect")
            finally:
                closed.append(True)

        handler, attempts = self.disconnected_handler("write", runtime)
        with self.assertLogs(level="ERROR"):
            handler._stream(events(), "conversation")
        self.assertEqual(closed, [True])
        self.assertEqual(attempts.count("write"), 1)
        snapshot = self.store.get_run_snapshot("run")
        self.assertEqual(snapshot["run"]["status"], "failed")
        self.assertIsNone(snapshot["result"])
        self.assertFalse(snapshot["retryable"])
        self.assertEqual(self.store.get_run_events("run")[-1]["event"], "request_failed")

    def test_api_paging_validates_cursors_and_does_not_cross_run_boundaries(self):
        self.saved()
        self.assertEqual(self.request('/api/traces/events?summary=1&run_id=run&after=bad')[0], 400)
        self.assertEqual(self.request('/api/traces/events?summary=1&run_id=run&limit=bad')[0], 400)
        self.assertEqual(self.request('/api/traces/event?run_id=run&event_id=bad')[0], 400)
        self.assertEqual(self.request('/api/traces/event?run_id=other&event_id=1')[0], 404)
        self.assertEqual(self.request('/api/traces/run?run_id=missing')[0], 404)
        self.assertEqual(self.request('/api/traces/run')[0], 400)
        self.assertEqual(self.request('/api/traces/run?run_id=run')[1]['result']['interrupt_id'], 'review-1')
        self.assertEqual(len(self.request('/api/traces/events?summary=1&run_id=run')[1]['events']), 1)
        # Existing full export remains available for diagnostic clients.
        self.assertIn('data', self.request('/api/traces/events?run_id=run')[1]['events'][0])

    def test_conversation_export_keeps_all_runs_and_full_payloads_without_paging_or_mutation(self):
        expected = [self.saved(status='cancelled')]
        for index in range(135):
            expected.append(self.event('agent_model_completed', prompt='full prompt ' * 1000,
                                       response={'index': index, 'text': '<script>untrusted</script>温度'},
                                       usage={'input_tokens': index, 'output_tokens': 10}))
        second = self.store.record_event({'kind': 'workflow_result', 'data': {
            'run_id': 'second', 'status': 'completed', 'outputs': {'document': {'body': 'entire document'}},
        }}, 'conversation')
        self.store.record_event({'kind': 'trace_event', 'event': 'agent_completed', 'run_id': 'unrelated',
                                 'response': 'must not leak'}, 'another-conversation')
        before = self.store.list_runs('conversation')
        status, trace = self.request('/api/traces/export?conversation_id=conversation')
        self.assertEqual(status, 200)
        self.assertEqual(trace['schema_version'], 1)
        self.assertEqual(trace['export_scope'], 'conversation')
        self.assertEqual(trace['conversation_id'], 'conversation')
        self.assertEqual(trace['run_count'], 2)
        self.assertEqual(trace['event_count'], 137)
        self.assertEqual([run['run_id'] for run in trace['runs']], ['run', 'second'])
        self.assertEqual(trace['runs'][0]['event_count'], 136)
        self.assertEqual([event['payload'] for event in trace['runs'][0]['events']], expected)
        self.assertEqual(trace['runs'][1]['events'][0]['payload'], second)
        ids = [event['event_id'] for run in trace['runs'] for event in run['events']]
        self.assertEqual(ids, sorted(set(ids)))
        self.assertEqual(trace['runs'][0]['status'], 'cancelled')
        self.assertEqual(trace['runs'][1]['status'], 'completed')
        self.assertEqual(self.store.list_runs('conversation'), before)
        self.assertNotIn('must not leak', json.dumps(trace))
        self.assertEqual(json.loads(json.dumps(trace)), trace)

    def test_conversation_export_requires_an_existing_exact_conversation_id(self):
        self.saved()
        for url in ['/api/traces/export', '/api/traces/export?conversation_id=%20%20']:
            self.assertEqual(self.request(url)[0], 400)
        for value in ['missing', 'run', 'conversation%27%20OR%201%3D1--']:
            self.assertEqual(self.request('/api/traces/export?conversation_id=' + value)[0], 404)
        self.assertIsNone(self.store.get_conversation_trace('missing'))

    def test_static_assets_are_allowlisted_and_revalidated(self):
        template = (Path(__file__).resolve().parents[1] / 'web/shell.html').read_text()
        scripts = re.findall(r'<script defer src="/([a-z-]+\.js)"></script>', template)
        for url, content_type in [('/', 'text/html'), ('/app.css', 'text/css'), *[('/' + name, 'text/javascript') for name in scripts]]:
            handler = object.__new__(handler_for(SimpleNamespace(), SimpleNamespace()))
            handler.path = url
            status, headers = [], {}
            handler.send_response = status.append
            handler.send_header = lambda key, value: headers.update({key: value})
            handler.end_headers = lambda: None
            handler.wfile = io.BytesIO()
            handler.do_GET()
            self.assertEqual(status, [200])
            self.assertIn(content_type, headers['Content-Type'])
            self.assertEqual(headers['Cache-Control'], 'no-cache')
            self.assertGreater(len(handler.wfile.getvalue()), 0)
        self.assertEqual(self.request('/../.env')[0], 404)

    def test_served_bundle_matches_maintained_source_assets(self):
        root = Path(__file__).resolve().parents[1]
        builder = runpy.run_path(str(root / 'scripts/build_web.py'))
        self.assertEqual((root / 'web/index.html').read_text(), builder['build']())
