**README** – *twin*  

---

## 🌐 Overview  

**twin** is a **local‑first digital‑twin daemon** that runs on your machine, learns from the tools you already use, and presents itself as an ambient “second mind” in your browser.

* **No cloud** – everything stays on‑device.  
* **No Docker / build step** – pure Python, pip‑installable.  
* **LLM‑agnostic** – auto‑detects Ollama, falls back to OpenAI or Anthropic API keys.  
* **Obsidian‑aware** – reads your vault directly, no plugin required.  
* **Extensible** – plug‑in connectors for browser history, git repos, AI‑chat exports, etc.  

The daemon serves a single‑page UI on `http://localhost:7842` (configurable) with three views:

1. **Setup wizard** – point to your vault, choose an LLM, opt‑in to screen observation.  
2. **Presence** – a live canvas visualisation that reflects your personality model.  
3. **Conversation** – streaming chat that draws on your notes, recent activity and long‑term memory.

---

## 🚀 Quick start

```bash
# 1. Install the package
pip install -e .

# 2. Run the daemon (opens browser automatically)
twin start

# 3. Follow the three‑step wizard:
#    • Vault path (any folder with .md files)
#    • LLM provider (Ollama auto‑detected or API key)
#    • Screen‑observation toggle (off by default)

# 4. Watch the bootstrap run – it analyses:
#    – Obsidian vault (note structure, tags, links)
#    – Browser history (domains, search patterns)
#    – Git repos (commit cadence, language mix)
#    – Any AI‑export files you have (ChatGPT, Claude, etc.)

# 5. Chat!  Type a message, the twin streams a reply that
#    references your own concepts and recent notes.
```

`Ctrl‑C` in the terminal or `twin stop` shuts the daemon down cleanly.

---

## 📦 Features

| Feature | How it works |
|---------|--------------|
| **Local data store** | SQLite (`~/.twin/events.db`) + ChromaDB vector store (`~/.twin/chroma`). |
| **Personality model** | Six trait dimensions (visual ↔ textual, calm ↔ restless, …) inferred from your digital footprints. |
| **Visual presence** | 8 canvas‑based renderers (breathing glyph, particle field, topology graph, …) that react to activity in real time. |
| **Obsidian integration** | Live `watchdog` watcher, semantic search, append‑only notes written with a `twin` marker. |
| **LLM‑agnostic** | Ollama (localhost:11434) auto‑detected; OpenAI & Anthropic adapters via a single config key. |
| **Streaming chat** | Server‑sent events + `ReadableStream` for token‑by‑token display. |
| **Extensible connectors** | `connectors/base.py` defines a `read/write/search/subscribe` interface – add new sources without touching the core. |
| **CLI** | `twin start|stop|status|bootstrap|reset` powered by Click. |
| **First‑run bootstrap** | One‑click analysis of vault, browser, git, and AI‑exports; results stored in `identity.json`. |
| **Privacy‑by‑design** | Screen observation is **off** by default and requires explicit opt‑in; all data stays in `~/.twin/`. |

---

## 📂 Project layout

```
twin/
├── pyproject.toml          # package metadata & dependencies
├── README.md               # you are here
├── twin/
│   ├── __init__.py
│   ├── cli.py               # click CLI (start, stop, status, bootstrap, reset)
│   ├── daemon.py            # FastAPI app, routes, lifespan, WebSocket hub
│   ├── config.py            # ~/.twin/config.json load/save helpers
│   ├── db/
│   │   ├── __init__.py
│   │   ├── events.py        # SQLite event log & concept graph CRUD
│   │   ├── identity.py      # identity.json (traits, visual form, confidence)
│   │   └── vectors.py       # ChromaDB wrapper (add/search)
│   ├── bootstrap/
│   │   ├── __init__.py
│   │   ├── runner.py        # orchestrates first‑run analysis, SSE progress
│   │   ├── obsidian.py      # vault statistics (notes, tags, links, tasks)
│   │   ├── browser.py       # Chrome/Firefox history reader
│   │   ├── git.py           # commit cadence, language distribution
│   │   └── conversations.py # ChatGPT/Claude export & memory file scanner
│   ├── connectors/
│   │   ├── __init__.py
│   │   ├── base.py          # abstract Connector ABC
│   │   ├── obsidian.py      # live vault watcher + semantic search
│   │   └── browser.py       # lightweight browser connector (read‑only)
│   ├── personality/
│   │   ├── __init__.py
│   │   ├── inference.py     # signal → trait scoring (0‑1 range)
│   │   └── visual.py        # trait vector → visual form + parameters
│   ├── twin_core/
│   │   ├── __init__.py
│   │   ├── context.py       # builds the current context snapshot
│   │   ├── memory.py        # semantic memory retrieval & synthesis
│   │   └── response.py      # dynamic system prompt + user prompt builder
│   └── static/
│       ├── index.html       # SPA shell (setup, presence, chat views)
│       ├── style.css        # minimal dark/light‑mode styles
│       ├── setup.js         # wizard navigation + SSE bootstrap progress
│       ├── presence.js      # 8 canvas renderers + WebSocket activity driver
│       └── chat.js          # streaming chat UI, context panel
└── tests/                    # (optional) unit/integration tests
```

---

## ⚙️ Configuration

All persistent state lives in `~/.twin/`. The main config file is `config.json`:

```json
{
  "vault_path": "/Users/you/Notes",
  "llm": {
    "provider": "ollama",          // "ollama" | "openai" | "anthropic"
    "model": "llama3",
    "api_key": null,
    "base_url": "http://localhost:11434"
  },
  "screen_observation": false,
  "setup_complete": true,
  "port": 7842
}
```

| Key | Description |
|-----|-------------|
| `vault_path` | Path to your Obsidian (or any markdown) vault. |
| `llm.provider` | `"ollama"` (auto‑detect on port 11434), `"openai"` or `"anthropic"`. |
| `llm.model` | Model name understood by the chosen provider. |
| `llm.api_key` | Required for OpenAI/Anthropic; `null` for Ollama. |
| `screen_observation` | **Opt‑in** – periodic screenshots (off by default). |
| `setup_complete` | Set to `true` after the first‑run wizard finishes. |
| `port` | Host port for the web UI (default `7842`). |

---

## 🧠 Personality model

During bootstrap the daemon collects **six** numeric traits (each 0 → 1):

| Trait | Low (0) | High (1) |
|-------|---------|----------|
| `visual_vs_textual` | Text‑heavy | Image/video‑oriented |
| `calm_vs_restless` | Slow, deliberate | Fast, multitasking |
| `depth_vs_breadth` | Broad explorer | Deep specialist |
| `methodical_vs_exploratory` | Structured, routine | Experimental, spontaneous |
| `abstract_vs_concrete` | Practical, concrete | Theoretical, abstract |
| `solitary_vs_collaborative` | Solo work | Team‑oriented |

These scores are derived from:

* **Obsidian** – note length, image ratio, tag density, task completion.  
* **Browser** – domain diversity, search‑query language, session timing.  
* **Git** – commit frequency, language mix, message style.  
* **AI exports** – topic clusters, coding vs. creative queries.  

The trait vector is stored in `identity.json` and drives both the **visual form** (e.g., calm + textual → *breathing glyph*) and the **system prompt** used for every chat response.

---

## 🎨 Visual presence

The presence canvas is rendered by one of eight JavaScript classes, selected by the personality model:

| Visual form | Typical personality |
|-------------|----------------------|
| `breathing_glyph` | Calm, textual |
| `particle_field` | Restless, visual |
| `flow_field` | Exploratory, organic |
| `topology_graph` | Structured, systemic |
| `typographic_orbit` | Textual, minimal |
| `weather_field` | Calm, ambient |
| `cellular_growth` | Nature‑oriented, deep |
| `oscilloscope` | Technical, code‑heavy |

Each renderer responds to an `activity` signal (0‑1) that the daemon pushes over a WebSocket, so the visual subtly speeds up when you’re active and settles when you’re idle.

---

## 🛠 Development

```bash
# Setup dev environment
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"   # dev extras if you add them later

# Run tests (if any)
pytest tests/ -v

# Start a hot‑reload server for UI tweaks
cd twin/static && python -m http.server 8080
```

The FastAPI app can be run directly for debugging:

```bash
uvicorn twin.daemon:app --host 127.0.0.1 --port 7842 --reload
```

---

## 📜 License

twin is released under the **MIT License** – see `LICENSE` for the full text.

---

## 🤝 Contributing

Pull requests, bug reports, and ideas are welcome!  
Please keep the code pure‑Python (no compiled extensions) and ensure all new connectors implement the `Connector` ABC in `twin/connectors/base.py`.

---

*Your digital twin, running where you do.* 🚀