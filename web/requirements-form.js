/* Laptop requirement field presentation and typed form values. */
const requirementLabels = {
  category: 'Item category', quantity: 'Quantity', locations: 'Delivery locations',
  machine_profile: 'Machine profile', cpu_requirement: 'CPU requirement',
  operating_system: 'Operating system', gpu_requirement: 'GPU requirement',
  minimum_ram_gb: 'Minimum RAM (GB)', minimum_ssd_tb: 'Minimum SSD (TB)',
  maximum_delivery_days: 'Maximum delivery time (days)', minimum_warranty_years: 'Minimum warranty (years)',
  evaluation_rubric: 'Evaluation weights', total_cost: 'Total cost (%)', delivery: 'Delivery (%)',
  historical_performance: 'Historical performance (%)', history_factor_weights: 'Performance factors',
  on_time_delivery: 'On-time delivery (%)', quality: 'Quality (%)', quote_responsiveness: 'Quote responsiveness (%)',
};
function requirementLabel(key) {
  return requirementLabels[key] || key.replaceAll('_', ' ').replace(/\b\w/g, letter => letter.toUpperCase());
}
function buildRequirementsForm(schema, proposedValue) {
  const formRoot = document.createElement('div');
  formRoot.className = 'requirements-form';
  const isBlankValue = value => value === null || value === undefined || (typeof value === 'string' && !value.trim()) || (Array.isArray(value) && value.length === 0);
  const renderObject = (container, objectSchema, objectValue, path) => {
    const required = new Set(objectSchema.required || []);
    const entries = Object.entries(objectSchema.properties || {}).sort(([left], [right]) => Number(isBlankValue(objectValue?.[right])) - Number(isBlankValue(objectValue?.[left])));
    entries.forEach(([key, fieldSchema]) => {
      const value = objectValue && Object.prototype.hasOwnProperty.call(objectValue, key) ? objectValue[key] : null;
      const fieldPath = [...path, key];
      if (fieldSchema?.type === 'object') {
        const group = document.createElement('fieldset');
        const legend = document.createElement('legend'); legend.textContent = requirementLabel(key);
        group.appendChild(legend);
        renderObject(group, fieldSchema, value, fieldPath);
        container.appendChild(group);
        return;
      }
      const label = document.createElement('label');
      label.className = 'requirement-field';
      label.textContent = fieldSchema?.title || requirementLabel(key);
      if (isBlankValue(value)) label.classList.add('needs-input');
      const input = document.createElement('input');
      input.dataset.path = JSON.stringify(fieldPath);
      input.dataset.valueType = fieldSchema?.type || 'string';
      input.required = required.has(key);
      if (fieldSchema?.type === 'number' || fieldSchema?.type === 'integer') {
        input.type = 'number';
        input.step = fieldSchema.type === 'integer' ? '1' : 'any';
        if (fieldSchema.minimum != null) input.min = String(fieldSchema.minimum);
        if (fieldSchema.maximum != null) input.max = String(fieldSchema.maximum);
      } else {
        input.type = 'text';
      }
      if (Array.isArray(value)) input.value = value.join(', ');
      else if (value !== null && value !== undefined) input.value = String(value);
      if (!input.value) {
        const placeholders = {
          machine_profile: 'e.g. standard developer; or supplier to propose',
          cpu_requirement: 'e.g. 8 cores; Intel Core Ultra 7; or supplier to propose',
          operating_system: 'e.g. Windows 11 Pro; or supplier to propose',
          gpu_requirement: 'Choose a graphics policy or specify a GPU model',
        };
        input.placeholder = placeholders[key] || `Enter ${requirementLabel(key).toLowerCase()}`;
      }
      const options = fieldSchema?.['x-input-options'];
      if (Array.isArray(options) && options.length) {
        const choice = document.createElement('select');
        choice.setAttribute('aria-label', fieldSchema.title || requirementLabel(key));
        choice.className = 'requirement-choice';
        for (const option of [{value:'', label:'Choose an option'}, ...options, {value:'__custom__', label:'Specify a model or another requirement'}]) {
          const item = document.createElement('option'); item.value = option.value; item.textContent = option.label;
          choice.appendChild(item);
        }
        choice.value = options.some(option => option.value === input.value) ? input.value : input.value ? '__custom__' : '';
        input.hidden = Boolean(choice.value && choice.value !== '__custom__');
        input.setAttribute('aria-label', `Specific ${requirementLabel(key).toLowerCase()}`);
        choice.addEventListener('change', () => {
          input.hidden = Boolean(choice.value && choice.value !== '__custom__');
          input.value = choice.value === '__custom__' ? '' : choice.value;
          input.dispatchEvent(new Event('input', {bubbles:true}));
          if (!input.hidden) input.focus();
        });
        input.addEventListener('input', () => {
          if (!input.hidden && input.value) choice.value = '__custom__';
        });
        label.appendChild(choice);
      }
      if (fieldSchema?.pattern) {
        input.dataset.validationPattern = fieldSchema.pattern;
        input.dataset.validationMessage = fieldSchema['x-validation-message'] || `${requirementLabel(key)} needs a more specific value.`;
      }
      label.appendChild(input);
      if (fieldSchema?.description) {
        const help = document.createElement('small');
        help.textContent = fieldSchema.description;
        help.id = `requirement-help-${crypto.randomUUID()}`;
        input.setAttribute('aria-describedby', help.id);
        label.querySelector('select')?.setAttribute('aria-describedby', help.id);
        label.appendChild(help);
      }
      container.appendChild(label);
    });
  };
  renderObject(formRoot, schema || {}, proposedValue || {}, []);
  return formRoot;
}
function readRequirementsForm(formRoot) {
  const result = {};
  for (const input of formRoot.querySelectorAll('input[data-path]')) {
    const path = JSON.parse(input.dataset.path);
    const raw = input.value.trim();
    if (!raw) throw new Error(`Enter a value for ${requirementLabel(path[path.length - 1])}.`);
    if (input.dataset.validationPattern && !new RegExp(input.dataset.validationPattern).test(raw)) {
      input.setAttribute('aria-invalid', 'true'); input.focus();
      throw new Error(input.dataset.validationMessage);
    }
    const type = input.dataset.valueType;
    let value = raw;
    if (type === 'number' || type === 'integer') {
      value = Number(raw);
      if (!Number.isFinite(value)) throw new Error(`${requirementLabel(path[path.length - 1])} must be a number.`);
    } else if (type === 'array') {
      value = raw.split(',').map(item => item.trim()).filter(Boolean);
    }
    let target = result;
    path.slice(0, -1).forEach(key => { target[key] ||= {}; target = target[key]; });
    target[path[path.length - 1]] = value;
  }
  return result;
}
