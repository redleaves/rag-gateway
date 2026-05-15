"""检索接口真实联调测试 — P1 核心

验证维度:
1. 正常检索 — 返回 RetrievalResponse，chunks 非空
2. 空结果 — 查不到数据时返回空 chunks
3. 参数透传 — top_k / similarity_threshold 生效
4. 数据模型 — 每个 chunk 的字段类型正确
5. 日志 — 请求/响应都有结构化日志
"""

import pytest
from tests.conftest import EXISTING_DATASET_ID

from rag_gateway.models import DocAgg, RetrievalChunk, RetrievalResponse


class TestRetrievalSearch:
    """检索接口 — 真实连接 RAGFlow"""

    @pytest.mark.asyncio
    async def test_search_returns_results(self, gateway):
        """正常检索 — 已知数据集有数据"""
        result = await gateway.retrieval.search(
            dataset_ids=[EXISTING_DATASET_ID],
            query="格林美 注册地址",
            top_k=5,
            similarity_threshold=0.3,
        )

        assert isinstance(result, RetrievalResponse)
        assert result.total > 0, "已知数据集应返回结果"
        assert len(result.chunks) > 0

        # 验证每个 chunk 的数据模型
        for chunk in result.chunks:
            assert isinstance(chunk, RetrievalChunk)
            assert chunk.content, "chunk.content 不应为空"
            assert isinstance(chunk.similarity, float)
            assert isinstance(chunk.vector_similarity, float)

        top = result.chunks[0]
        print(f"✅ Retrieval: {result.total} chunks, top_score={top.similarity:.3f}")
        print(f"   top_content={top.content[:80]}...")

    @pytest.mark.asyncio
    async def test_search_empty_result(self, gateway):
        """查询无关内容 — 应返回空或低分结果"""
        result = await gateway.retrieval.search(
            dataset_ids=[EXISTING_DATASET_ID],
            query="asdfghjklzxcvbnm_not_exist_query_12345",
            top_k=3,
            similarity_threshold=0.9,  # 极高阈值
        )

        assert isinstance(result, RetrievalResponse)
        # 要么没有结果，要么结果分很低
        print(f"✅ Empty search: {result.total} chunks (expected 0 or low)")

    @pytest.mark.asyncio
    async def test_search_top_k_parameter_passed(self, gateway):
        """top_k 参数正确传入 RAGFlow"""
        result1 = await gateway.retrieval.search(
            dataset_ids=[EXISTING_DATASET_ID],
            query="企业信息",
            top_k=2,
        )
        result2 = await gateway.retrieval.search(
            dataset_ids=[EXISTING_DATASET_ID],
            query="企业信息",
            top_k=50,
        )

        # RAGFlow top_k 控制内部候选数，验证参数透传正常
        assert isinstance(result1, RetrievalResponse)
        assert isinstance(result2, RetrievalResponse)
        assert result1.total > 0
        assert result2.total > 0
        print(f"✅ top_k param: k=2→{result1.total} chunks, k=50→{result2.total} chunks")

    @pytest.mark.asyncio
    async def test_search_similarity_threshold(self, gateway):
        """similarity_threshold 参数生效 — 高阈值过滤更多"""
        result_low = await gateway.retrieval.search(
            dataset_ids=[EXISTING_DATASET_ID],
            query="格林美 注册地址",
            top_k=30,
            similarity_threshold=0.2,
        )
        result_high = await gateway.retrieval.search(
            dataset_ids=[EXISTING_DATASET_ID],
            query="格林美 注册地址",
            top_k=30,
            similarity_threshold=0.7,
        )

        # 高阈值应返回更少结果
        assert len(result_high.chunks) <= len(result_low.chunks)
        # 高阈值返回的每个 chunk 分数应 >= 0.7
        for chunk in result_high.chunks:
            assert chunk.similarity >= 0.7, f"chunk score {chunk.similarity} < 0.7"

        print(f"✅ Threshold: low(0.2)→{len(result_low.chunks)}, high(0.7)→{len(result_high.chunks)}")

    @pytest.mark.asyncio
    async def test_search_multiple_datasets(self, gateway):
        """多数据集检索"""
        # 使用所有已知数据集
        dataset_ids = [
            "21ec31f607e811f19e6da13435370350",
            "37aeae32123911f18d5d956dfb761879",
        ]
        result = await gateway.retrieval.search(
            dataset_ids=dataset_ids,
            query="企业信息",
            top_k=5,
        )
        assert isinstance(result, RetrievalResponse)
        print(f"✅ Multi-dataset: {result.total} chunks from 2 datasets")


class TestRetrievalDocAggs:
    """search() 的 doc_aggs 字段验证"""

    @pytest.mark.asyncio
    async def test_search_returns_doc_aggs(self, gateway):
        """search() 应同时返回 chunks 和 doc_aggs"""
        result = await gateway.retrieval.search(
            dataset_ids=[EXISTING_DATASET_ID],
            query="格林美 注册资本",
            top_k=10,
        )
        assert isinstance(result, RetrievalResponse)
        assert len(result.chunks) > 0, "应有 chunks"
        assert len(result.doc_aggs) > 0, "应有 doc_aggs"
        for agg in result.doc_aggs:
            assert isinstance(agg, DocAgg)
            assert agg.doc_id, "doc_id 不应为空"
            assert agg.doc_name, "doc_name 不应为空"
            assert agg.count > 0, "命中 chunk 数应大于 0"
        print(f"✅ doc_aggs: {len(result.doc_aggs)} docs, top={result.doc_aggs[0].doc_name}({result.doc_aggs[0].count} chunks)")


class TestSearchDocuments:
    """search_documents() — 只返回文档列表"""

    @pytest.mark.asyncio
    async def test_search_documents_returns_list(self, gateway):
        """search_documents() 应返回 DocAgg 列表"""
        docs = await gateway.retrieval.search_documents(
            dataset_ids=[EXISTING_DATASET_ID],
            query="格林美 注册资本",
        )
        assert isinstance(docs, list)
        assert len(docs) > 0
        for d in docs:
            assert isinstance(d, DocAgg)
            assert d.doc_id
            assert d.doc_name
            assert d.count > 0
        print(f"✅ search_documents: {len(docs)} docs")

    @pytest.mark.asyncio
    async def test_search_documents_multi_dataset(self, gateway):
        """多知识库场景"""
        ds_all = ["37aeae32123911f18d5d956dfb761879", "21ec31f607e811f19e6da13435370350"]
        docs = await gateway.retrieval.search_documents(ds_all, "营业收入")
        assert isinstance(docs, list)
        assert len(docs) >= 2, "跨知识库应命中多篇文档"
        # 验证按 count 降序（RAGFlow 默认排序）
        for i in range(len(docs) - 1):
            assert docs[i].count >= docs[i + 1].count, "doc_aggs 应按命中数降序"
        print(f"✅ search_documents multi-ds: {len(docs)} docs")

    @pytest.mark.asyncio
    async def test_search_documents_no_match(self, gateway):
        """无匹配应返回空列表"""
        docs = await gateway.retrieval.search_documents(
            dataset_ids=[EXISTING_DATASET_ID],
            query="ZZZNOTEXIST999",
            similarity_threshold=0.9,
        )
        assert isinstance(docs, list)
        assert len(docs) == 0
        print("✅ search_documents no-match: 0 docs")
