# macro_briefing/pipeline.py
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Optional, List, Dict

from .client import OpenRouterClient
from .config import Config
from .prompts import MacroBriefingPrompt, last_week_window, overnight_window
from .types import ChatRequest, ChatMessage


# -----------------------------
# Utilities
# -----------------------------
def _count_section_bullets(md: str) -> Dict[str, int]:
    """
    Count bullets per section based on '## ' headers.
    Returns a dict: {section_title: bullet_count}.
    """
    counts: Dict[str, int] = {}
    current: Optional[str] = None
    for ln in md.splitlines():
        if ln.startswith("## "):
            current = ln.strip("# ").strip()
            counts[current] = 0
        elif current and ln.strip().startswith("- "):
            counts[current] += 1
    return counts


class _NullFetcher:
    """Default fetcher stub. Returns an empty findings string."""
    def fetch(self, _query: str) -> str:
        return ""


# -----------------------------
# Pipeline
# -----------------------------
class MacroBriefingPipeline:
    """
    Orchestrates: (prompt) -> (OpenRouter chat completion) -> (markdown briefing).
    """

    def __init__(
        self,
        client: Optional[OpenRouterClient] = None,
        model: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
        fetcher: Optional[object] = None,
    ) -> None:
        self.client = client or OpenRouterClient(Config())
        self.model = model or self.client.cfg.default_model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.fetcher = fetcher or _NullFetcher()

    def generate(
        self,
        query: str,
        findings_markdown: Optional[str] = None,
        *,
        window_mode: str = "week",        # 'week' or 'overnight'
        per_section_min: int = 8,         # retry if any section has < this many bullets
        total_min_bullets: int = 30,      # retry if total bullets < this
    ) -> str:
        """
        Generate the macro briefing.
        """
        # 1) Findings (optional, usually empty when using :online browsing)
        findings_md = findings_markdown if findings_markdown is not None else self.fetcher.fetch(query)

        # 2) Build messages for the chosen window
        messages: List[ChatMessage] = MacroBriefingPrompt.build_messages(
            findings_md,
            query_hint=query,
            window_mode=window_mode,
        )

        # 3) Choose window & browsing breadth
        if window_mode == "overnight":
            # Use a slightly wider capture (30h) to cover Asia→Europe→US handoff
            # We still tell the browser to stay strict, but we give it more chance to find credible items.
            now_utc = datetime.now(timezone.utc)
            end_ts = now_utc.replace(second=0, microsecond=0).isoformat().replace("+00:00", "Z")
            start_ts = (now_utc - timedelta(hours=30)).replace(second=0, microsecond=0).isoformat().replace("+00:00", "Z")
            start, end = start_ts, end_ts
            widen_hours = 12     # one retry can widen ±12h if thin
            max_results = 32     # broader fetch for overnight
            mode_label = "Overnight"
        else:
            start, end = last_week_window()
            widen_hours = 48     # ±2 days
            max_results = 28     # broad but reasonable for weekly
            mode_label = "Past week"

        # 4) Build plugin hints (only if using an :online model)
        # Add an explicit exclude list to reduce low-signal domains.
        extra = {}
        if isinstance(self.model, str) and self.model.endswith(":online"):
            search_hint = (
                f"Search within {start} to {end}. "
                f"If sparse, allow ±{widen_hours}h only. "
                "Prefer primary/statistical releases (BLS, DOL, BEA, ECB, Eurostat, BoE/ONS, BoJ/MoF, PBoC/NBS, "
                "BoC/StatCan, Banxico/INEGI, BCB/IBGE, BCCh/INE, BCRP/INEI; official CB statements) and "
                "tier-1 wires (Reuters, AP, Bloomberg, FT, WSJ, Nikkei, Yonhap, CNA, SCMP). "
                "Exclude low-signal aggregators: site:seekingalpha.com OR site:fxstreet.com OR site:investing.com OR site:dailyfx.com. "
                "Collect by section: "
                "PRINT = official numbers (m/m, y/y) only; "
                "GM = cross-asset tone/policy/flows (no numbers); "
                "FI/FX = rates/curves/issuance/FX pairs (no numbers); "
                'GEO = bullets grouped under "NA", "EMEA", "APAC", "LATAM". '
                "Avoid fund marketing posts; cite exact dates in (Source, [link], YYYY-MM-DD)."
            )
            extra = {
                "plugins": [
                    {
                        "id": "web",
                        "max_results": max_results,
                        "search_prompt": search_hint,
                    }
                ]
            }

        # 5) First attempt
        req = ChatRequest(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
            max_tokens=self.max_tokens or 3200,
            extra=extra,
        )
        resp = self.client.chat(req)
        text = resp.text().strip()

        # 6) Evaluate density (per-section + total) to decide on a single retry
        counts = _count_section_bullets(text)
        total_bullets = sum(counts.values())
        too_thin = (
            total_bullets < total_min_bullets
            or any(v < per_section_min for v in counts.values())
            or "no validated findings" in text.lower()
            or "no qualifying items" in text.lower()
        )
        if not too_thin:
            return text

        # 7) Single fallback retry: widen time & fetch more results
        if window_mode == "overnight":
            # start/end are ISO timestamps with Z
            end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
            start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
            widen_start_dt = start_dt - timedelta(hours=widen_hours)
            widen_end_dt = end_dt + timedelta(hours=widen_hours)
            widen_start = widen_start_dt.replace(second=0, microsecond=0).isoformat().replace("+00:00", "Z")
            widen_end = widen_end_dt.replace(second=0, microsecond=0).isoformat().replace("+00:00", "Z")
        else:
            # start/end are dates
            base_start = date.fromisoformat(start)
            base_end = date.fromisoformat(end)
            widen_start = (base_start - timedelta(days=widen_hours // 24)).isoformat()
            widen_end = (base_end + timedelta(days=widen_hours // 24)).isoformat()

        widened_user = MacroBriefingPrompt.build_user_payload(
            findings_md, widen_start, widen_end, query, f"{mode_label} (widened)"
        )
        widened_messages: List[ChatMessage] = [
            messages[0],  # same system
            ChatMessage(role="user", content=widened_user),
        ]

        extra_retry = {}
        if isinstance(self.model, str) and self.model.endswith(":online"):
            extra_retry = {
                "plugins": [
                    {
                        "id": "web",
                        "max_results": max_results + 8,  # fetch a bit more on retry
                        "search_prompt": (
                            f"Search within {widen_start} to {widen_end}. "
                            "Use the same source preferences and section collection rules as before. "
                            "Continue to exclude site:seekingalpha.com OR site:fxstreet.com OR site:investing.com OR site:dailyfx.com."
                        ),
                    }
                ]
            }

        req2 = ChatRequest(
            model=self.model,
            messages=widened_messages,
            temperature=self.temperature,
            max_tokens=(self.max_tokens or 3400),
            extra=extra_retry,
        )
        resp2 = self.client.chat(req2)
        text2 = resp2.text().strip()
        return text2 or text
