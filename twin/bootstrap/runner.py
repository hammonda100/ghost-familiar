"""Bootstrap runner — orchestrates first-run analysis."""

import asyncio
from typing import Callable
from twin.config import load_config
from twin.db.events import get_recent_events
from twin.db.identity import load_identity, save_identity
from twin.personality.inference import infer_personality
from twin.personality.visual import select_visual_form

BootstrapCallback = Callable[[int, str], None]


def _emit(progress: int, label: str, cb: BootstrapCallback | None = None):
    if cb:
        cb(progress, label)


def run_bootstrap(rebuild: bool = False, callback: BootstrapCallback | None = None) -> dict:
    """Run the full bootstrap pipeline. Returns identity dict."""
    identity = load_identity()

    # Skip if already bootstrapped and not rebuilding
    if identity.get("bootstrapped_at") and not rebuild:
        return identity

    # Collect all signals
    signals = {}

    # 1. Obsidian
    signals.update(_bootstrap_obsidian(callback))

    # 2. Browser history
    signals.update(_bootstrap_browser(callback))

    # 3. Agent memories / AI exports
    signals.update(_bootstrap_conversations(callback))

    # 4. Git repos
    signals.update(_bootstrap_git(callback))

    # 5. Infer personality
    traits = infer_personality(signals)
    identity["traits"] = traits
    identity["top_concepts"] = _extract_top_concepts()

    # 6. Select visual form
    form, params = select_visual_form(traits)
    identity["visual_form"] = form
    identity["visual_params"] = params
    identity["confidence"] = _compute_confidence(traits, signals)

    save_identity(identity)
    _emit(100, "Bootstrap complete!", callback)
    return identity


def _bootstrap_obsidian(cb: BootstrapCallback | None) -> dict:
    from twin.bootstrap.obsidian import ObsidianAnalyzer
    from twin.config import load_config
    signals = {}
    cfg = load_config()
    vault = cfg.get("vault_path")
    if not vault:
        _emit(5, "No vault configured, skipping", cb)
        return signals

    _emit(5, "Analyzing Obsidian vault…", cb)
    try:
        analyzer = ObsidianAnalyzer(vault)
        signals["obsidian"] = analyzer.analyze()
        from twin.connectors.obsidian import ObsidianConnector
        conn = ObsidianConnector(vault)
        signals["obsidian_indexed_notes"] = conn.index_vault()
    except Exception as e:
        signals["obsidian"] = {"error": str(e)}
    return signals


def _bootstrap_browser(cb: BootstrapCallback | None) -> dict:
    from twin.bootstrap.browser import BrowserAnalyzer
    _emit(15, "Reading browser history…", cb)
    signals = BrowserAnalyzer().analyze()
    return {"browser": signals}


def _bootstrap_conversations(cb: BootstrapCallback | None) -> dict:
    from twin.bootstrap.conversations import ConversationAnalyzer
    _emit(30, "Scanning agent memories…", cb)
    signals = ConversationAnalyzer().analyze()
    return {"conversations": signals}


def _bootstrap_git(cb: BootstrapCallback | None) -> dict:
    from twin.bootstrap.git import GitAnalyzer
    _emit(45, "Analyzing git repositories…", cb)
    signals = GitAnalyzer().analyze()
    return {"git": signals}


def _extract_top_concepts(limit: int = 20) -> list[dict]:
    """Extract top concepts from the event database."""
    from twin.db.events import get_top_concepts
    concepts = get_top_concepts(limit)
    return [
        {"label": c["label"], "weight": c["weight"]}
        for c in concepts
    ]


def _compute_confidence(traits: dict, signals: dict) -> float:
    """Compute overall confidence based on signal availability."""
    active_traits = sum(1 for v in traits.values() if 0.0 < v < 1.0)
    if active_traits == 0:
        return 0.0
    # More traits with distinct values = higher confidence
    return min(1.0, active_traits / len(traits))