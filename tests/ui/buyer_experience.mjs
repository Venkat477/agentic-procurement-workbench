// DOM interaction checks, not browser layout tests. Set HAPPY_DOM_PATH to an installed happy-dom package.
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
import {test} from 'node:test';
const modulePath = process.env.HAPPY_DOM_PATH;
const {Window} = await import(modulePath ? pathToFileURL(path.join(modulePath, 'lib/index.js')).href : 'happy-dom');
const root = path.resolve(import.meta.dirname, '../..');
const html = fs.readFileSync(path.join(root, 'web/shell.html'), 'utf8');
const scriptNames = [...html.matchAll(/<script defer src="\/([a-z-]+\.js)"><\/script>/g)].map(match => match[1]);
const scripts = scriptNames.map(f => fs.readFileSync(path.join(root, 'web', f), 'utf8')).join('\n');
const tick = () => new Promise(resolve => setImmediate(resolve));
const response = value => ({ok:true, json:async()=>value});
const plan = {run_id:'r1', status:'awaiting_plan_approval', approval_required:true, interrupt_id:'gate-1',
  approval:{type:'plan_approval'}, plan:[{step_id:'quotes', agent_id:'vendor_quote_file_extractor', for_each:{}, agent:{name:'Vendor Quote File Extractor'}, success_criteria:['Read available quote evidence']}], outputs:{}};
async function setup(t, fetcher, preferences = {}) {
  const w = new Window({url:'http://localhost:8000', settings:{enableJavaScriptEvaluation:true, disableJavaScriptFileLoading:true, disableCSSFileLoading:true}});
  w.document.write(html); const calls = [];
  for (const [key,value] of Object.entries(preferences)) w.localStorage.setItem(key,value);
  w.fetch = async (url, options) => { calls.push({url, options}); return url === '/api/health' ? response({status:'ok',ui_api_version:2}) : fetcher ? fetcher(url, options) : response({runs:[]}); };
  w.eval(scripts + '\nwindow.check = {BuyerUI, renderResult, addMessage, createTracePanel, resumeDynamicWorkflow, loadConversationRuns, loadRunTrace, restoreConversation, showSavedSnapshot, setView, loadAgents, loadModelSettings, setRequestBusy, sendStream, initializeWorkspace, getConversation:()=>conversationId};');
  await tick(); await tick();
  t.after(() => w.happyDOM.abort());
  return {w, d:w.document, api:w.check, calls};
}
test('Chat startup restores summaries without loading developer traces or configuration', async t => {
  const {calls,d} = await setup(t);
  assert.equal(calls.length,2); assert.equal(calls[0].url,'/api/health'); assert.match(calls[1].url,/^\/api\/traces\/runs/);
  assert.equal(d.querySelector('#send-button').disabled,false);
});
test('Plain-language requests submit without an advanced JSON field and keep keyboard submission guarded', async t => {
  const {w,d,calls}=await setup(t,(_url,options)=>options?Promise.reject(new Error('offline')):response({runs:[]}));
  assert.equal(d.querySelector('#context-input'),null);
  assert.equal(d.querySelector('.composer details'),null);
  const input=d.querySelector('#message-input'); input.value='Source 500 laptops, 32 GB RAM, within 30 days';
  input.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Enter',shiftKey:true,bubbles:true,cancelable:true}));
  assert.equal(calls.filter(call=>call.options).length,0);
  input.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));
  input.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));
  await tick();await tick();
  assert.equal(calls.filter(call=>call.options).length,1);
  const body=JSON.parse(calls.find(call=>call.options).options.body);
  assert.equal(body.message,'Source 500 laptops, 32 GB RAM, within 30 days');assert.deepEqual(body.context,{});
  assert.ok(body.conversation_id);
});
test('Welcome examples submit the exact request once, stop for plan review, and return on a new conversation', async t => {
  for (let index=0;index<3;index++) {
    const {d,api,calls}=await setup(t,(_url,options)=>options?Promise.resolve({ok:true,body:{getReader:()=>{let done=false;return {read:async()=>done?{done:true}:(done=true,{value:new TextEncoder().encode('event: result\ndata: '+JSON.stringify({data:plan})+'\n\n'),done:false})}}}}):response({runs:[]}));
    const samples=[...d.querySelectorAll('.sample-request')];assert.equal(samples.length,3);
    const expected=samples[index].querySelector('.sample-request-copy').textContent;
    api.setRequestBusy(true);samples[index].click();assert.equal(calls.filter(call=>call.options).length,0);
    api.setRequestBusy(false);samples[index].click();samples[index].click();
    await tick();await tick();
    const submissions=calls.filter(call=>call.options);assert.equal(submissions.length,1);
    assert.equal(JSON.parse(submissions[0].options.body).message,expected);
    assert.deepEqual(JSON.parse(submissions[0].options.body).context,{});
    assert.equal(d.querySelector('#welcome'),null);
    assert.ok(d.querySelector('.approval-callout'));
    assert.match(d.querySelector('.result-card').textContent,/Approve plan/);
    // Starting another conversation keeps the pending request in History; the confirmation is explicit.
    const oldId=api.getConversation();
    d.querySelector('#chat').scrollTop=500;
    d.defaultView.confirm=()=>true;d.querySelector('#new-conversation').click();
    assert.notEqual(api.getConversation(),oldId);assert.equal(d.querySelectorAll('.sample-request').length,3);
    assert.equal(d.querySelector('#chat').scrollTop,0);
  }
});
test('Sidebar collapse persists, preserves labeled navigation, and supports expansion and Escape', async t => {
  const {d,w}=await setup(t,undefined,{'procurement-sidebar-collapsed':'true'});
  const shell=d.querySelector('.shell'),toggle=d.querySelector('#sidebar-toggle');
  assert.ok(shell.classList.contains('sidebar-collapsed'));assert.equal(toggle.getAttribute('aria-expanded'),'false');
  assert.equal(toggle.getAttribute('aria-label'),'Expand navigation');
  assert.deepEqual([...d.querySelectorAll('.side-nav button')].map(b=>b.getAttribute('aria-label')),['Chat','Agent Hub','Settings','History']);
  toggle.click();assert.equal(shell.classList.contains('sidebar-collapsed'),false);assert.equal(toggle.getAttribute('aria-expanded'),'true');
  assert.equal(w.localStorage.getItem('procurement-sidebar-collapsed'),'false');
  d.querySelector('#workspace-sidebar').dispatchEvent(new w.KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
  assert.ok(shell.classList.contains('sidebar-collapsed'));assert.equal(d.activeElement,toggle);
  assert.equal(w.localStorage.getItem('procurement-sidebar-collapsed'),'true');
  toggle.click();d.querySelector('#sidebar-backdrop').click();assert.ok(shell.classList.contains('sidebar-collapsed'));
});
test('Research settings explain server key setup and refresh status without overwriting model edits or testing a service', async t => {
  let research={provider:'tavily',credential_configured:false},fail=false;
  const {d,api,calls}=await setup(t,url=>fail?Promise.reject(new Error('offline')):response(url==='/api/model-config'?{config:{provider:'openai'},public_research:research}:{providers:[],runs:[]}));
  await api.loadModelSettings();
  const status=d.querySelector('#research-status'),refresh=d.querySelector('#refresh-research');
  assert.match(status.textContent,/TAVILY_API_KEY is missing/);
  assert.match(d.querySelector('#research-heading').parentElement.textContent,/server environment or .env/);
  d.querySelector('#model-name').value='unsaved model edit';
  research={provider:'tavily',credential_configured:true};refresh.click();assert.equal(refresh.disabled,true);refresh.click();await tick();await tick();
  assert.match(status.textContent,/Credential detected/);assert.match(status.textContent,/has not been tested/);
  assert.equal(d.querySelector('#model-name').value,'unsaved model edit');
  assert.equal(calls.filter(c=>c.url==='/api/model-config').length,2);
  fail=true;refresh.click();await tick();assert.match(status.textContent,/Could not read/);assert.equal(refresh.disabled,false);
  fail=false;research={provider:'openai',credential_configured:true};refresh.click();await tick();assert.match(status.textContent,/provider: OpenAI/);
  research={provider:'invalid configuration',credential_configured:false};refresh.click();await tick();assert.match(status.textContent,/Check the server search-provider setting and .env/);
  assert.equal(calls.some(c=>c.options),false);
});
test('OpenAI key controls save without revealing or retaining the key and remove it to restore fallback', async t => {
  let saved=false;
  const credential=()=>({configured:true,source:saved?'saved':'dotenv',saved});
  const {d,w,api,calls}=await setup(t,(url,options)=>{
    if(url==='/api/credentials/openai') {saved=JSON.parse(options.body).api_key!==null;return response({openai_credential:credential()});}
    return response(url==='/api/model-config'?{config:{provider:'openai',model:'configured-model'},credential_settings_supported:true,openai_credential:credential(),public_research:{provider:'openai',credential_configured:true,credential_source:credential().source}}:{providers:[{id:'openai',label:'OpenAI',package:'langchain-openai'}],runs:[]});
  });
  await api.loadModelSettings();
  const input=d.querySelector('#openai-api-key'),save=d.querySelector('#save-openai-key'),remove=d.querySelector('#remove-openai-key');
  assert.equal(input.type,'password');assert.equal(input.value,'');assert.equal(save.disabled,true);assert.equal(remove.disabled,true);
  assert.match(d.querySelector('#openai-key-status').textContent,/.env file/);
  d.querySelector('#model-name').value='unsaved model';
  input.value='synthetic-secret';input.dispatchEvent(new w.Event('input'));save.click();save.click();
  assert.equal(input.value,'');assert.equal(save.disabled,true);
  await tick();await tick();
  const writes=calls.filter(c=>c.url==='/api/credentials/openai');assert.equal(writes.length,1);assert.equal(JSON.parse(writes[0].options.body).api_key,'synthetic-secret');
  assert.equal(remove.disabled,false);assert.equal(d.querySelector('#model-name').value,'unsaved model');
  assert.match(d.querySelector('#openai-key-status').textContent,/saved in Settings/);
  assert.match(d.querySelector('#model-status').textContent,/Credential configuration changed/);
  assert.doesNotMatch(d.body.textContent,/synthetic-secret/);
  assert.equal([...Array(w.localStorage.length)].some((_,i)=>String(w.localStorage.getItem(w.localStorage.key(i))).includes('synthetic-secret')),false);
  remove.click();await tick();await tick();
  assert.equal(JSON.parse(calls.filter(c=>c.url==='/api/credentials/openai')[1].options.body).api_key,null);
  assert.match(d.querySelector('#openai-key-status').textContent,/.env file/);assert.equal(remove.disabled,true);
});
test('Key entry is disabled on old backends and failed saves clear the secret and remain retryable', async t => {
  let supported=false;
  const {d,w,api,calls}=await setup(t,(url,options)=>options?Promise.reject(new Error('offline')):response(url==='/api/model-config'?{config:{provider:'openai'},credential_settings_supported:supported,openai_credential:{configured:false,source:'missing'}}:{providers:[],runs:[]}));
  await api.loadModelSettings();
  const input=d.querySelector('#openai-api-key'),save=d.querySelector('#save-openai-key');
  assert.equal(input.disabled,true);assert.match(d.querySelector('#openai-key-status').textContent,/Restart the server/);
  supported=true;d.querySelector('#refresh-research').click();await tick();await tick();
  assert.equal(input.disabled,false);input.value='synthetic-secret';input.dispatchEvent(new w.Event('input'));save.click();await tick();await tick();
  assert.equal(input.value,'');assert.equal(save.disabled,true);assert.equal(input.disabled,false);
  assert.match(d.querySelector('#openai-key-feedback').textContent,/Could not confirm/);
  assert.doesNotMatch(d.body.textContent,/synthetic-secret/);assert.equal(calls.filter(c=>c.options).length,1);
});
test('Missing OpenAI configuration preserves the request and offers Settings without a workflow retry', async t => {
  const {d,w,calls}=await setup(t,(url,options)=>options?{ok:false,status:409,json:async()=>({code:'model_configuration_required',error:'OpenAI configuration is required. Add your API key in Settings.'})}:response(url==='/api/model-config'?{config:{provider:'openai'},credential_settings_supported:true,openai_credential:{configured:false}}:{providers:[],runs:[]}));
  const input=d.querySelector('#message-input');input.value='Source laptops for Hyderabad';
  d.querySelector('#chat-form').dispatchEvent(new w.Event('submit',{cancelable:true}));await tick();await tick();
  assert.equal(input.value,'Source laptops for Hyderabad');
  assert.match(d.querySelector('.message.assistant .bubble').textContent,/OpenAI configuration is required/);
  const settings=d.querySelector('.recovery-actions button');assert.equal(settings.textContent,'Configure API key');
  assert.equal(d.querySelectorAll('.result-card').length,0);assert.equal(calls.filter(c=>c.options).length,1);
  settings.click();await tick();assert.equal(d.querySelector('#settings-view').hidden,false);
  assert.equal(input.value,'Source laptops for Hyderabad');
});
test('Saved technical failures request retry consistently while genuine clarifications still ask for an answer', async t => {
  const {api}=await setup(t);
  for (const origin of ['planner_validation','planner_failure','agent_failure']) {
    for (const steps of [[],plan.plan]) {
      const result={...plan,plan:steps,status:'awaiting_clarification',approval:{type:'clarification',origin,can_retry_planner:origin!=='agent_failure',can_retry_agent:origin==='agent_failure'}};
      const wrapper=api.showSavedSnapshot({run:{run_id:'r1',requirement:'Saved request'},result});
      assert.match(wrapper.querySelector('.bubble').textContent,/another attempt|try again/i);
      assert.doesNotMatch(wrapper.querySelector('.bubble').textContent,/I need|Your answer needed|before I.*workflow/i);
      assert.equal(wrapper.querySelector('.status').textContent,'Retry needed');
      assert.equal(wrapper.querySelector('.approval-callout textarea'),null);
      assert.ok([...wrapper.querySelectorAll('.approval-actions button')].some(button=>/try|again/i.test(button.textContent)));
    }
  }
  const wrapper=api.showSavedSnapshot({run:{run_id:'r1'},result:{...plan,status:'awaiting_clarification',approval:{type:'clarification',question:'Which locations need delivery?'}}});
  assert.match(wrapper.querySelector('.bubble').textContent,/need your answer/i);
  assert.equal(wrapper.querySelector('.status').textContent,'Your answer needed');
  assert.ok(wrapper.querySelector('.approval-callout textarea'));
});
test('Approval collapses plan immediately, retains one card, and changed plan reopens review', async t => {
  let resolveStream;
  const {w,d,api,calls} = await setup(t,(url,opts)=>opts ? new Promise(resolve=>{resolveStream=resolve}) : response({runs:[]}));
  const wrapper = api.addMessage('assistant','Ready').wrapper; api.renderResult(wrapper,plan);
  assert.equal(wrapper.querySelector('.workflow-disclosure').open,true);
  assert.equal(wrapper.querySelector('.approval-actions').parentNode,wrapper.querySelector('.approval-callout'));
  const pending = api.resumeDynamicWorkflow('r1',true);
  assert.equal(wrapper.querySelector('.workflow-disclosure').open,false);
  assert.equal(wrapper.querySelector('.approval-callout').hidden,true);
  assert.equal(d.querySelector('#send-button').disabled,true);
  // A second Enter/submission cannot create an overlapping request.
  d.querySelector('#message-input').value='Another request';
  d.querySelector('#chat-form').dispatchEvent(new w.Event('submit',{cancelable:true}));
  assert.equal(calls.filter(c=>c.options).length,1);
  const post = JSON.parse(calls.find(c=>c.options).options.body);
  assert.equal(post.decision.expected_interrupt_id,'gate-1');
  const next = {...plan, interrupt_id:'gate-2', approval:{type:'external_input',input_key:'confirmed_requirements',input_schema:{type:'object',properties:{quantity:{type:'integer',minimum:1}},required:['quantity']},proposed_value:{quantity:20}}, status:'awaiting_external_input',plan_approved:true};
  resolveStream({ok:true,body:{getReader:()=>{let done=false;return {read:async()=>done?{done:true}:(done=true,{value:new TextEncoder().encode('event: result\ndata: '+JSON.stringify({data:next})+'\n\n'),done:false})}}}});
  await pending;
  assert.equal(wrapper.querySelectorAll('.result-card').length,1);
  assert.equal(wrapper.querySelector('.workflow-disclosure').open,false);
  assert.equal(wrapper.querySelector('.result-card').children[1].className,'approval-callout requirements-confirmation');
  assert.equal(wrapper.querySelector('input[data-path]').value,'20');
  api.renderResult(wrapper,{...plan,approval:{type:'plan_approval',replan:true}});
  assert.equal(wrapper.querySelector('.workflow-disclosure').open,true);
});
test('Form validation uses buyer labels for numeric limits and fixed policy weights', async t => {
  const {api,calls}=await setup(t);
  const cases=[
    {key:'confirmed_requirements',field:'quantity',spec:{type:'integer',minimum:1},value:0,message:'Quantity must be at least 1.'},
    {key:'confirmed_requirements',field:'maximum_delivery_days',spec:{type:'integer',maximum:30},value:31,message:'Maximum delivery time (days) must be at most 30.'},
    {key:'confirmed_requirements',field:'evaluation_rubric',spec:{type:'object',properties:{total_cost:{type:'number'}},enum:[{total_cost:50}]},value:{total_cost:60},message:'Evaluation weights must match the policy values proposed above.'},
    {key:'procurement_brief',field:'term',spec:{type:'integer',title:'Contract duration (months)',minimum:1},value:0,message:'Contract duration (months) must be at least 1.'},
  ];
  for(const item of cases){
    const wrapper=api.addMessage('assistant','Review').wrapper;
    api.renderResult(wrapper,{...plan,status:'awaiting_external_input',approval:{type:'external_input',input_key:item.key,
      input_schema:{type:'object',properties:{[item.field]:item.spec},required:[item.field]},proposed_value:{[item.field]:item.value}}});
    wrapper.querySelector('.approval-actions button.send').click();
    assert.ok(wrapper.textContent.includes(item.message),wrapper.textContent);
    assert.ok(!wrapper.textContent.includes(item.key+'.'+item.field));
  }
  assert.equal(calls.filter(call=>call.options).length,0);
});
test('Live quote progress deduplicates workers, respects generations, and avoids premature qualification', async t => {
  const {api,w} = await setup(t);const wrapper=api.addMessage('assistant','Working').wrapper;
  const trace=api.createTracePanel(wrapper,null,'r1');
  const tasks=[0,1,2].map(i=>({step_id:'quotes',agent_id:'vendor_quote_file_extractor',fan_out_index:i}));
  trace.add({event:'parallel_batch_started',tasks});
  const complete={event:'agent_completed',step_id:'quotes',agent_id:'vendor_quote_file_extractor',fan_out_index:0,response:{vendor:'Example supplier',ram_gb:32}};
  trace.add(complete);trace.add(complete);
  assert.match(wrapper.querySelector('.step-state').textContent,/1 of 3/);
  assert.match(wrapper.querySelector('.step-output').textContent,/32 GB RAM/);
  assert.match(wrapper.querySelector('.step-output').textContent,/Qualification is still pending/);
  assert.equal(wrapper.querySelectorAll('.trace-item').length,0);
  trace.add({...complete,fan_out_index:1});trace.add({...complete,fan_out_index:2});
  assert.equal(wrapper.querySelector('.buyer-step').dataset.state,'done');
  trace.add({...complete,event:'agent_started',step_generation:1});
  assert.equal(wrapper.querySelector('.buyer-step').dataset.state,'running');
  trace.add(complete); assert.equal(wrapper.querySelector('.buyer-step').dataset.state,'running');
  const details=wrapper.querySelector('.trace-panel details'); details.open=true;details.dispatchEvent(new w.Event('toggle'));
  assert.ok(wrapper.querySelectorAll('.trace-item').length>0);
  assert.equal(wrapper.querySelectorAll('.trace-item pre').length,0);
  trace.finish('awaiting_agent_approval');
});
test('Confirmed requirements replace stale input guidance across resumes without hiding research gaps', async t => {
  const {api}=await setup(t);
  for (const agent_id of ['sop_requirements_analyst','procurement_requirements_researcher']) {
    const wrapper=api.addMessage('assistant','Working').wrapper;
    let trace=api.createTracePanel(wrapper,null,'r1');
    const complete={event:'agent_completed',step_id:'requirements',agent_id,response:{missing_requirements:['profile','cpu','os','gpu'],research_complete:false}};
    trace.add(complete);trace.finish('awaiting_external_input');
    assert.match(wrapper.querySelector('.step-output').textContent,/4 (details|missing details)/);
    trace=api.createTracePanel(wrapper,null,'r1');
    const received={event:'external_input_received',step_id:'requirements',agent_id,input_key:'confirmed_requirements'};
    trace.add(received);
    assert.match(wrapper.querySelector('.step-output').textContent,/Your details are confirmed and saved/);
    assert.doesNotMatch(wrapper.querySelector('.step-output').textContent,/4 (details|missing details)/);
    if(agent_id==='procurement_requirements_researcher') assert.match(wrapper.querySelector('.step-output').textContent,/Compliance research remains unresolved/);
    trace.add(complete); // A repeated completion cannot undo accepted input.
    assert.match(wrapper.querySelector('.step-output').textContent,/confirmed and saved/);
    trace.add({...received,step_id:'unknown'});
    assert.equal(wrapper.querySelectorAll('.buyer-step').length,1);
    trace.add({...complete,step_generation:1});
    trace.add({...received,step_generation:0});
    assert.match(wrapper.querySelector('.step-output').textContent,/4 (details|missing details)/);
    trace.add(received); // Current server input events omit generation.
    assert.match(wrapper.querySelector('.step-output').textContent,/confirmed and saved/);
    assert.equal(complete.response.missing_requirements.length,4);
    trace.finish('completed');
  }
});
test('History ignores out-of-order conversation and run responses', async t => {
  const pending = new Map();
  const {d,api} = await setup(t,(url)=>url.includes('conversation_id=')&&!url.includes('older')&&!url.includes('current')?response({runs:[]}):new Promise(resolve=>pending.set(url,resolve)));
  const a=api.loadConversationRuns('older'), b=api.loadConversationRuns('current');
  pending.get('/api/traces/runs?conversation_id=current')(response({runs:[{run_id:'new',requirement:'Current selection'}]}));
  await tick();
  pending.get('/api/traces/events?summary=1&run_id=new')(response({events:[],next_after:null}));
  pending.get('/api/traces/run?run_id=new')(response({run:{run_id:'new',status:'completed'}})); await b;
  pending.get('/api/traces/runs?conversation_id=older')(response({runs:[{run_id:'old',requirement:'Older selection'}]}));await a;
  assert.match(d.querySelector('#history-runs').textContent,/Current selection/);
  assert.doesNotMatch(d.querySelector('#history-runs').textContent,/Older selection/);
  assert.equal(d.querySelector('#trace-copy-conversation-id').value,'current');
  const first=api.loadRunTrace({run_id:'old',requirement:'Old'}),second=api.loadRunTrace({run_id:'newer',requirement:'Newer'});
  for(const id of ['newer','old']){
    pending.get('/api/traces/events?summary=1&run_id='+id)(response({events:[],next_after:null}));
    pending.get('/api/traces/run?run_id='+id)(response({run:{run_id:id,status:'completed'}}));
    await tick();
  }
  await Promise.all([first,second]);assert.match(d.querySelector('#history-detail h3').textContent,/Newer/);
});
test('History pages events and fetches payload only when expanded', async t => {
  const {d,api,calls,w}=await setup(t,url=>response(url.includes('/events?')?{events:[{event_id:1,event:'agent_completed'}],next_after:url.includes('after=')?null:1}:url.includes('/run?')?{run:{run_id:'r1',status:'completed'}}:url.includes('/event?')?{response:{safe:'value'}}:{runs:[]}));
  await api.loadRunTrace({run_id:'r1'});
  assert.equal(calls.filter(c=>c.url.includes('/event?')).length,0);
  const disclosure=d.querySelector('.history-event details'); disclosure.open=true;disclosure.dispatchEvent(new w.Event('toggle'));await tick();
  assert.equal(calls.filter(c=>c.url.includes('/event?')).length,1);
  assert.match(disclosure.textContent,/value/);
  const more=[...d.querySelectorAll('#history-detail button')].find(b=>b.textContent==='Load more events');more.click();await tick();
  assert.equal(d.querySelectorAll('.history-event').length,2);assert.equal(more.hidden,true);
});
test('Conversation copy exports all runs and full payloads only on demand, including a manually entered ID', async t => {
  const trace={schema_version:1,conversation_id:'older/id & special',run_count:2,event_count:136,runs:[
    {run_id:'first',events:Array.from({length:135},(_,i)=>({event_id:i,payload:{prompt:'full '.repeat(2000),response:{index:i,text:'温度'}}}))},
    {run_id:'second',events:[{event_id:135,payload:{data:{outputs:{document:'complete RFP'}}}}]},
  ]};
  let copied,complete;
  const {w,d,calls}=await setup(t,url=>url.startsWith('/api/traces/export?')?new Promise(resolve=>{complete=resolve}):response({runs:[]}));
  Object.defineProperty(w.navigator,'clipboard',{configurable:true,value:{writeText:async text=>{copied=text}}});
  const input=d.querySelector('#trace-copy-conversation-id'),button=d.querySelector('#history-copy-trace');
  assert.equal(button.disabled,true);assert.equal(calls.some(c=>c.url.includes('/export?')),false);
  input.value=trace.conversation_id;input.dispatchEvent(new w.Event('input'));button.click();button.click();
  assert.equal(button.disabled,true);
  assert.equal(calls.filter(c=>c.url.includes('/export?')).length,1);
  assert.ok(calls.some(c=>c.url.endsWith('conversation_id=older%2Fid%20%26%20special')));
  complete(response(trace));await tick();await tick();
  assert.deepEqual(JSON.parse(copied),trace);assert.equal(button.disabled,false);
  assert.match(d.querySelector('#trace-copy-status').textContent,/Copied 2 runs and 136 events/);
  assert.equal(d.querySelector('#trace-copy-fallback').hidden,true);
});
test('Changing the trace target ignores an old export and never copies the previous conversation', async t => {
  let complete;const copied=[];
  const {w,d,api}=await setup(t,url=>url.includes('/export?')?new Promise(resolve=>{complete=resolve}):response({runs:[]}));
  Object.defineProperty(w.navigator,'clipboard',{configurable:true,value:{writeText:async text=>copied.push(text)}});
  const input=d.querySelector('#trace-copy-conversation-id');input.value='old';input.dispatchEvent(new w.Event('input'));
  d.querySelector('#history-copy-trace').click();
  await api.loadConversationRuns('new');
  complete(response({conversation_id:'old',run_count:1,event_count:0,runs:[]}));await tick();await tick();
  assert.deepEqual(copied,[]);assert.equal(input.value,'new');
  assert.equal(d.querySelector('#trace-copy-status').textContent,'');
  assert.equal(d.querySelector('#history-copy-trace').disabled,false);
});
test('Clipboard refusal offers the complete selectable JSON and a failed export clears old content', async t => {
  const trace={conversation_id:'available',run_count:1,event_count:1,runs:[{events:[{payload:{response:'</textarea><script>danger()</script>'}}]}]};
  const {w,d}=await setup(t,url=>url.includes('/export?')?url.endsWith('available')?response(trace):{ok:false,json:async()=>({error:url.endsWith('old-server')?'Not found':'No saved trace found for this conversation ID.'})}:response({runs:[]}));
  Object.defineProperty(w.navigator,'clipboard',{configurable:true,value:{writeText:async()=>{throw new Error('Permission denied')}}});
  const input=d.querySelector('#trace-copy-conversation-id'),button=d.querySelector('#history-copy-trace');
  input.value='available';input.dispatchEvent(new w.Event('input'));button.click();await tick();await tick();
  const text=d.querySelector('#trace-copy-text');
  assert.deepEqual(JSON.parse(text.value),trace);assert.equal(text.readOnly,true);
  assert.equal(text.selectionStart,0);assert.equal(text.selectionEnd,text.value.length);
  assert.equal(d.querySelector('#trace-copy-fallback').hidden,false);
  assert.match(d.querySelector('#trace-copy-status').textContent,/Ctrl\+C or Command\+C/);
  assert.equal(d.querySelector('#trace-copy-fallback script'),null);
  input.value='missing';input.dispatchEvent(new w.Event('input'));button.click();await tick();await tick();
  assert.equal(text.value,'');assert.equal(d.querySelector('#trace-copy-fallback').hidden,true);
  assert.match(d.querySelector('#trace-copy-status').textContent,/Could not copy.*No saved trace/);
  assert.equal(button.disabled,false);
  input.value='old-server';input.dispatchEvent(new w.Event('input'));button.click();await tick();await tick();
  assert.match(d.querySelector('#trace-copy-status').textContent,/server needs to restart/);
  assert.equal(text.value,'');assert.equal(button.disabled,false);
});
test('Reload restores pending action with its interrupt token and no automatic resume', async t => {
  const {d,calls}=await setup(t,url=>response(url.includes('/runs?')?{runs:[{run_id:'r1',status:plan.status}]}:{run:{run_id:'r1',conversation_id:'conversation',status:plan.status},result:plan}));
  assert.equal(d.querySelector('.result-card').dataset.interruptId,'gate-1');
  assert.equal(calls.filter(c=>c.options).length,0);
  assert.equal(d.querySelectorAll('.result-card').length,1);
});
test('Ambiguous resume failure offers saved-state recovery and does not reenable stale approval', async t => {
  const {api}=await setup(t,(_url,opts)=>opts?Promise.reject(new Error('raw schema contract failure')):response({runs:[]}));
  const wrapper=api.addMessage('assistant','Ready').wrapper;api.renderResult(wrapper,plan);
  await api.resumeDynamicWorkflow('r1',true);
  assert.match(wrapper.querySelector('.recovery-actions').textContent,/Check saved progress/);
  assert.equal(wrapper.querySelector('.approval-callout').hidden,true);
  assert.doesNotMatch(wrapper.querySelector('.bubble').textContent,/schema/);
});
test('An unavailable agent catalog does not prevent model settings or Chat loading', async t => {
  const {api,d}=await setup(t,url=>url==='/api/agents'?Promise.reject(new Error('offline')):response(url==='/api/providers'?{providers:[]}:url==='/api/model-config'?{config:{provider:'openai'}}:{runs:[]}));
  await api.loadAgents();await api.loadModelSettings();
  assert.match(d.querySelector('#agent-list').textContent,/Try again/);assert.equal(d.querySelector('#save-model').disabled,false);
});
test('Progress does not move the scroll position while the buyer reads earlier messages', async t => {
  const {api,d}=await setup(t);const chat=d.querySelector('#chat');
  Object.defineProperties(chat,{scrollHeight:{value:1500,configurable:true},clientHeight:{value:400,configurable:true}});chat.scrollTop=150;
  const wrapper=api.addMessage('assistant','Working').wrapper;const trace=api.createTracePanel(wrapper);
  trace.add({event:'agent_started',step_id:'quotes',agent_id:'vendor_quote_file_extractor'});
  assert.equal(chat.scrollTop,150);trace.finish('completed');
});
test('Supplier response forms retain typed nested values without requiring JSON', async t => {
  const {api,w} = await setup(t);
  const wrapper = api.addMessage('assistant','Please review').wrapper;
  api.renderResult(wrapper,{...plan,status:'awaiting_external_input',approval:{type:'external_input',input_key:'supplier_responses',
    input_schema:{type:'array',minItems:1,items:{type:'object',required:['vendor','quantity','confirmed'],properties:{vendor:{type:'string'},quantity:{type:'integer',minimum:1},confirmed:{type:'boolean'},notes:{type:'string'}}}},
    proposed_value:[{vendor:'Example',quantity:32,confirmed:false}]}});
  const editor=wrapper.querySelector('.structured-input');
  assert.ok(editor);assert.equal(wrapper.querySelector('textarea'),null);
  assert.equal(editor.readValue()[0].quantity,32);assert.equal(editor.readValue()[0].confirmed,false);
  assert.equal('notes' in editor.readValue()[0],false);
  const select=editor.querySelector('select');select.value='';assert.throws(()=>editor.readValue(),/Enter confirmed/);
});
test('Empty and removable list fields retain required rows and validate before submitting', async t => {
  const {api,w,d,calls}=await setup(t,(_url,options)=>options?Promise.reject(new Error('offline')):response({runs:[]}));
  const schema={type:'object',required:['specifications'],properties:{specifications:{type:'object',required:['sites','volume'],
    'x-field-groups':[{id:'locations',title:'Locations',fields:['sites'],collapse_when_complete:true}],properties:{
      sites:{type:'array',title:'Pickup sites and destination labs',minItems:1,maxItems:2,items:{type:'string',minLength:1}},
      volume:{type:'string',title:'Expected volume'},notes:{type:'array',title:'Optional notes',minItems:0,maxItems:2,items:{type:'string'}}}}}};
  const wrapper=api.addMessage('assistant','Review saved requirements').wrapper;
  api.renderResult(wrapper,{...plan,status:'awaiting_external_input',approval:{type:'external_input',input_key:'procurement_brief',
    input_schema:schema,proposed_value:{specifications:{sites:[],volume:'500 samples/month',notes:[]}}}});
  const editor=wrapper.querySelector('.structured-input');
  const group=title=>[...editor.querySelectorAll('fieldset')].find(node=>node.querySelector('legend')?.textContent===title);
  const sites=group('Pickup sites and destination labs');const notes=group('Optional notes');
  const button=(node,label)=>[...node.querySelectorAll('button')].find(b=>b.textContent===label);
  assert.equal(sites.querySelectorAll('input').length,1,'Restoring [] must show a blank required row');
  assert.equal(sites.querySelector('input').value,'');assert.equal(notes.querySelectorAll('input').length,0);
  const remove=button(sites,'Remove item');assert.equal(remove.disabled,true);remove.click();
  assert.equal(sites.querySelectorAll('input').length,1);
  const section=sites.closest('details');section.open=false;
  const submit=button(wrapper,'Submit and continue');submit.click();await tick();
  assert.equal(calls.filter(call=>call.options?.method==='POST').length,0);
  assert.equal(section.open,true);assert.equal(d.activeElement,sites.querySelector('input'));
  assert.equal(sites.querySelector('input').getAttribute('aria-invalid'),'true');
  assert.match(sites.querySelector('.field-error').textContent,/enter.*pickup sites/i);
  assert.doesNotMatch(wrapper.querySelector('.requirement-error').textContent,/procurement_brief|specifications|item\(s\)/);
  const first=sites.querySelector('input');first.value='Actual hospital A → Actual lab B';first.dispatchEvent(new w.Event('input',{bubbles:true}));
  assert.equal(first.hasAttribute('aria-invalid'),false);assert.equal(sites.querySelector('.field-error').hidden,true);
  assert.equal(wrapper.querySelector('.requirement-error').hidden,true);
  const add=button(sites,'Add item');add.click();assert.equal(add.disabled,true);
  assert.ok([...sites.querySelectorAll('button')].filter(b=>b.textContent==='Remove item').every(b=>!b.disabled));
  submit.click();await tick();assert.equal(calls.filter(call=>call.options?.method==='POST').length,0);
  const rows=sites.querySelectorAll('.input-item');button(rows[1],'Remove item').click();
  assert.equal(add.disabled,false);assert.equal(button(sites,'Remove item').disabled,true);assert.equal(first.value,'Actual hospital A → Actual lab B');
  button(notes,'Add item').click();assert.equal(button(notes,'Remove item').disabled,false);button(notes,'Remove item').click();
  assert.deepEqual([...editor.readValue().specifications.notes],[]);
  submit.click();await tick();await tick();
  const posts=calls.filter(call=>call.options?.method==='POST');assert.equal(posts.length,1);
  assert.deepEqual(JSON.parse(posts[0].options.body).decision.context_patch.procurement_brief.specifications,
    {sites:['Actual hospital A → Actual lab B'],volume:'500 samples/month',notes:[]});

  // A saved list shorter than its minimum gains empty rows without changing supplied values.
  const multi=api.addMessage('assistant','Review routes').wrapper;
  api.renderResult(multi,{...plan,status:'awaiting_external_input',approval:{type:'external_input',input_key:'routes',
    input_schema:{type:'array',minItems:2,maxItems:3,items:{type:'string'}},proposed_value:['Existing route']}});
  const inputs=multi.querySelectorAll('.structured-input input');assert.equal(inputs.length,2);
  assert.equal(inputs[0].value,'Existing route');assert.equal(inputs[1].value,'');
  assert.ok([...multi.querySelectorAll('.input-item button')].every(b=>b.disabled));
});
test('Source-provided markup is displayed as text in intermediate results', async t => {
  const {api}=await setup(t);const wrapper=api.addMessage('assistant','Working').wrapper;const trace=api.createTracePanel(wrapper);
  trace.add({event:'agent_completed',step_id:'quote',agent_id:'vendor_quote_file_extractor',response:{vendor:'<img src=x onerror=alert(1)>',ram_gb:32}});
  assert.equal(wrapper.querySelector('.step-output img'),null);assert.match(wrapper.querySelector('.step-output').textContent,/<img/);trace.finish('completed');
});
// Optional read-only replay of a locally captured trace; never contacts suppliers or resumes a run.
if (process.env.PROCUREMENT_REPLAY_TRACE) {
  test('Recorded procurement trace renders each review and final result in one card', async t => {
    const {api}=await setup(t);const wrapper=api.addMessage('assistant','Recorded request').wrapper;
    const trace=api.createTracePanel(wrapper,null,'recorded');
    const {events}=JSON.parse(fs.readFileSync(process.env.PROCUREMENT_REPLAY_TRACE,'utf8'));let results=0;
    for(const event of events){
      if(event.kind==='workflow_result'){
        results++;trace.finish(event.data.status);api.renderResult(wrapper,event.data);
        assert.equal(wrapper.querySelectorAll('.result-card').length,1);
        if(event.data.approval?.type!=='plan_approval')assert.equal(wrapper.querySelector('.workflow-disclosure')?.open,false);
        if(event.data.approval_required)assert.ok(wrapper.querySelector('.approval-callout .approval-actions'));
      } else trace.add(event);
    }
    assert.ok(results>=3);assert.match(wrapper.querySelector('.answer').textContent,/simulat/i);
    assert.equal(wrapper.querySelectorAll('.trace-item').length,0);trace.finish('completed');
  });
}
test('Older backend is reported clearly before the updated UI can submit a request', async t => {
  const {api,w,d}=await setup(t);const calls=[];
  w.fetch=async url=>{calls.push(url);return response({status:'ok',build_id:'previous-build'});};
  await api.initializeWorkspace();
  assert.equal(d.querySelector('#send-button').disabled,true);
  assert.match(d.querySelector('#recovery-status').textContent,/restart/);
  assert.deepEqual(calls,['/api/health']);
});
test('The generated self-contained page initializes with its separately embedded scripts', async t => {
  const w=new Window({url:'http://localhost:8000',settings:{enableJavaScriptEvaluation:true,disableCSSFileLoading:true,disableJavaScriptFileLoading:true}});
  w.fetch=async url=>response(url==='/api/health'?{status:'ok',ui_api_version:2}:{runs:[]});
  t.after(()=>w.happyDOM.abort());
  w.document.write(fs.readFileSync(path.join(root,'web/index.html'),'utf8'));
  await tick();await tick();
  assert.equal(w.document.querySelector('#send-button').disabled,false);
  assert.equal(w.document.querySelector('#recovery-status').hidden,true);
  assert.equal(w.document.querySelectorAll('script[src]').length,0);
});

test('Researched intake preserves fixed evidence and shows sourced suggestions without exposing schema internals', async t => {
  const {api}=await setup(t); const wrapper=api.addMessage('assistant','Review').wrapper;
  const sources=[{source_id:'s1',title:'Official guidance',url:'https://authority.example.org/rules',retrieved_at:'2026-11-29'}];
  const obligations=[{requirement:'Current license evidence',jurisdiction:'Selected jurisdiction',applicability:'Before award',verification:'needs_review',source_ids:['s1']}];
  const fixed={original_request:'Request quotes for boxes',compliance_requirements:obligations,research_sources:sources};
  const spec={type:'object',required:['quantity','sizes'],properties:{quantity:{type:'integer',title:'Number of boxes'},sizes:{type:'array',minItems:1,items:{type:'string','x-options':[{value:'300 x 200 x 100 mm',basis:'illustrative',source_ids:[]}]}}}};
  const schema={type:'object',required:['specifications',...Object.keys(fixed)],properties:{specifications:spec,...Object.fromEntries(Object.entries(fixed).map(([key,value])=>[key,{type:Array.isArray(value)?'array':'string',readOnly:true,enum:[value],title:key.replaceAll('_',' ').replace(/^./,x=>x.toUpperCase())}]))}};
  api.renderResult(wrapper,{...plan,status:'awaiting_external_input',approval:{type:'external_input',agent_id:'procurement_requirements_researcher',input_key:'procurement_brief',
    input_schema:schema,proposed_value:{specifications:{quantity:2000000,sizes:['Custom size']},...fixed},result:{summary:'Answer missing dimensions.',confirmation_schema:schema,limitations:['Public sources do not establish ownership.']}}});
  const editor=wrapper.querySelector('.structured-input');const value=editor.readValue();
  assert.equal(value.specifications.quantity,2000000);assert.deepEqual(JSON.parse(JSON.stringify(value.compliance_requirements)),obligations);
  assert.equal(editor.querySelectorAll('.fixed-requirement input').length,0);
  assert.match(editor.textContent,/example; confirm suitability/);assert.match(editor.textContent,/Further evidence needed/);
  assert.equal(editor.querySelector('a').href,'https://authority.example.org/rules');
  assert.doesNotMatch(wrapper.querySelector('.research-review').textContent,/Confirmation schema|additionalProperties/);
  const size=editor.querySelector('input[list]');size.value='Buyer custom dimensions';assert.equal(editor.readValue().specifications.sizes[0],'Buyer custom dimensions');
});
test('Generic final RFP presents exact contacts, evidence and simulation clearly with safe links', async t => {
  const {api}=await setup(t);const wrapper=api.addMessage('assistant','RFP ready').wrapper;
  api.renderResult(wrapper,{...plan,plan:[{step_id:'dispatch',agent_id:'procurement_rfp_distribution',depends_on:['rfp']}],status:'awaiting_agent_approval',approval:{type:'agent_approval',agent_id:'procurement_rfp_author',step_id:'rfp',result:{
    requires_buyer_approval:true,selected_suppliers:[{name:'Supplier <img src=x>',email:'contact@example.org'}],
    document:{title:'Facilities RFP',sections:[{title:'Scope',text:'24x7 service'}],confirmed_requirements:{specifications:{contract_years:3}},mandatory_compliance_requirements:[],compliance_assessment:'Applicability researched; supplier evidence required.'},
    research_sources:[{title:'Unsafe link',url:'javascript:alert(1)'},{title:'Original guidance',url:'https://authority.example.org',retrieved_at:'2026-11-29',refresh_without_text:{retrieved_at:'2026-11-30',retrieval_status:'citation_only'}}]}}});
  assert.match(wrapper.querySelector('.research-review').textContent,/contact@example.org/);assert.match(wrapper.querySelector('.research-review').textContent,/No supplier email/);
  assert.match(wrapper.querySelector('.approval-actions .send').textContent,/Approve final RFP & distribute/);
  assert.equal(wrapper.querySelector('.research-review img'),null);assert.equal(wrapper.querySelectorAll('.research-review a').length,1);
  assert.match(wrapper.querySelector('.research-sources').textContent,/previously retrieved source text/);
  assert.match(wrapper.querySelector('.research-sources').textContent,/Retrieved 2026-11-29/);
});
test('Generic research progress stays honest about qualification and blocked RFPs', async t => {
  const {api}=await setup(t);
  assert.match(api.BuyerUI.summary('procurement_requirements_researcher',{research_complete:false,missing_requirements:[]}),/Compliance research remains unresolved/);
  assert.doesNotMatch(api.BuyerUI.summary('procurement_requirements_researcher',{research_complete:false}),/Research ready/);
  assert.match(api.BuyerUI.summary('procurement_supplier_researcher',{candidates:[{},{}]}),/2 potential suppliers/);
  assert.match(api.BuyerUI.summary('procurement_supplier_researcher',{candidates:[]}),/qualification is still pending/);
  assert.match(api.BuyerUI.summary('procurement_rfp_author',{requires_buyer_approval:false}),/More evidence is needed/);
});

test('RFP review separates optional recommendations from binding requirements and pending supplier evidence', async t => {
  const {api}=await setup(t);const wrapper=api.addMessage('assistant','RFP ready').wrapper;
  const condition={requirement:'Proposed calibration practice',jurisdiction:'Buyer-selected region',applicability:'Suggested quality control',
    kind:'recommendation',verification:'needs_review',response_evidence:'Describe the proposed validation method with your offer.',source_ids:[]};
  api.renderResult(wrapper,{...plan,status:'awaiting_agent_approval',approval:{type:'agent_approval',agent_id:'procurement_rfp_author',step_id:'rfp',result:{
    requires_buyer_approval:true,selected_suppliers:[{name:'Test supplier',email:'demo-61@suppliers.example.test'}],research_sources:[],
    document:{title:'Service RFP',sections:[],confirmed_requirements:{specifications:{telemetry:'Live temperature readings and alerts'}},
      mandatory_compliance_requirements:[{...condition,requirement:'Applicable licensed activity',kind:'legal_requirement',verification:'sourced_requirement'}],
      recommended_practices:[condition],buyer_service_requirements:[{...condition,requirement:'Live temperature readings and alerts',kind:'buyer_requirement'}],
      supplier_response_followups:[{detail:'Identify the proposed validation standard in your offer.',stage:'recommendation',obligation_indexes:[2]}]}}}});
  const panel=wrapper.querySelector('.research-review');
  assert.match(panel.textContent,/Optional recommendations for supplier proposals/);
  assert.match(panel.textContent,/Buyer service requirements/);
  assert.match(panel.textContent,/Requested with proposals: Describe the proposed validation method/);
  assert.match(panel.textContent,/Identify the proposed validation standard/);
  assert.doesNotMatch(panel.textContent,/Further evidence needed.*before RFP approval/);
  assert.match(panel.textContent,/No supplier email will be sent/);
});

test('Tentative legal corrections show both clauses and exact quoted evidence at final approval', async t => {
  const {api}=await setup(t);const wrapper=api.addMessage('assistant','RFP ready').wrapper;
  const quote='Synthetic test evidence: this practice is optional. <script>unsafe()</script>';
  api.renderResult(wrapper,{...plan,status:'awaiting_agent_approval',approval:{type:'agent_approval',agent_id:'procurement_rfp_author',step_id:'rfp',result:{
    requires_buyer_approval:true,selected_suppliers:[{name:'Test supplier',email:'demo-61@suppliers.example.test'}],
    research_sources:[{source_id:'web_test',title:'Scope evidence',url:'https://example.org/scope'}],
    document:{title:'Service RFP',sections:[],confirmed_requirements:{specifications:{replacement:'< 24-hour excursion replacement'}},
      mandatory_compliance_requirements:[],requirement_resolutions:[{classification_changed:true,
        original_requirement:{requirement:'Earlier tentative legal claim'},replacement_requirement:{requirement:'Requested certificate',kind:'buyer_requirement'},
        reason:'Scope evidence supports correcting the earlier hypothesis; the buyer requirement remains binding.',
        classification_evidence:[{source_id:'web_test',quote}]}]}}}});
  const panel=wrapper.querySelector('.research-review');
  assert.match(panel.textContent,/Research corrections to review/);
  assert.match(panel.textContent,/Earlier tentative legal claim/);
  assert.match(panel.textContent,/Revised condition \(buyer_requirement\): Requested certificate/);
  assert.equal(panel.querySelector('blockquote').textContent,quote);
  assert.equal(panel.querySelector('blockquote script'),null);
  assert.equal(panel.querySelector('a').href,'https://example.org/scope');
  assert.match(panel.textContent,/< 24-hour excursion replacement/);
  assert.match(panel.textContent,/No supplier email will be sent/);
});

test('Recorded blank supplier contacts become selectable demo recipients without email input', async t => {
  const fixture=JSON.parse(fs.readFileSync(path.join(root,'tests/fixtures/trace_e1ae4b39.json'),'utf8'));
  const {api,w,calls}=await setup(t,(_url,options)=>options?Promise.reject(new Error('offline')):response({runs:[]}));
  const wrapper=api.addMessage('assistant','Review suppliers').wrapper;
  const gate={...fixture.recipient_gate,type:'external_input',agent_id:'procurement_supplier_researcher',
    message:'Select the suppliers to invite and verify each contact email.'};
  api.renderResult(wrapper,{...plan,status:'awaiting_external_input',approval:gate});
  const review=wrapper.querySelector('.approval-callout');const editor=review.querySelector('.supplier-selection');
  assert.ok(editor);assert.equal(editor.querySelectorAll('input[type="checkbox"]').length,8);
  assert.equal(editor.querySelectorAll('input:not([type="checkbox"])').length,0);
  assert.doesNotMatch(review.textContent,/Verified contact email|verify each contact email|Confirmation schema/);
  assert.match(review.textContent,/Demo delivery address/);assert.match(review.textContent,/No email will be sent/);
  const checks=[...editor.querySelectorAll('input')];
  checks.forEach(input=>{input.checked=false;input.dispatchEvent(new w.Event('change',{bubbles:true}));});
  const submit=[...review.querySelectorAll('button')].find(button=>button.textContent==='Confirm vendors and continue');
  submit.click();await tick();assert.equal(calls.filter(call=>call.options?.method==='POST').length,0);
  assert.match(editor.querySelector('.field-error').textContent,/Select at least one vendor/);
  for (const input of checks.slice(0,2)) { input.checked=true;input.dispatchEvent(new w.Event('change',{bubbles:true})); }
  assert.match(editor.querySelector('.selection-count').textContent,/2 of 8/);
  submit.click();await tick();await tick();
  const sent=JSON.parse(calls.find(call=>call.options?.method==='POST').options.body).decision.context_patch.procurement_recipients;
  assert.deepEqual(sent.map(r=>r.name),['Akuratemp','ColdBox']);
  const {execFileSync}=await import('node:child_process');
  const expected=JSON.parse(execFileSync(path.join(root,'.venv/bin/python'),['-c',
    'import json; from pathlib import Path; from procurement_poc.demo_recipients import demo_recipient; from procurement_poc.research_contracts import RECIPIENT_SCHEMA; from procurement_poc.workflow.validation import WorkflowValidation; f=json.loads(Path("tests/fixtures/trace_e1ae4b39.json").read_text()); r=[demo_recipient(x) for x in f["recipient_gate"]["proposed_value"] if x["vendor_id"] in f["selected_vendor_ids"]]; WorkflowValidation._validate_json_schema_value(r,RECIPIENT_SCHEMA,"recipients"); print(json.dumps(r))'],
    {cwd:root,env:{...process.env,PYTHONPATH:'src',PYTHONDONTWRITEBYTECODE:'1'},encoding:'utf8'}));
  assert.deepEqual(sent,expected);
  const restored=api.addMessage('assistant','Review saved selection').wrapper;
  api.renderResult(restored,{...plan,status:'awaiting_external_input',approval:{...gate,
    input_schema:{...gate.input_schema,'x-recipient-mode':'demo'},proposed_value:sent}});
  assert.equal(restored.querySelectorAll('.supplier-selection input:checked').length,2);
  assert.equal(restored.querySelectorAll('.supplier-selection input').length,8);
  assert.deepEqual(JSON.parse(JSON.stringify(restored.querySelector('.supplier-selection').readValue())),sent);
  const blocked=api.addMessage('assistant','RFP needs evidence').wrapper;
  api.renderResult(blocked,{...plan,status:'awaiting_clarification',approval:{type:'clarification',question:'Resolve evidence'},outputs:{rfp:{agent_id:'procurement_rfp_author',result:{
    status:'blocked_pending_evidence',requires_buyer_approval:false,selected_suppliers:[],invitation_shortlist:sent,recipient_mode:'demo'}}}});
  const shortlist=blocked.querySelector('.invitation-shortlist');assert.ok(shortlist);
  assert.match(shortlist.textContent,/2 vendors/);assert.match(shortlist.textContent,/Akuratemp/);assert.doesNotMatch(shortlist.textContent,/Scorpion Express/);
  assert.match(shortlist.textContent,/unverified/);assert.match(shortlist.textContent,/fictional demo addresses/);
  assert.doesNotMatch(blocked.querySelector('.approval-actions').textContent,/Approve final RFP/);
  const empty=api.addMessage('assistant','No candidates').wrapper;
  api.renderResult(empty,{...plan,status:'awaiting_external_input',approval:{...gate,proposed_value:[],
    result:{...gate.result,candidates:[],limitations:['Source coverage is incomplete.']}}});
  const emptyEditor=empty.querySelector('.supplier-selection');assert.equal(emptyEditor.querySelectorAll('input').length,0);
  assert.match(emptyEditor.textContent,/No supplier candidates/);assert.match(emptyEditor.textContent,/Source coverage is incomplete/);
  assert.throws(()=>emptyEditor.readValue(),/Select at least one vendor/);
});

test('GPU form preserves ambiguous saved answers, explains choices and submits explicit intent', async t => {
  const {execFileSync} = await import('node:child_process');
  const gpu = JSON.parse(execFileSync(path.join(root,'.venv/bin/python'), ['-c',
    'import json; from procurement_poc.procurement_gpu import GPU_REQUIREMENT_SCHEMA; print(json.dumps(GPU_REQUIREMENT_SCHEMA))'],
    {env:{...process.env,PYTHONPATH:path.join(root,'src'),PYTHONDONTWRITEBYTECODE:'1'},encoding:'utf8'}));
  const {api,w,calls}=await setup(t,(_url,opts)=>opts ? Promise.reject(new Error('stop after recording submission')) : response({runs:[]}));
  const wrapper=api.addMessage('assistant','Confirm graphics').wrapper;
  api.renderResult(wrapper,{...plan,status:'awaiting_external_input',plan_approved:true,approval:{
    type:'external_input',input_key:'confirmed_requirements',
    input_schema:{type:'object',required:['gpu_requirement'],properties:{gpu_requirement:gpu}},
    proposed_value:{gpu_requirement:'N/A'}}});
  const choice=wrapper.querySelector('.requirement-choice');
  const input=wrapper.querySelector('input[data-path]');
  const confirm=wrapper.querySelector('.approval-actions .send');
  assert.ok(choice);assert.equal(input.value,'N/A');assert.equal(input.hidden,false);
  for(const ambiguous of ['N/A','NO','unknown']) {
    input.value=ambiguous;input.dispatchEvent(new w.Event('input',{bubbles:true}));confirm.click();
    assert.match(wrapper.querySelector('.requirement-error').textContent,/optional, required, or prohibited/);
    assert.equal(calls.filter(call=>call.options).length,0);
  }
  choice.value='Dedicated GPU prohibited';choice.dispatchEvent(new w.Event('change'));
  assert.equal(input.value,'Dedicated GPU prohibited');assert.equal(input.hidden,true);
  choice.value='__custom__';choice.dispatchEvent(new w.Event('change'));
  assert.equal(input.hidden,false);assert.equal(input.value,'');
  input.value='RTX 2000';input.dispatchEvent(new w.Event('input',{bubbles:true}));
  assert.equal(choice.value,'__custom__');
  choice.value='GPU optional';choice.dispatchEvent(new w.Event('change'));
  assert.equal(input.value,'GPU optional');assert.equal(input.hidden,true);
  confirm.click();await tick();await tick();
  const submitted=JSON.parse(calls.find(call=>call.options)?.options.body);
  assert.equal(submitted.decision.context_patch.confirmed_requirements.gpu_requirement,'GPU optional');
});

test('Failed research offers saved-details retry and stop without inventing a buyer question', async t => {
  const {api,calls}=await setup(t,(_url,options)=>options?Promise.reject(new Error('offline')):response({runs:[]}));
  const wrapper=api.addMessage('assistant','').wrapper;
  api.renderResult(wrapper,{...plan,status:'awaiting_clarification',approval:{type:'clarification',origin:'agent_failure',can_retry_agent:true}});
  const review=wrapper.querySelector('.approval-callout');
  assert.match(review.textContent,/This step needs another attempt/);
  assert.match(review.textContent,/Your details are saved/);
  assert.doesNotMatch(review.textContent,/JSON|schema|preparing the plan|question before/i);
  assert.equal(review.querySelector('textarea'),null);
  assert.ok([...review.querySelectorAll('button')].some(b=>b.textContent==='Stop request'));
  [...review.querySelectorAll('button')].find(b=>b.textContent==='Retry this step with saved details').click();
  await tick(); await tick();
  const post=calls.find(call=>call.options?.method==='POST');
  const body=JSON.parse(post.options.body);
  assert.equal(body.decision.retry_agent,true); assert.equal(body.decision.approved,true);
  assert.equal(body.decision.expected_interrupt_id,'gate-1');
});

test('RFP source gaps explain research recovery without requesting supplier certificates', async t => {
  const {api}=await setup(t,()=>response({runs:[]}));
  const wrapper=api.addMessage('assistant','').wrapper;
  const reason='I could not verify which compliance conditions apply to this request after a focused research attempt. Your requirements and selected suppliers are saved. Retry research or stop this request. You do not need to provide supplier licenses or certificates; those will be requested in the RFP.';
  api.renderResult(wrapper,{...plan,status:'awaiting_clarification',
    outputs:{rfp:{agent_id:'procurement_rfp_author',result:{__execution_status__:'failed',error_type:'ResearchEvidenceIncomplete',
      status:'blocked_pending_evidence',requires_buyer_approval:false,reason,document:{},
      invitation_shortlist:[{vendor_id:'one',name:'Selected test supplier',email:'demo-6f6e65@suppliers.example.test'}]}}},
    approval:{type:'clarification',origin:'agent_failure',can_retry_agent:true}});
  const review=wrapper.querySelector('.approval-callout');
  assert.match(review.textContent,/Research needs another attempt/);
  assert.match(review.textContent,/do not need to provide supplier licenses or certificates/);
  assert.equal(review.querySelector('textarea'),null);
  assert.ok([...review.querySelectorAll('button')].some(b=>b.textContent==='Retry this step with saved details'));
  assert.match(wrapper.textContent,/Selected test supplier/);
  assert.doesNotMatch(review.textContent,/A question before|Distributors must|GMP|GDP/);
});

test('Clinical logistics confirmation uses fixed grouped fields and examples without defaulting missing answers', async t => {
  const {execFileSync}=await import('node:child_process');
  const result=JSON.parse(execFileSync(path.join(root,'.venv/bin/python'),['-c',
    'import json; from support.research import cases,brief_for,RESEARCH; from procurement_poc.research_contracts import ProcurementBrief; from procurement_poc.intake_profiles import compile_profiled_brief,select_intake_profile; case=cases()[0]; print(json.dumps(compile_profiled_brief(case[0],{},ProcurementBrief.model_validate(brief_for(case)),RESEARCH,profile=select_intake_profile(case[0]))))'],
    {cwd:root,env:{...process.env,PYTHONPATH:'src:tests',PYTHONDONTWRITEBYTECODE:'1'},encoding:'utf8'}));
  const {api}=await setup(t);const wrapper=api.addMessage('assistant','Review requirements').wrapper;
  api.renderResult(wrapper,{...plan,status:'awaiting_external_input',approval:{type:'external_input',agent_id:'procurement_requirements_researcher',input_key:'procurement_brief',
    input_schema:result.confirmation_schema,proposed_value:result.proposed_requirements,result}});
  const review=wrapper.querySelector('.approval-callout');
  assert.match(review.textContent,/temperature range/i);assert.match(review.textContent,/Pickup sites and destination labs/i);
  assert.match(review.textContent,/Example only/);assert.doesNotMatch(review.textContent,/RAM|SSD|CPU|GPU|warranty|operating system|machine profile/i);
  const editor=review.querySelector('.structured-input');
  const scalar=title=>[...editor.querySelectorAll('label')].find(label=>label.textContent.startsWith(title)).querySelector('input');
  const collection=title=>[...editor.querySelectorAll('fieldset')].find(group=>group.querySelector('legend')?.textContent===title).querySelector('input');
  assert.equal(scalar('Required transport temperature').value,'');assert.match(scalar('Required transport temperature').placeholder,/2–8/);
  assert.equal(scalar('Contract duration').value,'');assert.equal(scalar('Contract duration').placeholder,'12');
  const groups=[...editor.querySelectorAll('.intake-group')];assert.equal(groups.length,3);
  const commitments=groups.find(group=>group.querySelector('summary')?.textContent==='Service commitments');
  assert.equal(commitments.open,false);
  assert.equal(groups.find(group=>group.querySelector('summary')?.textContent==='Additional details (optional)').open,false);
  assert.throws(()=>editor.readValue(),/types of samples/i);
  collection('Types of samples').value='Plasma samples';
  scalar('Required transport temperature').value='2 to 8 degrees C';
  collection('Pickup sites and destination labs').value='Buyer hospital A → Buyer lab B';
  scalar('Expected volume').value='1200 samples/month; Mon/Wed/Fri pickups';
  scalar('Contract duration').value='6';
  const value=editor.readValue();
  assert.equal(value.specifications.certification,'GDP');assert.equal(value.specifications.replacement,'< 24-hour excursion replacement');
  assert.equal(value.specifications.telemetry,'real-time IoT temperature telemetry');
  assert.equal(value.specifications.temperature,'2 to 8 degrees C');assert.equal(value.specifications.term,6);
  assert.equal(value.specifications.handling_notes,undefined);
  assert.deepEqual([...value.specifications.sites],['Buyer hospital A → Buyer lab B']);
  scalar('Temperature monitoring').value='';commitments.open=false;
  assert.throws(()=>editor.readValue(),/temperature monitoring/i);assert.equal(commitments.open,true);
  const restored=api.addMessage('assistant','Review saved requirements').wrapper;
  api.renderResult(restored,{...plan,status:'awaiting_external_input',approval:{type:'external_input',agent_id:'procurement_requirements_researcher',input_key:'procurement_brief',
    input_schema:result.confirmation_schema,proposed_value:{...value,specifications:{...value.specifications,handling_notes:'Buyer requires chain-of-custody records'}},result}});
  const notes=[...restored.querySelectorAll('.intake-group')].find(group=>group.querySelector('summary')?.textContent==='Additional details (optional)');
  assert.equal(notes.open,true);assert.equal(notes.querySelector('input').value,'Buyer requires chain-of-custody records');
});

test('Supplier scope roles stay visible and specialists require deliberate selection', async t => {
  const {api,w}=await setup(t);
  const candidates=[
    {vendor_id:'primary',name:'Full service',service_role:'primary_provider',service_role_reason:'Core service supported by source text'},
    {vendor_id:'specialist',name:'Telemetry specialist',service_role:'specialist_component',service_role_reason:'Monitoring equipment only'},
    {vendor_id:'uncertain',name:'Discovery lead',service_role:'unconfirmed',service_role_reason:'No retrieved text establishes the service scope'}
  ];
  const wrapper=api.addMessage('assistant','Choose vendors').wrapper;
  const gate={type:'external_input',input_key:'procurement_recipients',agent_id:'procurement_supplier_researcher',
    input_schema:{type:'array',minItems:1,'x-recipient-mode':'demo'},proposed_value:[candidates[0]],
    result:{policy_version:'procurement-research-v1',candidates,research_sources:[]}};
  api.renderResult(wrapper,{...plan,status:'awaiting_external_input',approval:gate});
  const editor=wrapper.querySelector('.supplier-selection');
  assert.equal(editor.querySelectorAll('input:checked').length,1);
  assert.match(editor.textContent,/Specialist provider/);assert.match(editor.textContent,/Full-service capability not established/);
  assert.deepEqual(JSON.parse(JSON.stringify(editor.readValue())).map(r=>r.vendor_id),['primary']);
  const specialist=editor.querySelectorAll('input')[1];specialist.checked=true;specialist.dispatchEvent(new w.Event('change'));
  const selected=JSON.parse(JSON.stringify(editor.readValue()));
  assert.deepEqual(selected.map(r=>r.vendor_id),['primary','specialist']);
  api.renderResult(wrapper,{...plan,status:'awaiting_external_input',approval:{...gate,proposed_value:selected}});
  assert.equal(wrapper.querySelectorAll('.supplier-selection input:checked').length,2);
  for (const details of wrapper.querySelectorAll('.supplier-candidate details')) assert.equal(details.open,false);
});

test('Saved completion hides delivery identifiers while preserving expandable receipts and partial status', async t => {
  const {api}=await setup(t);
  const receipts=[{name:'Selected supplier',vendor_id:'one',email:'demo-long@suppliers.example.test',status:'simulated_not_sent',receipt_id:'receipt-123'}];
  const data={...plan,status:'completed',approval_required:false,approval:null,
    answer:'Old output: demo-long@suppliers.example.test simulated_not_sent receipt-123',
    outputs:{rfp:{agent_id:'procurement_rfp_author',result:{recipient_mode:'demo',invitation_shortlist:receipts}},
      dispatch:{agent_id:'procurement_rfp_distribution',result:{distribution_complete:true,dispatch_status:'simulated_not_sent',recipient_results:receipts}}}};
  const wrapper=api.addMessage('assistant','Complete').wrapper;api.renderResult(wrapper,data);
  const answer=wrapper.querySelector('.answer').textContent;
  assert.match(answer,/Selected supplier/);assert.match(answer,/No email/);assert.match(answer,/still need verification/);
  assert.doesNotMatch(answer,/@|simulated_not_sent|receipt-123/);
  const details=wrapper.querySelector('.distribution-details');assert.ok(details);assert.equal(details.open,false);
  assert.match(details.textContent,/demo-long@suppliers.example.test/);assert.match(details.textContent,/receipt-123/);
  assert.match(details.textContent,/Simulated — no email sent/);
  assert.equal(wrapper.querySelector('.invitation-shortlist'),null);
  details.open=true;assert.equal(details.open,true);
  const partial=api.addMessage('assistant','Pending').wrapper;
  api.renderResult(partial,{...data,status:'awaiting_clarification',answer:'Distribution remains incomplete',outputs:{dispatch:{agent_id:'procurement_rfp_distribution',result:{...data.outputs.dispatch.result,distribution_complete:false}}}});
  assert.match(partial.querySelector('.answer').textContent,/remains incomplete/);
  assert.equal(partial.querySelector('.distribution-details'),null);
});
