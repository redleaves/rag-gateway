"""RAGFlow Session + Completion — 10 个接口

Chat Assistant Sessions:
  POST   /chats/{chat_id}/sessions                       → create_session
  GET    /chats/{chat_id}/sessions                       → list_sessions
  PUT    /chats/{chat_id}/sessions/{session_id}          → update_session
  DELETE /chats/{chat_id}/sessions                       → delete_sessions
  POST   /chats/{chat_id}/completions                    → completion (含流式 SSE)

Agent Sessions:
  POST   /agents/{agent_id}/sessions                     → create_agent_session
  POST   /agents/{agent_id}/completions                  → agent_completion (含流式)
  GET    /agents/{agent_id}/sessions                     → list_agent_sessions
  DELETE /agents/{agent_id}/sessions                     → delete_agent_sessions

Misc:
  POST   /chats/{chat_id}/sessions/{session_id}/related_questions → related_questions
"""

import json
from typing import Any, AsyncIterator, Dict, List, Optional

from rag_gateway.backends.ragflow.client import RAGFlowHTTPClient
from rag_gateway.models import (
    CompletionChunk,
    CompletionResponse,
    Message,
    RelatedQuestion,
    Session,
    SessionListResponse,
    PageInfo,
)


class SessionAPI:
    """会话 + Completion 封装"""

    def __init__(self, http: RAGFlowHTTPClient):
        self._http = http

    # ============================================================
    # Chat Assistant Sessions
    # ============================================================

    async def create(self, chat_id: str, **kwargs) -> Session:
        result = await self._http.post(f"/chats/{chat_id}/sessions", json_data=kwargs or {})
        return _parse_session(result.get("data", {}))

    async def list(
        self,
        chat_id: str,
        *,
        page: int = 1,
        page_size: int = 30,
        orderby: str = "create_time",
        desc: bool = True,
        name: Optional[str] = None,
        id: Optional[str] = None,
    ) -> SessionListResponse:
        params: Dict[str, Any] = {
            "page": page,
            "page_size": page_size,
            "orderby": orderby,
            "desc": desc,
        }
        if name:
            params["name"] = name
        if id:
            params["id"] = id

        result = await self._http.get(f"/chats/{chat_id}/sessions", params=params)
        data = result.get("data", [])
        sessions = [_parse_session(s) for s in data] if isinstance(data, list) else []
        return SessionListResponse(
            sessions=sessions,
            page_info=PageInfo(total=len(sessions), page=page, page_size=page_size),
        )

    async def update(self, chat_id: str, session_id: str, **kwargs) -> Session:
        result = await self._http.put(
            f"/chats/{chat_id}/sessions/{session_id}",
            json_data=kwargs,
        )
        return _parse_session(result.get("data", {}))

    async def delete(self, chat_id: str, session_ids: List[str]) -> None:
        await self._http.delete(
            f"/chats/{chat_id}/sessions",
            json_data={"ids": session_ids},
        )

    async def completion(
        self,
        chat_id: str,
        question: str,
        *,
        session_id: Optional[str] = None,
        doc_ids: Optional[List[str]] = None,
        metadata_condition: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> CompletionResponse:
        """同步问答 — 等待完整回复"""
        payload: Dict[str, Any] = {
            "question": question,
            "stream": False,
        }
        if session_id:
            payload["session_id"] = session_id
        if doc_ids:
            payload["doc_ids"] = doc_ids
        if metadata_condition:
            payload["metadata_condition"] = metadata_condition
        payload.update(kwargs)

        result = await self._http.post(
            f"/chats/{chat_id}/completions",
            json_data=payload,
            timeout=120.0,
        )
        data = result.get("data", {})
        return _parse_completion(data)

    async def completion_stream(
        self,
        chat_id: str,
        question: str,
        *,
        session_id: Optional[str] = None,
        doc_ids: Optional[List[str]] = None,
        metadata_condition: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> AsyncIterator[CompletionChunk]:
        """流式问答 — SSE 逐 chunk 返回"""
        payload: Dict[str, Any] = {
            "question": question,
            "stream": True,
        }
        if session_id:
            payload["session_id"] = session_id
        if doc_ids:
            payload["doc_ids"] = doc_ids
        if metadata_condition:
            payload["metadata_condition"] = metadata_condition
        payload.update(kwargs)

        async for chunk_data in self._http.request_stream(
            "POST",
            f"/chats/{chat_id}/completions",
            json_data=payload,
            timeout=120.0,
        ):
            yield _parse_completion_chunk(chunk_data)

    # ============================================================
    # Agent Sessions
    # ============================================================

    async def create_agent_session(self, agent_id: str, **kwargs) -> Session:
        result = await self._http.post(f"/agents/{agent_id}/sessions", json_data=kwargs or {})
        return _parse_session(result.get("data", {}))

    async def agent_completion(
        self,
        agent_id: str,
        question: str,
        *,
        session_id: Optional[str] = None,
        **kwargs,
    ) -> CompletionResponse:
        payload: Dict[str, Any] = {
            "question": question,
            "stream": False,
        }
        if session_id:
            payload["session_id"] = session_id
        payload.update(kwargs)

        result = await self._http.post(
            f"/agents/{agent_id}/completions",
            json_data=payload,
            timeout=120.0,
        )
        return _parse_completion(result.get("data", {}))

    async def agent_completion_stream(
        self,
        agent_id: str,
        question: str,
        *,
        session_id: Optional[str] = None,
        **kwargs,
    ) -> AsyncIterator[CompletionChunk]:
        payload: Dict[str, Any] = {
            "question": question,
            "stream": True,
        }
        if session_id:
            payload["session_id"] = session_id
        payload.update(kwargs)

        async for chunk_data in self._http.request_stream(
            "POST",
            f"/agents/{agent_id}/completions",
            json_data=payload,
            timeout=120.0,
        ):
            yield _parse_completion_chunk(chunk_data)

    async def list_agent_sessions(
        self, agent_id: str, **kwargs
    ) -> SessionListResponse:
        params = dict(kwargs)
        result = await self._http.get(f"/agents/{agent_id}/sessions", params=params)
        data = result.get("data", [])
        sessions = [_parse_session(s) for s in data] if isinstance(data, list) else []
        return SessionListResponse(sessions=sessions)

    async def delete_agent_sessions(
        self, agent_id: str, session_ids: List[str]
    ) -> None:
        await self._http.delete(
            f"/agents/{agent_id}/sessions",
            json_data={"ids": session_ids},
        )

    # ============================================================
    # Related Questions
    # ============================================================

    async def related_questions(
        self,
        chat_id: str,
        question: str,
        **kwargs,
    ) -> List[RelatedQuestion]:
        payload = {"question": question, **kwargs}
        result = await self._http.post(
            f"/chats/{chat_id}/related_questions",
            json_data=payload,
        )
        data = result.get("data", [])
        return [RelatedQuestion(question=q) for q in data] if isinstance(data, list) else []


# ============================================================
# Parsers
# ============================================================

def _parse_session(data: Any) -> Session:
    if not isinstance(data, dict):
        data = {}
    messages = []
    for m in data.get("messages", []):
        if isinstance(m, dict):
            messages.append(Message(
                role=m.get("role", ""),
                content=m.get("content", ""),
            ))
    return Session(
        id=data.get("id", ""),
        name=data.get("name"),
        chat_id=data.get("chat_id"),
        messages=messages,
        created_at=data.get("create_time"),
        updated_at=data.get("update_time"),
    )


def _parse_completion(data: Any) -> CompletionResponse:
    if not isinstance(data, dict):
        data = {}
    return CompletionResponse(
        answer=data.get("answer", ""),
        reference=data.get("reference"),
        audio=data.get("audio"),
        session_id=data.get("session_id"),
    )


def _parse_completion_chunk(data: Any) -> CompletionChunk:
    if not isinstance(data, dict):
        data = {}

    # RAGFlow SSE 格式: {"data": {"answer": "...", "reference": {...}}}
    # 或直接: {"answer": "...", "reference": {...}}
    inner = data.get("data", data)
    if isinstance(inner, dict):
        content = inner.get("answer", "")
        reference = inner.get("reference")
        audio = inner.get("audio")
        # 最后一帧: answer 为空且有 reference
        done = (content == "" and reference is not None)
    else:
        content = str(inner) if inner else ""
        reference = data.get("reference")
        audio = data.get("audio")
        done = False

    return CompletionChunk(
        content=content,
        reference=reference,
        audio=audio,
        done=done,
    )
