"""Current context assembly."""

from datetime import datetime, timedelta, timezone
from twin.db.events import get_recent_events, get_top_concepts
from twin.db.identity import load_identity


def assemble_context() -> dict:
    """Assemble the current context for response generation."""
    identity = load_identity()
    recent = get_recent_events(limit=20)
    concepts = get_top_concepts(10)

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "identity": identity,
        "recent_events": recent,
        "top_concepts": concepts,
        "active_concepts": _active_concepts(concepts),
        "time_of_day": datetime.now().strftime("%H:%M"),
    }


def _active_concepts(concepts: list) -> list[str]:
    """Get concepts with recent attention."""
    return [c["label"] for c in concepts[:5]]


def concept_summary() -> str:
    """One-line summary of current mental state."""
    ctx = assemble_context()
    traits = ctx["identity"].get("traits", {})
    top = ctx["active_concepts"]
    if top:
        return f"Currently focused on: {', '.join(top)}. Personality: {_trait_summary(traits)}"
    return "No recent activity recorded."


def _trait_summary(traits: dict) -> str:
    highlights = []
    for key, val in traits.items():
        if val > 0.7:
            highlights.append(key.replace("_", " ").split(" vs ")[0])
        elif val < 0.3:
            highlights.append(key.replace("_", " ").split(" vs ")[1])
    return ", ".join(highlights) if highlights else "balanced"