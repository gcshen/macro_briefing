# macro_briefing/fetchers/__init__.py

"""
Fetcher subpackage.

This package defines interfaces and implementations for fetching
internet-sourced findings to feed into the macro briefing pipeline.
"""

from .base import FindingsFetcher, NullFetcher

# Optional: export concrete fetchers if you add them
try:
    from .rss_fetcher import RSSFetcher
except ImportError:
    RSSFetcher = None  # feedparser not installed or file missing

__all__ = [
    "FindingsFetcher",
    "NullFetcher",
    "RSSFetcher",
]
