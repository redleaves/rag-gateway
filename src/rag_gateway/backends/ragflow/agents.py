"""RAGFlow Agent（智能体）CRUD — 4 个接口

GET    /agents              → list
POST   /agents              → create
PUT    /agents/{agent_id}   → update
DELETE /agents/{agent_id}   → delete
"""

from typing import Any, Dict, List, Optional

from rag_gateway.backends.ragflow.client import RAGFlowHTTPClient
from rag_gateway.models import Agent, AgentListResponse, PageInfo


class AgentAPI:
    """智能体 CRUD 封装"""

    def __init__(self, http: RAGFlowHTTPClient):
        self._http = http

    async def list(self, **kwargs) -> AgentListResponse:
        result = await self._http.get("/agents", params=kwargs)
        data = result.get("data", [])
        agents = [_parse_agent(a) for a in data] if isinstance(data, list) else []
        return AgentListResponse(agents=agents)

    async def create(self, **kwargs) -> Agent:
        result = await self._http.post("/agents", json_data=kwargs)
        return _parse_agent(result.get("data", {}))

    async def update(self, agent_id: str, **kwargs) -> Agent:
        result = await self._http.put(f"/agents/{agent_id}", json_data=kwargs)
        return _parse_agent(result.get("data", {}))

    async def delete(self, agent_id: str) -> None:
        await self._http.delete(f"/agents/{agent_id}")


def _parse_agent(data: Any) -> Agent:
    if not isinstance(data, dict):
        data = {}
    return Agent(
        id=data.get("id", ""),
        title=data.get("title"),
        description=data.get("description"),
        avatar=data.get("avatar"),
        dataset_ids=data.get("dataset_ids", []),
        dsl=data.get("dsl"),
        created_at=data.get("create_time"),
        updated_at=data.get("update_time"),
    )
