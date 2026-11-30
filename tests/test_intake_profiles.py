"""Consistent clinical intake with illustrative examples and explicit buyer answers."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from procurement_poc.intake_profiles import select_intake_profile, intake_response_schema, compile_profiled_brief
from procurement_poc.procurement_research import ProcurementRequirementsResearcher
from procurement_poc.research_contracts import ProcurementBrief, ResearchPlan, compile_brief
from procurement_poc.workflow.validation import WorkflowValidation
from support.research import cases, brief_for, ModelDouble, SearchDouble, RESEARCH


class IntakeProfileTests(unittest.IsolatedAsyncioTestCase):
    def compile(self, raw=None, request=None, context=None):
        request=request or cases()[0][0]
        return compile_profiled_brief(request,context or {},ProcurementBrief.model_validate(raw or brief_for(cases()[0])),RESEARCH,
                                     profile=select_intake_profile(request))

    def test_model_labels_order_options_and_required_flags_cannot_change_fixed_form(self):
        original=self.compile(); changed=deepcopy(brief_for(cases()[0]))
        changed['fields'].reverse()
        for field in changed['fields']:
            field.update(question='Different model wording?',explanation='Extra question',required=False,
                         options=[{'value':'Invented suggestion','basis':'illustrative','source_ids':[]}])
        result=self.compile(changed)
        self.assertEqual(result['confirmation_schema'],original['confirmation_schema'])
        self.assertEqual(result['proposed_requirements'],original['proposed_requirements'])
        fields=result['confirmation_schema']['properties']['specifications']['properties']
        self.assertEqual(len(fields),10)
        self.assertEqual(list(fields),['country','sample_types','temperature','sites','volume','term','telemetry','certification','replacement','handling_notes'])
        self.assertEqual(set(result['missing_requirements']),{'sample_types','temperature','sites','volume','term'})
        self.assertEqual(len(result['clarification_questions']),5)

    async def test_recorded_fourteen_question_response_is_repaired_without_more_web_searches(self):
        fixture=json.loads((Path(__file__).parent/'fixtures/trace_307784e4.json').read_text())
        self.assertEqual(len(fixture['brief']['fields']),14)
        class LegacyThenFixed(ModelDouble):
            async def call(self,schema,instruction,payload,spans):
                if issubclass(schema,ProcurementBrief) and not any(issubclass(s,ProcurementBrief) for s,_ in self.calls):
                    self.calls.append((schema,payload))
                    return schema.model_validate(fixture['brief'])
                return await super().call(schema,instruction,payload,spans)
        model=LegacyThenFixed(brief_for(cases()[0])); search=SearchDouble()
        result=(await ProcurementRequirementsResearcher(model,search).run({'request':fixture['request'],'context':{}}))['__agent_result__']
        self.assertEqual(len(search.queries),1)
        self.assertEqual(len([s for s,_ in model.calls if s is ResearchPlan]),1)
        self.assertEqual(len([s for s,_ in model.calls if issubclass(s,ProcurementBrief)]),2)
        self.assertIn('validation_feedback',model.calls[-1][1])
        self.assertEqual(len(result['confirmation_schema']['properties']['specifications']['properties']),10)
        self.assertEqual(result['proposed_requirements']['specifications']['replacement'],'< 24-hour excursion replacement')

    def test_examples_and_public_pages_cannot_become_buyer_protocol_defaults(self):
        raw=brief_for(cases()[0]); temperature=next(f for f in raw['fields'] if f['field_id']=='temperature')
        temperature.update(value_json='"2–8 °C"',origin='web',provided_evidence='A public page gives this example.',source_ids=['web_test'])
        result=self.compile(raw)
        values=result['proposed_requirements']['specifications'];fields=result['confirmation_schema']['properties']['specifications']['properties']
        for key in ['temperature','sites','sample_types','volume','term']:
            self.assertNotIn(key,values)
        self.assertEqual(fields['term']['examples'],[12])
        self.assertTrue(all(option['basis']=='illustrative' for option in fields['temperature']['x-options']))
        self.assertEqual(result['compliance_requirements'],result['proposed_requirements']['compliance_requirements'])
        self.assertNotIn('compliance_regulations',fields)

    def test_actual_jurisdiction_inventory_and_confirmed_changes_override_examples(self):
        request=cases()[0][0].replace('India','Kenya');raw=brief_for(cases()[0])
        country=next(f for f in raw['fields'] if f['field_id']=='country')
        country.update(value_json='"Kenya"',provided_evidence='Kenya')
        replacement=next(f for f in raw['fields'] if f['field_id']=='replacement')
        replacement.update(value_json='"within 48 hours"',origin='context',provided_evidence='within 48 hours')
        context={'procurement_brief':{'specifications':{'replacement':'within 48 hours'}},'organization_assets':[{'name':'Buyer site Nairobi'}]}
        result=self.compile(raw,request,context)
        self.assertEqual(result['proposed_requirements']['specifications']['country'],'Kenya')
        self.assertEqual(result['proposed_requirements']['specifications']['replacement'],'within 48 hours')
        self.assertNotIn('sites',result['proposed_requirements']['specifications'])
        options=result['confirmation_schema']['properties']['specifications']['properties']['sites']['items']['x-options']
        self.assertEqual(options,[{'value':'Buyer site Nairobi','basis':'organization_inventory','source_ids':[]}])
        country.update(value_json='null',origin='missing',provided_evidence='')
        result=self.compile(raw,request.replace('Kenya','the agreed region'),context)
        self.assertIn('country',result['missing_requirements'])

    def test_fixed_schema_validates_custom_answers_and_rejects_duplicates_wrong_types_and_zero_term(self):
        result=self.compile(); value=deepcopy(result['proposed_requirements']);value['specifications'].update(cases()[0][3])
        value['specifications']['temperature']='Protocol-specific ranges, with separate validated handling per sample type'
        WorkflowValidation._validate_json_schema_value(value,result['confirmation_schema'],'clinical brief')
        without_sites=deepcopy(value);without_sites['specifications']['sites']=[]
        with self.assertRaises(ValueError): WorkflowValidation._validate_json_schema_value(without_sites,result['confirmation_schema'],'clinical brief')
        value['specifications']['term']=0
        with self.assertRaises(ValueError): WorkflowValidation._validate_json_schema_value(value,result['confirmation_schema'],'clinical brief')
        raw=brief_for(cases()[0]); raw['fields'].append(deepcopy(raw['fields'][0]))
        with self.assertRaisesRegex(ValueError,'duplicate'): self.compile(raw)
        raw=brief_for(cases()[0]); next(f for f in raw['fields'] if f['field_id']=='term')['value_type']='string'
        with self.assertRaisesRegex(ValueError,'term must use integer'): self.compile(raw)

    def test_profile_schema_constrains_model_ids_and_other_categories_keep_dynamic_intake(self):
        profile=select_intake_profile(cases()[0][0]);schema=intake_response_schema(profile).model_json_schema()
        self.assertEqual(schema['properties']['fields']['maxItems'],10)
        self.assertEqual(len(schema['$defs']['ProfileRequirementField']['properties']['field_id']['enum']),10)
        for case in cases()[1:]:
            self.assertIsNone(select_intake_profile(case[0])); self.assertIs(intake_response_schema(None),ProcurementBrief)
            brief=ProcurementBrief.model_validate(brief_for(case))
            self.assertEqual(compile_profiled_brief(case[0],{},brief,RESEARCH),compile_brief(case[0],{},brief,RESEARCH))
