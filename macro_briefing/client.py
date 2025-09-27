from __future__ import annotations
import json
from typing import Any, Dict, Generator

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .config import Config, LLMError
from .types import ChatRequest, ChatResponse, ChatChoice, ChatMessage

class OpenRouterClient:
    """Transport wrapper for OpenRouter Chat Completions."""

    def __init__(self, cfg: Config | None = None):
        self.cfg = cfg or Config()

    def _make_payload(self, req: ChatRequest) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": req.model,
            "messages": [m.model_dump() for m in req.messages],
            "temperature": req.temperature,
        }
        if req.max_tokens is not None:
            payload["max_tokens"] = req.max_tokens
        if req.response_format is not None:
            payload["response_format"] = req.response_format
        if req.tools is not None:
            payload["tools"] = req.tools
        if req.tool_choice is not None:
            payload["tool_choice"] = req.tool_choice
        if req.stream:
            payload["stream"] = True
        if req.extra:
            payload.update(req.extra)
        return payload

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, LLMError)),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=8),
        stop=stop_after_attempt(4),
        reraise=True,
    )
    def chat(self, req: ChatRequest) -> ChatResponse:
        payload = self._make_payload(req)
        with httpx.Client(timeout=self.cfg.timeout_seconds) as client:
            r = client.post(self.cfg.chat_url(), headers=self.cfg.headers(), json=payload)
            content = r.text  # keep body for debugging
            try:
                data = r.json()
            except Exception:
                data = None

            if r.status_code >= 400:
                # If API returned structured error, prefer that
                if isinstance(data, dict) and "error" in data:
                    raise LLMError(f"HTTP {r.status_code}: {data['error']}")
                raise LLMError(f"HTTP {r.status_code}: {content}")

            if isinstance(data, dict) and "error" in data:
                raise LLMError(str(data["error"]))
        if "error" in data:
            raise LLMError(str(data["error"]))
        choices = []
        for i, ch in enumerate(data.get("choices", [])):
            msg = ch.get("message") or {}
            choices.append(ChatChoice(index=i, finish_reason=ch.get("finish_reason"),
                                      message=ChatMessage(**msg) if msg else None))
        return ChatResponse(id=data.get("id"), model=data.get("model"), choices=choices)

    def stream(self, req: ChatRequest) -> Generator[str, None, None]:
        req.stream = True
        payload = self._make_payload(req)
        with httpx.Client(timeout=self.cfg.timeout_seconds) as client:
            with client.stream("POST", self.cfg.chat_url(), headers=self.cfg.headers(), json=payload) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if not line or not line.startswith(b"data:"):
                        continue
                    line_str = line.decode("utf-8").removeprefix("data:").strip()
                    if line_str == "[DONE]":
                        break
                    try:
                        event = json.loads(line_str)
                        delta = (event.get("choices", [{}])[0] or {}).get("delta", {})
                        chunk = delta.get("content")
                        if chunk:
                            yield chunk
                    except json.JSONDecodeError:
                        continue
