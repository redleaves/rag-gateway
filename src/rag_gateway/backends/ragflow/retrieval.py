"""RAGFlow Retrieval（检索）— 核心接口

POST /api/v1/retrieval
"""

from typing import Any, Dict, List, Optional

from rag_gateway.backends.ragflow.client import RAGFlowHTTPClient
from rag_gateway.models import DocAgg, RetrievalChunk, RetrievalResponse


class RetrievalAPI:
    """检索 API 封装"""

    def __init__(self, http: RAGFlowHTTPClient):
        self._http = http

    async def search(
        self,
        dataset_ids: List[str],
        query: str,
        *,
        top_k: int = 5,
        similarity_threshold: float = 0.0,
        keyword: bool = False,
        highlight: bool = False,
        doc_ids: Optional[List[str]] = None,
        metadata_condition: Optional[Dict[str, Any]] = None,
    ) -> RetrievalResponse:
        """向量检索 — 核心能力

        Args:
            dataset_ids: 目标知识库 ID 列表
            query: 检索查询文本
            top_k: 返回结果数量上限
            similarity_threshold: 相似度阈值 (0.0~1.0)
            keyword: 是否同时做关键词检索
            highlight: 是否返回高亮
            doc_ids: 限定搜索的文档 ID 列表
            metadata_condition: 元数据过滤条件

        Returns:
            RetrievalResponse 包含检索结果列表和总数
        """
        payload: Dict[str, Any] = {
            "dataset_ids": dataset_ids,
            "question": query,
            "top_k": top_k,
            "similarity_threshold": similarity_threshold,
            "keyword": keyword,
            "highlight": highlight,
        }
        if doc_ids:
            payload["doc_ids"] = doc_ids
        if metadata_condition:
            payload["metadata_condition"] = metadata_condition

        result = await self._http.post("/retrieval", json_data=payload)

        data = result.get("data", {})
        chunks_raw = data.get("chunks", []) if isinstance(data, dict) else []
        doc_aggs_raw = data.get("doc_aggs", []) if isinstance(data, dict) else []

        chunks = []
        for c in chunks_raw:
            chunks.append(RetrievalChunk(
                id=c.get("id", ""),
                content=c.get("content", ""),
                document_id=c.get("document_id", ""),
                document_name=c.get("document_keyword", c.get("document_name", "")),
                dataset_id=c.get("dataset_id", ""),
                image_id=c.get("image_id", ""),
                similarity=c.get("similarity", 0.0),
                vector_similarity=c.get("vector_similarity", 0.0),
                term_similarity=c.get("term_similarity", 0.0),
                positions=c.get("positions"),
                highlight=c.get("highlight", ""),
            ))

        doc_aggs = []
        for a in doc_aggs_raw:
            doc_aggs.append(DocAgg(
                doc_id=a.get("doc_id", ""),
                doc_name=a.get("doc_name", ""),
                count=a.get("count", 0),
            ))

        return RetrievalResponse(
            chunks=chunks,
            doc_aggs=doc_aggs,
            total=len(chunks),
        )

    async def search_documents(
        self,
        dataset_ids: List[str],
        query: str,
        *,
        top_k: int = 1024,
        similarity_threshold: float = 0.0,
        keyword: bool = False,
        doc_ids: Optional[List[str]] = None,
        metadata_condition: Optional[Dict[str, Any]] = None,
    ) -> List[DocAgg]:
        """按关键词检索，只返回命中的文档列表（不返回 chunks）

        内部调用 POST /retrieval，仅提取 doc_aggs 部分。
        每个 DocAgg 包含 doc_id、doc_name、命中 chunk 数。

        Args:
            dataset_ids: 目标知识库 ID 列表
            query: 检索查询文本
            top_k: 检索上限（越大覆盖文档越全）
            similarity_threshold: 相似度阈值
            keyword: 是否同时做关键词检索
            doc_ids: 限定搜索的文档 ID 列表
            metadata_condition: 元数据过滤条件

        Returns:
            DocAgg 列表，按命中 chunk 数降序
        """
        resp = await self.search(
            dataset_ids,
            query,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
            keyword=keyword,
            doc_ids=doc_ids,
            metadata_condition=metadata_condition,
        )
        return resp.doc_aggs
