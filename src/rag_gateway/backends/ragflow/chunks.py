"""RAGFlow Chunk（分块）管理 — 7 个接口

POST   /datasets/{dataset_id}/documents/{doc_id}/chunks     → add_chunk
GET    /datasets/{dataset_id}/documents/{doc_id}/chunks     → list_chunks
DELETE /datasets/{dataset_id}/documents/{doc_id}/chunks     → delete_chunks
PUT    /datasets/{dataset_id}/documents/{doc_id}/chunks/{chunk_id} → update_chunk
GET    /datasets/{dataset_id}/metadata                      → get_metadata_summary
POST   /datasets/{dataset_id}/metadata                      → update_metadata
"""

from typing import Any, Dict, List, Optional

from rag_gateway.backends.ragflow.client import RAGFlowHTTPClient
from rag_gateway.models import Chunk, ChunkListResponse, MetadataSummary, PageInfo


class ChunkAPI:
    """分块管理封装"""

    def __init__(self, http: RAGFlowHTTPClient):
        self._http = http

    async def add(
        self,
        dataset_id: str,
        document_id: str,
        content: str,
        **kwargs,
    ) -> Chunk:
        payload = {"content": content, **kwargs}
        result = await self._http.post(
            f"/datasets/{dataset_id}/documents/{document_id}/chunks",
            json_data=payload,
        )
        return _parse_chunk(result.get("data", {}))

    async def list(
        self,
        dataset_id: str,
        document_id: str,
        *,
        page: int = 1,
        page_size: int = 30,
        keywords: Optional[str] = None,
        available: Optional[bool] = None,
        id: Optional[str] = None,
    ) -> ChunkListResponse:
        params: Dict[str, Any] = {
            "page": page,
            "page_size": page_size,
        }
        if keywords:
            params["keywords"] = keywords
        if available is not None:
            params["available"] = available
        if id:
            params["id"] = id

        result = await self._http.get(
            f"/datasets/{dataset_id}/documents/{document_id}/chunks",
            params=params,
        )
        data = result.get("data", {})

        if isinstance(data, dict):
            chunks_raw = data.get("chunks", [])
            total = data.get("total", len(chunks_raw))
        elif isinstance(data, list):
            chunks_raw = data
            total = len(data)
        else:
            chunks_raw = []
            total = 0

        return ChunkListResponse(
            chunks=[_parse_chunk(c) for c in chunks_raw],
            page_info=PageInfo(total=total, page=page, page_size=page_size),
        )

    async def update(
        self,
        dataset_id: str,
        chunk_id: str,
        **kwargs,
    ) -> Chunk:
        # chunk 属于哪个 doc 需要在 kwargs 中传入 document_id
        document_id = kwargs.pop("document_id", "")
        result = await self._http.put(
            f"/datasets/{dataset_id}/documents/{document_id}/chunks/{chunk_id}",
            json_data=kwargs,
        )
        return _parse_chunk(result.get("data", {}))

    async def delete(
        self,
        dataset_id: str,
        document_id: str,
        chunk_ids: List[str],
    ) -> None:
        await self._http.delete(
            f"/datasets/{dataset_id}/documents/{document_id}/chunks",
            json_data={"ids": chunk_ids},
        )

    # --- Metadata ---
    async def get_metadata_summary(self, dataset_id: str) -> MetadataSummary:
        result = await self._http.get(f"/datasets/{dataset_id}/metadata")
        data = result.get("data", {})
        return MetadataSummary(fields=data if isinstance(data, dict) else {})

    async def update_metadata(self, dataset_id: str, **kwargs) -> None:
        await self._http.post(f"/datasets/{dataset_id}/metadata", json_data=kwargs)


def _parse_chunk(data: Any) -> Chunk:
    if not isinstance(data, dict):
        data = {}
    return Chunk(
        id=data.get("id", ""),
        content=data.get("content", ""),
        document_id=data.get("document_id"),
        document_name=data.get("document_name") or data.get("document_keyword"),
        dataset_id=data.get("dataset_id") or data.get("kb_id"),
        image_id=data.get("image_id"),
        positions=data.get("positions"),
        available=data.get("available", True),
        created_at=data.get("create_time"),
    )
