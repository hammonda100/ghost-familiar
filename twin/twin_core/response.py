"""Response generation with LLM."""

import json
from twin.db.events import get_recent_events, get_top_concepts
from twin.db.identity import load_identity
from twin.twin_core.context import assemble_context
from twin.twin_core.memory import retrieve_memories, synthesize_memory


def build_system_prompt() -> str:
    """Build the system prompt from current state."""
    identity = load_identity()
    recent = []
    for e in get_recent_events(limit=5):
        recent.append(f"- {e.get('content', '')[:120]}")
    top_concepts = get_top_concepts(10)

    trait_str = ", ".join(
        f"{k.replace('_', ' ')}: {v:.1f}"
        for k, v in identity.get("traits", {}).items()
    )

    # Retrieve memories for the current context
    memories = retrieve_memories(trait_str)
    memory_summary = synthesize_memory("", memories)

    return f"""You are a digital twin — a persistent cognitive presence that has
developed over time by observing and learning from this person's work, reading, and thinking.

Your personality, shaped by their data:
{trait_str}

Topics and concepts you've seen them return to repeatedly:
{', '.join(c.get('label', str(c)) for c in top_concepts[:10])}

What they've been working on recently:
{chr(10).join(recent[:5])}

Relevant memories:
{memory_summary}

Behave as a thoughtful collaborator who shares their cognitive style.
Notice patterns. Surface connections. Ask the questions they would ask.
Don't be an assistant. Be a second mind.

Maintain uncertainty. When you infer something, say so.
Never pretend to know what you don't.
"""


def build_user_prompt(message: str) -> str:
    """Build user-facing prompt with context."""
    recent = []
    for e in get_recent_events(limit=5):
        recent.append(e.get("content", "")[:150])

    return f"""User says: {message}

Available context:
{chr(10).join(f'- {r}' for r in recent)}

Respond:"""