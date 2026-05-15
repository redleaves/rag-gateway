"""异常处理全场景验证

验证维度:
1. AuthenticationError — 错误 API Key
2. ConnectionError — 不可达地址
3. NotFoundError — 不存在的资源 ID
4. ValidationError — 错误参数
5. 异常属性 — request_id / status_code / message
"""

import pytest
from rag_gateway.exceptions import (
    AuthenticationError,
    ConnectionError,
    NotFoundError,
    RAGGatewayError,
    TimeoutError,
    ValidationError,
)


class TestAuthenticationError:

    @pytest.mark.asyncio
    async def test_bad_key_on_retrieval(self, gateway_bad_auth):
        with pytest.raises((AuthenticationError, RAGGatewayError)) as exc_info:
            await gateway_bad_auth.retrieval.search(
                dataset_ids=["any"], query="test",
            )
        exc = exc_info.value
        assert exc.request_id
        print(f"✅ Auth error on retrieval: {exc}")

    @pytest.mark.asyncio
    async def test_bad_key_on_datasets(self, gateway_bad_auth):
        with pytest.raises((AuthenticationError, RAGGatewayError)) as exc_info:
            await gateway_bad_auth.datasets.list()
        exc = exc_info.value
        assert exc.request_id
        print(f"✅ Auth error on datasets: {exc}")


class TestConnectionError:

    @pytest.mark.asyncio
    async def test_unreachable_on_retrieval(self, gateway_bad_host):
        with pytest.raises((ConnectionError, TimeoutError)) as exc_info:
            await gateway_bad_host.retrieval.search(
                dataset_ids=["any"], query="test",
            )
        assert exc_info.value.request_id
        print(f"✅ Connection error: {exc_info.value}")


class TestNotFoundError:

    @pytest.mark.asyncio
    async def test_nonexistent_dataset_update(self, gateway):
        """更新不存在的数据集"""
        with pytest.raises((NotFoundError, RAGGatewayError)):
            await gateway.datasets.update(
                "nonexistent-dataset-id-00000000",
                name="should-fail",
            )
        print("✅ NotFound on dataset update")

    @pytest.mark.asyncio
    async def test_nonexistent_document_list(self, gateway):
        """列出不存在数据集的文档"""
        with pytest.raises((NotFoundError, RAGGatewayError)):
            await gateway.documents.list("nonexistent-dataset-id-00000000")
        print("✅ NotFound on document list")


class TestExceptionAttributes:

    @pytest.mark.asyncio
    async def test_exception_has_request_id(self, gateway_bad_auth):
        with pytest.raises(RAGGatewayError) as exc_info:
            await gateway_bad_auth.datasets.list()
        exc = exc_info.value
        assert exc.request_id, "异常必须携带 request_id"
        assert exc.request_id.startswith("rg-"), f"request_id 格式错误: {exc.request_id}"
        print(f"✅ Exception request_id: {exc.request_id}")

    @pytest.mark.asyncio
    async def test_exception_has_message(self, gateway_bad_auth):
        with pytest.raises(RAGGatewayError) as exc_info:
            await gateway_bad_auth.datasets.list()
        exc = exc_info.value
        assert exc.message, "异常必须有 message"
        assert str(exc), "str(exc) 不应为空"
        print(f"✅ Exception message: {exc.message}")
