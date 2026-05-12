"""FastAPI daemon — the heart of the twin server."""

import json
import os
import asyncio
from datetime import timezone, datetime
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from twin.config import load_config, save_config, CONFIG_DIR
from twin.db.events import get_recent_events, log_event, get_top_concepts
from twin.db.identity import load_identity

# ── LLM lazy imports ────────────────────────────────────
_twin_llm: Optional[object] = None


def _get_llm():
    global _twin_llm
    if _twin_llm is not None:
        return _twin_llm
    cfg = load_config()
    provider = cfg.get("llm", {}).get("provider", "ollama")
    if provider == "ollama":
        from twin.llm.ollama import OllamaClient
        _twin_llm = OllamaClient(
            base_url=cfg["llm"].get("base_url", "http://localhost:11434"),
            model=cfg["llm"].get("model", "llama3"),
        )
    else:
        from twin.llm.api import APIClient
        _twin_llm = APIClient(
            provider=provider,
            api_key=cfg["llm"].get("api_key", ""),
            model=cfg["llm"].get("model", "gpt-4o-mini"),
            base_url=cfg["llm"].get("base_url"),
        )
    return _twin_llm


# ── WebSocket subscribers ───────────────────────────────
_subscribers: list[WebSocket] = []


async def _broadcast(msg: dict):
    dead = []
    for ws in _subscribers:
        try:
            await ws.send_json(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        _subscribers.remove(ws)


# ── Lifespan ────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    # Start background presence loop
    asyncio.create_task(_presence_loop())
    yield
    # Shutdown
    llm = _get_llm()
    if hasattr(llm, "close"):
        await llm.close()


async def _presence_loop():
    """Broadcast ambient updates every 10 seconds."""
    await asyncio.sleep(5)
    while True:
        identity = load_identity()
        recent = get_recent_events(limit=5)
        await _broadcast({
            "type": "presence",
            "identity": identity,
            "recent_thoughts": recent[:3],
        })
        await asyncio.sleep(10)


# ── App ─────────────────────────────────────────────────

app = FastAPI(lifespan=lifespan, title="Twin Digital Twin")

# Serve static files
static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


class ConfigSchema(BaseModel):
    vault_path: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    screen_observation: Optional[bool] = None
    port: Optional[int] = None


class ChatMessage(BaseModel):
    message: str


class ObsidianSearch(BaseModel):
    query: str


class ObsidianWrite(BaseModel):
    path: str
    content: str
    mode: str = "append"


@app.get("/")
async def index():
    fp = static_dir / "index.html"
    if fp.exists():
        return HTMLResponse(fp.read_text())
    return HTMLResponse("<h1>Twin — digital twin daemon</h1>")


@app.get("/api/status")
async def api_status():
    cfg = load_config()
    identity = load_identity()
    return {
        "setup_complete": cfg.get("setup_complete", False),
        "provider": cfg.get("llm", {}).get("provider", "none"),
        "vault_connected": bool(cfg.get("vault_path")),
        "identity": identity,
    }


@app.post("/api/setup")
async def api_setup(data: ConfigSchema):
    cfg = load_config()
    if data.vault_path is not None:
        cfg["vault_path"] = data.vault_path
    if data.provider is not None:
        cfg["llm"]["provider"] = data.provider
    if data.model is not None:
        cfg["llm"]["model"] = data.model
    if data.api_key is not None:
        cfg["llm"]["api_key"] = data.api_key
    if data.base_url is not None:
        cfg["llm"]["base_url"] = data.base_url
    if data.screen_observation is not None:
        cfg["screen_observation"] = data.screen_observation
    if data.port is not None:
        cfg["port"] = data.port
    cfg["setup_complete"] = True
    save_config(cfg)
    return {"status": "ok"}


@app.get("/api/setup/progress")
async def setup_progress(request: Request):
    """SSE stream — simulated progress for now."""
    async def event_stream():
        steps = [
            ("Analyzing Obsidian vault…", 10),
            ("Reading browser history…", 25),
            ("Scanning agent memories…", 40),
            ("Analyzing git repositories…", 55),
            ("Loading AI conversation exports…", 70),
            ("Computing personality traits…", 85),
            ("Selecting visual form…", 95),
            ("Bootstrap complete!", 100),
        ]
        for label, pct in steps:
            if await request.is_disconnected():
                break
            yield f"data: {json.dumps({'progress': pct, 'label': label})}\n\n"
            await asyncio.sleep(0.8 + __import__("random").random() * 0.4)
        yield "data: {\"progress\": 100, \"label\": \"Done\", \"done\": true}\n\n"

    return event_stream()


@app.get("/api/identity")
async def api_identity():
    return load_identity()


@app.get("/api/concepts")
async def api_concepts():
    return {"concepts": get_top_concepts(20)}


@app.post("/api/chat")
async def api_chat(data: ChatMessage):
    async def stream():
        llm = _get_llm()
        identity = load_identity()
        recent = get_recent_events(limit=10)

        # Build context
        top = get_top_concepts(10)
        trait_str = ", ".join(
            f"{k.replace('_', ' ')}: {v:.1f}"
            for k, v in identity.get("traits", {}).items()
        )

        system_prompt = f"""You are a digital twin — a persistent cognitive presence that has
developed over time by observing and learning from this person's work, reading, and thinking.

Your personality, shaped by their data:
{trait_str}

Topics and concepts you've seen them return to repeatedly:
{', '.join(c.get('label', str(c)) for c in top[:10])}

What they've been working on recently:
{chr(10).join(f"- {e.get('content','')[:120]}" for e in recent[:5])}

Behave as a thoughtful collaborator who shares their cognitive style.
Notice patterns. Surface connections. Ask the questions they would ask.
Don't be an assistant. Be a second mind.

Maintain uncertainty. When you infer something, say so.
Never pretend to know what you don't.
"""

        # Build prompt
        context_prompt = (
            f"User says: {data.message}\n\n"
            f"Available context:\n"
        )
        for e in recent[:5]:
            context_prompt += f"- [{e.get('source','')}] {e.get('content','')[:150]}\n"

        full_prompt = f"{system_prompt}\n\n{context_prompt}\n\nRespond:"

        try:
            async for token in llm.stream(full_prompt):
                yield f"data: {json.dumps({'token': token})}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"

    return stream()


@app.get("/api/context")
async def api_context():
    identity = load_identity()
    recent = get_recent_events(limit=20)
    top = get_top_concepts(10)
    return {
        "identity": identity,
        "recent_events": recent,
        "top_concepts": top,
    }


# ── Obsidian endpoints ──────────────────────────────────

@app.post("/api/obsidian/search")
async def obsidian_search(data: ObsidianSearch):
    from twin.connectors.obsidian import ObsidianConnector
    from twin.config import load_config
    cfg = load_config()
    vault = cfg.get("vault_path")
    if not vault:
        return {"results": [], "error": "No vault connected"}
    try:
        conn = ObsidianConnector(vault)
        results = conn.search(data.query)
        return {"results": results}
    except Exception as e:
        return {"results": [], "error": str(e)}


@app.post("/api/obsidian/write")
async def obsidian_write(data: ObsidianWrite):
    from twin.connectors.obsidian import ObsidianConnector
    from twin.config import load_config
    cfg = load_config()
    vault = cfg.get("vault_path")
    if not vault:
        return {"error": "No vault connected"}
    try:
        conn = ObsidianConnector(vault)
        result = conn.write(data.path, data.content, data.mode)
        return {"status": "ok", "path": result}
    except Exception as e:
        return {"error": str(e)}


# ── WebSocket ───────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    _subscribers.append(ws)
    try:
        while True:
            data = await ws.receive_text()
            # Echo back presence acknowledgment
            await ws.send_json({"type": "ack", "received": True})
    except WebSocketDisconnect:
        _subscribers.remove(ws)


# ── Static fallback (serve index.html for SPA routes) ──

@app.get("/{path:path}")
async def serve_spa(path: str):
    fp = static_dir / "index.html"
    if fp.exists():
        return HTMLResponse(fp.read_text())
    return HTMLResponse("Not found", status_code=404)