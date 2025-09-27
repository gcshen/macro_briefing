from __future__ import annotations
import datetime as dt
from typing import Iterable, List, Optional
import feedparser

from .base import FindingsFetcher

def _fmt_date(d: dt.datetime) -> str:
    return d.strftime("%Y-%m-%d")

class RSSFetcher(FindingsFetcher):
    """
    Minimal example: pull items from multiple RSS feeds and format as markdown bullets.
    You should filter/score/dedupe according to your needs.
    """
    def __init__(self, feeds: Iterable[str], max_items: int = 30):
        self.feeds = list(feeds)
        self.max_items = max_items

    def fetch(self, query: str) -> str:
        items: List[str] = []
        for url in self.feeds:
            parsed = feedparser.parse(url)
            for entry in parsed.entries[: self.max_items // max(1, len(self.feeds))]:
                title = entry.get("title", "").strip()
                link = entry.get("link", "").strip()
                published = entry.get("published_parsed")
                date = dt.datetime(*published[:6]) if published else dt.datetime.utcnow()
                source = (parsed.feed.get("title") or "RSS").strip()
                # Keep lines short; the model will group them under sections per your system prompt.
                items.append(f"- {title} ({source}, [{source}]({link}), {_fmt_date(date)})")
        # You may dedupe by title/link here, or group by theme (Global Macro, etc.) before passing to the model.
        return "\n".join(items)
