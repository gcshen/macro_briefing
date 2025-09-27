from __future__ import annotations
from typing import Optional
import typer

from .config import Config
from .client import OpenRouterClient
from .pipeline import MacroBriefingPipeline
from .fetchers.base import NullFetcher
# from .fetchers.rss_fetcher import RSSFetcher  # optional

app = typer.Typer(help="Macro briefing generator (OpenRouter)")

@app.command("brief")
def brief(
    query: str = typer.Option("Past week global macro + markets recap", help="High-level query or time window"),
    findings_file: Optional[str] = typer.Option(None, help="Path to a markdown file with internet-sourced findings"),
    stream: bool = typer.Option(False, help="Stream output to stdout"),
    model: Optional[str] = typer.Option(None, help="Override model id"),
    temperature: float = typer.Option(0.0, help="Sampling temperature"),
    max_tokens: Optional[int] = typer.Option(None, help="Max tokens for completion"),
):
    cfg = Config()
    client = OpenRouterClient(cfg)

    # choose a fetcher
    fetcher = NullFetcher()
    # Example:
    # fetcher = RSSFetcher([
    #   "https://feeds.a.dj.com/rss/RSSMarketsMain.xml",
    #   "https://www.reutersagency.com/feed/?best-topics=business-finance&post_type=best",
    # ])

    findings_md = None
    if findings_file:
        with open(findings_file, "r", encoding="utf-8") as f:
            findings_md = f.read()

    pipeline = MacroBriefingPipeline(client=client, fetcher=fetcher, model=model or cfg.default_model,
                                     temperature=temperature, max_tokens=max_tokens)

    if stream:
        for chunk in pipeline.stream_generate(query, findings_markdown=findings_md):
            print(chunk, end="", flush=True)
        print()
    else:
        out = pipeline.generate(query, findings_markdown=findings_md)
        print(out)
