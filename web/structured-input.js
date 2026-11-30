// Registered input contracts are presented as ordinary fields, including repeated supplier responses.
function buildInputEditor(schema, proposed) {
  const root = BuyerUI.element('div', 'structured-input');
  const sources = schema?.properties?.research_sources?.enum?.[0] || [];
  let optionId = 0;
  const examples = (node, spec) => {
    if (spec.examples?.length) node.append(BuyerUI.element('small', 'field-help', 'Example only: ' + spec.examples.map(readableValue).join('; ') + '. Enter your actual requirements.'));
  };
  const feedback = (node, getControl) => {
    const error = BuyerUI.element('small', 'field-error'); error.hidden = true;
    error.id = `input-error-${crypto.randomUUID()}`; error.setAttribute('role', 'alert'); node.append(error);
    let invalidControl;
    const clear = () => { error.hidden = true; invalidControl?.removeAttribute('aria-invalid'); };
    node.addEventListener('input', clear); node.addEventListener('change', clear);
    return {clear, fail: message => {
      invalidControl = getControl();
      error.textContent = message; error.hidden = false;
      if (invalidControl) {
        invalidControl.setAttribute('aria-invalid', 'true');
        const descriptions = new Set((invalidControl.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean));
        descriptions.add(error.id); invalidControl.setAttribute('aria-describedby', [...descriptions].join(' '));
      }
      for (let parent=node;parent && parent!==root;parent=parent.parentElement) if(parent.tagName==='DETAILS') parent.open=true;
      invalidControl?.focus(); throw new Error(message);
    }};
  };
  const make = (spec, value, title, required = true) => {
    if (spec.readOnly && spec.enum?.length === 1) {
      const fixed = spec.enum[0];
      const group = BuyerUI.element('details', 'fixed-requirement');
      group.append(BuyerUI.element('summary', '', title));
      if (title === 'Research sources') group.append(renderResearchSources(fixed));
      else if (title === 'Compliance requirements') group.append(renderCompliance(fixed, sources));
      else group.append(BuyerUI.element('p', '', readableValue(fixed)));
      return {node:group, read:()=>JSON.parse(JSON.stringify(fixed))};
    }
    const nullable = Array.isArray(spec.type) && spec.type.includes('null');
    const type = Array.isArray(spec.type) ? spec.type.find(t => t !== 'null') : spec.type;
    if (type === 'object') {
      const group = BuyerUI.element('fieldset'); group.append(BuyerUI.element('legend', '', title)); const readers = [];
      if (spec.description) group.append(BuyerUI.element('p', 'field-help', spec.description));
      const rendered = new Set();
      const appendField = (target, key) => {
        const child = spec.properties?.[key];
        if (!child || rendered.has(key)) return;
        const field = make(child, value?.[key], child.title || requirementLabel(key), (spec.required || []).includes(key));
        target.append(field.node); readers.push([key, field.read]); rendered.add(key);
      };
      for (const section of spec['x-field-groups'] || []) {
        const keys = (section.fields || []).filter(key => spec.properties?.[key]);
        if (!keys.length) continue;
        const disclosure = section.collapse_when_complete || section.collapse_when_empty;
        const block = BuyerUI.element(disclosure ? 'details' : 'fieldset', 'intake-group');
        block.append(BuyerUI.element(disclosure ? 'summary' : 'legend', '', section.title || 'Details'));
        const supplied = key => value?.[key] != null && value[key] !== '' && (!Array.isArray(value[key]) || value[key].length > 0);
        if (disclosure) block.open = section.collapse_when_complete ? keys.some(key => (spec.required || []).includes(key) && !supplied(key)) : keys.some(supplied);
        keys.forEach(key => appendField(block, key)); group.append(block);
      }
      Object.keys(spec.properties || {}).forEach(key => appendField(group, key));
      return {node:group, read:()=>Object.fromEntries(readers.map(([key, read])=>[key,read()]).filter(([,value])=>value!==undefined))};
    }
    if (type === 'array') {
      const group = BuyerUI.element('fieldset'); group.append(BuyerUI.element('legend', '', title));
      if (spec.description) group.append(BuyerUI.element('small','field-help',spec.description));
      examples(group, spec);
      appendResearchLinks(group, spec['x-source-ids'], sources);
      const items = BuyerUI.element('div'); const rows = [];
      const minimum = Number(spec.minItems || 0);
      const add = BuyerUI.element('button', 'sample', 'Add item'); add.type = 'button';
      const refreshButtons = () => {
        add.disabled = spec.maxItems != null && rows.length >= spec.maxItems;
        for (const entry of rows) {
          entry.remove.disabled = rows.length <= minimum;
          entry.remove.title = entry.remove.disabled ? `Keep at least ${minimum} ${minimum === 1 ? 'entry' : 'entries'} for ${title.toLowerCase()}.` : '';
        }
      };
      const addItem = initial => {
        const field = make(spec.items || {type:'string'}, initial, spec.items?.title || title, true);
        const row = BuyerUI.element('div', 'input-item'); const remove = BuyerUI.element('button', 'sample', 'Remove item'); remove.type = 'button';
        const entry = {read:field.read, row, remove}; rows.push(entry); row.append(field.node, remove); items.append(row);
        remove.onclick = () => {
          if (rows.length <= minimum) return;
          rows.splice(rows.indexOf(entry),1); row.remove(); refreshButtons(); fieldFeedback.clear();
          group.dispatchEvent(new Event('input', {bubbles:true}));
        };
        refreshButtons();
      };
      add.onclick = () => { if (!add.disabled) { addItem(undefined); fieldFeedback.clear(); } };
      const initial = Array.isArray(value) ? [...value] : [];
      while (initial.length < minimum) initial.push(undefined);
      initial.forEach(addItem); refreshButtons();
      group.append(items, add);
      const fieldFeedback = feedback(group, () => items.querySelector('input,select,textarea') || add);
      return {node:group, read:()=>{
        fieldFeedback.clear();
        if (rows.length < minimum) fieldFeedback.fail(`Add at least ${minimum} ${minimum === 1 ? 'entry' : 'entries'} for ${title.toLowerCase()}.`);
        if (spec.maxItems != null && rows.length > spec.maxItems) fieldFeedback.fail(`Keep no more than ${spec.maxItems} entries for ${title.toLowerCase()}.`);
        return rows.map(row=>row.read());
      }};
    }
    if (type === 'boolean' && !spec.enum) spec = {...spec, enum:[true, false]};
    const label = BuyerUI.element('label', '', title + (required ? '' : ' (optional)'));
    const input = document.createElement(spec.enum ? 'select' : 'input'); input.required = required;
    if (spec.enum) {
      input.append(BuyerUI.element('option', '', 'Choose an option')); input.firstChild.value = '';
      spec.enum.forEach((option,index)=>{ const item=BuyerUI.element('option','',readableValue(option));item.value=String(index);input.append(item); });
      const index = spec.enum.findIndex(option=>Object.is(option,value));input.value=index>=0?String(index):'';
    } else if (type === 'boolean') { input.type = 'checkbox'; input.required = false; input.checked = value === true; }
    else { input.type = ['integer','number'].includes(type) ? 'number' : 'text'; input.value = value ?? ''; if (spec.minimum != null) input.min=String(spec.minimum);if(spec.maximum!=null)input.max=String(spec.maximum);input.step=type==='integer'?'1':'any'; }
    label.append(input);
    if (spec.examples?.length && !spec.enum) input.placeholder = String(spec.examples[0]);
    examples(label, spec);
    if (spec['x-options']?.length && !spec.enum) {
      const list = BuyerUI.element('datalist'); list.id = `research-options-${crypto.randomUUID()}-${++optionId}`; input.setAttribute('list', list.id);
      const choices = BuyerUI.element('small', 'field-help');
      const basis = {organization_inventory:'from supplied inventory', public_reference:'public reference; confirm suitability', illustrative:'example; confirm suitability'};
      for (const option of spec['x-options']) { const entry=BuyerUI.element('option','',basis[option.basis] || 'Suggestion');entry.value=option.value;list.append(entry); }
      choices.textContent = 'Suggestions: ' + spec['x-options'].map(o=>`${o.value} (${basis[o.basis] || 'suggestion'})`).join('; ') + '. You may enter another value.';
      label.append(list, choices);
      appendResearchLinks(label, spec['x-options'].flatMap(option=>option.source_ids || []), sources);
    }
    if(spec.description) label.append(BuyerUI.element('small','field-help',BuyerUI.text(spec.description)));
    appendResearchLinks(label, spec['x-source-ids'], sources);
    const fieldFeedback = feedback(label, () => input);
    return {node:label, read:()=>{
      fieldFeedback.clear();
      if (type === 'boolean' && !spec.enum) return input.checked;
      if (!input.value.trim()) { if(required && !nullable) fieldFeedback.fail(`Enter ${title.toLowerCase()}.`);
        return required && nullable ? null : undefined; }
      if (spec.enum) return spec.enum[Number(input.value)];
      return ['number','integer'].includes(type) ? Number(input.value) : input.value.trim();
    }};
  };
  const editor=make(schema || {}, proposed, 'Requested details');root.append(editor.node);root.readValue=editor.read;return root;
}
