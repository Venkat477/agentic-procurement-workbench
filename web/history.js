/* History requests use selection generations so late responses cannot replace current work. */
let historyGeneration = 0, runsGeneration = 0, traceGeneration = 0, recoveryGeneration = 0;
let selectedHistoryRun = '', selectedHistoryConversation = '', recoveryLoading = false;
let traceCopyGeneration = 0;
const traceCopyId = document.getElementById('trace-copy-conversation-id');
const traceCopyButton = document.getElementById('history-copy-trace');
const traceCopyStatus = document.getElementById('trace-copy-status');
const traceCopyFallback = document.getElementById('trace-copy-fallback');
const traceCopyText = document.getElementById('trace-copy-text');
function resetTraceCopy(id = traceCopyId.value) {
  ++traceCopyGeneration; traceCopyId.value = id;
  traceCopyButton.disabled = !id.trim(); traceCopyButton.textContent = 'Copy entire conversation trace';
  traceCopyStatus.textContent = ''; traceCopyFallback.hidden = true; traceCopyText.value = '';
}
async function copyConversationTrace() {
  const id = traceCopyId.value.trim();
  if (!id || traceCopyButton.disabled) return;
  const generation = ++traceCopyGeneration;
  const current = () => generation === traceCopyGeneration && traceCopyId.value.trim() === id;
  traceCopyButton.disabled = true; traceCopyButton.textContent = 'Copying…';
  traceCopyStatus.textContent = 'Loading every saved run and event…';
  traceCopyFallback.hidden = true; traceCopyText.value = '';
  try {
    const trace = await BuyerUI.get(`/api/traces/export?conversation_id=${encodeURIComponent(id)}`);
    if (!current()) return;
    if (trace.conversation_id !== id || !Array.isArray(trace.runs)) throw new Error('The returned trace does not match this conversation.');
    const text = JSON.stringify(trace, null, 2);
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable');
      await navigator.clipboard.writeText(text);
      if (current()) traceCopyStatus.textContent = `Copied ${trace.run_count} runs and ${trace.event_count} events for ${id}. Includes everything saved at export time.`;
    } catch {
      if (!current()) return;
      traceCopyFallback.hidden = false; traceCopyText.value = text; traceCopyText.focus(); traceCopyText.select();
      traceCopyStatus.textContent = 'Clipboard access is unavailable. Press Ctrl+C or Command+C to copy the selected full trace below.';
    }
  } catch (error) {
    if (current()) traceCopyStatus.textContent = error.message === 'Not found'
      ? 'This server needs to restart before full trace export is available. Restart the local app and reload this page.'
      : `Could not copy the trace: ${error.message} Check the conversation ID and try again.`;
  } finally {
    if (current()) { traceCopyButton.disabled = false; traceCopyButton.textContent = 'Copy entire conversation trace'; }
  }
}
async function loadTraceHistory(preferredConversationId) {
  const generation = ++historyGeneration; ++runsGeneration; ++traceGeneration;
  historyStatus.textContent = 'Loading…';
  try {
    const data = await BuyerUI.get('/api/traces/conversations');
    if (generation !== historyGeneration) return;
    const conversations = data.conversations || [];
    historyConversation.replaceChildren();
    for (const conversation of conversations) {
      const option = BuyerUI.element('option', '', `${(conversation.title || 'Procurement conversation').slice(0, 72)} · ${conversation.run_count} requests`);
      option.value = conversation.conversation_id; historyConversation.append(option);
    }
    if (!conversations.length) {
      selectedHistoryConversation = ''; resetTraceCopy('');
      showHistoryEmpty(historyRuns, 'No saved requests yet.'); showHistoryEmpty(historyDetail, 'Your request history will appear here.');
      historyStatus.textContent = 'No history yet'; return;
    }
    const preferred = selectedHistoryConversation || preferredConversationId;
    const selected = conversations.some(item => item.conversation_id === preferred) ? preferred : conversations[0].conversation_id;
    historyConversation.value = selected; historyStatus.textContent = `${conversations.length} conversations`;
    await loadConversationRuns(selected);
  } catch (error) { if (generation === historyGeneration) { historyStatus.textContent = error.message; showHistoryEmpty(historyRuns, 'Could not load history. Use Refresh to try again.'); } }
}
async function loadConversationRuns(id) {
  const generation = ++runsGeneration; ++traceGeneration;
  if (!id) return;
  const prior = selectedHistoryConversation === id ? selectedHistoryRun : '';
  selectedHistoryConversation = id;
  resetTraceCopy(id);
  showHistoryEmpty(historyRuns, 'Loading requests…'); if (!prior) showHistoryEmpty(historyDetail, 'Select a request to inspect its events.');
  try {
    const data = await BuyerUI.get(`/api/traces/runs?conversation_id=${encodeURIComponent(id)}`);
    if (generation !== runsGeneration) return;
    historyRuns.replaceChildren(); const runs = data.runs || [];
    if (!runs.length) { showHistoryEmpty(historyRuns, 'No requests in this conversation yet.'); return; }
    const selected = runs.find(run => run.run_id === prior) || runs[0];
    for (const run of runs) {
      const button = BuyerUI.element('button', 'history-run'); button.type = 'button'; button.dataset.runId = run.run_id;
      button.append(BuyerUI.element('strong', '', (run.requirement || 'Procurement request').slice(0, 125)),
        BuyerUI.element('small', '', `${run.status} · ${formatTimestamp(run.created_at)} · ${run.event_count} events`));
      button.onclick = () => {
        selectedHistoryRun = run.run_id;
        historyRuns.querySelectorAll('.history-run').forEach(item => item.classList.toggle('selected', item === button));
        loadRunTrace(run);
      };
      historyRuns.append(button);
      if (run.run_id === selected.run_id) button.classList.add('selected');
    }
    selectedHistoryRun = selected.run_id; await loadRunTrace(selected);
  } catch (error) { if (generation === runsGeneration) showHistoryEmpty(historyRuns, error.message); }
}
async function loadRunTrace(run) {
  const generation = ++traceGeneration;
  const key = `${run.run_id}:${run.updated_at}:${run.event_count}`;
  if (historyDetail.dataset.loadedKey === key && historyDetail.querySelector('.history-event')) return;
  delete historyDetail.dataset.loadedKey;
  showHistoryEmpty(historyDetail, 'Loading event summaries…');
  try {
    const [page, snapshot] = await Promise.all([
      BuyerUI.get(`/api/traces/events?summary=1&run_id=${encodeURIComponent(run.run_id)}`),
      BuyerUI.get(`/api/traces/run?run_id=${encodeURIComponent(run.run_id)}`),
    ]);
    if (generation !== traceGeneration) return;
    const heading = BuyerUI.element('div', 'history-run-heading');
    heading.append(BuyerUI.element('h3', '', run.requirement || 'Procurement request'),
      BuyerUI.element('p', '', `${snapshot.run.status} · ${run.event_count} events · ${run.run_id}`));
    const reopen = BuyerUI.element('button', 'sample', 'Open saved progress in Chat'); reopen.type = 'button';
    reopen.onclick = () => openSavedRun(run); heading.append(reopen);
    const list = BuyerUI.element('div');
    const more = BuyerUI.element('button', 'sample', 'Load more events'); more.type = 'button'; let cursor = null;
    const appendPage = data => {
      for (const event of data.events || []) {
        const row = BuyerUI.element('article', 'history-event');
        const title = BuyerUI.element('div', 'history-event-title');
        title.append(BuyerUI.element('strong', '', (event.event || event.kind || 'Event').replaceAll('_', ' ')), BuyerUI.element('time', '', formatTimestamp(event.timestamp)));
        const metrics = [event.agent_name, event.model, event.latency_ms != null ? `${event.latency_ms} ms` : null,
          event.model ? `${event.input_tokens ?? '—'} input / ${event.output_tokens ?? '—'} output tokens` : null,
          event.model ? event.estimated_cost_usd != null ? `$${Number(event.estimated_cost_usd).toFixed(8)}` : 'Cost unavailable' : null].filter(Boolean);
        row.append(title, BuyerUI.element('small', 'trace-meta', metrics.join(' · ')),
          BuyerUI.lazyDetails('Inspect event payload', () => BuyerUI.get(`/api/traces/event?run_id=${encodeURIComponent(run.run_id)}&event_id=${event.event_id}`)));
        list.append(row);
      }
      cursor = data.next_after; more.hidden = cursor == null;
    };
    more.onclick = async () => {
      if (more.disabled) return; more.disabled = true; more.textContent = 'Loading…';
      try {
        const data = await BuyerUI.get(`/api/traces/events?summary=1&run_id=${encodeURIComponent(run.run_id)}&after=${cursor}`);
        if (generation === traceGeneration) appendPage(data);
      } catch { more.textContent = 'Try loading more again'; }
      finally { more.disabled = false; if (more.textContent === 'Loading…') more.textContent = 'Load more events'; }
    };
    appendPage(page); historyDetail.replaceChildren(heading, list, more); historyDetail.dataset.loadedKey = key;
  } catch (error) { if (generation === traceGeneration) showHistoryEmpty(historyDetail, error.message); }
}
function showSavedSnapshot(snapshot, wrapper = null) {
  const {run, result} = snapshot;
  if (!wrapper) {
    wrapper = [...chat.querySelectorAll('.message.assistant')].find(item => item.dataset.runId === run.run_id);
    if (!wrapper) { addMessage('user', run.requirement || 'Saved request'); wrapper = addMessage('assistant', 'Your saved progress').wrapper; }
  }
  wrapper.dataset.runId = run.run_id;
  wrapper.querySelector('.recovery-actions')?.remove();
  if (result) {
    wrapper.querySelector('.bubble').textContent = workflowPendingMessage(result);
    wrapper.querySelector('.bubble').classList.remove('error'); renderResult(wrapper, result); return wrapper;
  }
  wrapper.querySelector('.result-card')?.remove();
  const bubble = wrapper.querySelector('.bubble');
  bubble.textContent = run.status === 'running' ? 'This request has not returned a new result yet. Check for updates to continue from saved progress.'
    : snapshot.retryable ? 'This request was interrupted. You can retry the unfinished work using your saved details.'
    : 'This request needs attention. Check for updates or open its technical details before starting again.';
  const actions = BuyerUI.element('div', 'recovery-actions');
  if (snapshot.retryable) {
    const retry = BuyerUI.element('button', 'send', 'Retry with saved details'); retry.type = 'button';
    retry.onclick = () => resumeDynamicWorkflow(run.run_id, {retry_failed_task:true}); actions.append(retry);
  }
  const refresh = BuyerUI.element('button', 'sample', 'Check for updates'); refresh.type = 'button';
  refresh.onclick = () => recoverRun(run.run_id, wrapper); actions.append(refresh);
  const inspect = BuyerUI.element('button', 'sample', 'Technical details'); inspect.type = 'button';
  inspect.onclick = () => { selectedHistoryConversation = run.conversation_id; selectedHistoryRun = run.run_id; setView('history'); };
  actions.append(inspect); wrapper.append(actions); return wrapper;
}
async function recoverRun(runId, wrapper) {
  if (sendButton.disabled) return;
  const expectedConversation = conversationId;
  const actions = wrapper.querySelector('.recovery-actions'); actions?.querySelectorAll('button').forEach(b => b.disabled = true);
  try {
    const snapshot = await BuyerUI.get(`/api/traces/run?run_id=${encodeURIComponent(runId)}`);
    if (expectedConversation !== conversationId || sendButton.disabled || !wrapper.isConnected) return;
    showSavedSnapshot(snapshot, wrapper);
  } catch {
    wrapper.querySelector('.bubble').textContent = 'Saved progress could not be loaded. Try checking again when the connection is available.';
  } finally { actions?.querySelectorAll('button').forEach(b => b.disabled = false); }
}
async function openSavedRun(run) {
  if (sendButton.disabled || recoveryLoading) return;
  const generation = ++recoveryGeneration; recoveryLoading = true;
  try {
    const snapshot = await BuyerUI.get(`/api/traces/run?run_id=${encodeURIComponent(run.run_id)}`);
    if (generation !== recoveryGeneration || sendButton.disabled) return;
    if (conversationId !== run.conversation_id) chat.replaceChildren();
    conversationId = run.conversation_id;
    try { localStorage.setItem('procurement-conversation-id', conversationId); } catch {}
    setView('chat'); showSavedSnapshot(snapshot);
  } catch { historyStatus.textContent = 'Could not open saved progress. Please try again.'; }
  finally { recoveryLoading = false; }
}
async function restoreConversation() {
  const generation = ++recoveryGeneration, id = conversationId;
  recoveryLoading = true; setRequestBusy(true); const banner = document.getElementById('recovery-status');
  banner.hidden = false; banner.textContent = 'Checking for saved requests…';
  try {
    const {runs = []} = await BuyerUI.get(`/api/traces/runs?conversation_id=${encodeURIComponent(id)}`);
    // Restore the latest requests plus every pending review; never silently hide an older pending action.
    const selected = runs.filter((run, i) => i < 3 || String(run.status || '').startsWith('awaiting_'));
    const settled = await Promise.allSettled(selected.map(run => BuyerUI.get(`/api/traces/run?run_id=${encodeURIComponent(run.run_id)}`)));
    if (generation !== recoveryGeneration || conversationId !== id) return;
    let failed = 0;
    for (const record of settled.reverse()) {
      if (record.status === 'fulfilled') showSavedSnapshot(record.value); else failed++;
    }
    if (failed) {
      banner.textContent = 'Some saved requests could not be loaded. ';
      const retry = BuyerUI.element('button', 'sample', 'Try again'); retry.type = 'button'; retry.onclick = restoreConversation; banner.append(retry);
    } else { banner.hidden = !runs.length; banner.textContent = runs.length > selected.length ? 'Recent requests restored. Older requests are available in History.' : 'Your saved progress has been restored.'; }
  } catch {
    banner.textContent = 'Could not load saved requests. ';
    const retry = BuyerUI.element('button', 'sample', 'Try again'); retry.type = 'button'; retry.onclick = restoreConversation; banner.append(retry);
  } finally { if (generation === recoveryGeneration) { recoveryLoading = false; setRequestBusy(false); } }
}

async function initializeWorkspace() {
  setRequestBusy(true);
  const banner = document.getElementById('recovery-status'); banner.hidden = false; banner.textContent = 'Opening your workspace…';
  try {
    const health = await BuyerUI.get('/api/health');
    if (health.ui_api_version !== 2) {
      banner.textContent = 'This update needs the local app to restart. Ask the workspace owner to restart it, then reload this page. Your saved requests are unchanged.';
      return;
    }
    await restoreConversation();
  } catch {
    banner.textContent = 'Could not connect to the workspace. ';
    const retry = BuyerUI.element('button', 'sample', 'Try again'); retry.type = 'button'; retry.onclick = initializeWorkspace; banner.append(retry);
  }
}
