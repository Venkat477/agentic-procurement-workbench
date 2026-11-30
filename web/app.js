/* Application entry point. Wire interactions only after all components load. */
document.getElementById('agent-hub-back').addEventListener('click', () => {
  agentDetailPageOpen = false;
  setView('agents');
  window.scrollTo(0, 0);
});
sideNavButtons.forEach(button => button.addEventListener('click', () => setView(button.dataset.view)));
document.getElementById('history-refresh').addEventListener('click', () => loadTraceHistory(historyConversation.value || conversationId));
historyConversation.addEventListener('change', () => { ++historyGeneration; loadConversationRuns(historyConversation.value); });
document.getElementById('new-conversation').addEventListener('click', () => {
  if (sendButton.disabled) return;
  const hasPendingReview = [...chat.querySelectorAll('.result-card .approval-callout')].length > 0;
  if (hasPendingReview && !window.confirm('You have a request waiting for review. It will remain available in History. Start a new conversation?')) return;
  ++recoveryGeneration;
  document.getElementById('recovery-status').hidden = true;
  conversationId = makeId();
  try { localStorage.setItem('procurement-conversation-id', conversationId); } catch {}
  chat.replaceChildren();
  const welcome = document.createElement('div'); welcome.className = 'welcome'; welcome.id = 'welcome';
  const mark = document.createElement('span'); mark.className = 'welcome-mark'; mark.textContent = '✳';
  const heading = document.createElement('h2'); heading.textContent = 'What outcome do you need?';
  const paragraph = document.createElement('p'); paragraph.textContent = 'Tell me what you need to buy. I’ll prepare a plan, compare available suppliers, and ask for your approval at each decision.';
  welcome.append(mark, heading, paragraph); chat.appendChild(welcome);
  messageInput.value = '';
  document.getElementById('context-input').value = '';
  setView('chat');
});
messageInput.addEventListener('keydown', event => { if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); if (!sendButton.disabled && !recoveryLoading) form.requestSubmit(); } });
form.addEventListener('submit', async event => {
  event.preventDefault();
  if (sendButton.disabled || recoveryLoading) return;
  const message = messageInput.value.trim();
  if (!message) return;
  let context = {};
  try { const raw = document.getElementById('context-input').value.trim(); if (raw) context = JSON.parse(raw); if (!context || typeof context !== 'object' || Array.isArray(context)) throw new Error('Context must be a JSON object.'); }
  catch (error) { addMessage('assistant', `Please fix the context JSON: ${error.message}`); return; }
  addMessage('user', message);
  const pending = addMessage('assistant', 'Preparing a plan for your request…');
  const trace = createTracePanel(pending.wrapper, pending.bubble);
  setRequestBusy(true);
  messageInput.value = '';
  try {
    const requestConversationId = conversationId;
    const data = await sendStream('/api/chat/stream', {message, context, conversation_id:requestConversationId}, trace.add);
    trace.setRunId(data.run_id);
    trace.finish(data.status || 'completed');
    pending.bubble.textContent = workflowPendingMessage(data);
    renderResult(pending.wrapper, data);
  } catch (error) {
    trace.add({event:'request_failed', message:error.message}); trace.finish('failed');
    showRequestRecovery(pending.wrapper, pending.wrapper.dataset.runId);
    pending.bubble.classList.add('error');
  } finally { setRequestBusy(false); if (!chatView.hidden && BuyerUI.nearBottom()) messageInput.focus(); }
});
initializeWorkspace();
