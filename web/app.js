/* Application entry point. Wire interactions only after all components load. */
const sampleRequirements = [
  {title:'Developer laptops', scope:'Compare sample quotes · no web research needed', request:'Source 500 developer laptops for Hyderabad & Bangalore delivered within 30 days'},
  {title:'Custom shipping boxes', scope:'Public research · search configuration required', request:'Request quotes for 2 million custom-printed eco-friendly e-commerce shipping boxes across multiple sizes delivered to regional warehouses in India, with FSC certification and max 10-day replenishment lead time.'},
  {title:'Clinical sample logistics', scope:'Public research · search configuration required', request:'Source temperature-controlled clinical trial sample logistics across hospital sites in India with real-time IoT temperature telemetry, GDP certification, and < 24-hour excursion replacement.'},
];
function renderWelcome() {
  const welcome = BuyerUI.element('div', 'welcome'); welcome.id = 'welcome';
  welcome.append(BuyerUI.element('span', 'welcome-mark', '✳'), BuyerUI.element('h2', '', 'What outcome do you need?'),
    BuyerUI.element('p', '', 'Choose an example to start, or describe your own requirement below. You’ll review the plan before any agents run.'));
  const examples = BuyerUI.element('div', 'sample-requests'); examples.setAttribute('aria-label', 'Example procurement requests');
  for (const example of sampleRequirements) {
    const button = BuyerUI.element('button', 'sample-request'); button.type = 'button';
    button.disabled = sendButton.disabled || recoveryLoading;
    button.append(BuyerUI.element('strong', '', example.title), BuyerUI.element('span', 'sample-request-copy', example.request), BuyerUI.element('small', '', example.scope), BuyerUI.element('span', 'sample-request-action', 'Start this request →'));
    button.addEventListener('click', () => {
      if (sendButton.disabled || recoveryLoading) return;
      messageInput.value = example.request; form.requestSubmit();
    });
    examples.append(button);
  }
  welcome.append(examples);
  document.getElementById('welcome')?.remove(); chat.append(welcome); chat.scrollTop = 0;
}
const workspaceShell = document.querySelector('.shell');
const sidebarToggle = document.getElementById('sidebar-toggle');
function setSidebarCollapsed(collapsed) {
  workspaceShell.classList.toggle('sidebar-collapsed', collapsed);
  sidebarToggle.setAttribute('aria-expanded', String(!collapsed));
  sidebarToggle.setAttribute('aria-label', collapsed ? 'Expand navigation' : 'Collapse navigation');
  sidebarToggle.title = sidebarToggle.getAttribute('aria-label');
  sidebarToggle.firstElementChild.textContent = collapsed ? '›' : '‹';
  try { localStorage.setItem('procurement-sidebar-collapsed', String(collapsed)); } catch {}
}
let initialSidebarCollapsed = window.matchMedia('(max-width: 760px)').matches;
try { const saved = localStorage.getItem('procurement-sidebar-collapsed'); if (saved !== null) initialSidebarCollapsed = saved === 'true'; } catch {}
setSidebarCollapsed(initialSidebarCollapsed);
sidebarToggle.addEventListener('click', () => setSidebarCollapsed(!workspaceShell.classList.contains('sidebar-collapsed')));
document.getElementById('sidebar-backdrop').addEventListener('click', () => { setSidebarCollapsed(true); sidebarToggle.focus(); });
document.getElementById('workspace-sidebar').addEventListener('keydown', event => { if (event.key === 'Escape') { setSidebarCollapsed(true); sidebarToggle.focus(); } });
document.getElementById('agent-hub-back').addEventListener('click', () => {
  agentDetailPageOpen = false;
  setView('agents');
  window.scrollTo(0, 0);
});
sideNavButtons.forEach(button => button.addEventListener('click', () => setView(button.dataset.view)));
document.getElementById('history-refresh').addEventListener('click', () => loadTraceHistory(historyConversation.value || conversationId));
historyConversation.addEventListener('change', () => { ++historyGeneration; loadConversationRuns(historyConversation.value); });
traceCopyId.addEventListener('input', () => resetTraceCopy());
traceCopyButton.addEventListener('click', copyConversationTrace);
document.getElementById('new-conversation').addEventListener('click', () => {
  if (sendButton.disabled) return;
  const hasPendingReview = [...chat.querySelectorAll('.result-card .approval-callout')].length > 0;
  if (hasPendingReview && !window.confirm('You have a request waiting for review. It will remain available in History. Start a new conversation?')) return;
  ++recoveryGeneration;
  document.getElementById('recovery-status').hidden = true;
  conversationId = makeId();
  try { localStorage.setItem('procurement-conversation-id', conversationId); } catch {}
  chat.replaceChildren();
  renderWelcome();
  messageInput.value = '';
  setView('chat');
  messageInput.focus();
});
messageInput.addEventListener('keydown', event => { if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); if (!sendButton.disabled && !recoveryLoading) form.requestSubmit(); } });
form.addEventListener('submit', async event => {
  event.preventDefault();
  if (sendButton.disabled || recoveryLoading) return;
  const message = messageInput.value.trim();
  if (!message) return;
  addMessage('user', message);
  const pending = addMessage('assistant', 'Preparing a plan for your request…');
  const trace = createTracePanel(pending.wrapper, pending.bubble);
  setRequestBusy(true);
  messageInput.value = '';
  try {
    const requestConversationId = conversationId;
    const data = await sendStream('/api/chat/stream', {message, context:{}, conversation_id:requestConversationId}, trace.add);
    trace.setRunId(data.run_id);
    trace.finish(data.status || 'completed');
    pending.bubble.textContent = workflowPendingMessage(data);
    renderResult(pending.wrapper, data);
  } catch (error) {
    trace.add({event:'request_failed', message:error.message}); trace.finish('failed');
    if (error.code === 'model_configuration_required') {
      pending.bubble.textContent = error.message;
      if (!messageInput.value) messageInput.value = message;
      const actions = BuyerUI.element('div', 'recovery-actions');
      const settings = BuyerUI.element('button', 'send', 'Configure API key'); settings.type = 'button';
      settings.onclick = () => setView('settings'); actions.append(settings); pending.wrapper.append(actions);
    } else showRequestRecovery(pending.wrapper, pending.wrapper.dataset.runId);
    pending.bubble.classList.add('error');
  } finally { setRequestBusy(false); if (!chatView.hidden && BuyerUI.nearBottom()) messageInput.focus(); }
});
renderWelcome();
initializeWorkspace();
