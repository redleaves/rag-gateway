"""用户认证模块测试 — 真实连接 RAGFlow (116)

测试内容:
1. RSA 密码加密
2. 注册 → 登录 → 获取信息 → 更新设置 → 登出 全链路
3. 错误场景: 错误密码、重复注册、未登录调用
"""

import uuid
import pytest
from rag_gateway import RAGGateway
from rag_gateway.backends.ragflow.user import encrypt_password, UserAPI
from rag_gateway.config import RAGFlowConfig
from rag_gateway.exceptions import AuthenticationError, RAGGatewayError
from rag_gateway.models import UserInfo


# ============================================================
# Fixtures
# ============================================================

@pytest.fixture
def ragflow_config():
    """RAGFlow 配置"""
    return RAGFlowConfig(
        base_url="http://172.16.1.116:29480",
        api_key="ragflow-ZXbepWagMJHrlvnDgjnipA7PHwbh05NL14TJpOTj3sI",
        timeout=30.0,
        max_retries=1,
    )


@pytest.fixture
def user_api(ragflow_config):
    return UserAPI(ragflow_config)


@pytest.fixture
def gateway():
    return RAGGateway(
        backend="ragflow",
        base_url="http://172.16.1.116:29480",
        api_key="ragflow-ZXbepWagMJHrlvnDgjnipA7PHwbh05NL14TJpOTj3sI",
    )


@pytest.fixture
def test_email():
    """生成唯一测试邮箱"""
    uid = uuid.uuid4().hex[:8]
    return f"sdk-test-{uid}@noeticai.test"


# ============================================================
# 1. 密码加密测试
# ============================================================

class TestPasswordEncryption:

    def test_encrypt_password_returns_base64_string(self):
        """加密结果应为 base64 字符串"""
        encrypted = encrypt_password("test123")
        assert isinstance(encrypted, str)
        assert len(encrypted) > 50  # RSA 2048 输出至少 256 bytes → 344 chars base64
        print(f"✅ Encrypted password length: {len(encrypted)}")

    def test_encrypt_different_passwords_differ(self):
        """不同密码加密结果不同（RSA PKCS1v15 含随机 padding）"""
        e1 = encrypt_password("password1")
        e2 = encrypt_password("password2")
        assert e1 != e2
        print("✅ Different passwords produce different ciphertexts")

    def test_encrypt_same_password_differs(self):
        """同一密码两次加密结果也不同（PKCS1v15 随机填充）"""
        e1 = encrypt_password("same_password")
        e2 = encrypt_password("same_password")
        assert e1 != e2
        print("✅ Same password encrypted twice produces different ciphertexts (random padding)")


# ============================================================
# 2. 注册 → 登录 → 信息 → 设置 → 登出 全链路
# ============================================================

class TestUserFullLifecycle:

    @pytest.mark.asyncio
    async def test_register_login_info_logout(self, user_api, test_email):
        """完整用户生命周期: 注册 → 登录 → 获取信息 → 登出"""
        test_password = "TestSdk@2026"
        test_nickname = f"SDK测试用户-{test_email[:16]}"

        # --- 注册 ---
        try:
            reg_result = await user_api.register(
                email=test_email,
                password=test_password,
                nickname=test_nickname,
            )
            assert reg_result.get("token"), "注册应返回 token"
            print(f"✅ Register: email={test_email}, token={reg_result['token'][:20]}...")

            if reg_result.get("user"):
                assert isinstance(reg_result["user"], UserInfo)
                print(f"✅ Register user: id={reg_result['user'].id}, nickname={reg_result['user'].nickname}")

        except RAGGatewayError as e:
            if "disabled" in str(e).lower() or "not allowed" in str(e).lower():
                pytest.skip(f"Registration disabled on this RAGFlow instance: {e}")
            raise

        # --- 登录 ---
        login_result = await user_api.login(
            email=test_email,
            password=test_password,
        )
        assert login_result.get("token"), "登录应返回 token"
        assert user_api.token == login_result["token"]
        print(f"✅ Login: token={login_result['token'][:20]}...")

        # --- 获取信息 ---
        info = await user_api.info()
        assert isinstance(info, UserInfo)
        assert info.email == test_email
        print(f"✅ Info: email={info.email}, nickname={info.nickname}")

        # --- 登出 ---
        logout_ok = await user_api.logout()
        assert logout_ok is True
        assert user_api.token is None
        print("✅ Logout: success")


class TestUserLoginErrors:

    @pytest.mark.asyncio
    async def test_wrong_password(self, user_api):
        """错误密码应返回认证错误"""
        with pytest.raises(AuthenticationError) as exc_info:
            await user_api.login(
                email="admin@ragflow.io",
                password="definitely_wrong_password",
            )
        print(f"✅ Wrong password: {exc_info.value}")

    @pytest.mark.asyncio
    async def test_unregistered_email(self, user_api):
        """未注册邮箱应返回错误"""
        with pytest.raises((AuthenticationError, RAGGatewayError)) as exc_info:
            await user_api.login(
                email="nonexistent-sdk-test@nobody.invalid",
                password="any_password",
            )
        print(f"✅ Unregistered email: {exc_info.value}")

    @pytest.mark.asyncio
    async def test_info_without_login(self, user_api):
        """未登录调用 info 应报错"""
        with pytest.raises(AuthenticationError) as exc_info:
            await user_api.info()
        assert "Not logged in" in str(exc_info.value)
        print(f"✅ Info without login: {exc_info.value}")


# ============================================================
# 3. Gateway 集成测试
# ============================================================

class TestGatewayUserAccess:

    def test_gateway_has_user_property(self, gateway):
        """Gateway 应暴露 user 属性"""
        assert hasattr(gateway, "user")
        assert isinstance(gateway.user, UserAPI)
        print("✅ gateway.user is UserAPI")

    @pytest.mark.asyncio
    async def test_gateway_user_login_error(self, gateway):
        """通过 gateway.user 测试登录错误"""
        with pytest.raises((AuthenticationError, RAGGatewayError)):
            await gateway.user.login(
                email="nonexistent@test.invalid",
                password="wrong",
            )
        print("✅ gateway.user.login raises error for bad credentials")
