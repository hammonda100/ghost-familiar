"""Analyze prior AI conversation exports."""

import json
from pathlib import Path
from collections import Counter


class ConversationAnalyzer:
    def analyze(self) -> dict:
        home = Path.home()
        sources = []

        # Search for common export files
        patterns = [
            "conversations.json",           # ChatGPT export
            "*.memory.json",
            "*.jsonl",
            "memories.json",
            "memory.json",
        ]

        found_files = []
        for pattern in patterns[:2]:
            for f in home.rglob(pattern):
                if f.stat().st_size < 50 * 1024 * 1024:  # Skip files > 50MB
                    found_files.append(f)
                    break

        # Also check common directories
        check_dirs = [
            home / ".chatgpt",
            home / "Downloads",
            home / "Desktop",
            home / "Documents",
        ]

        for d in check_dirs:
            if d.exists():
                for f in d.rglob("conversations*.json"):
                    if f not in found_files and f.stat().st_size < 50 * 1024 * 1024:
                        found_files.append(f)

        results = []
        for f in found_files[:10]:
            try:
                content = f.read_text(encoding="utf-8", errors="replace")
                # Try to parse as JSON
                data = json.loads(content)
                analysis = self._analyze_data(data, f.name)
                results.append({"file": str(f), **analysis})
            except Exception as e:
                results.append({"file": str(f), "error": str(e)})

        # Search for ChromaDB / vector stores
        chroma_dirs = list(home.rglob(".chroma"))
        langchain_memory = list(home.rglob("memory*.json"))

        return {
            "export_files_found": len(results),
            "exports": results,
            "chroma_dbs_found": len(chroma_dirs),
            "langchain_memories_found": len(langchain_memory),
            "question_patterns": self._extract_patterns(results),
        }

    def _analyze_data(self, data, filename: str) -> dict:
        """Analyze a single export file's data."""
        result = {"filename": filename}

        # ChatGPT format
        if isinstance(data, dict) and "conversations" in data:
            conversations = data["conversations"]
            result["type"] = "chatgpt"
            result["conversation_count"] = len(conversations)
            topics = Counter()
            question_types = Counter()
            for conv in conversations:
                title = conv.get("title", "")
                if title:
                    topics[title.split()[0]] += 1 if len(title.split()) > 0 else 0

            result["top_topics"] = [t for t, _ in topics.most_common(10)]
            result["avg_title_length"] = round(
                sum(len(c.get("title", "").split()) for c in conversations)
                / max(len(conversations), 1), 1
            )

        # Claude format
        elif isinstance(data, list):
            result["type"] = "messages_array"
            result["message_count"] = len(data)
            topics = Counter()
            if len(data) > 0 and isinstance(data[0], dict):
                for msg in data:
                    content = str(msg.get("content", msg.get("text", "")))[:200]
                    if content:
                        words = content.lower().split()
                        for w in words[:50]:
                            if len(w) > 5:
                                topics[w] += 1

            result["recurring_terms"] = [t for t, _ in topics.most_common(10)]

        # Generic JSON with keys
        elif isinstance(data, dict):
            result["type"] = "generic_json"
            result["keys"] = list(data.keys())[:10]

        return result

    def _extract_patterns(self, results: list[dict]) -> dict:
        """Extract question/topic patterns from all exports."""
        all_topics = []
        total_conversations = 0
        coding_related = 0
        creative_related = 0
        technical_related = 0

        tech_words = {"code", "function", "api", "database", "server", "python", "javascript", "sql"}
        creative_words = {"design", "art", "creative", "write", "story", "poem", "music"}
        coding_words = {"debug", "error", "algorithm", "deploy", "compile", "git"}

        for r in results:
            for top in r.get("top_topics", []) + r.get("recurring_terms", []):
                all_topics.append(top.lower())
                if any(t in top.lower() for t in tech_words):
                    technical_related += 1
                if any(t in top.lower() for t in creative_words):
                    creative_related += 1
                if any(t in top.lower() for t in coding_words):
                    coding_related += 1
            total_conversations += r.get("conversation_count", r.get("message_count", 0))

        topic_counts = Counter(all_topics)
        return {
            "total_conversations": total_conversations,
            "top_recurring_terms": [t for t, _ in topic_counts.most_common(15)],
            "technical_ratio": round(technical_related / max(total_conversations, 1), 2),
            "creative_ratio": round(creative_related / max(total_conversations, 1), 2),
            "coding_ratio": round(coding_related / max(total_conversations, 1), 2),
        }