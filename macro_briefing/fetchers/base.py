from __future__ import annotations
from typing import Protocol

class FindingsFetcher(Protocol):
    def fetch(self, query: str) -> str:
        """Return findings as markdown text with sources and dates."""

class NullFetcher:
    """No-op fetcher. Useful when you supply findings yourself."""
    def fetch(self, query: str) -> str:
        return ""
