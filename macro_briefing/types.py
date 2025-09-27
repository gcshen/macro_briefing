from __future__ import annotations
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
    temperature: float = 0.0
    max_tokens: Optional[int] = None
    response_format: Optional[Dict[str, Any]] = None
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[str | Dict[str, Any]] = None
    stream: bool = False
    extra: Dict[str, Any] = Field(default_factory=dict)

class ChatChoiceDelta(BaseModel):
    role: Optional[str] = None
    content: Optional[str] = None

class ChatChoice(BaseModel):
    index: int
    finish_reason: Optional[str] = None
    message: Optional[ChatMessage] = None
    delta: Optional[ChatChoiceDelta] = None

class ChatResponse(BaseModel):
    id: Optional[str] = None
    model: Optional[str] = None
    choices: List[ChatChoice] = Field(default_factory=list)

    def text(self) -> str:
        if not self.choices:
            return ""
        msg = self.choices[0].message
        return msg.content if msg else ""
