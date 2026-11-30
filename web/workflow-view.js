/* Optional workflow graph and technical trace presentation. */
function createTracePanel(wrapper, progressBubble = null, runId = '') {
  let panel = [...wrapper.querySelectorAll('.trace-panel')].find(existing => !runId || existing.dataset.runId === runId);
  if (!panel) {
    panel = document.createElement('section'); panel.className = 'trace-panel';
    const details = document.createElement('details');
    const summary = document.createElement('summary'); summary.textContent = 'Technical trace';
    const list = document.createElement('ol'); list.className = 'trace-list';
    details.append(summary, list); panel.appendChild(details); wrapper.appendChild(panel);
  }
  if (runId) panel.dataset.runId = runId;
  const summary = panel.querySelector('summary');
  const list = panel.querySelector('.trace-list');
  const updates = BuyerUI.progress(wrapper); updates.start();
  if (progressBubble) progressBubble.hidden = true;
  const disclosure = panel.querySelector('details');
  panel.pendingEvents ||= [];
  
  let eventCount = list.childElementCount + panel.pendingEvents.length;
  summary.textContent = `Technical trace · ${eventCount} events`;
  const labels = {
    workflow_started: 'Request received', workflow_resumed: 'Checkpoint resumed', workflow_paused: 'Waiting for buyer action', workflow_stopped: 'Workflow stopped', workflow_completed: 'Workflow completed', planning_started: 'Planning started',
    catalog_loaded: 'Agent catalog loaded', planner_llm_started: 'Planner model called', planner_llm_completed: 'Planner decision returned', planner_question_deferred_to_input_gate: 'Using the selected typed input gate', completed_steps_reused: 'Reusing completed step results',
    planner_llm_failed: 'Planner model failed', planner_validation_retry: 'Correcting workflow contract issues', planner_repair_started: 'Planner repair started', planner_repair_completed: 'Planner repair returned', planner_repair_failed: 'Planner repair failed', planner_validation_failed: 'Workflow still needs clarification', workflow_planned: 'Workflow plan created', workflow_replanned: 'Workflow replanned',
    agent_contract_rejected: 'Agent contract validation failed', policy_version_verified: 'SOP policy version verified', clarification_needed: 'Clarification needed',
    tool_started: 'Tool started', tool_completed: 'Tool completed', tool_failed: 'Tool failed', agent_model_started: 'Agent model call started', agent_model_completed: 'Agent model call completed', agent_model_failed: 'Agent model call failed',
    agent_started: 'Agent started', agent_completed: 'Agent completed', agent_retrying: 'Retrying agent', agent_failed: 'Agent failed',
    plan_review_started: 'Plan ready for human review', plan_approval_granted: 'Plan approved by buyer', plan_approval_declined: 'Plan rejected by buyer',
    approval_required: 'Waiting for agent approval', approval_granted: 'Agent approval granted', approval_declined: 'Agent approval declined', approval_not_required: 'No actionable result to approve',
    external_input_required: 'Waiting for requested input', external_input_received: 'Requested input received', external_input_available: 'Using supplied input',
    outcome_review_started: 'Checking whether the goal is complete', outcome_review_evidence_compacted: 'Preparing bounded evidence for goal review', outcome_review_completed: 'Goal review decision returned', outcome_review_failed: 'Goal review failed', outcome_review_validation_adjusted: 'Correcting an invalid review reference', workflow_outcome_assessed: 'Goal status assessed', workflow_replan_prepared: 'Preparing a revised workflow', approved_input_recovery_replanned: 'Rebuilding steps from a saved buyer approval', replan_checkpoint_required: 'Buyer decision · continue or stop', replan_checkpoint_approved: 'Buyer approved more work', user_clarification_required: 'Waiting for your clarification', user_clarification_received: 'Clarification received', planner_retry_requested: 'Retrying with saved workflow inputs', planner_retry_memory_refreshed: 'Restored verified approval from this conversation', planner_retried_with_confirmed_context: 'Retrying with saved buyer input', workflow_stopped_by_buyer: 'Request stopped by buyer',
    workflow_node_failed: 'Workflow step failed', failed_node_retry_started: 'Retrying failed step from checkpoint', workflow_replan_no_new_work: 'No additional agent work found',
    synthesis_started: 'Final response started', synthesis_evidence_compacted: 'Preparing bounded evidence for final response', synthesis_completed: 'Final response ready', synthesis_failed: 'Response synthesis failed',
    response_ready: 'Response ready', parallel_batch_started: 'Execution batch dispatched', fanout_joined: 'Parallel results joined', workflow_usage_summary: 'Workflow token and cost summary', request_failed: 'Request failed'
  };
  disclosure.ontoggle = () => { if (disclosure.open) flush(); };
  return {
    add(event) {
      if (event.run_id) { panel.dataset.runId = event.run_id; wrapper.dataset.runId = event.run_id; }
      updates.add(event);
      eventCount += 1;
      summary.textContent = `Technical trace · running · ${eventCount} events`;


      panel.pendingEvents.push(event);
      if (disclosure.open) flush();
    },
    finish(status) {
      updates.finish(status);
      if (progressBubble) progressBubble.hidden = false;
      summary.textContent = `Technical trace · ${eventCount} events`;
    },
    setRunId(value) { if (value) { panel.dataset.runId = value; wrapper.dataset.runId = value; } }
  };
  function flush() {
    const following = BuyerUI.nearBottom();
    for (const event of panel.pendingEvents.splice(0)) {
      const row = document.createElement('li'); row.className = 'trace-item';
      if (event.event?.endsWith('_failed') || event.event === 'agent_retrying' || event.event === 'tool_failed' || event.event === 'approval_declined' || event.event === 'request_failed') row.classList.add('failed');
      const time = document.createElement('span'); time.className = 'trace-time'; time.textContent = new Date(event.timestamp || Date.now()).toLocaleTimeString();
      const dot = document.createElement('span'); dot.className = 'trace-dot';
      const copy = document.createElement('span'); copy.className = 'trace-copy';
      const inputLabels = {
        confirmed_requirements: {external_input_required:'Buyer requirements needed', external_input_received:'Buyer requirements confirmed', external_input_available:'Using confirmed buyer requirements'},
      };
      const titleText = inputLabels[event.input_key]?.[event.event] || labels[event.event] || event.event || 'Workflow event';
      const title = document.createElement('strong'); title.textContent = titleText;
      const message = document.createElement('span'); message.textContent = ` · ${event.message || ''}`;
      copy.append(title, message);
      const usage = event.usage;
      const usageMeta = usage ? [
        usage.model_calls != null ? `${usage.model_calls} model calls` : null,
        usage.input_tokens != null ? `in ${usage.input_tokens} tokens` : null,
        usage.output_tokens != null ? `out ${usage.output_tokens} tokens` : null,
        usage.cached_input_tokens ? `${usage.cached_input_tokens} cached` : null,
        usage.total_tokens != null ? `${usage.total_tokens} total` : null,
        usage.input_cost_usd != null ? `input $${Number(usage.input_cost_usd).toFixed(8)}` : null,
        usage.output_cost_usd != null ? `output $${Number(usage.output_cost_usd).toFixed(8)}` : null,
        usage.estimated_cost_usd != null ? `est. $${Number(usage.estimated_cost_usd).toFixed(8)}` : (usage.input_tokens != null || usage.output_tokens != null ? 'cost rates not configured' : null),
        usage.by_model?.length ? usage.by_model.map(item => `${item.provider}/${item.model}: ${item.input_tokens ?? '—'} in / ${item.output_tokens ?? '—'} out · ${item.estimated_cost_usd != null ? `$${Number(item.estimated_cost_usd).toFixed(8)}` : 'cost unavailable'} · ${item.cumulative_latency_ms ?? item.latency_ms ?? '—'} ms`).join(' | ') : null,
      ].filter(Boolean).join(' / ') : null;
      const parallelMeta = event.event === 'parallel_batch_started'
        ? (event.parallel
          ? `parallel group ${String(event.parallel_group_id || '').slice(0, 8)} · ${event.parallel_group_size} tasks ready · concurrency cap ${event.concurrency_limit}`
          : (event.parallel_group_size > 1 ? `${event.parallel_group_size} tasks queued · concurrency cap ${event.concurrency_limit}` : 'single task · no parallel quote processing'))
        : (event.parallel_group_size > 1
          ? `${event.parallel ? 'parallel group' : 'queued group'} ${String(event.parallel_group_id || '').slice(0, 8)} · task ${event.parallel_index || '?'} of ${event.parallel_group_size} · cap ${event.concurrency_limit ?? '—'}`
          : null);
      const metricsMeta = [
        event.latency_ms != null ? `${event.latency_ms} ms` : null,
        event.latency_status === 'pending' ? 'latency pending' : event.latency_status === 'unavailable' ? 'latency unavailable' : null,
        event.provider || event.model ? `tokens ${event.input_tokens ?? '—'} in / ${event.output_tokens ?? '—'} out` : null,
        event.provider || event.model ? (event.estimated_cost_usd != null ? `est. $${Number(event.estimated_cost_usd).toFixed(8)}` : event.metrics_status === 'pending' ? 'usage pending' : event.metrics_status === 'cost_rate_unconfigured' ? 'cost rates not configured' : event.metrics_status === 'cost_unavailable' ? 'cost unavailable' : 'usage unavailable') : null,
      ].filter(Boolean).join(' · ');
      const meta = [event.provider, event.model, event.agent_name, event.tool_id, event.step_id, event.step_generation > 0 ? `re-evaluation ${event.step_generation}` : null, event.execution_wave ? `wave ${event.execution_wave}` : null, parallelMeta, event.attempt ? `attempt ${event.attempt}` : null, event.fan_out_index != null ? `quote processing item ${event.fan_out_index + 1}` : null, metricsMeta, usageMeta].filter(Boolean);
      if (meta.length) { const extra = document.createElement('small'); extra.className = 'trace-meta'; extra.textContent = meta.join(' · '); copy.appendChild(extra); }
      const traceDetails = {};
      for (const key of ['request', 'prompt', 'response', 'parsed_response', 'usage', 'error_type', 'error_message', 'latency_ms', 'latency_status', 'input_tokens', 'output_tokens', 'estimated_cost_usd', 'metrics_status', 'model_call_id', 'parallel', 'parallel_group_id', 'parallel_group_size', 'parallel_index', 'parallel_dispatched_count', 'concurrency_limit', 'tasks', 'step_generation', 'input_key', 'reason', 'evaluation_summary', 'changed_fields', 'invalidated_step_ids', 'revision_count', 'revision_limit']) {
        if (event[key] !== undefined) traceDetails[key] = event[key];
      }
      if (Object.keys(traceDetails).length) {
        const detail = BuyerUI.lazyDetails('Inspect request, response, and usage', () => traceDetails); detail.className = 'trace-detail';
        copy.appendChild(detail);
      }
      if (event.steps?.length) {
        const extra = document.createElement('pre'); extra.className = 'trace-extra';
        const namesById = new Map(event.steps.map(step => [step.step_id, step.agent_name]));
        extra.textContent = event.steps.map(step => `Stage ${step.execution_wave || '?'} · ${step.agent_name}${step.depends_on?.length ? ` after ${step.depends_on.map(id => namesById.get(id) || 'earlier work').join(', ')}` : ' · ready after plan approval'}${step.for_each ? ' · one task per item' : ''}${step.approved_input_provenance?.length ? ` · uses a result previously approved from ${step.approved_input_provenance.map(source => source.agent_name || 'an agent').join(', ')}` : ''}${step.rationale ? ` — ${step.rationale}` : ''}`).join('\n');
        copy.appendChild(extra);
      }
      row.append(time, dot, copy); list.appendChild(row); BuyerUI.scrollIfFollowing(following);
    }
  }
}
function renderWorkflowGraph(data) {
  const steps = data.plan || [];
  if (!steps.length) {
    if (data.status !== 'needs_clarification' && data.approval?.type !== 'clarification') return null;
    const section = document.createElement('section'); section.className = 'workflow-graph-card';
    const heading = document.createElement('div'); heading.className = 'workflow-graph-heading'; heading.textContent = 'Plan waiting for your answer';
    const note = document.createElement('div'); note.className = 'workflow-graph-note'; note.textContent = 'The planner needs one more detail before it can create an executable workflow. No agent has run yet.';
    const flow = document.createElement('div'); flow.className = 'planning-flow'; flow.setAttribute('aria-label', 'Workflow planning status');
    const question = data.approval?.question || data.clarification_question || data.answer || 'Additional input is required.';
    [
      {title:'Buyer requirement', detail:'Received'},
      {title:'Agent discovery and planning', detail:'Catalog reviewed; plan not finalized'},
      {title:'Waiting for your clarification', detail:question, className:'waiting'},
      {title:'Execution graph', detail:'Appears after clarification', className:'pending'},
    ].forEach(stage => {
      const node = document.createElement('div'); node.className = `planning-stage ${stage.className || ''}`.trim();
      const label = document.createElement('strong'); label.textContent = stage.title;
      const description = document.createElement('span'); description.textContent = stage.detail;
      node.append(label, description); flow.appendChild(node);
    });
    section.append(heading, note, flow); return section;
  }
  const stepById = new Map(steps.map(step => [step.step_id, step]));
  const waves = data.execution_waves?.length
    ? data.execution_waves
    : [...new Set(steps.map(step => Number(step.execution_wave || 1)))].sort((a, b) => a - b).map(wave => ({
        wave,
        step_ids: steps.filter(step => Number(step.execution_wave || 1) === wave).map(step => step.step_id),
        parallel_step_count: steps.filter(step => Number(step.execution_wave || 1) === wave).length,
        fan_out_steps: steps.filter(step => Number(step.execution_wave || 1) === wave && step.for_each).map(step => step.step_id),
      }));
  const nodeWidth = 204, nodeHeight = 78, gapX = 46, gapY = 18, top = 42, gateX = 18, gateWidth = 190;
  const maxRows = Math.max(1, ...waves.map(wave => wave.step_ids.length));
  const graphHeight = Math.max(150, top + maxRows * nodeHeight + (maxRows - 1) * gapY + 30);
  const waveStartX = gateX + gateWidth + gapX;
  const outcomeX = waveStartX + waves.length * (nodeWidth + gapX);
  const synthesisX = outcomeX + nodeWidth + gapX;
  const graphWidth = synthesisX + nodeWidth + 15;
  const positions = new Map();
  waves.forEach((wave, index) => {
    const x = waveStartX + index * (nodeWidth + gapX);
    const totalHeight = wave.step_ids.length * nodeHeight + Math.max(0, wave.step_ids.length - 1) * gapY;
    const startY = (graphHeight - totalHeight) / 2;
    wave.step_ids.forEach((stepId, row) => positions.set(stepId, {x, y:startY + row * (nodeHeight + gapY)}));
  });
  const section = document.createElement('section'); section.className = 'workflow-graph-card';
  const heading = document.createElement('div'); heading.className = 'workflow-graph-heading'; heading.textContent = !data.plan_approved && data.approval?.type === 'plan_approval' && data.approval?.replan ? 'Your updated plan' : !data.plan_approved && data.approval?.type === 'plan_approval' ? 'Your proposed plan' : 'Your workflow';
  const note = document.createElement('div'); note.className = 'workflow-graph-note';
  const usesEarlierApproval = steps.some(step => (step.approved_input_provenance || []).length > 0);
  note.textContent = 'We check the results after each stage. You will review any changes to the plan before new work begins.' + (usesEarlierApproval ? ' Steps labeled “Prior approved result” reuse an approval from this conversation.' : '');
  const scroller = document.createElement('div'); scroller.className = 'workflow-graph-scroll';
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'workflow-graph'); svg.setAttribute('viewBox', `0 0 ${graphWidth} ${graphHeight}`); svg.setAttribute('width', graphWidth); svg.setAttribute('height', graphHeight); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', 'Workflow graph with a buyer approval gate and execution waves');
  const defs = document.createElementNS(svg.namespaceURI, 'defs');
  const marker = document.createElementNS(svg.namespaceURI, 'marker');
  const markerId = `workflow-arrow-${String(data.run_id || 'graph').replace(/[^a-zA-Z0-9_-]/g, '')}-${Math.random().toString(36).slice(2, 7)}`;
  marker.setAttribute('id', markerId); marker.setAttribute('viewBox', '0 0 10 10'); marker.setAttribute('refX', '9'); marker.setAttribute('refY', '5'); marker.setAttribute('markerWidth', '7'); marker.setAttribute('markerHeight', '7'); marker.setAttribute('orient', 'auto-start-reverse');
  const arrow = document.createElementNS(svg.namespaceURI, 'path'); arrow.setAttribute('d', 'M 0 0 L 10 5 L 0 10 z'); arrow.setAttribute('fill', '#6f9299'); marker.appendChild(arrow); defs.appendChild(marker); svg.appendChild(defs);
  const gateY = (graphHeight - nodeHeight) / 2;
  const gateCenterY = gateY + nodeHeight / 2;
  const firstWave = waves.find(wave => wave.wave === 1) || waves[0];
  (firstWave?.step_ids || []).forEach(stepId => {
    const target = positions.get(stepId); if (!target) return;
    const path = document.createElementNS(svg.namespaceURI, 'path');
    const endY = target.y + nodeHeight / 2, midX = gateX + gateWidth + gapX / 2;
    path.setAttribute('d', `M ${gateX + gateWidth} ${gateCenterY} C ${midX} ${gateCenterY}, ${midX} ${endY}, ${target.x} ${endY}`);
    path.setAttribute('fill', 'none'); path.setAttribute('stroke', '#6f9299'); path.setAttribute('stroke-width', '1.8'); path.setAttribute('marker-end', `url(#${markerId})`); svg.appendChild(path);
  });
  steps.forEach(step => (step.depends_on || []).forEach(dependencyId => {
    const source = positions.get(dependencyId), target = positions.get(step.step_id); if (!source || !target) return;
    const path = document.createElementNS(svg.namespaceURI, 'path');
    const startY = source.y + nodeHeight / 2, endY = target.y + nodeHeight / 2;
    const midX = source.x + nodeWidth + (target.x - (source.x + nodeWidth)) / 2;
    path.setAttribute('d', `M ${source.x + nodeWidth} ${startY} C ${midX} ${startY}, ${midX} ${endY}, ${target.x} ${endY}`);
    path.setAttribute('fill', 'none'); path.setAttribute('stroke', '#6f9299'); path.setAttribute('stroke-width', '1.8'); path.setAttribute('marker-end', `url(#${markerId})`); svg.appendChild(path);
  }));
  const dependedOn = new Set(steps.flatMap(step => step.depends_on || []));
  const terminalSteps = steps.filter(step => !dependedOn.has(step.step_id));
  const addNode = (x, y, title, subtitle, footer, fill, stroke) => {
    const group = document.createElementNS(svg.namespaceURI, 'g');
    const rect = document.createElementNS(svg.namespaceURI, 'rect'); rect.setAttribute('x', x); rect.setAttribute('y', y); rect.setAttribute('width', nodeWidth); rect.setAttribute('height', nodeHeight); rect.setAttribute('rx', '10'); rect.setAttribute('fill', fill); rect.setAttribute('stroke', stroke); rect.setAttribute('stroke-width', '1.4'); group.appendChild(rect);
    [[title, y + 21, 12, '700'], [subtitle, y + 42, 11, '600'], [footer, y + 62, 9, '400']].forEach(([text, textY, size, weight]) => {
      const label = document.createElementNS(svg.namespaceURI, 'text'); label.setAttribute('x', x + 11); label.setAttribute('y', textY); label.setAttribute('font-size', size); label.setAttribute('font-weight', weight); label.setAttribute('fill', '#29434e'); label.textContent = String(text).slice(0, 30); group.appendChild(label);
    });
    svg.appendChild(group);
  };
  const planApproved = Boolean(data.plan_approved);
  addNode(gateX, gateY, planApproved ? 'Plan approved' : 'Your approval', planApproved ? 'Plan approved' : 'Review and approve plan', planApproved ? 'Approved before execution' : 'Execution blocked until approval', planApproved ? '#e9f7f5' : '#fff8ed', planApproved ? '#85c6bb' : '#d9b878');
  waves.forEach(wave => {
    const firstPosition = positions.get(wave.step_ids[0]); if (!firstPosition) return;
    const waveLabel = document.createElementNS(svg.namespaceURI, 'text'); waveLabel.setAttribute('x', firstPosition.x); waveLabel.setAttribute('y', 23); waveLabel.setAttribute('font-size', '11'); waveLabel.setAttribute('font-weight', '700'); waveLabel.setAttribute('fill', '#087e78');
    const waveMode = wave.parallel_step_count > 1 ? `${wave.parallel_step_count} concurrent steps` : (wave.fan_out_steps?.length ? 'quote processing' : 'next steps');
    waveLabel.textContent = `Stage ${wave.wave} · ${waveMode}`; svg.appendChild(waveLabel);
    wave.step_ids.forEach(stepId => {
      const step = stepById.get(stepId), position = positions.get(stepId); if (!step || !position) return;
      const agentName = BuyerUI.label(step.agent_id, step.agent?.name);
      const dependencyNames = (step.depends_on || []).map(id => stepById.get(id)?.agent?.name).filter(Boolean);
      const approvalMode = step.agent_id === 'award_advisor'
        ? 'Review supplier shortlist'
        : step.agent_id === 'rfp_policy_architect'
          ? 'Review final RFP'
          : step.agent?.approval_after_condition ? 'Conditional buyer approval' : 'Buyer approval before dependent work';
      const mode = step.agent?.approval_after ? approvalMode : step.agent?.input_gate ? 'Buyer input required' : (step.for_each ? 'One task per matched item' : (dependencyNames.length ? 'After ' + dependencyNames.join(', ') : 'Ready after plan approval'));
      const usesPriorApproval = (step.approved_input_provenance || []).length > 0;
      addNode(position.x, position.y, agentName, data.client_step_status?.[step.step_id] || (data.outputs?.[step.step_id] ? 'Results available' : usesPriorApproval ? 'Previously approved result' : 'Planned step'), mode, '#ffffff', '#b9d0d2');
    });
  });
  const outcomeY = (graphHeight - nodeHeight) / 2;
  const outcomeLabel = document.createElementNS(svg.namespaceURI, 'text'); outcomeLabel.setAttribute('x', outcomeX); outcomeLabel.setAttribute('y', 23); outcomeLabel.setAttribute('font-size', '11'); outcomeLabel.setAttribute('font-weight', '700'); outcomeLabel.setAttribute('fill', '#087e78'); outcomeLabel.textContent = 'Goal review'; svg.appendChild(outcomeLabel);
  terminalSteps.forEach(step => {
    const source = positions.get(step.step_id); if (!source) return;
    const path = document.createElementNS(svg.namespaceURI, 'path');
    const startY = source.y + nodeHeight / 2, endY = outcomeY + nodeHeight / 2;
    const midX = source.x + nodeWidth + (outcomeX - (source.x + nodeWidth)) / 2;
    path.setAttribute('d', `M ${source.x + nodeWidth} ${startY} C ${midX} ${startY}, ${midX} ${endY}, ${outcomeX} ${endY}`);
    path.setAttribute('fill', 'none'); path.setAttribute('stroke', '#6f9299'); path.setAttribute('stroke-width', '1.8'); path.setAttribute('marker-end', `url(#${markerId})`); svg.appendChild(path);
  });
  const outcomeToResponse = document.createElementNS(svg.namespaceURI, 'path');
  outcomeToResponse.setAttribute('d', `M ${outcomeX + nodeWidth} ${outcomeY + nodeHeight / 2} L ${synthesisX} ${outcomeY + nodeHeight / 2}`);
  outcomeToResponse.setAttribute('fill', 'none'); outcomeToResponse.setAttribute('stroke', '#6f9299'); outcomeToResponse.setAttribute('stroke-width', '1.8'); outcomeToResponse.setAttribute('marker-end', `url(#${markerId})`); svg.appendChild(outcomeToResponse);
  const replanLoop = document.createElementNS(svg.namespaceURI, 'path');
  const loopY = graphHeight - 8;
  replanLoop.setAttribute('d', `M ${outcomeX + nodeWidth / 2} ${outcomeY + nodeHeight} C ${outcomeX + nodeWidth / 2} ${loopY}, ${gateX + gateWidth / 2} ${loopY}, ${gateX + gateWidth / 2} ${gateY + nodeHeight}`);
  replanLoop.setAttribute('fill', 'none'); replanLoop.setAttribute('stroke', '#b47b2a'); replanLoop.setAttribute('stroke-width', '1.8'); replanLoop.setAttribute('stroke-dasharray', '5 4'); replanLoop.setAttribute('marker-end', `url(#${markerId})`); svg.appendChild(replanLoop);
  const replanLabel = document.createElementNS(svg.namespaceURI, 'text'); replanLabel.setAttribute('x', gateX + gateWidth + 8); replanLabel.setAttribute('y', graphHeight - 5); replanLabel.setAttribute('font-size', '9'); replanLabel.setAttribute('font-weight', '700'); replanLabel.setAttribute('fill', '#8c5b19'); replanLabel.textContent = 'REVIEW ANY CHANGES BEFORE CONTINUING'; svg.appendChild(replanLabel);
  const synthesisLabel = document.createElementNS(svg.namespaceURI, 'text'); synthesisLabel.setAttribute('x', synthesisX); synthesisLabel.setAttribute('y', 23); synthesisLabel.setAttribute('font-size', '11'); synthesisLabel.setAttribute('font-weight', '700'); synthesisLabel.setAttribute('fill', '#087e78'); synthesisLabel.textContent = 'Final response'; svg.appendChild(synthesisLabel);
  addNode(outcomeX, outcomeY, 'Review the outcome', 'Checks goal and criteria', 'Replan or ask buyer if open', '#fff8ed', '#d9b878');
  addNode(synthesisX, (graphHeight - nodeHeight) / 2, 'Your results', 'Grounded final answer', 'After required agent results', '#edf8f7', '#85c6bb');
  scroller.appendChild(svg); section.append(heading, note, scroller); return section;
}
