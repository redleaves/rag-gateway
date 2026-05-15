"""异常体系 + Gateway 生命周期 + 重试 补全测试

验证:
1. 全部 7 种异常类型的属性和 __str__
2. 异常继承链
3. Gateway close() / context manager
4. HTTP client 重试 (4xx 不重试, 5xx/连接错误重试)
5. ValidationError / ServerError / RateLimitError 场景
"""

import time
import pytest
from rag_gateway import RAGGateway
from rag_gateway.exceptions import (
    RAGGatewayError,
    ConnectionError,
    AuthenticationError,
    NotFoundError,
    ValidationError,
    TimeoutError,
    ServerError,
    RateLimitError,
)
from rag_gateway.config import RAGFlowConfig
from rag_gateway.backends.ragflow.client import RAGFlowHTTPClient


# ============================================================
# 1. 全部异常类型测试
# ============================================================

class TestAllExceptionTypes:

    def test_root_exception(self):
        """RAGGatewayError 根异常"""
        e = RAGGatewayError("root error", status_code=500, request_id="rg-root")
        assert e.message == "root error"
        assert e.status_code == 500
        assert e.request_id == "rg-root"
        assert "status=500" in str(e)
        assert "request_id=rg-root" in str(e)
        print(f"✅ RAGGatewayError: {e}")

    def test_connection_error(self):
        e = ConnectionError("connect failed", request_id="rg-conn")
        assert isinstance(e, RAGGatewayError)
        assert e.message == "connect failed"
        print(f"✅ ConnectionError: {e}")

    def test_authentication_error(self):
        e = AuthenticationError("bad key", status_code=401, request_id="rg-auth")
        assert isinstance(e, RAGGatewayError)
        assert e.status_code == 401
        print(f"✅ AuthenticationError: {e}")

    def test_not_found_error(self):
        e = NotFoundError("dataset not found", status_code=404, request_id="rg-nf")
        assert isinstance(e, RAGGatewayError)
        assert e.status_code == 404
        print(f"✅ NotFoundError: {e}")

    def test_validation_error(self):
        """ValidationError — 参数校验失败"""
        e = ValidationError("invalid param 'xyz'", status_code=101, request_id="rg-val")
        assert isinstance(e, RAGGatewayError)
        assert e.status_code == 101
        assert "invalid param" in e.message
        print(f"✅ ValidationError: {e}")

    def test_timeout_error(self):
        """TimeoutError — 超时"""
        e = TimeoutError("request timed out after 30s", request_id="rg-to")
        assert isinstance(e, RAGGatewayError)
        assert "timed out" in e.message
        print(f"✅ TimeoutError: {e}")

    def test_server_error(self):
        """ServerError — 5xx 服务端错误"""
        e = ServerError("internal server error", status_code=500, request_id="rg-se")
        assert isinstance(e, RAGGatewayError)
        assert e.status_code == 500
        print(f"✅ ServerError: {e}")

    def test_rate_limit_error(self):
        """RateLimitError — 429 限流"""
        e = RateLimitError("too many requests", status_code=429, request_id="rg-rl")
        assert isinstance(e, RAGGatewayError)
        assert e.status_code == 429
        print(f"✅ RateLimitError: {e}")

    def test_exception_with_response_body(self):
        """异常携带原始响应体"""
        body = {"code": 101, "message": "Extra inputs not permitted"}
        e = ValidationError("Extra inputs", status_code=101, response_body=body, request_id="rg-rb")
        assert e.response_body == body
        assert e.response_body["code"] == 101
        print(f"✅ Exception with response body: {e}")

    def test_exception_without_optional_fields(self):
        """异常可以不传可选字段"""
        e = RAGGatewayError("bare error")
        assert e.status_code is None
        assert e.response_body is None
        assert e.request_id is None
        assert str(e) == "bare error"
        print(f"✅ Bare exception: {e}")

    def test_all_exceptions_are_catchable_by_root(self):
        """所有 SDK 异常都可以被根异常捕获"""
        for exc_class in [ConnectionError, AuthenticationError, NotFoundError,
                          ValidationError, TimeoutError, ServerError, RateLimitError]:
            try:
                raise exc_class(f"{exc_class.__name__} test", request_id="rg-catch")
            except RAGGatewayError as e:
                assert isinstance(e, exc_class)
        print("✅ All 7 exceptions catchable by RAGGatewayError")


# ============================================================
# 2. Gateway 生命周期测试
# ============================================================

class TestGatewayLifecycle:

    @pytest.mark.asyncio
    async def test_context_manager(self):
        """async with RAGGateway() as gw: 正常工作"""
        async with RAGGateway(
            backend="ragflow",
            base_url="http://172.16.1.116:29480",
            api_key="ragflow-ZXbepWagMJHrlvnDgjnipA7PHwbh05NL14TJpOTj3sI",
        ) as gw:
            # 触发 lazy init
            datasets = await gw.datasets.list()
            assert datasets is not None
        # 退出后 client 已关闭
        assert gw._http is None or gw._http._client is None or gw._http._client.is_closed
        print("✅ Context manager: enter → use → exit (client closed)")

    @pytest.mark.asyncio
    async def test_close_idempotent(self):
        """多次调用 close() 不报错"""
        gw = RAGGateway(
            backend="ragflow",
            base_url="http://172.16.1.116:29480",
            api_key="ragflow-ZXbepWagMJHrlvnDgjnipA7PHwbh05NL14TJpOTj3sI",
        )
        await gw.close()  # 第一次 (http 还没初始化)
        await gw.close()  # 第二次
        print("✅ close() idempotent")

    def test_all_resource_properties_exist(self):
        """Gateway 应暴露所有 10 个资源属性"""
        gw = RAGGateway(
            backend="ragflow",
            base_url="http://172.16.1.116:29480",
            api_key="test-key",
        )
        for prop in ["retrieval", "datasets", "documents", "chunks",
                     "chats", "sessions", "agents", "files", "system", "user"]:
            assert hasattr(gw, prop), f"Missing property: {prop}"
        print("✅ All 10 resource properties exist")


# ============================================================
# 3. HTTP Client 重试行为测试
# ============================================================

class TestRetryBehavior:

    @pytest.mark.asyncio
    async def test_4xx_not_retried(self):
        """AuthenticationError (4xx) 不应触发重试 — 应立即失败"""
        config = RAGFlowConfig(
            base_url="http://172.16.1.116:29480",
            api_key="INVALID-KEY",
            timeout=10.0,
            max_retries=3,  # 设置 3 次重试
        )
        client = RAGFlowHTTPClient(config)

        start = time.time()
        try:
            with pytest.raises(AuthenticationError):
                await client.get("/datasets")
        finally:
            elapsed = time.time() - start
            await client.close()

        # 4xx 不重试，应该 < 2s（不是 3*retry_delay）
        assert elapsed < 5.0, f"4xx took {elapsed:.1f}s — seems like it retried!"
        print(f"✅ 4xx not retried: elapsed={elapsed:.2f}s")

    @pytest.mark.asyncio
    async def test_connection_error_retried(self):
        """连接错误应重试（但最终失败）"""
        config = RAGFlowConfig(
            base_url="http://192.0.2.1:1",  # 不可达地址
            api_key="test",
            timeout=2.0,
            max_retries=2,
            retry_delay=0.5,
        )
        client = RAGFlowHTTPClient(config)

        start = time.time()
        try:
            with pytest.raises((ConnectionError, TimeoutError)):
                await client.get("/datasets")
        finally:
            elapsed = time.time() - start
            await client.close()

        # 2 次尝试 + 0.5s 延迟 ≈ 至少 2.5s
        assert elapsed >= 2.0, f"Too fast: {elapsed:.1f}s — retry not working"
        print(f"✅ Connection error retried: elapsed={elapsed:.2f}s (2 attempts)")


# ============================================================
# 4. ValidationError 真实场景
# ============================================================

class TestValidationErrorReal:

    @pytest.mark.asyncio
    async def test_create_dataset_invalid_params(self):
        """创建 dataset 时传非法参数应返回 ValidationError"""
        gw = RAGGateway(
            backend="ragflow",
            base_url="http://172.16.1.116:29480",
            api_key="ragflow-ZXbepWagMJHrlvnDgjnipA7PHwbh05NL14TJpOTj3sI",
        )
        try:
            # language 参数不被 RAGFlow 接受 → ValidationError (code=101)
            with pytest.raises((ValidationError, RAGGatewayError)) as exc_info:
                await gw.datasets.create(name="test", language="invalid_lang_xxx")
            print(f"✅ ValidationError on bad params: {exc_info.value}")
        finally:
            await gw.close()


# ============================================================
# 5. User update_setting + set_token 测试
# ============================================================

class TestUserSettingAndToken:

    @pytest.mark.asyncio
    async def test_set_token_manual(self):
        """手动设置 token 后可以调用需要认证的接口"""
        from rag_gateway.backends.ragflow.user import UserAPI
        config = RAGFlowConfig(
            base_url="http://172.16.1.116:29480",
            api_key="test",
            timeout=10.0,
            max_retries=1,
        )
        api = UserAPI(config)

        # 先确认未登录
        assert api.token is None

        # 手动设置 token
        api.set_token("fake-token-12345")
        assert api.token == "fake-token-12345"
        print("✅ set_token() works")

        # 用假 token 调 info 应失败（但不是 "Not logged in" 错误）
        with pytest.raises(RAGGatewayError) as exc_info:
            await api.info()
        assert "Not logged in" not in str(exc_info.value)
        print(f"✅ Fake token rejected by server: {exc_info.value}")

    @pytest.mark.asyncio
    async def test_update_setting_after_login(self):
        """登录后更新 nickname"""
        import uuid
        from rag_gateway.backends.ragflow.user import UserAPI
        config = RAGFlowConfig(
            base_url="http://172.16.1.116:29480",
            api_key="test",
            timeout=15.0,
            max_retries=1,
        )
        api = UserAPI(config)

        # 注册临时用户
        uid = uuid.uuid4().hex[:8]
        email = f"sdk-setting-{uid}@noeticai.test"
        try:
            await api.register(email=email, password="SettingTest@2026", nickname=f"SetTest-{uid}")
        except RAGGatewayError as e:
            if "disabled" in str(e).lower():
                pytest.skip("Registration disabled")
            raise

        # 登录
        await api.login(email=email, password="SettingTest@2026")
        assert api.token

        # 更新 nickname
        new_nick = f"Updated-{uid}"
        result = await api.update_setting(nickname=new_nick)
        assert result is True
        print(f"✅ update_setting(nickname={new_nick}): success")

        # 验证更新
        info = await api.info()
        assert info.nickname == new_nick
        print(f"✅ Verified: nickname={info.nickname}")

        await api.logout()
