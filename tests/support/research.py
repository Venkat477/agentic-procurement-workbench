"""Controlled public evidence, category examples and research-model doubles."""
from __future__ import annotations

from copy import deepcopy
import json
from procurement_poc.dynamic_graph import PlannedInput
from procurement_poc.research_contracts import ProcurementBrief, ResearchPlan, SupplierResearch, ResearchedRFP
from support.workflow import _plan, _step


SOURCE = {'source_id':'web_test', 'url':'https://regulator.example.org/current-guidance', 'title':'Official test guidance',
          'excerpt':'Public supplier contact: quotes@supplier.example.org. Provides the complete requested service.', 'retrieved_at':'2026-11-29T00:00:00Z'}
RESEARCH = [{'query':'public requirements', 'sources':[SOURCE]}]

class SearchDouble:
    def __init__(self): self.queries=[]
    async def search(self, query):
        self.queries.append(query)
        return {**deepcopy(RESEARCH[0]), 'query':query}

class ModelDouble:
    def __init__(self, brief, *, draft=None, suppliers=None, missing_identity=True):
        self.brief=brief; self.draft=draft; self.suppliers=suppliers; self.calls=[]; self.missing_identity=missing_identity
    async def call(self, schema, instruction, payload, spans):
        self.calls.append((schema,payload))
        if schema is ResearchPlan:
            value={'category':self.brief['category'], 'jurisdiction':'User-selected jurisdiction',
                   'queries':[{'query':'official public requirements current', 'purpose':'compliance'}],
                   'missing_organization_identity':self.missing_identity}
        elif issubclass(schema, ProcurementBrief): value=self.brief
        elif schema is SupplierResearch:
            value=self.suppliers or {'candidates':[{'name':'Test supplier','website_source_id':'web_test','email':'quotes@supplier.example.org',
                'email_source_id':'web_test','relevance':'Potential relevant service provider', 'unverified_requirements':['Certifications and service commitments'],
                'service_role':'primary_provider', 'service_role_reason':'Test full-scope service evidence',
                'service_role_evidence':'Provides the complete requested service.'}], 'limitations':['Public claims need verification.']}
        elif schema is ResearchedRFP:
            value=self.draft or {'title':'Category-specific RFP', 'sections':[{'title':'Scope','text':'Respond against every confirmed requirement.'}],
                'obligations':self.brief['obligations'], 'unresolved_issues':[], 'compliance_research_complete':True,
                'compliance_assessment':'Test evidence establishes applicable requirements; suppliers remain unverified.'}
        else: raise AssertionError(schema)
        return schema.model_validate(deepcopy(value))

def field(key, question, value=None, evidence='', *, kind='string', options=None, scope='general'):
    return {'field_id':key,'question':question,'explanation':'Needed to price and evaluate this scope.', 'value_type':kind,
        'value_json':json.dumps(value),'origin':'request' if value is not None else 'missing', 'scope':scope,
        'provided_evidence':evidence,'source_ids':[],'required':True,'options':options or []}

def cases():
    return [
      ('Source temperature-controlled clinical trial sample logistics across hospital sites in India with real-time IoT temperature telemetry, GDP certification, and < 24-hour excursion replacement.',
       'Clinical logistics', [field('temperature','Required temperature ranges (degrees C)?'),field('sites','Which hospital sites?',kind='string_list',scope='organization_asset'),
        field('telemetry','Telemetry requirement','real-time IoT temperature telemetry','real-time IoT temperature telemetry'),
        field('certification','Certification required','GDP','GDP'),field('replacement','Excursion replacement limit','< 24-hour excursion replacement','< 24-hour excursion replacement'),
        field('country','Service country','India','India'),field('sample_types','Types of samples?',kind='string_list'),field('volume','Volume and pickup frequency?'),field('term','Contract duration (months)?',kind='integer')],
       {'temperature':'2 to 8 degrees C, buyer confirmed','sites':['Buyer hospital A'],'sample_types':['Plasma samples'],'volume':'500 samples/month; weekday pickups','term':12}),
      ('Request quotes for 2 million custom-printed eco-friendly e-commerce shipping boxes across multiple sizes delivered to regional warehouses in India, with FSC certification and max 10-day replenishment lead time.',
       'Custom packaging', [field('quantity','Total boxes',2000000,'2 million',kind='integer'),field('sizes','Dimensions in mm and quantity by size?',kind='string_list'),
        field('warehouses','Which delivery warehouses?',kind='string_list',scope='organization_asset'),field('certification','Required certification','FSC','FSC'),
        field('replenishment','Maximum replenishment days',10,'max 10-day',kind='integer')],
       {'sizes':['300 x 200 x 150 mm: 2 million'],'warehouses':['Buyer warehouse A']}),
      ('Source integrated facility management, housekeeping, and 24x7 physical security services for our Hyderabad GCC campus, strictly compliant with Telangana Minimum Wages Act, PF/ESIC norms, and PSARA licensing.',
       'Facilities and security', [field('organization','Organization and campus identity?',scope='organization_identity'),field('area','Confirmed service area in square metres?',scope='organization_asset'),
        field('term','Contract duration in years?',kind='integer'),field('coverage','Security hours','24x7','24x7'),
        field('location','Campus city','Hyderabad','Hyderabad')], {'organization':'Test company, campus A','area':'10000 square metres','term':3}),
      ('Source commercial laundry services for our hotels in Nairobi, Kenya, with a 12-hour turnaround.', 'Commercial laundry',
       [field('sites','Which hotels?',kind='string_list',scope='organization_asset'),field('volume','Laundry kg per day?',kind='integer'),
        field('turnaround','Turnaround limit','12-hour','12-hour')], {'sites':['Buyer hotel A'],'volume':1500})
    ]

def brief_for(case):
    return {'category':case[1],'summary':'Review the scope and answer missing details.','fields':case[2],
        'obligations':[{'requirement':'Applicable current authorization and workforce evidence', 'jurisdiction':'Confirmed service jurisdiction',
            'applicability':'Applies to the sourced services in this synthetic test.', 'source_ids':['web_test'],'verification':'sourced_requirement'}], 'limitations':[]}

def ref(name,path): return PlannedInput(name=name,source='reference',reference=path,literal_value=None)

def generic_plan():
    return _plan(
        _step('requirements','procurement_requirements_researcher',inputs=[ref('request','request'),ref('context','context')]),
        _step('suppliers','procurement_supplier_researcher',depends_on=['requirements'],inputs=[ref('request','request'),ref('brief','context.procurement_brief')]),
        _step('rfp','procurement_rfp_author',depends_on=['requirements','suppliers'],inputs=[ref('request','request'),ref('brief','context.procurement_brief'),ref('recipients','context.procurement_recipients')]),
        _step('dispatch','procurement_rfp_distribution',depends_on=['rfp'],inputs=[ref('rfp','steps.rfp.result'),ref('suppliers','steps.rfp.result.selected_suppliers')]))
