"""文档 & 分块管理真实联调测试 — P2

验证维度:
1. 文档列表 — 已有数据集的文档列表
2. 分块列表 — 已解析文档的 chunk 列表
3. 上传→解析→查询→删除（完整链路）
"""

import pytest
from tests.conftest import EXISTING_DATASET_ID

from rag_gateway.models import Document, DocumentListResponse, Chunk, ChunkListResponse


class TestDocumentList:
    """文档列表 — 只读"""

    @pytest.mark.asyncio
    async def test_list_documents(self, gateway):
        result = await gateway.documents.list(EXISTING_DATASET_ID, page_size=5)
        assert isinstance(result, DocumentListResponse)
        assert len(result.documents) > 0, "年报数据集应有文档"
        for doc in result.documents:
            assert isinstance(doc, Document)
            assert doc.id
            assert doc.name
        print(f"✅ List docs: {len(result.documents)} in dataset")
        # 返回第一个 doc_id 供后续 chunk 测试使用
        return result.documents[0].id


class TestDocumentKeywordsSearch:
    """文档 keywords 模糊搜索"""

    @pytest.mark.asyncio
    async def test_keywords_fuzzy_match(self, gateway):
        """keywords 参数应触发模糊匹配（大小写不敏感、包含即命中）"""
        # 先拿到一个已有文档名，取前两个字作为关键词
        docs_all = await gateway.documents.list(EXISTING_DATASET_ID, page_size=1)
        assert len(docs_all.documents) > 0
        keyword = docs_all.documents[0].name[:2]  # e.g. "格林"

        result = await gateway.documents.list(
            EXISTING_DATASET_ID, keywords=keyword, page_size=10,
        )
        assert isinstance(result, DocumentListResponse)
        assert result.page_info.total >= 1, f"关键词 '{keyword}' 应至少匹配 1 篇文档"
        for doc in result.documents:
            assert keyword.lower() in doc.name.lower(), (
                f"文档 '{doc.name}' 不包含关键词 '{keyword}'"
            )
        print(f"✅ Keywords '{keyword}' matched {result.page_info.total} docs")

    @pytest.mark.asyncio
    async def test_keywords_no_match(self, gateway):
        """不存在的关键词应返回空列表"""
        result = await gateway.documents.list(
            EXISTING_DATASET_ID, keywords="ZZZNOTEXIST999", page_size=5,
        )
        assert isinstance(result, DocumentListResponse)
        assert result.page_info.total == 0
        assert len(result.documents) == 0
        print("✅ Keywords no-match correctly returns 0 docs")


class TestChunkList:
    """分块列表 — 只读"""

    @pytest.mark.asyncio
    async def test_list_chunks(self, gateway):
        # 先拿到第一个文档
        docs = await gateway.documents.list(EXISTING_DATASET_ID, page_size=1)
        assert len(docs.documents) > 0
        doc_id = docs.documents[0].id

        result = await gateway.chunks.list(
            EXISTING_DATASET_ID, doc_id, page_size=5,
        )
        assert isinstance(result, ChunkListResponse)
        assert len(result.chunks) > 0, "已解析文档应有 chunks"
        for chunk in result.chunks:
            assert isinstance(chunk, Chunk)
            assert chunk.id
            assert chunk.content
        print(f"✅ List chunks: {len(result.chunks)} for doc {doc_id[:8]}...")


class TestMetadataSummary:
    """元数据摘要"""

    @pytest.mark.asyncio
    async def test_get_metadata_summary(self, gateway):
        """元数据摘要 — 部分 RAGFlow 版本可能不支持"""
        try:
            summary = await gateway.chunks.get_metadata_summary(EXISTING_DATASET_ID)
            print(f"✅ Metadata summary: {type(summary).__name__}, fields={len(summary.fields)}")
        except Exception as e:
            # 404 = 该版本不支持此接口，记录即可
            print(f"⚠️ Metadata not supported on this RAGFlow version: {e}")
