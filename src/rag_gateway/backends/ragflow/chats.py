"""RAGFlow Chat Assistant（对话助手）CRUD — 4 个接口

POST   /chats           → create
GET    /chats           → list
PUT    /chats/{chat_id} → update
DELETE /chats           → delete (body: {"ids": [...]})
"""

from typing import Any, Dict, List, Optional

from rag_gateway.backends.ragflow.client import RAGFlowHTTPClient
from rag_gateway.models import ChatAssistant, ChatAssistantListResponse, PageInfo


class ChatAPI:
    """对话助手 CRUD 封装"""

    def __init__(self, http: RAGFlowHTTPClient):
        self._http = http

    async def create(self, name: str, **kwargs) -> ChatAssistant:
        payload = {"name": name, **kwargs}
        result = await self._http.post("/chats", json_data=payload)
        return _parse_chat(result.get("data", {}))

    async def list(
        self,
        *,
        page: int = 1,
        page_size: int = 30,
        orderby: str = "create_time",
        desc: bool = True,
        name: Optional[str] = None,
        id: Optional[str] = None,
    ) -> ChatAssistantListResponse:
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

        result = await self._http.get("/chats", params=params)
        data = result.get("data", [])
        assistants = [_parse_chat(d) for d in data] if isinstance(data, list) else []
        return ChatAssistantListResponse(
            assistants=assistants,
            page_info=PageInfo(total=len(assistants), page=page, page_size=page_size),
        )

    async def update(self, chat_id: str, **kwargs) -> ChatAssistant:
        result = await self._http.put(f"/chats/{chat_id}", json_data=kwargs)
        return _parse_chat(result.get("data", {}))

    async def delete(self, chat_ids: List[str]) -> None:
        await self._http.delete("/chats", json_data={"ids": chat_ids})


def _parse_chat(data: Any) -> ChatAssistant:
    if not isinstance(data, dict):
        data = {}
    return ChatAssistant(
        id=data.get("id", ""),
        name=data.get("name", ""),
        avatar=data.get("avatar"),
        description=data.get("description"),
        dataset_ids=data.get("dataset_ids", []),
        llm=data.get("llm"),
        prompt=data.get("prompt"),
        created_at=data.get("create_time"),
        updated_at=data.get("update_time"),
    )
