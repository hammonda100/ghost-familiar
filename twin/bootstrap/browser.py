"""Analyze browser history for personality signals."""

import platform
import sqlite3
import re
from pathlib import Path
from collections import Counter
from datetime import datetime


class BrowserAnalyzer:
    HISTORY_DURATION_DAYS = 30

    def analyze(self) -> dict:
        db_paths = self._find_history_db()
        if not db_paths:
            return {"error": "No browser history found", "domains": []}

        results = {}
        for db_path in db_paths[:2]:  # Check max 2 browsers
            try:
                result = self._analyze_db(db_path)
                results[result.pop("browser")] = result
            except Exception as e:
                results[db_path] = {"error": str(e)}

        return results

    def _find_history_db(self) -> list[Path]:
        paths = []
        system = platform.system()
        home = Path.home()

        if system == "Darwin":
            chrome = home / "Library/Application Support/Google/Chrome/Default/History"
            ff_dir = home / "Library/Application Support/Firefox/Profiles"
            if chrome.exists():
                paths.append(chrome)
            if ff_dir.exists():
                for p in ff_dir.rglob("places.sqlite"):
                    paths.append(p)
                    break
        elif system == "Linux":
            chrome = home / ".config/google-chrome/Default/History"
            ff_dir = home / ".mozilla/firefox"
            if chrome.exists():
                paths.append(chrome)
            if ff_dir.exists():
                for p in ff_dir.rglob("places.sqlite"):
                    paths.append(p)
                    break
        elif system == "Windows":
            chrome = home / r"AppData/Local/Google/Chrome/User Data/Default/History"
            ff_dir = home / r"AppData/Roaming/Mozilla/Firefox/Profiles"
            if chrome.exists():
                paths.append(chrome)
            if ff_dir.exists():
                for p in ff_dir.rglob("places.sqlite"):
                    paths.append(p)
                    break

        return paths

    def _analyze_db(self, db_path: Path) -> dict:
        import shutil
        tmp = Path(db_path.parent / f"twin_history_{db_path.name}")
        shutil.copy2(db_path, tmp)

        try:
            conn = sqlite3.connect(f"file:{tmp}?mode=ro", uri=True)
            browser = "chrome" if "History" in str(db_path) and "Default" in str(db_path) else "firefox"

            if browser == "chrome":
                return self._analyze_chrome(conn) | {"browser": browser}
            else:
                return self._analyze_firefox(conn) | {"browser": browser}
        finally:
            conn.close() if 'conn' in dir() else None
            tmp.unlink(missing_ok=True)

    def _analyze_chrome(self, conn) -> dict:
        cutoff = (self.HISTORY_DURATION_DAYS * 86400 * 1000000)
        # Chrome uses microseconds since 1601
        epoch_1601 = datetime(1601, 1, 1)
        epoch_1970 = datetime(1970, 1, 1)
        offset = int((epoch_1970 - epoch_1601).total_seconds() * 1e6)

        try:
            rows = conn.execute(
                "SELECT url, title, visit_count, last_visit_time FROM urls "
                f"WHERE last_visit_time > {offset - cutoff} AND hidden = 0 "
                "ORDER BY visit_count DESC LIMIT 200"
            ).fetchall()
        except sqlite3.OperationalError:
            rows = []

        domains = []
        domain_counter = Counter()
        hour_pattern = Counter()

        for url, title, visits, last_visit in rows:
            domain = self._extract_domain(url)
            domain_counter[domain] += visits

            # Time of day
            if last_visit > offset:
                ts = (last_visit - offset) / 1e6
                try:
                    dt = datetime.utcfromtimestamp(ts)
                    hour_pattern[dt.hour] += 1
                except (ValueError, OSError):
                    pass

        top_domains = domain_counter.most_common(20)
        domains = [{"domain": d, "visits": c} for d, c in top_domains]

        # Patterns
        search_domains = {"google.com", "bing.com", "duckduckgo.com", "youtube.com", "github.com"}
        search_queries = []
        for url, _, _, _ in rows[:100]:
            domain = self._extract_domain(url)
            if domain in search_domains:
                parsed = self._extract_search_query(url)
                if parsed:
                    search_queries.append(parsed)

        peak_hours = hour_pattern.most_common(5)

        return {
            "domain_count": len(domain_counter),
            "top_domains": domains[:10],
            "search_queries_sample": search_queries[:20],
            "search_query_language": self._language_complexity(search_queries),
            "peak_hours": [{"hour": h, "count": c} for h, c in peak_hours],
            "total_visits_analyzed": sum(v for _, v in top_domains),
        }

    def _analyze_firefox(self, conn) -> dict:
        try:
            rows = conn.execute(
                """SELECT p.url, p.title, p.visit_count,
                   max(h.visit_date) as last_visit
                   FROM moz_places p JOIN moz_historyvisits h ON p.id = h.place_id
                   WHERE p.visit_count > 0
                   GROUP BY p.id
                   ORDER BY p.visit_count DESC LIMIT 200"""
            ).fetchall()
        except sqlite3.OperationalError:
            rows = []

        domain_counter = Counter()
        for url, title, visits, _ in rows:
            domain = self._extract_domain(url)
            domain_counter[domain] += visits

        top_domains = domain_counter.most_common(20)
        return {
            "domain_count": len(domain_counter),
            "top_domains": [{"domain": d, "visits": c} for d, c in top_domains[:10]],
        }

    def _extract_domain(self, url: str) -> str:
        from urllib.parse import urlparse
        try:
            parsed = urlparse(url)
            host = parsed.hostname or ""
            # Strip www
            return host.removeprefix("www.").removeprefix("m.")
        except Exception:
            return "unknown"

    def _extract_search_query(self, url: str) -> str | None:
        from urllib.parse import urlparse, parse_qs
        try:
            parsed = urlparse(url)
            qs = parse_qs(parsed.query)
            for key in ("q", "query", "search"):
                if key in qs:
                    return qs[key][0][:100]
        except Exception:
            pass
        return None

    def _language_complexity(self, queries: list[str]) -> dict:
        """Analyze search query language patterns."""
        total = max(len(queries), 1)
        long_queries = sum(1 for q in queries if len(q.split()) > 5)
        english = sum(1 for q in queries if q.isascii())
        return {
            "avg_length": round(sum(len(q) for q in queries) / total, 1),
            "long_query_ratio": round(long_queries / total, 2),
            "english_ratio": round(english / total, 2),
        }