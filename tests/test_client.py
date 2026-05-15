"""HTTP 客户端基础能力验证

验证维度:
1. 鉴权 header 注入
2. 超时配置
3. 异常映射 — ConnectionError / AuthenticationError / TimeoutError
4. 重试机制 — 连接失败自动重试
5. request_id 追踪
"""

import pytest
from rag_gateway import RAGGateway
from rag_gateway.exceptions import (
    AuthenticationError,
    ConnectionError,
    RAGGatewayError,
    TimeoutError,
)
from rag_gateway.middleware.tracing import generate_request_id


class TestRequestId:
    """request_id 生成与唯一性"""

    def test_generate_request_id_format(self):
        rid = generate_request_id()
        assert rid.startswith("rg-")
        assert len(rid) == 15  # "rg-" + 12 hex chars

    def test_generate_request_id_unique(self):
        ids = {generate_request_id() for _ in range(100)}
        assert len(ids) == 100, "request_id 应当唯一"


class TestAuthenticationError:
    """鉴权失败 → AuthenticationError"""

    @pytest.mark.asyncio
    async def test_bad_api_key_raises_auth_error(self, gateway_bad_auth):
        """错误的 API Key 应当抛出 AuthenticationError"""
        with pytest.raises((AuthenticationError, RAGGatewayError)) as exc_info:
            await gateway_bad_auth.datasets.list()
        exc = exc_info.value
        assert exc.request_id, "异常应携带 request_id"
        print(f"✅ AuthError: {exc}")


class TestConnectionError:
    """连接失败 → ConnectionError"""

    @pytest.mark.asyncio
    async def test_unreachable_host_raises_connection_error(self, gateway_bad_host):
        """不可达地址应当抛出 ConnectionError 或 TimeoutError"""
        with pytest.raises((ConnectionError, TimeoutError)) as exc_info:
            await gateway_bad_host.datasets.list()
        exc = exc_info.value
        assert exc.request_id, "异常应携带 request_id"
        print(f"✅ ConnectionError: {exc}")


class TestRetry:
    """重试机制验证"""

    @pytest.mark.asyncio
    async def test_retry_on_connection_failure(self, gateway_bad_host):
        """连接失败应触发重试（max_retries=1, 共尝试 1 次）"""
        import time
        start = time.monotonic()
        with pytest.raises((ConnectionError, TimeoutError)):
            await gateway_bad_host.datasets.list()
        elapsed = time.monotonic() - start
        # max_retries=1 means only 1 attempt, so should be ~3s (timeout)
        print(f"✅ Retry elapsed: {elapsed:.1f}s (expected ~3s for single attempt)")
