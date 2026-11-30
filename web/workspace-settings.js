/* Agent catalog details, profile editing and model configuration. */
function renderAgents(agents, source) {
  availableAgents = agents;
  const sourceLabel = document.getElementById('agent-source');
  sourceLabel.textContent = `${agents.length} agent${agents.length === 1 ? '' : 's'} · ${source || 'unknown'}`;
  sourceLabel.dataset.source = source || 'unknown';
  agentList.replaceChildren();
  if (selectedAgentId && !agents.some(agent => agent.agent_id === selectedAgentId)) {
    selectedAgentId = null;
    selectedAgentDetails = null;
    agentDetailRequestId += 1;
  }
  if (!agents.length) {
    const empty = document.createElement('div'); empty.className = 'agent-card-empty history-empty'; empty.textContent = 'No agents are available in this workspace.'; agentList.appendChild(empty);
    selectedAgentId = null; selectedAgentDetails = null; agentDetailPageOpen = false; renderAgentDetail(null); setView('agents'); return;
  }
  agents.forEach(agent => {
    const entry = document.createElement('button'); entry.type = 'button'; entry.className = `agent-card${agent.agent_id === selectedAgentId ? ' active' : ''}`;
    entry.dataset.agentId = agent.agent_id;
    const top = document.createElement('span'); top.className = 'agent-card-top';
    const mark = document.createElement('span'); mark.className = 'agent-card-mark'; mark.setAttribute('aria-hidden', 'true');
    mark.textContent = String(agent.name || 'A').split(/\s+/).filter(Boolean).slice(0, 2).map(part => part[0]).join('').toUpperCase();
    const status = document.createElement('span'); status.className = `agent-capability-tag ${capabilityStatusClass(agent)}`;
    status.textContent = capabilityStatusLabel(agent);
    top.append(mark, status);
    const name = document.createElement('h3'); name.textContent = agent.name;
    const description = document.createElement('p'); description.className = 'agent-card-description'; description.textContent = agent.description || 'No description has been published for this agent.';
    entry.append(top, name, description);
    entry.setAttribute('aria-pressed', agent.agent_id === selectedAgentId ? 'true' : 'false');
    entry.addEventListener('click', () => selectAgent(agent.agent_id));
    agentList.appendChild(entry);
  });
  if (selectedAgentDetails && selectedAgentDetails.agent_id === selectedAgentId) {
    renderAgentDetail(selectedAgentDetails);
  } else if (!selectedAgentId) {
    renderAgentDetail(null);
  }
}
async function selectAgent(agentId) {
  selectedAgentId = agentId;
  selectedAgentDetails = null;
  agentDetailPageOpen = true;
  setView('agents');
  window.scrollTo(0, 0);
  const requestId = ++agentDetailRequestId;
  [...agentList.querySelectorAll('.agent-card')].forEach(entry => {
    const active = entry.dataset.agentId === agentId;
    entry.classList.toggle('active', active);
    entry.setAttribute('aria-pressed', active ? 'true' : 'false');
  });
  const detail = document.getElementById('agent-detail');
  document.getElementById('agent-detail-breadcrumb').textContent = availableAgents.find(agent => agent.agent_id === agentId)?.name || 'Agent details';
  detail.hidden = false;
  detail.innerHTML = '<div class="history-empty">Loading agent configuration…</div>';
  try {
    const response = await fetch(`/api/agents/${encodeURIComponent(agentId)}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not load this agent.');
    if (requestId !== agentDetailRequestId) return;
    selectedAgentDetails = data.agent;
    renderAgentDetail(selectedAgentDetails);
  } catch (error) {
    if (requestId !== agentDetailRequestId) return;
    detail.innerHTML = '';
    const message = document.createElement('div'); message.className = 'history-empty'; message.textContent = error.message;
    detail.appendChild(message);
  }
}
function capabilityStatusLabel(agent) {
  if (agent.capability_status === 'prototype') return 'Prototype · excluded';
  if (agent.planner_enabled === false) return 'Unavailable · excluded';
  if (agent.capability_status === 'conditional') return 'Conditional';
  return 'Available';
}
function capabilityStatusClass(agent) {
  if (agent.capability_status === 'prototype') return 'prototype';
  if (agent.planner_enabled === false) return 'disabled';
  return agent.capability_status || 'available';
}
function renderAgentDetail(agent) {
  const detail = document.getElementById('agent-detail');
  if (!agent) { detail.hidden = true; detail.innerHTML = '<div class="history-empty">Select an agent to inspect its configuration.</div>'; return; }
  detail.hidden = false;
  detail.innerHTML = `
    <div class="agent-detail-heading"><h3 id="agent-title"></h3><span class="agent-capability-tag" id="agent-capability-status"></span><div class="agent-id" id="agent-id"></div><p class="agent-status-note" id="agent-status-note"></p></div>
    <div class="agent-section"><h4>Role and responsibilities</h4><div class="agent-edit-grid">
      <label>Description<textarea id="agent-description" maxlength="2000"></textarea></label>
      <label>Agent instructions for workflow planning<textarea id="agent-guidance" maxlength="8000" placeholder="Optional workspace guidance for when and how the supervisor should select this agent."></textarea></label>
    </div><p class="contract-lock">Planner guidance informs agent selection and input binding. It cannot change capability availability, planner inclusion, registered tool grants, or workflow guardrails.</p>
    <div class="agent-save-row"><button class="send" id="save-agent-profile" type="button">Save changes</button><button class="sample" id="reset-agent-profile" type="button">Reset to catalog defaults</button><span class="agent-save-status" id="agent-profile-status"></span></div></div>
    <div class="agent-section"><h4>Required inputs</h4><pre class="contract-block" id="agent-input-schema"></pre></div>
    <div class="agent-section"><h4>Outputs</h4><pre class="contract-block" id="agent-output-schema"></pre></div>
    <div class="agent-section"><h4>Bound tools</h4><div class="agent-chips" id="agent-tools"></div><pre class="contract-block" id="agent-tool-contracts"></pre></div>
    <div class="agent-section"><h4>Guardrails and workflow gates</h4><div class="agent-chips" id="agent-guardrails"></div><pre class="contract-block" id="agent-gate-schema"></pre><p class="contract-lock">Schemas, trust zones, tool grants, approvals, and input gates are read-only and enforced by the server catalog.</p></div>
    <div class="agent-section"><h4>Model configuration</h4><pre class="contract-block" id="agent-model-config"></pre><p class="contract-lock" id="agent-model-note"></p></div>`;
  document.getElementById('agent-title').textContent = agent.name;
  const capabilityTag = document.getElementById('agent-capability-status');
  capabilityTag.className = `agent-capability-tag ${capabilityStatusClass(agent)}`;
  capabilityTag.textContent = capabilityStatusLabel(agent);
  document.getElementById('agent-id').textContent = `${agent.agent_id} · version ${agent.version || 'unversioned'}${agent.profile_customized ? ' · workspace profile customized' : ''}`;
  document.getElementById('agent-status-note').textContent = agent.status_note || (agent.planner_enabled === false ? 'This capability is not available to workflow planning.' : 'This capability may be selected by workflow planning when relevant.');
  document.getElementById('agent-description').value = agent.description || '';
  document.getElementById('agent-guidance').value = agent.planner_guidance || '';
  document.getElementById('agent-input-schema').textContent = JSON.stringify(agent.input_schema || {}, null, 2);
  document.getElementById('agent-output-schema').textContent = JSON.stringify(agent.output_schema || {}, null, 2);
  const toolList = document.getElementById('agent-tools');
  const tools = agent.tools || [];
  if (!tools.length) { const chip = document.createElement('span'); chip.className = 'agent-chip'; chip.textContent = 'No tools'; toolList.appendChild(chip); }
  tools.forEach(tool => { const chip = document.createElement('span'); chip.className = 'agent-chip'; chip.textContent = typeof tool === 'string' ? tool : tool.name || tool.tool_id || 'Tool'; toolList.appendChild(chip); });
  document.getElementById('agent-tool-contracts').textContent = JSON.stringify(tools, null, 2);
  const guardrails = [
    `Trust zone: ${agent.trust_zone || 'default'}`,
    agent.approval_after ? (agent.approval_after_condition ? 'Conditional HITL approval after result' : 'HITL approval after result') : 'No post-result approval gate',
    agent.input_gate ? `Input gate: context.${agent.input_gate}` : 'No input gate',
    ...(agent.model_configuration?.guardrails || []),
  ];
  const guardrailList = document.getElementById('agent-guardrails');
  guardrails.forEach(value => { const chip = document.createElement('span'); chip.className = 'agent-chip'; chip.textContent = value; guardrailList.appendChild(chip); });
  document.getElementById('agent-gate-schema').textContent = JSON.stringify(agent.input_gate_schema || {}, null, 2);
  const modelConfig = agent.model_configuration || {};
  const isLocalCatalog = (document.getElementById('agent-source').dataset.source || '').includes('local');
  document.getElementById('agent-model-config').textContent = Object.keys(modelConfig).length
    ? JSON.stringify(modelConfig, null, 2)
    : isLocalCatalog
      ? 'This local agent runs deterministic Python/tools and has no agent-level LLM call.'
      : 'The Agent Hub has not published an agent-specific model configuration.';
  document.getElementById('agent-model-note').textContent = isLocalCatalog
    ? 'The global workflow model is configured in Model settings and powers planning and response synthesis. Agent-specific model routing requires a model-backed Hub runtime.'
    : 'This is the model configuration reported by the Agent Hub. Configure model routing in the Hub runtime.';
  document.getElementById('save-agent-profile').addEventListener('click', () => saveAgentProfile(false));
  document.getElementById('reset-agent-profile').addEventListener('click', () => saveAgentProfile(true));
}
async function saveAgentProfile(reset) {
  const savingAgentId = selectedAgentId;
  const saveButton = document.getElementById('save-agent-profile');
  const resetButton = document.getElementById('reset-agent-profile');
  const status = document.getElementById('agent-profile-status');
  saveButton.disabled = true; resetButton.disabled = true; status.classList.remove('error');
  status.textContent = reset ? 'Resetting…' : 'Validating and saving…';
  try {
    const payload = reset ? {reset:true} : {
      description: document.getElementById('agent-description').value,
      planner_guidance: document.getElementById('agent-guidance').value,
    };
    const response = await sendJson(`/api/agents/${encodeURIComponent(savingAgentId)}/profile`, payload);
    if (selectedAgentId !== savingAgentId) return;
    selectedAgentDetails = response.agent;
    const source = document.getElementById('agent-source').dataset.source;
    renderAgents(availableAgents.map(agent => agent.agent_id === savingAgentId
      ? {...agent, description:selectedAgentDetails.description}
      : agent), source);
    const refreshedStatus = document.getElementById('agent-profile-status');
    refreshedStatus.textContent = reset
      ? 'Restored catalog defaults.'
      : selectedAgentDetails?.planner_enabled === false
        ? 'Saved profile. This prototype remains excluded from planning.'
        : 'Saved. New plans will use this profile.';
  } catch (error) {
    if (selectedAgentId === savingAgentId) { status.textContent = error.message; status.classList.add('error'); }
  } finally {
    const currentSave = document.getElementById('save-agent-profile');
    const currentReset = document.getElementById('reset-agent-profile');
    if (currentSave) currentSave.disabled = false;
    if (currentReset) currentReset.disabled = false;
  }
}
function renderProviders(providers, config) {
  providerCatalog = providers;
  providerSelect.replaceChildren();
  providers.forEach(provider => {
    const option = document.createElement('option'); option.value = provider.id; option.textContent = `${provider.label} · ${provider.package}`;
    providerSelect.appendChild(option);
  });
  document.getElementById('model-name').value = config.model || '';
  document.getElementById('model-base-url').value = config.base_url || '';
  document.getElementById('model-key-env').value = config.api_key_env || '';
  document.getElementById('model-temperature').value = config.temperature ?? 0;
  document.getElementById('model-input-rate').value = config.input_cost_per_1m_tokens ?? '';
  document.getElementById('model-output-rate').value = config.output_cost_per_1m_tokens ?? '';
  document.getElementById('model-cached-rate').value = config.cached_input_cost_per_1m_tokens ?? '';
  document.getElementById('model-options').value = JSON.stringify(config.provider_options || {}, null, 2);
  providerSelect.value = config.provider;
  modelStatus.textContent = config.credential_configured ? `Credential available (${credentialSourceLabel(config.credential_source)}). Connection has not been tested.` : 'Model configuration is required. Configure the API key above for OpenAI, or the provider credential in the server environment or .env.';
}
providerSelect.addEventListener('change', () => {
  const provider = providerCatalog.find(item => item.id === providerSelect.value);
  document.getElementById('model-key-env').value = provider?.key_env || '';
});
function readOptionalRate(id) {
  const value = document.getElementById(id).value.trim();
  if (!value) return null;
  const rate = Number(value);
  if (!Number.isFinite(rate) || rate < 0) throw new Error('Token rates must be finite, non-negative numbers.');
  return rate;
}
document.getElementById('save-model').addEventListener('click', async () => {
  const button = document.getElementById('save-model'); button.disabled = true; modelStatus.classList.remove('error'); modelStatus.textContent = 'Saving and testing model…';
  let providerOptions;
  let inputRate, outputRate, cachedInputRate;
  try {
    providerOptions = JSON.parse(document.getElementById('model-options').value || '{}');
    inputRate = readOptionalRate('model-input-rate');
    outputRate = readOptionalRate('model-output-rate');
    cachedInputRate = readOptionalRate('model-cached-rate');
  }
  catch (error) { modelStatus.textContent = error.message.includes('Token rates') ? error.message : `Provider options must be valid JSON: ${error.message}`; button.disabled = false; return; }
  const payload = {
    provider: providerSelect.value,
    model: document.getElementById('model-name').value.trim(),
    base_url: document.getElementById('model-base-url').value.trim(),
    api_key_env: document.getElementById('model-key-env').value.trim(),
    temperature: Number(document.getElementById('model-temperature').value || 0),
    provider_options: providerOptions,
    input_cost_per_1m_tokens: inputRate,
    output_cost_per_1m_tokens: outputRate,
    cached_input_cost_per_1m_tokens: cachedInputRate,
  };
  try {
    const saved = await sendJson('/api/model-config', payload);
    button.dataset.configSaved = 'true';
    renderProviders(providerCatalog, saved.config);
    const result = await sendJson('/api/model-config/test', {});
    modelStatus.textContent = `Saved and connected (${result.response}).`;
  } catch (error) {
    const isSaved = Boolean(button.dataset.configSaved === 'true');
    modelStatus.textContent = isSaved ? `Settings were saved, but the connection test failed: ${error.message}` : `Could not save settings or confirm the save: ${error.message}`;
    modelStatus.classList.add('error');
  } finally { button.dataset.configSaved = 'false'; button.disabled = false; }
});
let agentsLoaded = false, agentsLoading = false, modelLoaded = false, modelLoading = false;
let openaiKeySupported = false, openaiKeySaved = false, openaiKeyBusy = false;
const openaiKeyInput = document.getElementById('openai-api-key');
const saveOpenaiKey = document.getElementById('save-openai-key');
const removeOpenaiKey = document.getElementById('remove-openai-key');
const keyFeedback = document.getElementById('openai-key-feedback');
function credentialSourceLabel(source) {
  return ({saved:'saved in Settings',environment:'server environment',dotenv:'.env file',not_required:'not required',missing:'missing',unavailable:'unavailable'})[source] || 'server configuration';
}
function updateKeyControls() {
  openaiKeyInput.disabled = !openaiKeySupported || openaiKeyBusy;
  saveOpenaiKey.disabled = !openaiKeySupported || openaiKeyBusy || !openaiKeyInput.value.trim();
  removeOpenaiKey.disabled = !openaiKeySupported || openaiKeyBusy || !openaiKeySaved;
}
function renderOpenaiCredential(status, supported = true) {
  openaiKeySupported = supported; openaiKeySaved = Boolean(status?.saved);
  document.getElementById('openai-key-status').textContent = !supported
    ? 'Restart the server with the updated code to enable API-key configuration.'
    : status?.configured ? `OpenAI key configured · ${credentialSourceLabel(status.source)}. Connection has not been tested.`
    : status?.source === 'unavailable' ? 'Saved configuration is unavailable. Replace or remove it, or check the server .env file.'
    : 'OpenAI configuration is required for OpenAI models and search. Save an API key here or set OPENAI_API_KEY in the server environment or .env.';
  updateKeyControls();
}
openaiKeyInput.addEventListener('input', () => { keyFeedback.textContent = ''; updateKeyControls(); });
async function saveOpenaiCredential(remove = false) {
  if (openaiKeyBusy || !openaiKeySupported || (remove ? !openaiKeySaved : !openaiKeyInput.value.trim())) return;
  openaiKeyBusy = true; updateKeyControls(); keyFeedback.classList.remove('error');
  keyFeedback.textContent = remove ? 'Removing saved key…' : 'Saving API key…';
  const value = remove ? null : openaiKeyInput.value.trim();
  openaiKeyInput.value = '';
  try {
    const data = await sendJson('/api/credentials/openai', {api_key:value});
    renderOpenaiCredential(data.openai_credential);
    keyFeedback.textContent = remove ? 'Saved key removed. Environment and .env fallback now apply.' : 'API key saved. Use Save and test below to verify the workflow model.';
    if (providerSelect.value === 'openai') {
      modelStatus.classList.remove('error');
      modelStatus.textContent = 'Credential configuration changed. Use Save and test to verify the selected model.';
    }
    // Refresh status only; keep unsaved provider/model edits intact.
    try { const config = await BuyerUI.get('/api/model-config'); renderResearchStatus(config.public_research); }
    catch { keyFeedback.textContent += ' Research status could not be refreshed.'; }
  } catch (error) { keyFeedback.textContent = `Could not confirm the credential update: ${error.message} ${remove ? 'Try removing it again.' : 'Re-enter the key to retry.'}`; keyFeedback.classList.add('error'); }
  finally { openaiKeyBusy = false; updateKeyControls(); }
}
saveOpenaiKey.addEventListener('click', () => saveOpenaiCredential());
removeOpenaiKey.addEventListener('click', () => saveOpenaiCredential(true));
function renderResearchStatus(research) {
  const status = document.getElementById('research-status');
  if (!research) { status.textContent = 'Public research configuration is unavailable from this server.'; return; }
  if (research.provider === 'invalid configuration') { status.textContent = 'Public research configuration could not be read. Check the server search-provider setting and .env file, then refresh.'; return; }
  const provider = research.provider === 'tavily' ? 'Tavily' : research.provider === 'openai' ? 'OpenAI' : research.provider;
  status.textContent = `Active search provider: ${provider}. ${research.credential_configured ? `Credential detected (${credentialSourceLabel(research.credential_source)}). Search connection has not been tested.` : research.provider === 'tavily' ? 'TAVILY_API_KEY is missing from the server environment and .env. Follow the setup steps below.' : 'OpenAI configuration is required for search. Save an OpenAI key above or configure its server environment/.env credential.'}`;
}
document.getElementById('refresh-research').addEventListener('click', async () => {
  const button = document.getElementById('refresh-research'); button.disabled = true;
  const status = document.getElementById('research-status'); status.textContent = 'Checking server research configuration…';
  try { const config = await BuyerUI.get('/api/model-config'); renderResearchStatus(config.public_research); renderOpenaiCredential(config.openai_credential, config.credential_settings_supported === true); }
  catch { status.textContent = 'Could not read research configuration. Check that the server is running, then refresh again.'; }
  finally { button.disabled = false; }
});
async function loadAgents() {
  if (agentsLoaded || agentsLoading) return; agentsLoading = true;
  try { const agents = await BuyerUI.get('/api/agents'); renderAgents(agents.agents || [], agents.source); agentsLoaded = true; }
  catch { agentList.textContent = 'The agent catalog could not be loaded. ';
    const retry = BuyerUI.element('button', 'sample', 'Try again'); retry.type = 'button'; retry.onclick = loadAgents; agentList.append(retry);
    document.getElementById('agent-source').textContent = 'Unavailable'; }
  finally { agentsLoading = false; }
}
async function loadModelSettings() {
  if (modelLoaded || modelLoading) return; modelLoading = true;
  const save = document.getElementById('save-model'); save.disabled = true;
  try { const [providers, config] = await Promise.all([BuyerUI.get('/api/providers'), BuyerUI.get('/api/model-config')]);
    renderResearchStatus(config.public_research);
    renderOpenaiCredential(config.openai_credential, config.credential_settings_supported === true);
    renderProviders(providers.providers || [], config.config || {}); modelLoaded = true; save.disabled = false; }
  catch { modelStatus.textContent = 'Settings could not be loaded. ';
    document.getElementById('openai-key-status').textContent = 'Credential status could not be loaded. Retry loading Settings.';
    document.getElementById('research-status').textContent = 'Research configuration could not be loaded. Try refreshing its status.';
    const retry = BuyerUI.element('button', 'sample', 'Try again'); retry.type = 'button'; retry.onclick = loadModelSettings; modelStatus.append(retry); }
  finally { modelLoading = false; }
}
