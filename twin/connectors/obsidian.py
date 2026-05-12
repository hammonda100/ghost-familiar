"""Live Obsidian vault connector with watcher."""

import re
import time
from pathlib import Path
from datetime import datetime, timezone

from twin.connectors.base import Connector
from twin.config import get_chroma_path
from twin.db.events import log_event, upsert_concept, upsert_concept_link, get_top_concepts
from twin.db.vectors import add_document, search

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    HAS_WATCHDOG = True
except ImportError:
    HAS_WATCHDOG = False


class ObsidianConnector(Connector):
    def __init__(self, vault_path: str):
        self.vault = Path(vault_path).resolve()
        self._observer = None
        self._indexed_files = set()

    def index_vault(self) -> int:
        """Walk vault, index all .md files into ChromaDB."""
        count = 0
        for f in self.vault.rglob("*.md"):
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
                rel = str(f.relative_to(self.vault))
                tags = self._extract_tags(text)
                title = f.stem
                word_count = len(text.split())
                backlinks = self._extract_backlinks(text)

                doc_id = add_document(
                    text=text[:5000],
                    source="obsidian",
                    doc_id=rel,
                    metadata={
                        "path": rel, "title": title, "tags": tags,
                        "word_count": word_count, "backlink_count": len(backlinks),
                        "last_modified": f.stat().st_mtime,
                    },
                )

                # Log event
                log_event(
                    source="obsidian",
                    content=text[:500],
                    summary=f"Indexed note: {title}",
                    concept_ids=[],
                    embedding_id=doc_id,
                )

                # Upsert concepts for tags
                for tag in set(tags):
                    upsert_concept(tag, tag)

                self._indexed_files.add(str(f))
                count += 1
            except Exception:
                continue
        return count

    def search(self, query: str) -> list[dict]:
        results = search(query)
        output = []
        for r in results:
            meta = r.get("source", "")
            # Read snippet from disk if possible
            snippet = ""
            try:
                p = self.vault / r["id"]
                if p.exists():
                    text = p.read_text(encoding="utf-8", errors="replace")
                    snippet = text[:300]
            except Exception:
                pass
            output.append({
                "path": r["id"],
                "snippet": snippet,
                "score": r.get("distance"),
            })
        return output

    def write(self, path: str, content: str, mode: str = "append") -> str:
        out = self.vault / path
        if not out.parent.exists():
            out.parent.mkdir(parents=True, exist_ok=True)

        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
        block = f"\n\n---\n*Twin · {ts}*\n{content}"

        if mode == "append":
            out.write_text(block + "\n", encoding="utf-8")
        else:
            out.write_text(content + "\n", encoding="utf-8")

        self.index_vault()
        return str(out)

    def subscribe(self, callback):
        """Start file watcher."""
        if not HAS_WATCHDOG:
            print("watchdog not installed — file watching unavailable")
            return
        self._observer = Observer()
        self._observer.schedule(
            TwinFileHandler(callback, self),
            str(self.vault),
            recursive=True,
        )
        self._observer.start()

    def unsubscribe(self):
        if self._observer:
            self._observer.stop()
            self._observer.join()

    # ── Helpers ──────────────────────────────────────────

    @staticmethod
    def _extract_tags(text: str) -> list[str]:
        return re.findall(r'(?<!#)#([\w/]+)', text)

    @staticmethod
    def _extract_backlinks(text: str) -> list[str]:
        return re.findall(r'\[\[([^\]]+)\]\]', text)


class TwinFileHandler:
    """Watchdog handler that re-indexes changed files."""

    def __init__(self, callback, connector: ObsidianConnector):
        self.callback = callback
        self.connector = connector

    def on_modified(self, event):
        if not event.is_directory and event.src_path.endswith('.md'):
            time.sleep(0.5)  # debounce
            self.connector.index_vault()
            if self.callback:
                self.callback("obsidian", event.src_path)