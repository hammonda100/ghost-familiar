"""Analyze git repositories for personality signals."""

import re
import subprocess
from pathlib import Path
from collections import Counter
from datetime import datetime


class GitAnalyzer:
    SCAN_DIRS = [
        Path.home() / "code",
        Path.home() / "projects",
        Path.home() / "dev",
        Path.home() / "src",
        Path.home() / "repos",
        Path.home() / "workspace",
    ]

    def analyze(self) -> dict:
        repos = self._find_repos()
        if not repos:
            return {"error": "No git repositories found"}

        all_commits = []
        lang_counter = Counter()
        total_repos = len(repos)
        commit_messages = []

        for repo in repos[:20]:
            try:
                commits = self._analyze_repo(repo)
                all_commits.extend(commits)
                commit_messages.extend([c["message"] for c in commits])
                lang_counter.update(self._detect_languages(repo))
            except Exception:
                continue

        timestamps = sorted([c["timestamp"] for c in all_commits])
        avg_interval = 0
        if len(timestamps) > 1:
            intervals = [timestamps[i+1] - timestamps[i] for i in range(len(timestamps)-1)]
            avg_interval = sum(intervals) / len(intervals)

        return {
            "repo_count": total_repos,
            "total_commits_analyzed": len(all_commits),
            "avg_commit_message_length": round(
                sum(len(m) for m in commit_messages) / max(len(commit_messages), 1), 1
            ),
            "commit_message_styles": self._classify_messages(commit_messages)[:5],
            "commits_per_week": round(len(all_commits) / max(len(timestamps) / 7, 1), 1) if timestamps else 0,
            "avg_commit_interval_hours": round(avg_interval / 3600, 1),
            "languages": dict(lang_counter.most_common(10)),
            "commit_cadence": {
                "hourly_distribution": self._hourly_dist(all_commits),
                "weekday_distribution": self._weekday_dist(all_commits),
            },
            "top_contributors": [c["author"] for c in all_commits[:5]],
        }

    def _find_repos(self) -> list[Path]:
        repos = []
        for base in self.SCAN_DIRS:
            if not base.exists():
                continue
            for item in base.iterdir():
                if item.is_dir() and (item / ".git").exists():
                    repos.append(item)
        for item in Path.home().iterdir():
            if item.is_dir() and (item / ".git").exists() and item.name != ".twin":
                repos.append(item)
        return repos

    def _analyze_repo(self, repo: Path) -> list[dict]:
        try:
            result = subprocess.run(
                ["git", "log", "--oneline", "-50", "--format=%H|%an|%ae|%at|%s"],
                capture_output=True, text=True, timeout=15, cwd=str(repo),
            )
            if result.returncode != 0:
                return []
            commits = []
            for line in result.stdout.strip().split("\n"):
                if not line:
                    continue
                parts = line.split("|")
                if len(parts) >= 5:
                    commits.append({
                        "hash": parts[0][:8], "author": parts[1],
                        "email": parts[2], "timestamp": int(parts[3]),
                        "message": "|".join(parts[4:]), "repo": str(repo.name),
                    })
            return commits
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return []

    def _detect_languages(self, repo: Path) -> dict:
        ext_map = {
            ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript",
            ".java": "Java", ".go": "Go", ".rs": "Rust", ".rb": "Ruby",
            ".c": "C", ".cpp": "C++", ".cs": "C#", ".swift": "Swift",
            ".kt": "Kotlin", ".html": "HTML", ".css": "CSS",
            ".md": "Markdown", ".json": "JSON", ".yaml": "YAML",
            ".sh": "Shell", ".sql": "SQL",
        }
        counter = Counter()
        try:
            for f in repo.rglob("*"):
                if f.is_file() and f.suffix:
                    lang = ext_map.get(f.suffix)
                    if lang:
                        counter[lang] += 1
        except Exception:
            pass
        return counter

    def _classify_messages(self, messages: list[str]) -> list[dict]:
        types = {"conventional": 0, "descriptive": 0, "terse": 0, "emoji": 0}
        conventional = re.compile(r'^(feat|fix|docs|style|refactor|test|chore|perf|ci|build)')
        for msg in messages:
            if re.match(r'^[✨🔧🐛📝♻️⬆️🚀🧹🔒📦]', msg):
                types["emoji"] += 1
            elif conventional.match(msg.lower()):
                types["conventional"] += 1
            elif len(msg.split()) > 5:
                types["descriptive"] += 1
            else:
                types["terse"] += 1
        total = max(sum(types.values()), 1)
        return [{"style": k, "ratio": round(v / total, 2)} for k, v in types.items()]

    def _hourly_dist(self, commits: list[dict]) -> dict:
        hours = Counter()
        for c in commits:
            try:
                dt = datetime.utcfromtimestamp(c["timestamp"])
                hours[dt.hour] += 1
            except Exception:
                pass
        return {str(h): hours.get(h, 0) for h in range(24)}

    def _weekday_dist(self, commits: list[dict]) -> dict:
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        weekdays = Counter()
        for c in commits:
            try:
                dt = datetime.utcfromtimestamp(c["timestamp"])
                weekdays[days[dt.weekday()]] += 1
            except Exception:
                pass
        return dict(weekdays)