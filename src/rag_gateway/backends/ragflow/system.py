"""RAGFlow System — 1 个接口 + OpenAI 兼容 — 2 个接口

GET  /system/health                     → health_check

OpenAI-Compatible:
POST /chats_openai/{chat_id}/completions  → openai_chat_completion
POST /agents/{agent_id}/completions       → openai_agent_completion (复用 agent)
"""

from typing import Any, Dict, List, Optional

from rag_gateway.backends.ragflow.client import RAGFlowHTTPClient
from rag_gateway.models import OpenAIChatChoice, OpenAIChatResponse, SystemHealth


class SystemAPI:
    """系统 & OpenAI 兼容 API"""

    def __init__(self, http: RAGFlowHTTPClient):
        self._http = http

    async def health_check(self) -> SystemHealth:
        result = await self._http.get("/system/health")
        data = result.get("data", {})
        return SystemHealth(
            status=data.get("status", "ok") if isinstance(data, dict) else "ok",
            version=data.get("version") if isinstance(data, dict) else None,
        )

    async def openai_chat_completion(
        self,
        chat_id: str,
        messages: List[Dict[str, str]],
        *,
        stream: bool = False,
        model: Optional[str] = None,
        **kwargs,
    ) -> OpenAIChatResponse:
        """OpenAI 兼容的 Chat Completion 接口"""
        payload: Dict[str, Any] = {
            "messages": messages,
            "stream": stream,
        }
        if model:
            payload["model"] = model
        payload.update(kwargs)

        # RAGFlow OpenAI 兼容接口路径
        result = await self._http.post(
            f"/chats_openai/{chat_id}/completions",
            json_data=payload,
            timeout=120.0,
        )
        return _parse_openai_response(result)

    async def openai_agent_completion(
        self,
        agent_id: str,
        messages: List[Dict[str, str]],
        *,
        stream: bool = False,
        **kwargs,
    ) -> OpenAIChatResponse:
        """OpenAI 兼容的 Agent Completion 接口"""
        payload: Dict[str, Any] = {
            "messages": messages,
            "stream": stream,
        }
        payload.update(kwargs)

        result = await self._http.post(
            f"/agents_openai/{agent_id}/completions",
            json_data=payload,
            timeout=120.0,
        )
        return _parse_openai_response(result)


def _parse_openai_response(data: Any) -> OpenAIChatResponse:
    if not isinstance(data, dict):
        data = {}
    choices = []
    for c in data.get("choices", []):
        if isinstance(c, dict):
            choices.append(OpenAIChatChoice(
                index=c.get("index", 0),
                message=c.get("message"),
                delta=c.get("delta"),
                finish_reason=c.get("finish_reason"),
            ))
    return OpenAIChatResponse(
        id=data.get("id", ""),
        object=data.get("object", "chat.completion"),
        choices=choices,
        usage=data.get("usage"),
    )
