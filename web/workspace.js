/* Shared workspace state and navigation helpers. */
const chat = document.getElementById('chat');
const chatView = document.getElementById('chat-view');
const agentsView = document.getElementById('agents-view');
const agentListPage = document.getElementById('agent-list-page');
const agentDetailPage = document.getElementById('agent-detail-page');
const settingsView = document.getElementById('settings-view');
const historyView = document.getElementById('history-view');
const sideNavButtons = [...document.querySelectorAll('.side-nav [data-view]')];
const historyConversation = document.getElementById('history-conversation');
const historyRuns = document.getElementById('history-runs');
const historyDetail = document.getElementById('history-detail');
const historyStatus = document.getElementById('history-status');
const form = document.getElementById('chat-form');
const messageInput = document.getElementById('message-input');
const sendButton = document.getElementById('send-button');
const agentList = document.getElementById('agent-list');
const providerSelect = document.getElementById('model-provider');
const modelStatus = document.getElementById('model-status');
let providerCatalog = [];
let availableAgents = [];
let selectedAgentId = null;
let agentDetailRequestId = 0;
let selectedAgentDetails = null;
let agentDetailPageOpen = false;
function makeId() {
  return globalThis.crypto?.randomUUID?.() || `conv-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}
function loadConversationId() {
  try {
    let value = localStorage.getItem('procurement-conversation-id');
    if (!value) { value = makeId(); localStorage.setItem('procurement-conversation-id', value); }
    return value;
  } catch { return makeId(); }
}
let conversationId = loadConversationId();
function setView(view) {
  chatView.hidden = view !== 'chat';
  agentsView.hidden = view !== 'agents';
  agentListPage.hidden = view !== 'agents' || agentDetailPageOpen;
  agentDetailPage.hidden = view !== 'agents' || !agentDetailPageOpen;
  settingsView.hidden = view !== 'settings';
  historyView.hidden = view !== 'history';
  sideNavButtons.forEach(button => { button.classList.toggle('active', button.dataset.view === view); if (button.dataset.view === view) button.setAttribute('aria-current', 'page'); else button.removeAttribute('aria-current'); });
  if (view === 'history') loadTraceHistory(conversationId);
  if (view === 'agents') loadAgents();
  if (view === 'settings') loadModelSettings();
  if (window.matchMedia('(max-width: 760px)').matches) setSidebarCollapsed(true);
}
function setRequestBusy(busy) {
  sendButton.disabled = busy;
  document.getElementById('new-conversation').disabled = busy;
  chat.querySelectorAll('.sample-request').forEach(button => { button.disabled = busy; });
  form.setAttribute('aria-busy', String(busy));
  chat.querySelectorAll('.approval-callout button, .recovery-actions button').forEach(button => {
    if (busy) { if (button.dataset.wasDisabled === undefined) button.dataset.wasDisabled = String(button.disabled); button.disabled = true; }
    else if (button.dataset.wasDisabled !== undefined) { button.disabled = button.dataset.wasDisabled === 'true'; delete button.dataset.wasDisabled; }
  });
}
function addMessage(role, text) {
  const following = BuyerUI.nearBottom();
  document.getElementById('welcome')?.remove();
  const wrapper = document.createElement('div');
  wrapper.className = `message ${role}`;
  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.textContent = text;
  wrapper.appendChild(bubble);
  chat.appendChild(wrapper);
  BuyerUI.scrollIfFollowing(following);
  return { wrapper, bubble };
}
function formatTimestamp(value) {
  const date = value ? new Date(value) : null;
  return date && !Number.isNaN(date.getTime()) ? date.toLocaleString() : 'Time unavailable';
}
function showHistoryEmpty(container, message) {
  const empty = document.createElement('div'); empty.className = 'history-empty'; empty.textContent = message;
  container.replaceChildren(empty);
}
