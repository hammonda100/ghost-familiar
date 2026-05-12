"""ChromaDB wrapper for semantic search."""

import chromadb
import hashlib
import json
from pathlib import Path
from typing import Optional

from twin.config import get_chroma_path

_persistent_client = None


def _get_client():
    global _persistent_client
    if _persistent_client is None:
        _persistent_client = chromadb.PersistentClient(path=str(get_chroma_path()))
    return _persistent_client


COLLECTION_NAME = "twin_observations"


def get_or_create_collection():
    try:
        client = _get_client()
        return client.get_collection(name=COLLECTION_NAME)
    except ValueError:
        client = _get_client()
        return client.create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )


def add_document(
    text: str,
    source: str,
    doc_id: str | None = None,
    metadata: Optional[dict] = None,
) -> str:
    """Add a document to the vector store. Returns the embedding ID."""
    if doc_id is None:
        doc_id = hashlib.sha256(text.encode()).hexdigest()[:16]

    coll = get_or_create_collection()
    meta = {"source": source, **(metadata or {})}

    try:
        coll.add(
            documents=[text],
            ids=[doc_id],
            metadatas=[meta],
        )
    except Exception:
        # Duplicate ID — update instead
        coll.update(
            documents=[text],
            ids=[doc_id],
            metadatas=[meta],
        )
    return doc_id


def search(query: str, n_results: int = 5) -> list[dict]:
    """Semantic search across all stored documents."""
    coll = get_or_create_collection()
    results = coll.query(
        query_texts=[query],
        n_results=n_results,
    )
    output = []
    if results["documents"] and results["documents"][0]:
        for i in range(len(results["ids"][0])):
            output.append({
                "id": results["ids"][0][i],
                "document": results["documents"][0][i],
                "source": (results["metadatas"][0][i] or {}).get("source", "unknown"),
                "distance": results["distances"][0][i] if results.get("distances") else None,
            })
    return output