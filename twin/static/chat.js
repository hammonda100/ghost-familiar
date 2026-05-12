// ── Chat flow ────────────────────────────────────────────
let chatAbort = null;

export function initChat() {
  const input = document.getElementById('chat-input');
  const sendBtn = document.getElementById('chat-send');
  if (!input || !sendBtn) return;

  sendBtn.addEventListener('click', () => sendMessage(input.value));
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') sendMessage(input.value);
  });
}

async function sendMessage(text) {
  if (!text.trim()) return;

  // Switch to chat view
  document.getElementById('presence-view').style.display = 'none';
  document.getElementById('chat-view').style.display = 'flex';

  const messagesEl = document.getElementById('chat-messages');
  const inputEl = document.getElementById('chat-input-main');

  // User message
  const userDiv = document.createElement('div');
  userDiv.className = 'msg user';
  userDiv.innerHTML = `<div class="speaker">You</div><div>${escapeHtml(text)}</div>`;
  messagesEl.appendChild(userDiv);

  // Assistant
  const assDiv = document.createElement('div');
  assDiv.className = 'msg assistant';
  assDiv.innerHTML = '<div class="speaker">Twin</div><div id="ass-stream"></div>';
  messagesEl.appendChild(assDiv);
  const streamEl = document.getElementById('ass-stream');

  // Context
  const ctxDiv = document.getElementById('context-concepts');
  ctxDiv.innerHTML = '<em>Loading context…</em>';

  let fullText = '';
  chatAbort = new AbortController();

  try {
    const resp = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text }),
      signal: chatAbort.signal,
    });

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value);
      // Parse SSE lines
      chunk.split('\n').forEach(line => {
        if (line.startsWith('data: ')) {
          try {
            const d = JSON.parse(line.slice(6));
            if (d.token) { fullText += d.token; streamEl.textContent = fullText; }
            if (d.error) { streamEl.textContent = `Error: ${d.error}`; }
          } catch { /* partial json */ }
        }
      });
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    // Update context panel
    const ctx = await fetch('/api/context').then(r => r.json());
    ctxDiv.innerHTML = '<strong>Top concepts:</strong> ' +
      ctx.top_concepts.slice(0, 8).map(c => `<span class="hint">${c.label}</span>`).join(', ');
    document.getElementById('context-notes').innerHTML =
      '<strong>Recent activity:</strong> ' +
      ctx.recent_events.slice(0, 5).map(e => `<div class="feed-item"><span class="feed-source">${e.source}</span> ${e.content.substring(0, 100)}</div>`).join('');

  } catch (e) {
    if (e.name !== 'AbortError') streamEl.textContent = `Connection error.`;
  }

  inputEl.value = '';
}

// Handle back button
document.getElementById('chat-close')?.addEventListener('click', () => {
  if (chatAbort) chatAbort.abort();
  document.getElementById('chat-view').style.display = 'none';
  document.getElementById('presence-view').style.display = 'flex';
});

function escapeHtml(t) {
  const d = document.createElement('div');
  d.textContent = t;
  return d.innerHTML;
}