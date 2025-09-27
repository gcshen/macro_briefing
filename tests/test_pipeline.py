from __future__ import annotations
from macro_briefing.pipeline import MacroBriefingPipeline
from macro_briefing.client import OpenRouterClient
from macro_briefing.types import ChatResponse, ChatChoice, ChatMessage
from macro_briefing.fetchers.base import FindingsFetcher

class StubFetcher(FindingsFetcher):
    def fetch(self, query: str) -> str:
        return "- US CPI rose 2.9% y/y. (BLS, [link](https://example.com), 2025-09-11)"

class StubClient(OpenRouterClient):
    def chat(self, req):
        # Return a pre-baked response without calling the network
        content = "## Global Macro\n- US CPI rose 2.9% y/y. (BLS, [link](https://example.com), 2025-09-11)\n\n## Geopolitical\n\n## Fixed Income and Currencies (G10 + Emerging Markets)\n\n## Macro Print Recap\n"
        return ChatResponse(choices=[ChatChoice(index=0, message=ChatMessage(role="assistant", content=content))])

def test_pipeline_generate():
    pipeline = MacroBriefingPipeline(client=StubClient(), fetcher=StubFetcher())
    out = pipeline.generate("Past week")
    assert "Global Macro" in out
    assert "2.9%" in out
