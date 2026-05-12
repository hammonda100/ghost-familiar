"""SQLite event log for twin observations."""

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from twin.config import get_db_path

_local = threading.local()


def _get_conn() -> sqlite3.Connection:
    """Thread-local connection."""
    if not hasattr(_local, "conn") or _local.conn is None:
        _local.conn = sqlite3.connect(str(get_db_path()), check_same_thread=False)
        _local.conn.execute("PRAGMA journal_mode=WAL")
        _local.conn.execute("PRAGMA foreign_keys=ON")
        _init_schema(_local.conn)
    return _local.conn


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            source TEXT NOT NULL,
            content TEXT NOT NULL,
            summary TEXT,
            concept_ids TEXT,
            embedding_id TEXT
        );

        CREATE TABLE IF NOT EXISTS concepts (
            id TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            weight REAL DEFAULT 1.0,
            attention_duration INTEGER DEFAULT 0,
            revisit_count INTEGER DEFAULT 0,
            last_seen TEXT,
            first_seen TEXT,
            embedding_id TEXT
        );

        CREATE TABLE IF NOT EXISTS concept_links (
            concept_a TEXT,
            concept_b TEXT,
            strength REAL DEFAULT 0.5,
            reason TEXT,
            created TEXT,
            PRIMARY KEY (concept_a, concept_b)
        );
    """)
    conn.commit()


# ── Events ──────────────────────────────────────────────

def log_event(
    source: str,
    content: str,
    summary: str | None = None,
    concept_ids: list[str] | None = None,
    embedding_id: str | None = None,
) -> int:
    conn = _get_conn()
    now = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        """INSERT INTO events (timestamp, source, content, summary, concept_ids, embedding_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (now, source, content, summary, json.dumps(concept_ids or []), embedding_id),
    )
    conn.commit()
    return cur.lastrowid


def get_recent_events(limit: int = 50) -> list[dict]:
    conn = _get_conn()
    rows = conn.execute(
        "SELECT id, timestamp, source, content, summary FROM events ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [
        {"id": r[0], "timestamp": r[1], "source": r[2], "content": r[3], "summary": r[4]}
        for r in rows
    ]


# ── Concepts ────────────────────────────────────────────

def upsert_concept(
    cid: str,
    label: str,
    weight: float = 1.0,
    embedding_id: str | None = None,
) -> None:
    conn = _get_conn()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO concepts (id, label, weight, first_seen, last_seen, embedding_id)
           VALUES (?, ?, ?, ?, ?, ?)
           ON CONFLICT(id) DO UPDATE SET
               weight = weight + ?,
               revisit_count = revisit_count + 1,
               last_seen = ?,
               embedding_id = COALESCE(?, embedding_id)""",
        (cid, label, weight, now, now, embedding_id, weight, now, embedding_id),
    )
    conn.commit()


def get_top_concepts(limit: int = 20) -> list[dict]:
    conn = _get_conn()
    rows = conn.execute(
        "SELECT id, label, weight, revisit_count, last_seen FROM concepts ORDER BY weight DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [
        {"id": r[0], "label": r[1], "weight": r[2], "revisit_count": r[3], "last_seen": r[4]}
        for r in rows
    ]


# ── Concept links ───────────────────────────────────────

def upsert_concept_link(a: str, b: str, strength: float = 0.5, reason: str | None = None) -> None:
    conn = _get_conn()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO concept_links (concept_a, concept_b, strength, reason, created)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(concept_a, concept_b) DO UPDATE SET
               strength = (strength * revisit_count + ?) / (revisit_count + 1),
               revisit_count = revisit_count + 1""",
        (a, b, reason, now, strength, strength),
    )
    conn.commit()


def get_concept_neighbors(cid: str, limit: int = 10) -> list[dict]:
    conn = _get_conn()
    rows = conn.execute(
        """SELECT concept_a, concept_b, strength FROM concept_links
           WHERE concept_a = ? OR concept_b = ?
           ORDER BY strength DESC LIMIT ?""",
        (cid, cid, limit),
    ).fetchall()
    return [
        {"other": r[0] if r[0] != cid else r[1], "strength": r[2]}
        for r in rows
    ]