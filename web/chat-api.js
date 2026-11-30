/* Streaming requests, resume decisions and saved-state recovery. */
function requiresSavedDetailsRetry(data) {
  return data.approval?.type === 'clarification'
    && ['planner_validation', 'planner_failure', 'agent_failure'].includes(data.approval.origin);
}
function workflowPendingMessage(data) {
  const type = data.approval?.type;
  if (requiresSavedDetailsRetry(data)) return data.approval.origin === 'agent_failure'
    ? 'This step needs another attempt. Your details are saved.'
    : 'The plan needs another attempt. Your details are saved.';
  if (type === 'plan_approval') return data.approval?.replan ? 'Updated workflow awaiting your review.' : 'Your plan is ready to review.';
  if (type === 'clarification') return data.plan?.length ? 'I need your answer before I revise the remaining workflow.' : 'I need one more detail before I can draft the workflow.';
  if (type === 'workflow_continue') return 'Choose whether I should keep working toward the goal.';
  if (type === 'external_input') return 'Review the details below to continue.';
  if (data.approval_required) return data.approval?.agent_id === 'award_advisor' ? 'Your supplier comparison is ready.' : data.approval?.agent_id === 'rfp_policy_architect' ? 'Your RFP is ready to review.' : 'Your review is needed to continue.';
  if (data.status === 'cancelled') return 'Request stopped.';
  return data.answer ? 'Your results' : 'This request has finished.';
}
async function resumeDynamicWorkflow(runId, decision) {
  if (sendButton.disabled || recoveryLoading) return;
  const existingCard = [...chat.querySelectorAll('.result-card')].find(card => card.dataset.runId === runId);
  const savedWrapper = [...chat.querySelectorAll('.message.assistant')].find(item => item.dataset.runId === runId);
  if (existingCard?.dataset.resuming === 'true') return;
  let wrapper, progressBubble;
  if (existingCard) {
    wrapper = existingCard.parentElement;
    progressBubble = wrapper.querySelector('.bubble');
    existingCard.dataset.resuming = 'true';
    const plan = existingCard.querySelector('.workflow-disclosure'); if (plan) { plan.open = false; plan.querySelector('summary').textContent = 'View workflow and progress'; }
    const review = existingCard.querySelector('.approval-callout'); if (review) review.hidden = true;
    existingCard.querySelectorAll('button').forEach(button => { button.disabled = true; });
    const status = existingCard.querySelector('.status');
    if (status) status.textContent = 'Continuing';
    if (progressBubble) progressBubble.textContent = 'Continuing this workflow…';
  } else if (savedWrapper) {
    wrapper = savedWrapper; progressBubble = wrapper.querySelector('.bubble');
  } else {
    const pending = addMessage('assistant', 'Continuing your saved request…');
    wrapper = pending.wrapper;
    progressBubble = pending.bubble;
  }
  const resumeDecision = typeof decision === 'object' && decision !== null ? decision : {approved:Boolean(decision)};
  if (existingCard?.dataset.interruptId && !resumeDecision.retry_failed_task) {
    resumeDecision.expected_interrupt_id = existingCard.dataset.interruptId;
  }
  const trace = createTracePanel(wrapper, progressBubble, runId);
  setRequestBusy(true);
  try {
    const data = await sendStream('/api/chat/resume/stream', {run_id:runId, decision:resumeDecision, conversation_id:conversationId}, trace.add);
    trace.finish(data.status || 'completed');
    progressBubble.textContent = workflowPendingMessage(data);
    renderResult(wrapper, data);
  } catch (error) {
    trace.add({event:'request_failed', message:error.message}); trace.finish('failed');
    showRequestRecovery(wrapper, runId);
    progressBubble.classList.add('error');
    const status = wrapper.querySelector('.result-card .status');
    if (status) status.textContent = 'Retry needed';
  }
  finally {
    if (existingCard?.isConnected) {
      delete existingCard.dataset.resuming;
      if (!wrapper.querySelector('.recovery-actions')) {
        existingCard.querySelectorAll('button').forEach(button => { button.disabled = false; });
        const review = existingCard.querySelector('.approval-callout'); if (review) review.hidden = false;
      }
    }
    setRequestBusy(false);
  }
}
async function sendJson(path, payload) {
  const response = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error || 'The workflow could not be completed.'), {code:data.code});
  return data;
}
async function sendStream(path, payload, onTrace) {
  const response = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw Object.assign(new Error(data.error || `Request failed (${response.status}).`), {code:data.code});
  }
  if (!response.body) throw new Error('This browser does not support streamed workflow events.');
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let result = null;
  function consumeFrame(frame) {
    let eventName = 'message';
    const dataLines = [];
    for (const line of frame.split(/\r?\n/)) {
      if (line.startsWith('event:')) eventName = line.slice(6).trim();
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart());
    }
    if (!dataLines.length) return;
    const data = JSON.parse(dataLines.join('\n'));
    if (eventName === 'trace') onTrace(data);
    else if (eventName === 'result') result = data.data;
    else if (eventName === 'error') throw Object.assign(new Error(data.message || 'Workflow stream failed.'), {code:data.code});
  }
  while (true) {
    const {value, done} = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), {stream:!done});
    let boundary;
    while ((boundary = buffer.indexOf('\n\n')) >= 0) {
      consumeFrame(buffer.slice(0, boundary));
      buffer = buffer.slice(boundary + 2);
    }
    if (done) break;
  }
  if (buffer.trim()) consumeFrame(buffer);
  if (!result) throw new Error('Workflow stream ended before returning a result.');
  return result;
}
function showRequestRecovery(wrapper, runId) {
  wrapper.querySelector('.recovery-actions')?.remove();
  wrapper.querySelector('.bubble').textContent = 'The connection was interrupted. Check saved progress before continuing; your last action may already have been received.';
  const actions = BuyerUI.element('div', 'recovery-actions');
  const recover = BuyerUI.element('button', 'send', 'Check saved progress'); recover.type = 'button';
  recover.onclick = () => runId ? recoverRun(runId, wrapper) : restoreConversation();
  actions.append(recover); wrapper.append(actions);
}
