// Public research evidence and final RFP review. Uses text nodes for untrusted content.
function renderResearchSources(sources) {
  const details = BuyerUI.element('details', 'research-sources');
  details.append(BuyerUI.element('summary', '', `Research sources (${sources?.length || 0})`));
  const list = BuyerUI.element('ul');
  for (const source of sources || []) {
    const row = BuyerUI.element('li');
    let url; try { url = new URL(source.url); } catch { continue; }
    if (!['https:', 'http:'].includes(url.protocol)) continue;
    const link = BuyerUI.element('a', '', source.title || url.hostname);
    link.href = url.href; link.target = '_blank'; link.rel = 'noopener noreferrer';
    row.append(link);
    if (source.retrieved_at) row.append(BuyerUI.element('small', 'field-help', `Retrieved ${String(source.retrieved_at).slice(0, 10)}`));
    if (source.refresh_without_text) row.append(BuyerUI.element('small', 'field-help', 'Using the previously retrieved source text; the later lookup returned no page text. The retrieval date above belongs to the retained evidence.'));
    list.append(row);
  }
  details.append(list); return details;
}
function appendResearchLinks(node, ids, sources) {
  for (const source of sources || []) {
    if (!ids?.includes(source.source_id)) continue;
    let url; try { url=new URL(source.url); } catch { continue; }
    if (!['http:','https:'].includes(url.protocol)) continue;
    const link=BuyerUI.element('a','field-help',source.title || url.hostname);
    link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';node.append(link);
  }
}
function renderCompliance(obligations, sources) {
  const list = BuyerUI.element('ul', 'compliance-requirements');
  for (const item of obligations || []) {
    const row = BuyerUI.element('li', '', item.requirement);
    const purpose = item.kind === 'recommendation' ? 'Optional recommendation; supplier proposal evidence remains pending.'
      : item.kind === 'buyer_requirement' ? 'Buyer service requirement; suppliers must respond with evidence.'
      : item.verification === 'needs_review' ? 'Further evidence needed to establish applicability before RFP approval.' : '';
    row.append(BuyerUI.element('small', 'field-help', `${item.jurisdiction}: ${item.applicability} ${purpose}`));
    if (item.response_evidence) row.append(BuyerUI.element('small', 'field-help', `Requested with proposals: ${item.response_evidence}`));
    if (item.evidence_issue) row.append(BuyerUI.element('small', 'field-help', item.evidence_issue));
    appendResearchLinks(row, item.source_ids, sources);
    list.append(row);
  }
  if (!list.children.length) list.append(BuyerUI.element('li', '', 'No specific obligations established at this stage. Applicability will be researched again for the confirmed scope.'));
  return list;
}
function renderProcurementResearch(id, result) {
  if (!id?.startsWith('procurement_') || !result || !['procurement_requirements_researcher','procurement_supplier_researcher','procurement_rfp_author'].includes(id)) return null;
  const panel = BuyerUI.element('section', 'research-review');
  if (result.summary || result.reason) panel.append(BuyerUI.element('p', '', result.summary || result.reason));
  for (const item of result.candidates || []) {
    const card = BuyerUI.element('article', 'supplier-candidate');
    card.append(BuyerUI.element('strong', '', item.name), BuyerUI.element('p', '', item.relevance),
      BuyerUI.element('p', 'field-help', `Evidence still needed: ${(item.unverified_requirements || []).join('; ')}`));
    panel.append(card);
  }
  if (result.document?.title) {
    const doc = result.document;
    panel.append(BuyerUI.element('h3', '', doc.title));
    if (doc.purpose) panel.append(BuyerUI.element('p', '', doc.purpose));
    for (const section of doc.sections || []) panel.append(BuyerUI.element('h4', '', section.title), BuyerUI.element('p', 'rfp-section', section.text));
    panel.append(BuyerUI.element('h4', '', 'Confirmed requirements'), renderReadableResult(doc.confirmed_requirements?.specifications || {}),
      BuyerUI.element('h4', '', 'Mandatory compliance and evidence'), renderCompliance(doc.mandatory_compliance_requirements, result.research_sources));
    if (doc.buyer_service_requirements?.length) panel.append(BuyerUI.element('h4', '', 'Buyer service requirements'), renderCompliance(doc.buyer_service_requirements, result.research_sources));
    if (doc.recommended_practices?.length) panel.append(BuyerUI.element('h4', '', 'Optional recommendations for supplier proposals'), renderCompliance(doc.recommended_practices, result.research_sources));
    if (doc.requirement_resolutions?.length) {
      const corrections = BuyerUI.element('ul');
      for (const correction of doc.requirement_resolutions) {
        const row = BuyerUI.element('li');
        row.append(BuyerUI.element('p', '', `Earlier research: ${correction.original_requirement?.requirement || ''}`),
          BuyerUI.element('p', '', `Revised condition (${correction.replacement_requirement?.kind || 'unclassified'}): ${correction.replacement_requirement?.requirement || ''}`),
          BuyerUI.element('p', 'field-help', correction.reason));
        for (const evidence of correction.classification_evidence || []) {
          row.append(BuyerUI.element('blockquote', '', evidence.quote));
          appendResearchLinks(row, [evidence.source_id], result.research_sources);
        }
        corrections.append(row);
      }
      panel.append(BuyerUI.element('h4', '', 'Research corrections to review'), corrections);
    }
    if (doc.supplier_response_followups?.length) {
      const followups = BuyerUI.element('ul');
      for (const item of doc.supplier_response_followups) followups.append(BuyerUI.element('li', '', item.detail));
      panel.append(BuyerUI.element('h4', '', 'Evidence and details requested with proposals'), followups);
    }
    panel.append(BuyerUI.element('p', '', doc.compliance_assessment), BuyerUI.element('p', '', doc.supplier_verification), BuyerUI.element('h4', '', 'Exact invitation recipients'));
    const list = BuyerUI.element('ul');
    for (const recipient of result.selected_suppliers || []) list.append(BuyerUI.element('li', '', `${recipient.name} — ${recipient.email}`));
    panel.append(list, BuyerUI.element('p', 'field-help', 'Approval permits local simulated distribution. No supplier email will be sent.'));
  }
  if (result.limitations?.length) panel.append(BuyerUI.element('p', 'field-help', result.limitations.join(' ')));
  if (id !== 'procurement_requirements_researcher') panel.append(renderResearchSources(result.research_sources));
  return panel;
}

