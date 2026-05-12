"""Browser history connector (read-only)."""

from twin.bootstrap.browser import BrowserAnalyzer


class BrowserConnector:
    """Minimal connector wrapping the analyzer."""

    def __init__(self):
        self.analyzer = BrowserAnalyzer()

    def search(self, query: str) -> list[dict]:
        result = self.analyzer.analyze()
        domains = result.get("chrome", result.get("firefox", {})).get("top_domains", [])
        return [d for d in domains if query.lower() in d.get("domain", "").lower()]

    def recent_activity(self, limit: int = 10) -> dict:
        result = self.analyzer.analyze()
        return result