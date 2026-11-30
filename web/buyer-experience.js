/* Buyer-facing presentation. No planning, qualification, or approval decisions live here. */
const BuyerUI = (() => {
  const labels = {
    sop_requirements_analyst: 'Review purchasing requirements',
    vendor_discovery_history_analyst: 'Find suppliers and available quotes',
    vendor_quote_file_extractor: 'Read supplier quotes',
    compliance_tco_evaluator: 'Compare requirements and costs',
    award_advisor: 'Prepare supplier shortlist',
    rfp_policy_architect: 'Prepare the request for proposal (RFP)',
    supplier_outreach_coordinator: 'Distribute the approved RFP',
    procurement_requirements_researcher: 'Research and confirm your requirements',
    procurement_supplier_researcher: 'Find potential suppliers and review recipients',
    procurement_rfp_author: 'Prepare the final request for proposals',
    procurement_rfp_distribution: 'Distribute the approved RFP',
    procurement_spend_analyst: 'Review previous purchasing costs',
  };
  function text(value) {
    return String(value || '').replace(/\bHITL\b/g, 'Your review').replace(/\bSOPs?\b/g, 'purchasing policy')
      .replace(/\bTCO\b/g, 'total cost').replace(/\bLLM\b/g, 'assistant')
      .replace(/\bcheckpoint\b/gi, 'saved progress').replace(/\bfan-out\b/gi, 'parallel work');
  }
  function label(id, fallback) { return labels[id] || text(fallback) || 'Process your request'; }
  function element(tag, className, copy) {
    const node = document.createElement(tag); if (className) node.className = className;
    if (copy != null) node.textContent = copy; return node;
  }
  async function get(path) {
    const response = await fetch(path);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not load saved information.');
    return data;
  }
  function lazyDetails(title, load, format = value => JSON.stringify(value, null, 2)) {
    const details = element('details'); const summary = element('summary', '', title);
    const body = element('div'); details.append(summary, body); let loaded = false, pending = false;
    const render = async () => {
      if (!details.open || loaded || pending) return;
      pending = true; body.textContent = 'Loading…';
      try { const value = await load(); body.replaceChildren(element('pre', '', format(value))); loaded = true; }
      catch { body.replaceChildren(element('p', 'error', 'This information could not be loaded.'));
        const retry = element('button', 'sample', 'Try again'); retry.type = 'button'; retry.onclick = render; body.append(retry); }
      finally { pending = false; }
    };
    details.addEventListener('toggle', render); return details;
  }
  function nearBottom() { return chat.scrollHeight - chat.clientHeight - chat.scrollTop < 100; }
  function scrollIfFollowing(following) { if (following) chat.scrollTop = chat.scrollHeight; }
  function summary(id, result, inputConfirmed = false) {
    if (!result || typeof result !== 'object') return '';
    const number = value => Number.isFinite(value) ? value : null;
    if (id === 'procurement_requirements_researcher') return `${inputConfirmed ? 'Your details are confirmed and saved.' : `Requirements ready for confirmation. ${result.missing_requirements?.length ?? 0} missing details to answer.`} ${result.research_complete === false ? 'Compliance research remains unresolved and must be resolved before final RFP approval.' : 'Review the proposed requirements and sources.'}`;
    if (id === 'procurement_supplier_researcher') return `${result.candidates?.length ?? 0} potential suppliers found. Review their contacts and outstanding evidence; qualification is still pending.`;
    if (id === 'procurement_rfp_author') return result.requires_buyer_approval ? `RFP prepared for ${result.selected_suppliers?.length ?? 0} recipients. Review the document before approving simulated distribution.` : 'More evidence is needed before the RFP can be approved.';
    if (id === 'sop_requirements_analyst') {
      if (inputConfirmed) return 'Purchasing policy checked. Your details are confirmed and saved.';
      const missing = result.missing_requirements?.length;
      return missing ? `Purchasing policy checked. ${missing} details need your confirmation.` : 'Purchasing policy checked. Review the proposed requirements before we continue.';
    }
    if (id === 'vendor_discovery_history_analyst') {
      return `${number(result.supplier_count) ?? 'Available'} suppliers found · ${number(result.quote_file_count) ?? 'available'} quotes to review. These suppliers have not yet been qualified.`;
    }
    if (id === 'vendor_quote_file_extractor') {
      const values = [result.ram_gb != null ? `${result.ram_gb} GB RAM` : null, result.ssd_tb != null ? `${result.ssd_tb} TB SSD` : null,
        result.lead_time_days != null ? `${result.lead_time_days} day delivery` : null].filter(Boolean);
      return `${result.vendor || 'Supplier quote'}${values.length ? ': ' + values.join(' · ') : ': quote information read'}. Qualification is still pending.`;
    }
    if (id === 'compliance_tco_evaluator') {
      return `${number(result.quote_count_evaluated) ?? 'Available'} quotes compared. ${number(result.award_ready_count) ?? 'See the comparison for'} fully qualified suppliers${number(result.unresolved_quote_count) != null ? `; ${result.unresolved_quote_count} quotes need more evidence` : ''}. Shortlist review follows.`;
    }
    if (id === 'award_advisor') return `${number(result.shortlisted_count) ?? result.shortlisted_suppliers?.length ?? 0} suppliers shortlisted from ${number(result.quote_count_evaluated) ?? 'the available'} quotes. ${result.shortlisted_suppliers?.map(s => s.vendor).filter(Boolean).join(', ') || 'Review the exclusions and next steps.'}`;
    if (id === 'rfp_policy_architect') return `RFP draft prepared for ${result.selected_suppliers?.length ?? result.document?.invited_suppliers?.length ?? 'the selected'} suppliers. Your approval is required before distribution.`;
    if (['supplier_outreach_coordinator', 'procurement_rfp_distribution'].includes(id)) {
      const simulated = result.channel === 'local_demo' || result.dispatch_status === 'simulated_not_sent';
      return simulated ? `Simulated distribution ${result.distribution_complete === true ? 'recorded' : 'incomplete'}. No supplier emails were sent.` : 'Distribution results received. Checking recipient receipts before confirming completion.';
    }
    // Unknown capabilities never turn arbitrary supplier text into a progress claim.
    return 'Results received. Checking them against your request.';
  }
  function progress(wrapper) {
    if (wrapper.buyerProgress) return wrapper.buyerProgress;
    const panel = element('section', 'buyer-progress'); panel.setAttribute('aria-label', 'Request progress');
    const heading = element('strong', '', 'Working on your request');
    const current = element('p', 'progress-current', 'Preparing your plan…'); current.setAttribute('role', 'status'); current.setAttribute('aria-live', 'polite');
    const list = element('ol', 'buyer-steps');
    panel.append(heading, current, list); wrapper.insertBefore(panel, wrapper.querySelector('.trace-panel'));
    const steps = new Map(); let started = Date.now(); let timer = null;
    const stepFor = event => {
      const id = event.step_id || event.agent_id; if (!id) return null;
      const generation = event.step_generation || 0; let step = steps.get(id);
      if (step && generation < step.generation) return null;
      if (!step || generation > step.generation) {
        const row = element('li', 'buyer-step'); const name = element('strong', '', label(event.agent_id, event.agent_name));
        const state = element('span', 'step-state', 'Waiting'); const detail = element('p', 'step-output');
        row.append(name, state, detail);
        if (step) step.row.replaceWith(row); else list.appendChild(row);
        step = {row, name, state, detail, generation, agentId: event.agent_id, response: null, inputConfirmed: false, done: new Set(), expected: null, failed: new Set()}; steps.set(id, step);
      }
      return step;
    };
    const api = {
      panel,
      start() {
        panel.hidden = false; panel.dataset.state = 'running'; heading.textContent = 'Working on your request'; started = Date.now();
        clearInterval(timer); timer = setInterval(() => {
          const seconds = Math.round((Date.now() - started) / 1000);
          heading.textContent = seconds >= 20 ? `Working on your request · ${seconds}s` : 'Working on your request';
        }, 1000);
      },
      add(event) {
        const following = nearBottom();
        if (event.event === 'plan_approval_granted' && wrapper.workflowData) {
          wrapper.workflowData.plan_approved = true; wrapper.refreshGraph?.();
        }
        if (event.event === 'parallel_batch_started') {
          const groups = new Map();
          for (const task of event.tasks || []) { const key = task.step_id; const g = groups.get(key) || {task, count:0}; g.count++; groups.set(key, g); }
          for (const {task, count} of groups.values()) { const step = stepFor(task); if (step) step.expected = count; }
        }
        if (['agent_started', 'agent_completed', 'agent_failed', 'agent_retrying'].includes(event.event)) {
          const step = stepFor(event);
          if (step) {
            const item = event.fan_out_index ?? 'single';
            if (event.event === 'agent_completed') { step.done.add(item); step.failed.delete(item); step.response = event.response; step.detail.textContent = summary(event.agent_id, step.response, step.inputConfirmed); }
            if (event.event === 'agent_failed') step.failed.add(item);
            const multiple = event.fan_out_index != null;
            const all = !multiple ? step.done.has('single') : step.expected != null && step.done.size === step.expected;
            step.state.textContent = event.event === 'agent_retrying' ? 'Trying again' : step.failed.size ? 'Needs attention'
              : multiple ? `${step.done.size}${step.expected != null ? ' of ' + step.expected : ''} quotes read` : all ? 'Done' : 'In progress';
            step.row.dataset.state = step.failed.size ? 'error' : all ? 'done' : 'running';
            current.textContent = all ? `${step.name.textContent}: results ready for review.` : `${step.name.textContent}…`;
            if (wrapper.workflowData) { wrapper.workflowData.client_step_status ||= {}; wrapper.workflowData.client_step_status[event.step_id] = step.state.textContent; wrapper.refreshGraph?.(); }
            for (const item of wrapper.querySelectorAll('.plan [data-step-id]')) {
              if (item.dataset.stepId === event.step_id) { const state = item.querySelector('.plan-state'); if (state) state.textContent = step.state.textContent; }
            }
          }
        }
        if (event.event === 'external_input_received') {
          const step = steps.get(event.step_id || event.agent_id);
          if (step && (event.step_generation == null || event.step_generation === step.generation)) {
            step.inputConfirmed = true;
            step.detail.textContent = summary(step.agentId, step.response, true);
          }
        }
        const messages = {
          planning_started: 'Preparing a plan for your request…', planner_llm_started: 'Working out the steps needed to reach your goal…',
          workflow_planned: 'Your plan is ready. Preparing it for your review…',
          plan_approval_granted: 'Plan approved. Starting the work…', external_input_received: 'Your details have been saved. Continuing…',
          outcome_review_started: 'Checking the results and what needs to happen next…',
          workflow_replan_prepared: 'Updating the plan based on the results. You will review any changed steps.',
          synthesis_started: 'Preparing your results and next steps…',
        };
        if (messages[event.event]) current.textContent = messages[event.event];
        scrollIfFollowing(following);
      },
      finish(status) {
        clearInterval(timer); timer = null; panel.dataset.state = status === 'failed' ? 'error' : 'paused';
        heading.textContent = status === 'completed' ? 'Work completed' : status === 'failed' ? 'Progress saved where available' : status === 'cancelled' ? 'Request stopped' : 'Ready for your review';
        current.textContent = status === 'failed' ? 'Check saved progress below before continuing.' : status === 'completed' ? 'Review the outcome below.' : status === 'cancelled' ? 'No further work will run.' : 'Your next action is shown below.';
        // Keep outcomes available, without making the approval card compete with the timeline.
        if (!steps.size) panel.hidden = true;
      },
    };
    wrapper.buyerProgress = api; return api;
  }
  return {text, label, element, get, lazyDetails, nearBottom, scrollIfFollowing, progress, summary};
})();

function readableValue(value) {
  if (value == null) return 'Not provided';
  if (Array.isArray(value)) return value.map(readableValue).join('; ');
  if (typeof value === 'object') return Object.entries(value).map(([key, child]) => `${requirementLabel(key)}: ${readableValue(child)}`).join('; ');
  return typeof value === 'boolean' ? value ? 'Yes' : 'No' : BuyerUI.text(value);
}
function renderReadableResult(result) {
  const list = BuyerUI.element('dl', 'readable-result');
  for (const [key, value] of Object.entries(result)) {
    list.append(BuyerUI.element('dt', '', requirementLabel(key)), BuyerUI.element('dd', '', readableValue(value)));
  }
  return list;
}
