// Setup wizard state machine
const STATES = { SETUP: 0, BOOTSTRAP: 1, PRESENCE: 2 };
let state = STATES.SETUP;

function showView(id) {
  document.querySelectorAll('.view').forEach(v => v.style.display = 'none');
  document.getElementById(id).style.display = 'flex';
}

// ── Step navigation ──────────────────────────────────────
async function detectOllama() {
  try {
    const r = await fetch('http://localhost:11434/');
    return r.ok;
  } catch { return false; }
}

document.addEventListener('DOMContentLoaded', async () => {
  // Detect Ollama
  const hasOllama = await detectOllama();
  document.getElementById('ollama-status').textContent =
    hasOllama ? '✅ Detected' : '❌ Not found';
  document.getElementById('ollama-status').style.color = hasOllama ? '#4caf50' : '#f44';

  // Provider radio toggle
  document.querySelectorAll('input[name="provider"]').forEach(r => {
    r.addEventListener('change', () => {
      const show = r.value !== 'ollama';
      document.getElementById('api-key-group').style.display = show ? 'block' : 'none';
    });
  });

  // Vault path picker
  const picker = document.getElementById('vault-picker');
  if (window.showDirectoryPicker) {
    picker.addEventListener('click', async () => {
      try {
        const handle = await window.showDirectoryPicker();
        document.getElementById('vault-path').value = handle.name;
        document.getElementById('vault-status').textContent = `📁 ${handle.name}`;
      } catch { /* user cancelled */ }
    });
  } else {
    picker.textContent = 'Type path';
    picker.addEventListener('click', () => picker.parentElement.querySelector('input').focus());
  }

  // Step 1 → 2
  document.getElementById('step1-next').addEventListener('click', () => {
    const path = document.getElementById('vault-path').value.trim();
    if (!path) { alert('Please enter or browse to a vault path.'); return; }
    document.querySelectorAll('.setup-step').forEach(s => s.style.display = 'none');
    document.getElementById('setup-step-2').style.display = 'block';
  });

  // Step 2 → 3
  document.getElementById('step2-next').addEventListener('click', () => {
    document.querySelectorAll('.setup-step').forEach(s => s.style.display = 'none');
    document.getElementById('setup-step-3').style.display = 'block';
  });

  // Step 3 → 2
  document.getElementById('step2-back').addEventListener('click', () => {
    document.querySelectorAll('.setup-step').forEach(s => s.style.display = 'none';
    document.getElementById('setup-step-1').style.display = 'block';
  });

  // Step 2 ← Back
  document.getElementById('step3-back').addEventListener('click', () => {
    document.querySelectorAll('.setup-step').forEach(s => s.style.display = 'none';
    document.getElementById('setup-step-2').style.display = 'block';
  });

  // Finish → bootstrap
  document.getElementById('step3-finish').addEventListener('click', async () => {
    const vaultPath = document.getElementById('vault-path').value.trim();
    const provider = document.querySelector('input[name="provider"]:checked').value;
    const apiKey = document.getElementById('api-key').value;
    const model = document.getElementById('model-name').value;
    const screenObs = document.getElementById('screen-observation').checked;

    // POST setup
    const resp = await fetch('/api/setup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        vault_path: vaultPath,
        provider,
        model,
        api_key: apiKey || null,
        screen_observation: screenObs,
      }),
    });
    if (!resp.ok) { alert('Setup failed'); return; }

    // Show progress
    document.getElementById('app').innerHTML = `
      <div id="bootstrap-view" class="view">
        <div class="setup-card" style="max-width:500px">
          <h2>Initializing your twin…</h2>
          <div class="progress-bar"><div class="progress-fill" id="progress-fill"></div></div>
          <p id="progress-label">Starting…</p>
        </div>
      </div>`;

    // SSE progress
    const evtSource = new EventSource('/api/setup/progress');
    evtSource.onmessage = (e) => {
      const data = JSON.parse(e.data);
      document.getElementById('progress-fill').style.width = data.progress + '%';
      document.getElementById('progress-label').textContent = data.label;
      if (data.done) {
        evtSource.close();
        setTimeout(() => {
          state = STATES.PRESENCE;
          showView('presence-view');
          initPresence();
          initChat();
        }, 500);
      }
    };
  });
});