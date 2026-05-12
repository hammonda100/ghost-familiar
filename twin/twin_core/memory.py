"""Memory retrieval and synthesis."""

from twin.db.events import get_recent_events, get_top_concepts, get_concept_neighbors
from twin.db.vectors import search


def retrieve_memories(query: str, limit: int = 10) -> list[dict]:
    """Retrieve memories relevant to a query."""
    results = []

    # Semantic search in vector store
    vector_hits = search(query, n_results=limit)
    for hit in vector_hits:
        results.append({
            "type": "semantic",
            "content": hit.get("document", ""),
            "source": hit.get("source", "unknown"),
            "relevance": hit.get("distance"),
        })

    # Recent events
    recent = get_recent_events(limit=10)
    results.append({
        "type": "recent",
        "content": [e["content"] for e in recent[:5]],
        "source": "local",
    })

    # Top concepts
    concepts = get_top_concepts(10)
    if concepts:
        results.append({
            "type": "concepts",
            "content": [c["label"] for c in concepts[:5]],
            "source": "identity",
        })

    return results


def synthesize_memory(query: str, memories: list[dict]) -> str:
    """Synthesize retrieved memories into a narrative summary."""
    parts = []
    for m in memories:
        if m["type"] == "semantic":
            snippet = m["content"][:200]
            parts.append(f"[{m['source']}] {snippet}")
        elif m["type"] == "concepts":
            parts.append(f"Key concepts: {', '.join(m['content'][:5])}")
    return "\n".join(parts[:5])