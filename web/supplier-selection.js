// Demo recipient review is separate from supplier contact and qualification evidence.
function demoRecipient(recipient) {
  const identity = String(recipient.vendor_id || '').trim();
  const encoded = [...new TextEncoder().encode(identity)].map(byte => byte.toString(16).padStart(2, '0')).join('');
  return {vendor_id:identity, name:String(recipient.name || '').trim(), email:`demo-${encoded}@suppliers.example.test`};
}

function buildSupplierSelection(proposed, result, schema) {
  const root = BuyerUI.element('section', 'structured-input supplier-selection');
  root.append(BuyerUI.element('p', '', 'Select the vendors for your invitation shortlist. Demo addresses are generated automatically; you do not need to supply an email.'),
    BuyerUI.element('p', 'field-help', 'No email will be sent. These are potential suppliers; certifications, capacity and service commitments still need verification.'));
  const saved = Array.isArray(proposed) ? proposed : [];
  const selected = new Set(saved.map(item => item.vendor_id));
  const candidates = new Map((result?.candidates || []).map(item => [item.vendor_id, item]));
  const choices = new Map([...candidates.values(), ...saved].map(item => [item.vendor_id, item]));
  const readers = [];
  const count = BuyerUI.element('p', 'selection-count'); root.append(count);
  const error = BuyerUI.element('p', 'field-error'); error.hidden = true; error.setAttribute('role', 'alert');
  error.id = `supplier-error-${crypto.randomUUID()}`;
  const update = () => { count.textContent = `${readers.filter(item => item.input.checked).length} of ${readers.length} vendors selected`; error.hidden = true; readers.forEach(item=>item.input.removeAttribute('aria-invalid')); };
  for (const [identity, item] of choices) {
    if (!identity || !item.name) continue;
    const candidate = candidates.get(identity) || item;
    const recipient = demoRecipient(item);
    const card = BuyerUI.element('article', 'supplier-candidate');
    const label = BuyerUI.element('label', 'supplier-choice');
    const input = document.createElement('input'); input.type = 'checkbox'; input.checked = selected.has(identity);
    input.setAttribute('aria-describedby', error.id); input.addEventListener('change', update);
    label.append(input, BuyerUI.element('strong', '', recipient.name)); card.append(label);
    const roleLabels = {primary_provider:'Potential full-service provider · qualification pending',
      specialist_component:'Specialist provider · covers part of the requested service',
      unconfirmed:'Full-service capability not established'};
    card.append(BuyerUI.element('p', 'field-help', roleLabels[candidate.service_role] || roleLabels.unconfirmed));
    if (candidate.service_role_reason) card.append(BuyerUI.element('p', 'field-help', candidate.service_role_reason));
    if (candidate.relevance) card.append(BuyerUI.element('p', '', candidate.relevance));
    const delivery = BuyerUI.element('details');
    delivery.append(BuyerUI.element('summary', '', 'Demo delivery address'), BuyerUI.element('p', 'field-help', recipient.email));
    card.append(delivery);
    if (candidate.unverified_requirements?.length) {
      const details = BuyerUI.element('details'); details.append(BuyerUI.element('summary', '', 'Evidence still needed'),
        BuyerUI.element('p', 'field-help', candidate.unverified_requirements.join('; '))); card.append(details);
    }
    appendResearchLinks(card, [candidate.website_source_id], result?.research_sources || []);
    root.append(card); readers.push({input, recipient});
  }
  if (!readers.length) root.append(BuyerUI.element('p', '', 'No supplier candidates are available yet. Retry supplier research or revise the requirements; a shortlist cannot be invented.'));
  if (result?.limitations?.length) root.append(BuyerUI.element('p', 'field-help', result.limitations.join(' ')));
  root.append(error, renderResearchSources(result?.research_sources || [])); update();
  root.readValue = () => {
    const values = readers.filter(item => item.input.checked).map(item => ({...item.recipient}));
    let message = '';
    if (values.length < Number(schema?.minItems ?? 1)) message = 'Select at least one vendor for the invitation shortlist.';
    if (schema?.maxItems != null && values.length > schema.maxItems) message = `Select no more than ${schema.maxItems} vendors.`;
    if (message) {
      error.textContent = message; error.hidden = false;
      readers[0]?.input.setAttribute('aria-invalid', 'true'); readers[0]?.input.focus(); throw new Error(message);
    }
    return values;
  };
  return root;
}

function renderInvitationShortlist(data) {
  if (data.status === 'completed' && completedDistribution(data)) return null;
  const rfp = data.approval?.agent_id === 'procurement_rfp_author' ? data.approval.result
    : Object.values(data.outputs || {}).find(entry => entry?.agent_id === 'procurement_rfp_author')?.result;
  const recipients = rfp?.invitation_shortlist || rfp?.selected_suppliers;
  if (!recipients?.length) return null;
  const panel = BuyerUI.element('section', 'invitation-shortlist');
  panel.append(BuyerUI.element('h3', '', `Selected invitation shortlist · ${recipients.length} vendors`),
    BuyerUI.element('p', 'field-help', 'Selected for the RFP invitation. Supplier qualifications and service commitments remain unverified.'));
  const list = BuyerUI.element('ul');
  for (const recipient of recipients) list.append(BuyerUI.element('li', '', recipient.name));
  panel.append(list);
  const details = BuyerUI.element('details');
  details.append(BuyerUI.element('summary', '', 'Delivery details'),
    BuyerUI.element('p', 'field-help', recipients.map(r => `${r.name} — ${r.email}`).join('\n')));
  panel.append(details);
  if (rfp.recipient_mode === 'demo') panel.append(BuyerUI.element('p', 'field-help', 'These are fictional demo addresses. No supplier email is sent.'));
  return panel;
}

function completedDistribution(data) {
  if (data.status !== 'completed') return null;
  return Object.values(data.outputs || {}).find(entry =>
    ['procurement_rfp_distribution', 'supplier_outreach_coordinator'].includes(entry?.agent_id)
    && entry.result?.distribution_complete === true)?.result || null;
}

function distributionPresentation(data) {
  const result = completedDistribution(data);
  if (!result) return null;
  const recipients = result.recipient_results || [];
  const simulated = result.dispatch_status === 'simulated_not_sent';
  // Reconstruct the display for saved traces too; keep original receipts intact.
  const answer = `The final RFP was reviewed and approved. Distribution was ${simulated ? 'simulated for' : 'confirmed for'} all ${recipients.length} approved recipients. This sourcing workflow is complete.\n\n`
    + 'Final invitation shortlist:\n' + recipients.map(r => `- ${r.name || 'Selected supplier'}`).join('\n')
    + (data.outputs && Object.values(data.outputs).some(e => e.agent_id === 'procurement_rfp_author') ? '\n\nSupplier qualifications and service commitments still need verification.' : '')
    + (simulated ? '\n\nThis was a PoC simulation. No email was sent or supplier portal contacted.' : '')
    + '\nNo purchase order was placed; delivery or service performance has not been confirmed.';
  const details = BuyerUI.element('details', 'distribution-details');
  details.append(BuyerUI.element('summary', '', 'Distribution details'));
  for (const recipient of recipients) {
    const entry = BuyerUI.element('div', 'field-help');
    entry.append(BuyerUI.element('strong', '', recipient.name || 'Selected supplier'),
      BuyerUI.element('p', '', `${simulated ? 'Demo address' : 'Delivery address'}: ${recipient.email || 'Not available'}`),
      BuyerUI.element('p', '', `Status: ${recipient.status === 'simulated_not_sent' ? 'Simulated — no email sent' : recipient.status}`),
      BuyerUI.element('p', '', `Receipt: ${recipient.receipt_id || 'Not available'}`));
    details.append(entry);
  }
  return {answer, details};
}
