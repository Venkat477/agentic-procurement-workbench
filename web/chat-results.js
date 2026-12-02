/* Buyer results, comparisons and approval cards. */
function renderQualificationChecklist(checklist) {
  if (!checklist?.rows?.length || !checklist?.criteria?.length) return null;
  const panel = document.createElement('details'); panel.className = 'qualification-checklist';
  const heading = document.createElement('summary'); heading.textContent = `Compare all ${checklist.rows.length} quotes by requirement`;
  const hint = document.createElement('p'); hint.textContent = 'Pass meets this check only. Review means evidence is missing, ambiguous, or does not establish a match. Scroll across to see every requirement.';
  const scroll = document.createElement('div'); scroll.className = 'qualification-scroll'; scroll.tabIndex = 0;
  scroll.setAttribute('role', 'region'); scroll.setAttribute('aria-label', 'Vendor qualification checklist');
  const table = document.createElement('table'); table.className = 'qualification-table';
  const caption = document.createElement('caption'); caption.textContent = 'Quoted values against your confirmed requirements'; table.appendChild(caption);
  const thead = document.createElement('thead'), headers = document.createElement('tr');
  for (const criterion of [{label:'Supplier / outcome'}, ...checklist.criteria]) {
    const cell = document.createElement('th'); cell.scope = 'col'; cell.textContent = criterion.label;
    if (criterion.required != null) { const required = document.createElement('small'); required.textContent = String(criterion.required); cell.appendChild(required); }
    headers.appendChild(cell);
  }
  thead.appendChild(headers); table.appendChild(thead);
  const body = document.createElement('tbody');
  for (const vendor of checklist.rows) {
    const row = document.createElement('tr'), name = document.createElement('th'); name.scope = 'row'; name.textContent = vendor.vendor || 'Unknown supplier';
    const outcome = document.createElement('small'); outcome.textContent = vendor.shortlisted ? 'Qualified · shortlisted' : vendor.qualified ? 'Qualified · outside shortlist limit' : 'Not fully qualified'; name.appendChild(outcome);
    if (vendor.citation) { const citation = document.createElement('small'); citation.textContent = 'Source: ' + vendor.citation; name.appendChild(citation); }
    row.appendChild(name);
    for (const criterion of checklist.criteria) {
      const check = vendor.checks?.[criterion.id] || {}, cell = document.createElement('td');
      const status = ['pass', 'fail', 'review'].includes(check.status) ? check.status : 'review';
      const label = document.createElement('strong'); label.className = 'qualification-' + status; label.textContent = {pass:'Pass', fail:'Fail', review:'Review'}[status];
      const value = document.createElement('div'); value.textContent = check.value == null ? 'Not stated' : String(check.value);
      cell.append(label, value);
      if (check.detail) { const detail = document.createElement('small'); detail.textContent = check.detail; cell.appendChild(detail); }
      row.appendChild(cell);
    }
    body.appendChild(row);
  }
  table.appendChild(body); scroll.appendChild(table); panel.append(heading, hint, scroll); return panel;
}

function approvalResultPresentation(agentId, result) {
  if (!result || typeof result !== 'object') return null;
  const lines = [];
  const detailLines = [];
  const amount = (value, currency) => value == null ? 'not stated' : (currency ? currency + ' ' : '') + Number(value).toLocaleString(undefined, {maximumFractionDigits: 2});
  if (agentId === 'award_advisor') {
    lines.push('Quotes evaluated: ' + (result.quote_count_evaluated ?? 0));
    const ram = result.qualification_checklist?.ram_summary;
    if (ram?.minimum_gb != null) lines.push(`RAM minimum ${ram.minimum_gb} GB: ${ram.pass} meet it, ${ram.fail} are below it, ${ram.review} have no stated RAM. Meeting RAM alone does not mean a quote qualifies.`);
    lines.push('Meet the required limits: ' + (result.hard_constraint_eligible_count ?? 0));
    lines.push('Fully qualified suppliers: ' + (result.qualified_count ?? 0));
    lines.push('Shortlisted: ' + (result.shortlisted_count ?? 0) + (result.shortlist_limit ? ' of requested ' + result.shortlist_limit : ''));
    lines.push('Distinct quotes not fully qualified: ' + (result.not_qualified_quote_count ?? 0));
    if (result.count_note) lines.push(result.count_note);
    const qualified = result.qualified_suppliers || [];
    if (qualified.length) {
      lines.push('Qualified suppliers: ' + qualified.map(vendor => vendor.vendor || 'Unknown supplier').join(', '));
      lines.push('Why qualified: passed confirmed hard requirements and technical review, had complete commercial data for TCO, and had verified history measures for the disclosed weighted score.');
    }
    if (result.technical_review_count) lines.push('Awaiting technical review: ' + result.technical_review_count);
    if (result.commercial_incomplete_count) lines.push('Commercial data incomplete: ' + result.commercial_incomplete_count);
    if (result.history_unverified_count) lines.push('History score incomplete: ' + result.history_unverified_count);
    const exclusionReasons = Object.entries(result.exclusion_reasons || {}).sort((a, b) => Number(b[1]) - Number(a[1])).slice(0, 5);
    if (exclusionReasons.length) lines.push('Common reasons quotes did not qualify: ' + exclusionReasons.map(([reason, count]) => reason + ' (' + count + ')').join('; ') + '. Counts are reason occurrences and may overlap.');
    if (result.no_qualification_explanation) lines.push('Why nobody qualified: ' + result.no_qualification_explanation);
    const shortlisted = result.shortlisted_suppliers || [];
    if (shortlisted.length) {
      lines.push('');
      lines.push('Shortlisted offers');
      shortlisted.forEach((vendor, index) => {
        const tco = vendor.tco_local != null ? amount(vendor.tco_local, vendor.currency) : amount(vendor.tco_usd, 'USD');
        const hardware = [vendor.ram_gb != null ? vendor.ram_gb + ' GB RAM' : null, vendor.ssd_tb != null ? vendor.ssd_tb + ' TB SSD' : null, vendor.cpu_model, vendor.operating_system, vendor.gpu_model].filter(Boolean).join(', ');
        lines.push((index + 1) + '. ' + (vendor.vendor || 'Unknown supplier') + ' — score ' + (vendor.weighted_score ?? 'n/a') + '/100; Total cost ' + tco + '; delivery ' + (vendor.delivery_days ?? 'unknown') + ' days; warranty ' + (vendor.warranty_years ?? 'unknown') + ' years.');
        const terms = ['pack size ' + (vendor.pack_size ?? 1), 'freight ' + amount(vendor.freight_usd, 'USD'), vendor.tax_included === true ? 'tax included' : vendor.tax_rate_applied_pct != null ? 'tax ' + vendor.tax_rate_applied_pct + '% applied' : null, vendor.sub_supplier ? 'sub-supplier ' + vendor.sub_supplier : null].filter(Boolean).join('; ');
        if (hardware || terms) lines.push('   Offer: ' + (hardware || 'specifications not stated') + '. Unit price ' + amount(vendor.effective_unit_price, vendor.currency) + '; ' + terms + (vendor.citation ? '; evidence ' + vendor.citation : ''));
        if (vendor.shortlisting_reason) lines.push('   Why shortlisted: ' + vendor.shortlisting_reason);
        if (vendor.on_time_delivery_rate != null || vendor.defect_rate != null || vendor.quote_response_rate != null) {
          const pct = value => value == null ? 'n/a' : (Number(value) * 100).toFixed(1) + '%';
          lines.push('   History: on-time ' + pct(vendor.on_time_delivery_rate) + ', quality ' + pct(vendor.defect_rate == null ? null : 1 - vendor.defect_rate) + ', quote response ' + pct(vendor.quote_response_rate) + ' across ' + (vendor.historical_transaction_count ?? 'unknown') + ' transactions.');
        }
      });
    }
    qualified.forEach(vendor => {
      const offer = [
        vendor.ram_gb != null ? vendor.ram_gb + ' GB RAM' : null,
        vendor.ssd_tb != null ? vendor.ssd_tb + ' TB SSD' : null,
        vendor.delivery_days != null ? vendor.delivery_days + ' day delivery' : null,
        vendor.warranty_years != null ? vendor.warranty_years + ' year warranty' : null,
        vendor.historical_performance_score != null ? 'history score ' + vendor.historical_performance_score + '/100' : null,
        vendor.historical_transaction_count != null ? vendor.historical_transaction_count + ' historical transactions' : null,
      ].filter(Boolean).join(', ');
      detailLines.push('Qualified: ' + (vendor.vendor || 'Unknown supplier') + ' — ' + (vendor.weighted_score ?? 'n/a') + '/100. ' + (vendor.qualification_reason || '') + (offer ? ' Offer evidence: ' + offer + '.' : '') + (vendor.citation ? ' Source: ' + vendor.citation : ''));
    });
    (result.excluded_quotes || []).forEach(vendor => {
      const reasons = [...(vendor.hard_rule_failures || []), ...(vendor.technical_review_findings || []), ...(vendor.reason ? [vendor.reason] : [])];
      detailLines.push((vendor.status || 'Not qualified') + ': ' + (vendor.vendor || 'Unknown supplier') + (reasons.length ? ' — ' + reasons.join('; ') : '') + (vendor.citation ? ' (' + vendor.citation + ')' : ''));
    });
    if (!detailLines.length && result.exclusion_reasons && Object.keys(result.exclusion_reasons).length) {
      Object.entries(result.exclusion_reasons).forEach(([reason, count]) => detailLines.push(reason + ' (' + count + ')'));
    }
    return {summary: lines.join('\n'), details: detailLines.join('\n'), detailsLabel: 'Qualification and exclusion evidence'};
  }
  if (agentId === 'rfp_policy_architect') {
    const document = result.document || {};
    lines.push('Status: ' + (result.status || 'draft'));
    lines.push('Purpose: ' + (document.purpose || result.requirements || ''));
    const invitees = document.invited_suppliers || result.selected_suppliers || [];
    lines.push('Recipients: ' + (invitees.length ? invitees.map(item => [item.name || item.vendor_id || 'Supplier', item.email].filter(Boolean).join(' · ')).join(', ') : 'Not specified'));
    lines.push('Confirmed requirements:');
    Object.entries(document.confirmed_requirements || result.confirmed_requirements || {}).forEach(([key, value]) => {
      lines.push('• ' + key.replaceAll('_', ' ') + ': ' + readableValue(value));
    });
    lines.push('Evaluation priorities: ' + readableValue(document.evaluation_rubric || result.evaluation_rubric || {}));
    lines.push('Submission instructions:');
    (document.submission_instructions || []).forEach(item => lines.push('• ' + item));
    lines.push('Demo: distribution is simulated after approval. No supplier email is sent.');
    return {summary: lines.join('\n'), details: (document.policy_evidence || []).join('\n') + (document.msa_reference ? '\nSupplier agreement: ' + readableValue(document.msa_reference) : ''), detailsLabel: 'Policy and agreement evidence'};
  }
  return null;
}
function renderResult(wrapper, data) {
  const following = BuyerUI.nearBottom();
  wrapper.dataset.runId = data.run_id || "";
  wrapper.workflowData = data;
  wrapper.querySelector(".recovery-actions")?.remove();
  wrapper.classList.add('assistant');
  const card = document.createElement('section');
  card.className = 'result-card';
  card.dataset.runId = data.run_id || '';
  card.dataset.interruptId = data.interrupt_id || '';
  const head = document.createElement('div');
  head.className = 'card-head';
  const title = document.createElement('span'); title.className = 'card-title'; title.textContent = 'Your procurement request';
  const status = document.createElement('span'); status.className = 'status';
  const statusLabels = {awaiting_plan_approval:'Plan review', awaiting_agent_approval:'Approval needed', awaiting_external_input:'Input needed', awaiting_clarification:'Your answer needed', awaiting_user_decision:'Your decision needed', needs_clarification:'Your answer needed', planning:'Planning', planned:'Plan ready', completed:'Complete', failed:'Retry needed', cancelled:'Stopped'};
  status.textContent = requiresSavedDetailsRetry(data) ? 'Retry needed' : statusLabels[data.status] || data.status || 'Complete';
  head.append(title, status);
  const agents = document.createElement('div'); agents.className = 'agents';
  const plannedAgentNames = [...new Set((data.plan || []).map(step => step.agent?.name || availableAgents.find(candidate => candidate.agent_id === step.agent_id)?.name || step.agent_id))];
  const agentNames = data.selected_agents?.length ? data.selected_agents : plannedAgentNames;
  agentNames.forEach(name => { const pill = document.createElement('span'); pill.className = 'agent-pill'; pill.textContent = data.selected_agents?.length ? name : `Planned · ${name}`; agents.appendChild(pill); });
  const toolsDetails = BuyerUI.lazyDetails('Technical details · capabilities', () => data.selected_agent_details || (data.plan || []).map(step => step.agent));
  const plan = document.createElement('ol'); plan.className = 'plan';
  (data.plan || []).forEach((step, index) => {
    const item = document.createElement('li'); item.dataset.index = `${String(index + 1).padStart(2, '0')}.`; item.dataset.stepId = step.step_id;
    const title = document.createElement('span'); title.className = 'plan-step';
    const agent = availableAgents.find(candidate => candidate.agent_id === step.agent_id);
    const wave = Number(step.execution_wave || 1);
    const waveSize = data.execution_waves?.find(group => group.wave === wave)?.parallel_step_count || 1;
    const readableMode = step.for_each ? ' · one task per input item' : (waveSize > 1 ? ` · runs alongside ${waveSize - 1} other step(s)` : '');
    title.textContent = `${BuyerUI.label(step.agent_id, step.agent?.name || agent?.name)}${readableMode}`;
    const reason = document.createElement('span'); reason.className = 'plan-reason';
    const priorApprovalNote = (step.approved_input_provenance || []).map(source => `Uses a result you approved earlier in this conversation (${source.agent_name || 'approved agent'}).`).join(' ');
    reason.textContent = BuyerUI.text([step.rationale || '', priorApprovalNote].filter(Boolean).join(' '));
    const criteria = document.createElement('span'); criteria.className = 'plan-criteria';
    criteria.textContent = step.success_criteria?.length ? `What this delivers: ${BuyerUI.text(step.success_criteria.join(' · '))}` : '';
    const state = document.createElement("span"); state.className = "plan-state";
    state.textContent = data.outputs?.[step.step_id] ? "Results available" : data.approval?.step_id === step.step_id ? "Your review" : "Planned";
    item.append(title, state, reason);
    if (criteria.textContent) item.appendChild(criteria);
    plan.appendChild(item);
  });
  const isClarification = data.approval?.type === 'clarification';
  const isPlannerValidation = isClarification && data.approval?.origin === 'planner_validation';
  const isPlannerFailure = isClarification && data.approval?.origin === 'planner_failure';
  const isAgentFailure = isClarification && data.approval?.origin === 'agent_failure';
  const retrySavedApprovals = isClarification && data.approval?.retry_saved_approvals === true;
  const plannerRetryOnly = requiresSavedDetailsRetry(data);
  const hasSavedContextRetry = isClarification && data.approval?.can_retry_with_confirmed_context === true;
  const answer = document.createElement('div'); answer.className = 'answer'; answer.textContent = data.answer || (data.approval?.type === 'plan_approval' ? 'Execution is paused until you approve this plan.' : isPlannerFailure ? 'The planner could not reach the configured model. Retry when the connection is available; your requirements remain saved.' : isPlannerValidation ? 'The supervisor tried to repair the workflow automatically, but an agent-contract issue remains. Your request and confirmed requirements are saved; no new input is needed.' : retrySavedApprovals ? 'I can check saved approvals, or you can answer the question below.' : hasSavedContextRetry ? 'Your confirmed requirements are saved. Answer only if a new detail is needed; otherwise retry planning with them.' : isClarification ? 'I need your answer before I can update the workflow.' : data.approval?.type === 'workflow_continue' ? 'The requested goal is not complete yet. Choose whether I should keep working.' : data.approval?.type === 'external_input' ? 'Additional input is needed to continue.' : (data.approval_required ? 'Waiting for approval to continue.' : ''));
  const planSummary = document.createElement('div'); planSummary.className = 'plan-summary'; planSummary.textContent = data.plan_summary || '';
  const goalDetails = document.createElement('details');
  const goalSummary = document.createElement('summary'); goalSummary.textContent = 'Goal and completion checks';
  const goalContent = document.createElement('div');
  const goalText = document.createElement('p'); goalText.textContent = data.goal_statement || 'The planner has not yet established a goal.';
  const criteriaList = document.createElement('ul');
  (data.completion_criteria || []).forEach(criterion => { const item = document.createElement('li'); item.textContent = criterion; criteriaList.appendChild(item); });
  goalContent.append(goalText, criteriaList); goalDetails.append(goalSummary, goalContent);
  const outcomeNote = document.createElement('div'); outcomeNote.className = 'plan-summary';
  const outcomeLabels = {continue:'Continuing the approved workflow', complete:'Goal criteria met', replan:'Additional work needed', ask_user:'Buyer input needed'};
  outcomeNote.textContent = data.outcome_assessment?.reason ? `${outcomeLabels[data.outcome_decision] || 'Latest goal check'} · ${data.outcome_assessment.reason}` : '';
  const details = BuyerUI.lazyDetails('Technical details · saved result', () => ({run_id:data.run_id, run_manifest:data.run_manifest, events:data.events, outputs:data.outputs}));
  const workflowDetails = document.createElement('details'); workflowDetails.className = 'workflow-disclosure';
  workflowDetails.open = data.approval?.type === 'plan_approval';
  const workflowSummary = document.createElement('summary');
  workflowSummary.textContent = workflowDetails.open ? (data.approval?.replan ? 'Review the updated plan' : 'Review your plan') : 'View workflow and progress';
  workflowDetails.append(workflowSummary);
  if (planSummary.textContent) { planSummary.textContent = BuyerUI.text(planSummary.textContent); workflowDetails.append(planSummary); }
  workflowDetails.append(plan);
  const graphDetails = document.createElement('details'); graphDetails.className = 'graph-disclosure';
  const graphLabel = document.createElement('summary'); graphLabel.textContent = 'View how the steps connect'; graphDetails.append(graphLabel); graphDetails.open = data.approval?.type === 'plan_approval';
  let graphBuilt = false;
  wrapper.refreshGraph = () => {
    graphBuilt = false;
    if (graphDetails.open && workflowDetails.open) { graphDetails.querySelector('.workflow-graph-card')?.remove(); const graph = renderWorkflowGraph(data); if (graph) graphDetails.append(graph); graphBuilt = true; }
  };
  graphDetails.addEventListener('toggle', () => { if (graphDetails.open && !graphBuilt) wrapper.refreshGraph(); });
  workflowDetails.addEventListener('toggle', () => { if (workflowDetails.open && !graphBuilt) wrapper.refreshGraph(); });
  workflowDetails.append(graphDetails, goalDetails);
  card.append(head);
  if (data.plan?.length) card.append(workflowDetails);
  const distribution = distributionPresentation(data);
  if (distribution) answer.textContent = distribution.answer;
  if (!data.approval_required && answer.textContent) { answer.textContent = BuyerUI.text(answer.textContent); card.append(answer); }
  if (distribution) card.append(distribution.details);
  card.append(toolsDetails, details);
  const isPlanReview = data.approval?.type === 'plan_approval';
  const isExternalInput = data.approval?.type === 'external_input';
  const isWorkflowContinue = data.approval?.type === 'workflow_continue';
  const isRequirementsGate = isExternalInput && data.approval?.input_key === 'confirmed_requirements';
  const approvalAgentId = data.approval?.agent_id;
  const approvalResult = data.approval?.result;
  const isDemoRecipientGate = isExternalInput && approvalAgentId === 'procurement_supplier_researcher'
    && data.approval?.input_key === 'procurement_recipients'
    && (data.approval?.input_schema?.['x-recipient-mode'] === 'demo' || approvalResult?.policy_version === 'procurement-research-v1');
  const approvalPresentation = approvalResultPresentation(approvalAgentId, approvalResult);
  const researchPresentation = isDemoRecipientGate ? null : renderProcurementResearch(approvalAgentId, approvalResult);
  const invitationShortlist = renderInvitationShortlist(data);
  if (invitationShortlist) card.insertBefore(invitationShortlist, toolsDetails);
  const awardEntry = Object.values(data.outputs || {}).find(entry => entry?.agent_id === 'award_advisor');
  const awardPresentation = approvalResultPresentation('award_advisor', awardEntry?.result);
  if ((data.approval_required || data.status === 'completed') && awardPresentation && approvalAgentId !== 'award_advisor') {
    const insight = document.createElement('details'); insight.className = 'evaluation-insight';
    const heading = document.createElement('summary'); heading.textContent = `Supplier comparison · ${awardEntry.result.qualified_count ?? '—'} qualified of ${awardEntry.result.quote_count_evaluated ?? '—'} quotes`;
    const summary = document.createElement('pre'); summary.className = 'approval-preview'; summary.textContent = awardPresentation.summary;
    insight.append(heading, summary);
    const checklist = renderQualificationChecklist(awardEntry?.result?.qualification_checklist);
    if (checklist) insight.appendChild(checklist);
    if (awardPresentation.details) {
      const evidence = document.createElement('details');
      const label = document.createElement('summary'); label.textContent = awardPresentation.detailsLabel;
      const contents = document.createElement('pre'); contents.className = 'approval-preview'; contents.textContent = awardPresentation.details;
      evidence.append(label, contents); insight.appendChild(evidence);
    }
    card.insertBefore(insight, toolsDetails);
  }
  if (isRequirementsGate && !data.answer) answer.textContent = data.approval?.revision ? 'Your saved values are shown below. Confirm changes within policy limits, then review the revised workflow.' : 'Review or complete the requirement fields to continue.';
  if (data.approval_required) {
    const review = document.createElement('section'); review.className = 'approval-callout';
    if (isRequirementsGate) review.classList.add('requirements-confirmation');
    const inputKeyLabel = ({procurement_brief:'requirements and research',procurement_recipients:'suppliers to invite'})[data.approval?.input_key] || String(data.approval?.input_key || 'additional information').replaceAll('_', ' ');
    const checkpointTitle = approvalAgentId === 'award_advisor' ? 'Review your supplier shortlist' : ['rfp_policy_architect','procurement_rfp_author'].includes(approvalAgentId) ? 'Review the final request for proposal (RFP)' : 'Review the results';
    const reviewTitle = document.createElement('strong'); reviewTitle.textContent = isPlanReview ? 'Approve your plan' : isPlannerFailure ? 'Connection interrupted' : isAgentFailure ? 'This step needs another attempt' : isPlannerValidation ? 'The plan needs another attempt' : retrySavedApprovals ? 'Check saved approval or answer' : isClarification ? 'A question before I continue' : isWorkflowContinue ? 'Continue this request?' : isRequirementsGate ? (data.approval?.revision ? 'Update confirmed requirements' : 'Confirm requirements') : isExternalInput ? `Input required · ${inputKeyLabel}` : checkpointTitle;
    const reviewText = document.createElement('p');
    reviewText.textContent = isPlannerFailure
      ? (data.approval?.message || 'The planner call failed before a new plan was created. Retry it when the configured model is reachable; no new requirements are needed.')
      : isPlannerValidation
      ? (data.approval?.message || 'The supervisor attempted an automatic workflow repair, but an agent-contract issue remains. Your request and confirmed requirements are saved; no new information is needed. Try preparing the plan again or stop this request.')
      : retrySavedApprovals
      ? (data.approval?.retry_message || 'A required approved result is missing. Check saved approvals or answer the question below.')
      : hasSavedContextRetry
      ? 'Your confirmed requirement values are saved. If this asks for a new detail, answer below. If it repeats values you already confirmed, retry planning to reuse them.'
      : isPlanReview
      ? `${data.approval?.message || 'Review the drafted workflow.'}${data.approval?.replan ? ' Completed work is kept. Your approval applies to the updated plan.' : ' Work begins only after your approval.'}`
      : isClarification || isWorkflowContinue
        ? `${data.approval?.question || data.approval?.message || 'Please tell me how you would like to continue.'}${isWorkflowContinue && data.approval?.replan_count ? ` I have revised the workflow ${data.approval.replan_count} times so far.` : ''}`
      : isExternalInput
        ? `${data.approval?.message || `Provide ${inputKeyLabel} to resume the workflow.`}`
        : approvalPresentation ? (data.approval?.message || approvalResult?.approval_message || 'Review the procurement result before dependent work proceeds.') : `${data.approval?.message || 'Review this agent result before dependent steps proceed.'}`;
    reviewText.textContent = BuyerUI.text(reviewText.textContent);
    if (isDemoRecipientGate) {
      reviewTitle.textContent = 'Review your invitation shortlist';
      reviewText.textContent = 'Choose the vendors to include. This PoC uses demo addresses and will not send real email.';
    }
    if (plannerRetryOnly) reviewText.textContent = isAgentFailure ? 'I could not finish this step after the available recovery attempts. Your details are saved. Retry with them or stop this request.' : 'I could not finish preparing the plan. Your details are saved. Try again to continue with them.';
    const researchFailure = isAgentFailure && Object.values(data.outputs || {}).map(output => output?.result)
      .find(result => result?.__execution_status__ === 'failed' && result.error_type === 'ResearchEvidenceIncomplete');
    if (researchFailure) {
      reviewTitle.textContent = 'Research needs another attempt';
      reviewText.textContent = researchFailure.reason;
    }
    review.appendChild(reviewTitle);
    if (!isRequirementsGate || isClarification || isWorkflowContinue) review.appendChild(reviewText);
    if (researchPresentation) review.append(researchPresentation);
    else if (!approvalPresentation && approvalResult && !isRequirementsGate && !isDemoRecipientGate) review.appendChild(renderReadableResult(approvalResult));
    if (approvalPresentation) {
      const preview = document.createElement('pre'); preview.className = 'approval-preview'; preview.textContent = approvalPresentation.summary; review.appendChild(preview);
      const checklist = renderQualificationChecklist(approvalResult?.qualification_checklist);
      if (checklist) review.appendChild(checklist);
      if (approvalPresentation.details) {
        const evidence = document.createElement('details');
        const label = document.createElement('summary'); label.textContent = approvalPresentation.detailsLabel;
        const contents = document.createElement('pre'); contents.className = 'approval-preview'; contents.textContent = approvalPresentation.details;
        evidence.append(label, contents); review.appendChild(evidence);
      }
    }
    const requirementError = isExternalInput ? document.createElement('div') : null;
    if (requirementError) {
      requirementError.className = 'requirement-error';
      requirementError.setAttribute('role', 'alert');
      requirementError.hidden = !data.approval?.validation_error;
      requirementError.textContent = data.approval?.validation_error || '';
      requirementError.id = `requirement-error-${String(data.run_id || 'run').replaceAll(/[^a-zA-Z0-9_-]/g, '')}`;
    }
    let inputEditor = null;
    if (isClarification && !plannerRetryOnly) {
      inputEditor = document.createElement('textarea'); inputEditor.rows = 3; inputEditor.className = 'quote-input';
      inputEditor.placeholder = 'Type your answer';
      inputEditor.setAttribute('aria-label', 'Answer the workflow clarification');
      review.appendChild(inputEditor);
    } else if (isExternalInput) {
      if (isRequirementsGate) {
        inputEditor = buildRequirementsForm(
          data.approval?.input_schema,
          data.approval?.proposed_value,
        );
        for (const input of inputEditor.querySelectorAll('input[data-path]')) {
          input.setAttribute('aria-describedby', [input.getAttribute('aria-describedby'), requirementError.id].filter(Boolean).join(' '));
          input.addEventListener('input', () => {
            const missing = !input.value.trim();
            input.closest('label')?.classList.toggle('needs-input', missing);
            if (!missing) input.removeAttribute('aria-invalid');
            if (!missing) requirementError.hidden = true;
          });
        }
      } else {
        inputEditor = isDemoRecipientGate
          ? buildSupplierSelection(data.approval?.proposed_value, approvalResult, data.approval?.input_schema)
          : buildInputEditor(data.approval?.input_schema || {}, data.approval?.proposed_value);
        inputEditor.addEventListener('input', () => { requirementError.hidden = true; });
        inputEditor.addEventListener('change', () => { requirementError.hidden = true; });
      }
      review.appendChild(inputEditor);
    }
    if (requirementError) review.appendChild(requirementError);
    const actions = document.createElement('div'); actions.className = 'approval-actions';
    if (isRequirementsGate) actions.classList.add('requirements-actions');
    if (isClarification) {
      if (data.approval?.can_retry_agent) {
        const retry = document.createElement('button'); retry.className = 'send'; retry.type = 'button';
        retry.textContent = 'Retry this step with saved details';
        retry.onclick = () => { addMessage('user', 'Retry this step with my saved details.'); resumeDynamicWorkflow(data.run_id, {approved:true, retry_agent:true}); };
        actions.appendChild(retry);
      }
      for (const option of data.approval?.input_revision_options || []) {
        const revise = document.createElement('button'); revise.className = 'sample'; revise.type = 'button';
        revise.textContent = option.label;
        revise.onclick = () => {
          addMessage('user', option.label);
          resumeDynamicWorkflow(data.run_id, {approved:true, revise_input_step_id:option.step_id});
        };
        actions.appendChild(revise);
      }
      if (data.approval?.can_retry_planner) {
        const retry = document.createElement('button'); retry.className = 'sample planner-retry-button';
        retry.textContent = data.approval?.retry_failed_task ? 'Retry with saved details' : retrySavedApprovals ? 'Continue with saved approvals' : data.approval?.can_retry_with_confirmed_context ? 'Retry with confirmed requirements' : isPlannerValidation ? 'Try preparing the plan again' : 'Try planning again';
        retry.type = 'button';
        retry.onclick = () => {
          addMessage('user', data.approval?.retry_failed_task ? 'Retry the failed planner request.' : retrySavedApprovals ? 'Check this conversation for buyer-approved results before asking me to repeat any supplier details.' : data.approval?.can_retry_with_confirmed_context ? 'Use the requirements I already confirmed.' : isPlannerValidation ? 'Try preparing the plan again; no new buyer requirements are needed.' : 'Try planning again with the details already provided.');
          resumeDynamicWorkflow(data.run_id, data.approval?.retry_failed_task ? {retry_failed_task:true} : {approved:true, retry_planner:true});
        };
        actions.appendChild(retry);
      }
      if (!plannerRetryOnly) {
        const continueButton = document.createElement('button'); continueButton.className = 'send'; continueButton.textContent = 'Answer and continue'; continueButton.type = 'button';
        continueButton.onclick = () => {
          const clarificationResponse = inputEditor.value.trim();
          if (!clarificationResponse) { inputEditor.focus(); inputEditor.setAttribute('aria-invalid', 'true'); return; }
          addMessage('user', clarificationResponse);
          resumeDynamicWorkflow(data.run_id, {approved:true, clarification_response:clarificationResponse});
        };
        actions.appendChild(continueButton);
      }
      if (!isPlannerFailure) {
        const stop = document.createElement('button'); stop.className = 'sample'; stop.textContent = 'Stop request'; stop.type = 'button'; stop.onclick = () => { addMessage('user', 'Stop this request.'); resumeDynamicWorkflow(data.run_id, {approved:false}); };
        actions.appendChild(stop);
      }
    } else if (isWorkflowContinue) {
      const continueButton = document.createElement('button'); continueButton.className = 'send'; continueButton.textContent = 'Keep working'; continueButton.type = 'button'; continueButton.onclick = () => { addMessage('user', 'Continue working toward the goal.'); resumeDynamicWorkflow(data.run_id, {approved:true}); };
      const stop = document.createElement('button'); stop.className = 'sample'; stop.textContent = 'Stop request'; stop.type = 'button'; stop.onclick = () => { addMessage('user', 'Stop this request.'); resumeDynamicWorkflow(data.run_id, {approved:false}); };
      actions.append(continueButton, stop);
    } else if (isExternalInput) {
      const submit = document.createElement('button'); submit.className = 'send'; submit.textContent = isRequirementsGate ? 'Confirm and continue' : isDemoRecipientGate ? 'Confirm vendors and continue' : 'Submit and continue';
      submit.type = 'button';
      submit.onclick = () => {
        try {
          const value = isRequirementsGate ? readRequirementsForm(inputEditor) : inputEditor.readValue();
          const validate = (candidate, schema, path) => {
            const label = schema?.title || requirementLabel(path.split(".").pop().replace(/\[\d+\]/g, ""));
            if (schema?.enum && !schema.enum.some(option => Object.is(candidate, option) || JSON.stringify(candidate) === JSON.stringify(option))) {
              throw new Error(isRequirementsGate && schema.type === 'object'
                ? `${label} must match the policy values proposed above.`
                : `${label} must match one of the allowed values.`);
            }
            const type = schema?.type;
            if (type === 'object') {
              if (!candidate || typeof candidate !== 'object' || Array.isArray(candidate)) throw new Error(`${label} must be an object.`);
              const required = schema.required || [];
              const missing = required.filter(key => !(key in candidate));
              if (missing.length) throw new Error(`${label} needs: ${missing.join(', ')}.`);
              const properties = schema.properties || {};
              if (schema.additionalProperties === false) {
                const extra = Object.keys(candidate).filter(key => !(key in properties));
                if (extra.length) throw new Error(`${label} has unsupported fields: ${extra.join(', ')}.`);
              }
              Object.entries(candidate).forEach(([key, child]) => { if (properties[key]) validate(child, properties[key], `${path}.${key}`); });
              if (schema['x-property-sum']) {
                const sum = schema['x-property-sum'].properties.reduce((total, key) => total + Number(candidate[key] || 0), 0);
                if (Math.abs(sum - Number(schema['x-property-sum'].equals ?? 100)) > 0.001) throw new Error(`${label} weights must sum to ${schema['x-property-sum'].equals ?? 100}.`);
              }
            } else if (type === 'array') {
              if (!Array.isArray(candidate)) throw new Error(`${label} must be an array.`);
              if (candidate.length < Number(schema.minItems || 0)) throw new Error(`Add at least ${schema.minItems} ${Number(schema.minItems) === 1 ? 'entry' : 'entries'} for ${schema.title || requirementLabel(path.split('.').pop())}.`);
              if (schema.maxItems != null && candidate.length > schema.maxItems) throw new Error(`Keep no more than ${schema.maxItems} entries for ${schema.title || requirementLabel(path.split('.').pop())}.`);
              if (schema.items) candidate.forEach((child, index) => validate(child, schema.items, `${path}[${index}]`));
            } else {
              const types = Array.isArray(type) ? type : [type];
              const valid = candidateType => candidateType === 'null' ? candidate === null
                : candidateType === 'string' ? typeof candidate === 'string'
                : candidateType === 'integer' ? Number.isInteger(candidate)
                : candidateType === 'number' ? typeof candidate === 'number' && Number.isFinite(candidate)
                : candidateType === 'boolean' ? typeof candidate === 'boolean'
                : candidateType === 'array' ? Array.isArray(candidate)
                : candidateType === 'object' ? candidate !== null && typeof candidate === 'object' && !Array.isArray(candidate)
                : true;
              if (!types.some(valid)) throw new Error(`${label} has the wrong type.`);
              if (typeof candidate === 'string' && candidate.length < Number(schema.minLength || 0)) throw new Error(`${label} must be a non-empty string.`);
              if (typeof candidate === 'string' && schema.maxLength != null && candidate.length > schema.maxLength) throw new Error(`${label} exceeds its maximum length.`);
              if (typeof candidate === 'string' && schema.pattern && !new RegExp(schema.pattern).test(candidate)) throw new Error(`Enter a valid ${label}.`);
              if (typeof candidate === 'number' && schema.minimum != null && candidate < schema.minimum) throw new Error(`${label} must be at least ${schema.minimum}.`);
              if (typeof candidate === 'number' && schema.maximum != null && candidate > schema.maximum) throw new Error(`${label} must be at most ${schema.maximum}.`);
              if (schema.enum && !schema.enum.includes(candidate)) throw new Error(`${label} must match one of the allowed values.`);
            }
          };
          validate(value, data.approval?.input_schema || {}, data.approval?.input_key || 'input');
          resumeDynamicWorkflow(data.run_id, {approved:true, context_patch:{[data.approval.input_key]:value}});
        } catch (error) {
          if (isRequirementsGate) {
            requirementError.textContent = error.message;
            requirementError.hidden = false;
            const firstMissing = [...inputEditor.querySelectorAll('input[data-path]')].find(input => !input.value.trim());
            if (firstMissing) {
              firstMissing.setAttribute('aria-invalid', 'true');
              firstMissing.focus();
            }
          } else { requirementError.textContent = BuyerUI.text(error.message); requirementError.hidden = false; }
        }
      };
      const cancel = document.createElement('button'); cancel.className = 'sample'; cancel.textContent = 'Stop request'; cancel.type = 'button'; cancel.onclick = () => resumeDynamicWorkflow(data.run_id, false);
      actions.append(submit, cancel);
    } else {
      const nextStepUsesRfp = (data.plan || []).some(step => step.agent_id === 'rfp_policy_architect' && (step.depends_on || []).includes(data.approval?.step_id));
      const nextStepUsesOutreach = (data.plan || []).some(step => ['supplier_outreach_coordinator','procurement_rfp_distribution'].includes(step.agent_id) && (step.depends_on || []).includes(data.approval?.step_id));
      const actionLabel = approvalAgentId === 'award_advisor' ? (nextStepUsesRfp ? 'Approve shortlist & prepare final RFP' : 'Approve shortlist') : ['rfp_policy_architect','procurement_rfp_author'].includes(approvalAgentId) ? (nextStepUsesOutreach ? 'Approve final RFP & distribute' : 'Approve final RFP') : `Approve ${data.approval?.agent_name || 'result'} and continue`;
      const approve = document.createElement('button'); approve.className = 'send'; approve.textContent = isPlanReview ? (data.approval?.replan ? 'Approve updated plan and continue' : 'Approve plan and begin') : actionLabel; approve.type = 'button';
      approve.onclick = () => resumeDynamicWorkflow(data.run_id, true);
      const decline = document.createElement('button'); decline.className = 'sample'; decline.textContent = isPlanReview ? (data.approval?.replan ? 'Reject update' : 'Reject plan') : 'Decline'; decline.type = 'button';
      decline.onclick = () => resumeDynamicWorkflow(data.run_id, false);
      actions.append(approve, decline);
    }
    review.appendChild(actions);
    card.insertBefore(review, data.approval?.type === 'plan_approval' ? toolsDetails : workflowDetails.parentNode === card ? workflowDetails : card.children[1] || null);
  }
  const previousCard = [...wrapper.querySelectorAll('.result-card')].find(existing => existing.dataset.runId === card.dataset.runId);
  if (previousCard) previousCard.replaceWith(card);
  else wrapper.appendChild(card);
  const tracePanel = wrapper.querySelector(".trace-panel"); if (tracePanel) wrapper.append(tracePanel);
  BuyerUI.scrollIfFollowing(following);
}
