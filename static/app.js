const messages = document.querySelector('#messages');
const form = document.querySelector('#composer');
const question = document.querySelector('#question');
const send = document.querySelector('#send');
const chatFile = document.querySelector('#chat-file');
const attachmentName = document.querySelector('#attachment-name');
const connection = document.querySelector('#connection');
const uploadStatus = document.querySelector('#upload-status');
let history = [];

async function readResponse(response) {
  const text = await response.text();
  try { return JSON.parse(text); }
  catch { throw Error(response.ok ? 'The server returned an invalid response.' : `Upload failed (${response.status}).`); }
}

function escapeHtml(value) { const div = document.createElement('div'); div.textContent = value; return div.innerHTML; }
function append(role, text, sources = []) {
  const el = document.createElement('article'); el.className = `message ${role}`;
  const sourceHtml = sources.length ? `<div class="sources">${sources.map(s => `<div class="source"><strong>[Source ${s.number}] ${escapeHtml(s.document)}</strong><br>${escapeHtml(s.excerpt)}…</div>`).join('')}</div>` : '';
  el.innerHTML = role === 'assistant' ? `<div class="avatar">§</div><div class="bubble"><p>${escapeHtml(text)}</p>${sourceHtml}</div>` : `<div class="bubble"><p>${escapeHtml(text)}</p></div>`;
  messages.appendChild(el); messages.scrollTop = messages.scrollHeight; return el;
}
async function checkHealth() {
  try { const r = await fetch('/api/health'); const d = await r.json(); if (!r.ok) throw Error(d.error); connection.textContent = `Groq ready · ${d.chat_model}`; connection.className = 'status ok'; }
  catch (e) { connection.textContent = 'Groq unavailable — check your API key'; connection.className = 'status error'; }
}
async function ask(text) {
  append('user', text); question.value = ''; question.style.height = 'auto'; send.disabled = true;
  const loading = append('assistant', 'Reviewing your question and sources…'); loading.querySelector('.bubble').classList.add('typing');
  try { const body = new FormData(); body.append('message', text); body.append('history', JSON.stringify(history)); if (chatFile.files[0]) body.append('file', chatFile.files[0]); const r = await fetch('/api/chat', {method:'POST', body}); const data = await readResponse(r); loading.remove(); if (!r.ok) throw Error(data.error || `Request failed (${r.status}).`); append('assistant', data.answer, data.sources); history.push({role:'user',content:text},{role:'assistant',content:data.answer}); chatFile.value=''; attachmentName.textContent=''; }
  catch (e) { loading.remove(); const err = append('assistant', e.message); err.querySelector('.bubble').classList.add('error-bubble'); }
  finally { send.disabled = false; question.focus(); }
}
form.addEventListener('submit', e => { e.preventDefault(); const text = question.value.trim(); if (text) ask(text); });
question.addEventListener('input', () => { question.style.height = 'auto'; question.style.height = `${Math.min(question.scrollHeight,130)}px`; });
document.querySelector('#clear').addEventListener('click', () => { history=[]; messages.innerHTML=''; append('assistant','New conversation started. Ask me a Pakistan-related legal question.'); });
document.querySelectorAll('.suggestions button').forEach(btn => btn.addEventListener('click', () => ask(btn.textContent)));
chatFile.addEventListener('change', () => { attachmentName.textContent = chatFile.files[0] ? `Attached for this question only: ${chatFile.files[0].name}` : ''; });
checkHealth();
