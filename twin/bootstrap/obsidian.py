"""Analyze an Obsidian vault for personality signals."""

from pathlib import Path
import re
from collections import Counter


class ObsidianAnalyzer:
    def __init__(self, vault_path: str):
        self.vault = Path(vault_path)

    def analyze(self) -> dict:
        if not self.vault.exists():
            return {"error": f"Vault not found: {self.vault}"}

        md_files = list(self.vault.rglob("*.md"))
        if not md_files:
            return {"note_count": 0}

        total_size = sum(f.stat().st_size for f in md_files)
        word_counts = []
        link_counts = []
        tag_counter = Counter()
        task_done = 0
        task_total = 0
        image_count = 0
        heading_depths = []

        tag_pattern = re.compile(r'#([\w/]+)')
        link_pattern = re.compile(r'\[\[([^\]]+)\]\]')
        image_pattern = re.compile(r'!\[.*?\]\(.*?\)')
        task_pattern = re.compile(r'^- \[([ xX])\]')
        heading_pattern = re.compile(r'^(#{1,6})\s')

        for f in md_files:
            try:
                text = f.read_text(encoding='utf-8', errors='replace')
            except Exception:
                continue

            words = text.split()
            word_counts.append(len(words))

            links = link_pattern.findall(text)
            link_counts.append(len(links))

            tags = tag_pattern.findall(text)
            for t in tags:
                tag_counter[t] += 1

            images = image_pattern.findall(text)
            image_count += len(images)

            for m in task_pattern.finditer(text):
                task_total += 1
                if m.group(1).lower() == 'x':
                    task_done += 1

            for m in heading_pattern.finditer(text):
                heading_depths.append(len(m.group(1)))

        avg_words = sum(word_counts) / max(len(word_counts), 1)
        avg_links = sum(link_counts) / max(len(link_counts), 1)
        completion = task_done / max(task_total, 1)
        avg_heading = sum(heading_depths) / max(len(heading_depths), 1) if heading_depths else 1

        # Vocabulary richness
        all_words = []
        for f in md_files:
            try:
                text = f.read_text(encoding='utf-8', errors='replace').lower()
                all_words.extend(re.findall(r'\b[a-z]{3,}\b', text))
            except Exception:
                pass
        unique_ratio = len(set(all_words)) / max(len(all_words), 1)

        top_tags = tag_counter.most_common(10)

        # Sentence length
        all_sentences = []
        for f in md_files:
            try:
                text = f.read_text(encoding='utf-8', errors='replace')
                sentences = re.split(r'[.!?]+', text)
                all_sentences.extend([len(s.split()) for s in sentences if len(s.split()) > 2])
            except Exception:
                pass
        avg_sentence_len = sum(all_sentences) / max(len(all_sentences), 1)

        return {
            "note_count": len(md_files),
            "total_size_bytes": total_size,
            "avg_words_per_note": round(avg_words, 1),
            "avg_links_per_note": round(avg_links, 2),
            "image_count": image_count,
            "image_ratio": round(image_count / max(len(md_files), 1), 3),
            "task_completion_ratio": round(completion, 3),
            "avg_heading_depth": round(avg_heading, 2),
            "vocabulary_richness": round(unique_ratio, 3),
            "avg_sentence_length": round(avg_sentence_len, 1),
            "top_tags": [{"tag": t, "count": c} for t, c in top_tags],
            "folder_depth": self._folder_depth(),
        }

    def _folder_depth(self) -> int:
        """Maximum nesting depth of folders."""
        if not self.vault.exists():
            return 0
        max_depth = 0
        for p in self.vault.rglob("*"):
            if p.is_dir():
                depth = len(p.relative_to(self.vault).parts)
                max_depth = max(max_depth, depth)
        return max_depth