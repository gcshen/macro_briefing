from __future__ import annotations
import os
from typing import Dict
from pydantic import BaseModel, Field

from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv(), override=False)

class LLMError(Exception):
    """Generic error for LLM/transport issues."""

class Config(BaseModel):
    openrouter_base_url: str = Field(default_factory=lambda: os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"))
    openrouter_api_key: str = Field(default_factory=lambda: os.environ.get("OPENROUTER_API_KEY", ""))
    openrouter_site_url: str = Field(default_factory=lambda: os.environ.get("OPENROUTER_SITE_URL", ""))
    openrouter_app_name: str = Field(default_factory=lambda: os.environ.get("OPENROUTER_APP_NAME", ""))
    default_model: str = Field(default_factory=lambda: os.environ.get("OPENROUTER_MODEL", "openai/gpt-5-chat"))
    timeout_seconds: float = 60.0

    def headers(self) -> Dict[str, str]:
        if not self.openrouter_api_key:
            raise LLMError("Missing OPENROUTER_API_KEY")
        h = {
            "Authorization": f"Bearer {self.openrouter_api_key}",
            "Content-Type": "application/json",
        }
        if self.openrouter_site_url:
            h["HTTP-Referer"] = self.openrouter_site_url
        if self.openrouter_app_name:
            h["X-Title"] = self.openrouter_app_name
        return h

    def chat_url(self) -> str:
        return f"{self.openrouter_base_url}/chat/completions"
