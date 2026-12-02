"""Recorded boundary drift, supplier roles and bounded public-research costs."""
import json
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from procurement_poc.agents.requirements import RFPPolicyArchitect

from procurement_poc.model_runtime import ResearchOutputError
from procurement_poc.procurement_research import ProcurementRFPAuthor, ProcurementSupplierResearcher, ResearchCapability
from procurement_poc.research_contracts import ResearchedRFP
from procurement_poc.rfp_constraints import validate_rfp_constraints
from procurement_poc.web_search import WebSearch
from support.research import ModelDouble, SearchDouble, SOURCE, brief_for, cases

FIXTURE = json.loads((Path(__file__).parent / 'fixtures/trace_6cc3bb02.json').read_text())


class RFPQualityTests(unittest.IsolatedAsyncioTestCase):
    async def test_laptop_rfp_does_not_restate_superseded_request_specifications(self):
        request = "Source 500 developer laptops with 512 GB RAM for Hyderabad."
        confirmed = {"category": "IT Hardware", "quantity": 500, "minimum_ram_gb": 32,
                     "locations": ["Hyderabad"], "evaluation_rubric": {"total_cost": 50}}
        tools = SimpleNamespace(search_policy=lambda _: ["Synthetic policy"],
                                lookup_active_msa=lambda _: {"status": "demo_match"})
        result = await RFPPolicyArchitect(tools).run({"request": request,
            "confirmed_requirements": confirmed,
            "selected_suppliers": [{"vendor_id": "VND-301", "name": "Quasar Computing"}]})
        self.assertNotIn("512", json.dumps(result["document"]))
        self.assertNotIn("512", result["requirements"])
        self.assertEqual(result["document"]["confirmed_requirements"]["minimum_ram_gb"], 32)
        self.assertEqual(result["original_request"], request)
        self.assertEqual(result["status"], "awaiting_buyer_approval")
        self.assertTrue(result["requires_buyer_approval"])

    async def test_recorded_rfp_boundary_is_repaired_once_without_repeating_search(self):
        brief = {'category':'Clinical logistics', 'specifications':deepcopy(FIXTURE['specifications']),
                 'compliance_requirements':brief_for(cases()[0])['obligations'], 'research_sources':[SOURCE]}
        original = deepcopy(brief)
        class RepairModel(ModelDouble):
            async def call(self, schema, instruction, payload, spans):
                result = await super().call(schema, instruction, payload, spans)
                if schema is ResearchedRFP:
                    sections = deepcopy(FIXTURE['sections'])
                    if payload.get('validation_feedback'):
                        self.feedback = payload['validation_feedback']
                        for section in sections:
                            section['text'] = section['text'].replace('within 24 hours', 'less than 24 hours')
                    result = result.model_copy(update={'sections':[type(result.sections[0]).model_validate(s) for s in sections]})
                return result
        model = RepairModel(brief_for(cases()[0])); search = SearchDouble()
        rfp = (await ProcurementRFPAuthor(model, search).run({'request':cases()[0][0], 'brief':brief,
               'recipients':[{'vendor_id':'one','name':'Example supplier'}]}))['__agent_result__']
        self.assertEqual(rfp['status'], 'awaiting_buyer_approval')
        self.assertEqual(len(search.queries), 1)
        self.assertEqual(sum(schema is ResearchedRFP for schema, _ in model.calls), 2)
        self.assertIn('within 24 hours', model.feedback)
        self.assertNotIn('within 24 hours', json.dumps(rfp['document']['sections']))
        self.assertEqual(rfp['document']['confirmed_requirements'], original)
        self.assertEqual(brief, original)

    async def test_persistent_boundary_conflict_stops_as_technical_draft_failure(self):
        model = ModelDouble(brief_for(cases()[0]), draft={'title':'RFP', 'sections':FIXTURE['sections'],
            'obligations':[], 'unresolved_issues':[], 'compliance_research_complete':True, 'compliance_assessment':'Review required'})
        search = SearchDouble()
        with self.assertRaises(ResearchOutputError):
            await ProcurementRFPAuthor(model, search).run({'request':'Source logistics',
                'brief':{'specifications':FIXTURE['specifications']}, 'recipients':[{'vendor_id':'one','name':'Example'}]})
        self.assertEqual(len(search.queries),1)
        self.assertEqual(sum(schema is ResearchedRFP for schema, _ in model.calls),2)

    def test_numeric_comparisons_keep_strictness_across_domains_and_equivalent_units(self):
        def draft(text):
            return ResearchedRFP(title='RFP', sections=[{'title':'Service','text':text}], obligations=[],
                unresolved_issues=[], compliance_research_complete=True, compliance_assessment='Synthetic evidence')
        for expected, changed in [('< 24-hour replacement','within 24 hours'), ('under 10 days','at most 10 days'),
                                  ('> 99 percent uptime','at least 99%'), ('< 60 minutes','within 1 hour'),
                                  ('at least 32 GB','more than 32 GB')]:
            with self.subTest(expected=expected):
                brief = {'specifications':{'service':expected}}
                with self.assertRaisesRegex(ValueError,'confirmed boundary'):
                    validate_rfp_constraints(draft(changed), brief)
                self.assertIsNotNone(validate_rfp_constraints(draft(expected), brief))
        self.assertIsNotNone(validate_rfp_constraints(draft('within 24 hours'), {'specifications':{'service':'at most 24 hours'}}))
        self.assertIsNotNone(validate_rfp_constraints(draft('at least 32 GB'), {'specifications':{'memory':'not less than 32 GB'}}))
        with self.assertRaisesRegex(ValueError,'confirmed boundary'):
            validate_rfp_constraints(draft('not less than 24 hours'), {'specifications':{'replacement':'< 24 hours'}})

    async def test_supplier_specialists_and_unsupported_scope_are_not_preselected(self):
        from langchain_core.utils.function_calling import convert_to_openai_function
        from procurement_poc.research_contracts import SupplierResearch
        item = convert_to_openai_function(SupplierResearch, strict=True)['parameters']['properties']['candidates']['items']
        for field in ('service_role', 'service_role_reason', 'service_role_evidence'):
            self.assertIn(field, item['required'])
            self.assertNotIn('default', item['properties'][field])
        candidates = []
        for name, role, quote in [('Full service','primary_provider','Provides the complete requested service.'),
                                  ('Telemetry only','specialist_component','Provides the complete requested service.'),
                                  ('Missing evidence','primary_provider','An invented capability claim')]:
            candidates.append({'name':name,'website_source_id':'web_test','email':None,'email_source_id':None,
                'relevance':'Potential service participant','unverified_requirements':['GDP and replacement commitments'],
                'service_role':role,'service_role_reason':'Scope assessment','service_role_evidence':quote})
        model = ModelDouble(brief_for(cases()[0]), suppliers={'candidates':candidates,'limitations':[]})
        result = (await ProcurementSupplierResearcher(model, SearchDouble()).run({'request':'Source logistics','brief':{}}))['__agent_result__']
        self.assertEqual([c['service_role'] for c in result['candidates']],['primary_provider','specialist_component','unconfirmed'])
        self.assertEqual([r['name'] for r in result['proposed_recipients']],['Full service'])
        self.assertTrue(all(c['qualification_status']=='not_verified' for c in result['candidates']))
        self.assertEqual(len(result['candidates']),3) # all leads remain available to the buyer
        self.assertEqual(result['candidates'][-1]['service_role_evidence'],'')

    async def test_recorded_twelve_openai_queries_use_three_bounded_research_calls(self):
        calls = []
        def transport(url, key, body):
            calls.append(body)
            return {'status':'completed','output':[{'type':'web_search_call','action':{'sources':[{'url':'https://public.example.org/source'}]}}]}
        search = WebSearch('openai', transport, lambda _: {'excerpt':'Source text'})
        with patch.dict('os.environ',{'OPENAI_API_KEY':'test-only','PROCUREMENT_WEB_SEARCH_KEY_ENV':'OPENAI_API_KEY'}):
            for queries in FIXTURE['queries'].values():
                results = await search.search_many(queries)
                self.assertEqual(sum(len(item['research_topics']) for item in results),len(queries))
                self.assertTrue(all(len(item['query'])<=600 for item in results))
        self.assertEqual(len(calls),3)
        self.assertTrue(all(call['tool_choice']=='required' for call in calls))
        self.assertEqual(sum(len(q) for q in FIXTURE['queries'].values()),12)

    async def test_long_queries_split_duplicates_coalesce_and_tavily_stays_independent(self):
        for provider, expected in [('openai',2),('tavily',2)]:
            search = WebSearch(provider)
            calls = []
            async def record(query, **kwargs): calls.append(query); return {'query':query, 'sources':[]}
            search.search = record
            long = 'public topic ' + 'x'*570
            result = await search.search_many([long,long.upper(),'another public topic'])
            self.assertEqual(len(calls),expected)
            self.assertTrue(all(len(query)<=600 for query in calls))
            self.assertEqual(sum(len(r['research_topics']) for r in result),2)
            with self.assertRaises(ValueError): await search.search_many(['x'*601])
            self.assertEqual(len(calls),expected)

    def test_prompt_sources_are_deduplicated_without_losing_references_or_retained_text(self):
        source = {**SOURCE,'excerpt':'Evidence '*600,'excerpt_truncated':True}
        evidence = ResearchCapability.model_evidence([
            {'query':'first','sources':[source]}, {'query':'second','sources':[{**source,'excerpt':''}]}])
        self.assertEqual(evidence[0]['source_ids'],evidence[1]['source_ids'])
        self.assertEqual(evidence[1]['sources'],[])
        self.assertTrue(evidence[0]['sources'][0]['excerpt'])
        self.assertTrue(evidence[0]['sources'][0]['excerpt_truncated'])
        brief = {'specifications':{'custom':'Exact buyer value'}, 'research_sources':[source,{**source,'source_id':'unused'}],
                 'compliance_requirements':[{'source_ids':['web_test']}]}
        projected = ResearchCapability.model_brief(brief)
        self.assertEqual(len(projected['research_sources']),1)
        self.assertEqual(projected['specifications'],brief['specifications'])
        self.assertEqual(len(brief['research_sources']),2)

    async def test_consolidation_preserves_source_read_budget_and_model_usage_accounting(self):
        from procurement_poc.model_runtime import invoke_with_model_config
        fetched = []
        def reader(url): fetched.append(url); return {'excerpt':'Retrieved evidence', 'retrieval_status':'retrieved_excerpt'}
        def transport(*_):
            return {'status':'completed','usage':{'input_tokens':10,'output_tokens':5,'total_tokens':15},
                    'output':[{'type':'web_search_call','action':{'sources':[{'url':f'https://public.example.org/{i}'} for i in range(16)]}}]}
        search = WebSearch('openai', transport, reader)
        class Hub:
            async def invoke(self,*_): return await search.search_many(['topic a','topic b','topic c','topic d'])
        with patch.dict('os.environ',{'OPENAI_API_KEY':'test-only','PROCUREMENT_WEB_SEARCH_KEY_ENV':'OPENAI_API_KEY'}):
            output = await invoke_with_model_config(Hub(),'search',{},'','',{})
        self.assertEqual(len(fetched),12)
        self.assertEqual(len(output['__agent_observability__']['model_calls']),1)
        self.assertEqual(output['__agent_observability__']['model_calls'][0]['usage']['total_tokens'],15)
        evidence = ResearchCapability.model_evidence(output['__agent_result__'])
        self.assertEqual(len(evidence[0]['sources']),16)
