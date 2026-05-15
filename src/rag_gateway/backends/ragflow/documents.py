"""RAGFlow Document（文档）管理 — 7 个接口

POST   /datasets/{dataset_id}/documents         → upload_documents (multipart)
PUT    /datasets/{dataset_id}/documents/{doc_id} → update_document
GET    /datasets/{dataset_id}/documents/{doc_id} → download_document
GET    /datasets/{dataset_id}/documents          → list_documents
DELETE /datasets/{dataset_id}/documents          → delete_documents
POST   /datasets/{dataset_id}/chunks             → parse_documents
DELETE /datasets/{dataset_id}/chunks             → stop_parsing_documents
"""

import os
from typing import Any, Dict, List, Optional

from rag_gateway.backends.ragflow.client import RAGFlowHTTPClient
from rag_gateway.models import Document, DocumentListResponse, PageInfo


class DocumentAPI:
    """文档管理封装"""

    def __init__(self, http: RAGFlowHTTPClient):
        self._http = http

    async def upload(
        self,
        dataset_id: str,
        file_paths: List[str],
        **kwargs,
    ) -> List[Document]:
        """上传文档到知识库（支持多文件）"""
        files = []
        for fp in file_paths:
            filename = os.path.basename(fp)
            with open(fp, "rb") as f:
                content = f.read()
            files.append(("file", (filename, content)))

        result = await self._http.request(
            "POST",
            f"/datasets/{dataset_id}/documents",
            files=files,
            content_type=None,  # let httpx set multipart boundary
        )
        data = result.get("data", [])
        return [_parse_document(d) for d in data] if isinstance(data, list) else []

    async def list(
        self,
        dataset_id: str,
        *,
        page: int = 1,
        page_size: int = 30,
        orderby: str = "create_time",
        desc: bool = True,
        name: Optional[str] = None,
        keywords: Optional[str] = None,
        id: Optional[str] = None,
    ) -> DocumentListResponse:
        """列出知识库中的文档

        Args:
            name: 精确匹配文档名（完全相等）
            keywords: 模糊搜索文档名（大小写不敏感，包含即匹配）
            id: 按文档 ID 精确查找
        """
        params: Dict[str, Any] = {
            "page": page,
            "page_size": page_size,
            "orderby": orderby,
            "desc": desc,
        }
        if name:
            params["name"] = name
        if keywords:
            params["keywords"] = keywords
        if id:
            params["id"] = id

        result = await self._http.get(f"/datasets/{dataset_id}/documents", params=params)
        data = result.get("data", {})

        # RAGFlow 返回 {"docs": [...], "total": N} 或直接 [...]
        if isinstance(data, dict):
            docs_raw = data.get("docs", [])
            total = data.get("total", len(docs_raw))
        elif isinstance(data, list):
            docs_raw = data
            total = len(data)
        else:
            docs_raw = []
            total = 0

        return DocumentListResponse(
            documents=[_parse_document(d) for d in docs_raw],
            page_info=PageInfo(total=total, page=page, page_size=page_size),
        )

    async def update(self, dataset_id: str, document_id: str, **kwargs) -> Document:
        result = await self._http.put(
            f"/datasets/{dataset_id}/documents/{document_id}",
            json_data=kwargs,
        )
        return _parse_document(result.get("data", {}))

    async def download(self, dataset_id: str, document_id: str) -> bytes:
        return await self._http.request_raw(
            "GET", f"/datasets/{dataset_id}/documents/{document_id}",
        )

    async def delete(self, dataset_id: str, document_ids: List[str]) -> None:
        await self._http.delete(
            f"/datasets/{dataset_id}/documents",
            json_data={"ids": document_ids},
        )

    async def parse(self, dataset_id: str, document_ids: List[str]) -> None:
        """触发文档解析（异步任务）"""
        await self._http.post(
            f"/datasets/{dataset_id}/chunks",
            json_data={"document_ids": document_ids},
        )

    async def stop_parsing(self, dataset_id: str, document_ids: List[str]) -> None:
        """停止文档解析"""
        await self._http.delete(
            f"/datasets/{dataset_id}/chunks",
            json_data={"document_ids": document_ids},
        )


def _parse_document(data: Any) -> Document:
    if not isinstance(data, dict):
        data = {}
    return Document(
        id=data.get("id", ""),
        name=data.get("name", ""),
        dataset_id=data.get("dataset_id") or data.get("kb_id"),
        thumbnail=data.get("thumbnail"),
        type=data.get("type"),
        size=data.get("size", 0),
        token_count=data.get("token_num", 0),
        chunk_count=data.get("chunk_num", 0),
        progress=data.get("progress", 0.0),
        progress_msg=data.get("progress_msg"),
        run=data.get("run"),
        status=data.get("status"),
        meta_fields=data.get("meta_fields"),
        created_at=data.get("create_time"),
        updated_at=data.get("update_time"),
    )
