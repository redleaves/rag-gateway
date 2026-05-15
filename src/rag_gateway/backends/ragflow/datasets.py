"""RAGFlow Dataset（知识库）CRUD — 10 个接口

POST   /datasets                              → create
DELETE /datasets                              → delete (body: {"ids": [...]})
PUT    /datasets/{dataset_id}                 → update
GET    /datasets                              → list
GET    /datasets/{dataset_id}/knowledge_graph  → get_knowledge_graph
DELETE /datasets/{dataset_id}/knowledge_graph  → delete_knowledge_graph
POST   /datasets/{dataset_id}/knowledge_graph  → construct_knowledge_graph
GET    /datasets/{dataset_id}/knowledge_graph/status → get_knowledge_graph_status
POST   /datasets/{dataset_id}/raptor          → construct_raptor
GET    /datasets/{dataset_id}/raptor/status   → get_raptor_status
"""

from typing import Any, Dict, List, Optional

from rag_gateway.backends.ragflow.client import RAGFlowHTTPClient
from rag_gateway.models import Dataset, DatasetListResponse, PageInfo


class DatasetAPI:
    """知识库 CRUD 封装"""

    def __init__(self, http: RAGFlowHTTPClient):
        self._http = http

    async def create(self, name: str, **kwargs) -> Dataset:
        payload = {"name": name, **kwargs}
        result = await self._http.post("/datasets", json_data=payload)
        return _parse_dataset(result.get("data", {}))

    async def list(
        self,
        *,
        page: int = 1,
        page_size: int = 30,
        orderby: str = "create_time",
        desc: bool = True,
        name: Optional[str] = None,
        id: Optional[str] = None,
    ) -> DatasetListResponse:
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

        result = await self._http.get("/datasets", params=params)
        data = result.get("data", [])
        datasets = [_parse_dataset(d) for d in data] if isinstance(data, list) else []
        return DatasetListResponse(
            datasets=datasets,
            page_info=PageInfo(total=len(datasets), page=page, page_size=page_size),
        )

    async def update(self, dataset_id: str, **kwargs) -> Dataset:
        result = await self._http.put(f"/datasets/{dataset_id}", json_data=kwargs)
        return _parse_dataset(result.get("data", {}))

    async def delete(self, dataset_ids: List[str]) -> None:
        await self._http.delete("/datasets", json_data={"ids": dataset_ids})

    # --- Knowledge Graph ---
    async def get_knowledge_graph(self, dataset_id: str, **kwargs) -> Dict[str, Any]:
        result = await self._http.get(f"/datasets/{dataset_id}/knowledge_graph", params=kwargs)
        return result.get("data", {})

    async def delete_knowledge_graph(self, dataset_id: str) -> None:
        await self._http.delete(f"/datasets/{dataset_id}/knowledge_graph")

    async def construct_knowledge_graph(self, dataset_id: str) -> None:
        await self._http.post(f"/datasets/{dataset_id}/knowledge_graph")

    async def get_knowledge_graph_status(self, dataset_id: str) -> Dict[str, Any]:
        result = await self._http.get(f"/datasets/{dataset_id}/knowledge_graph/status")
        return result.get("data", {})

    # --- RAPTOR ---
    async def construct_raptor(self, dataset_id: str) -> None:
        await self._http.post(f"/datasets/{dataset_id}/raptor")

    async def get_raptor_status(self, dataset_id: str) -> Dict[str, Any]:
        result = await self._http.get(f"/datasets/{dataset_id}/raptor/status")
        return result.get("data", {})


def _parse_dataset(data: Any) -> Dataset:
    if not isinstance(data, dict):
        data = {}
    return Dataset(
        id=data.get("id", ""),
        name=data.get("name", ""),
        avatar=data.get("avatar"),
        description=data.get("description"),
        language=data.get("language"),
        embedding_model=data.get("embedding_model"),
        permission=data.get("permission"),
        chunk_method=data.get("chunk_method"),
        parser_config=data.get("parser_config"),
        document_count=data.get("document_count", 0),
        chunk_count=data.get("chunk_count", 0),
        token_count=data.get("token_num", 0),
        created_at=data.get("create_time"),
        updated_at=data.get("update_time"),
    )
