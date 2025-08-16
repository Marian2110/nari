from datetime import datetime, timezone
from typing import List, Literal, Optional

from pydantic import BaseModel


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class RequestBody(BaseModel):
    messages: List[ChatMessage]
    persona: Optional[Literal["elev", "profesor", "parinte"]] = None


class CreateSessionRequest(BaseModel):
    persona: Literal["elev", "profesor", "parinte"]
    title: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    timestamp: datetime = datetime.now(timezone.utc)


class ChatHistory(BaseModel):
    messages: List[ChatMessage] = []
    responses: List[ChatResponse] = []
