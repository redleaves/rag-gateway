"""RAGFlow 用户认证模块

封装注册/登录/登出/用户信息/设置等接口。
注意: 用户接口的鉴权模式与 API Key 不同 — login/register 无需鉴权，
其余接口使用 login 返回的 session token。
"""

import base64
from typing import Any, Dict, Optional

import httpx
import structlog

from rag_gateway.config import RAGFlowConfig
from rag_gateway.exceptions import (
    AuthenticationError,
    RAGGatewayError,
    ValidationError,
)
from rag_gateway.middleware.logging import RequestLogger
from rag_gateway.middleware.tracing import generate_request_id, set_current_request_id
from rag_gateway.models import UserInfo

logger = structlog.get_logger("rag_gateway.ragflow.user")

# RAGFlow 前端硬编码的 RSA 公钥（PKCS#1 / PKCS#8 兼容）
_RAGFLOW_RSA_PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEArq9XTUSeYr2+N1h3Afl/
z8Dse/2yD0ZGrKwx+EEEcdsBLca9Ynmx3nIB5obmLlSfmskLpBo0UACBmB5rEjBp
2Q2f3AG3Hjd4B+gNCG6BDaawuDlgANIhGnaTLrIqWrrcm4EMzJOnAOI1fgzJRsOO
UEfaS318Eq9OVO3apEyCCt0lOQK6PuksduOjVxtltDav+guVAA068NrPYmRNabVKR
NLJpL8w4D44sfth5RvZ3q9t+6RTArpEtc5sh5ChzvqPOzKGMXW83C95TxmXqpbK6
olN4RevSfVjEAgCydH6HN6OhtOQEcnrU97r9H0iZOWwbw3pVrZiUkuRD1R56Wzs2
wIDAQAB
-----END PUBLIC KEY-----"""


def encrypt_password(password: str) -> str:
    """使用 RAGFlow RSA 公钥加密密码

    流程: password → base64(password) → RSA_encrypt → base64(ciphertext)
    与 RAGFlow 前端 rsaPsw() 完全一致。
    """
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import padding as asym_padding
    except ImportError:
        raise ImportError(
            "Password encryption requires 'cryptography' package. "
            "Install with: pip install cryptography"
        )

    public_key = serialization.load_pem_public_key(
        _RAGFLOW_RSA_PUBLIC_KEY.encode("utf-8")
    )
    # 与前端一致: 先 base64 编码明文，再 RSA 加密
    password_b64 = base64.b64encode(password.encode("utf-8"))
    ciphertext = public_key.encrypt(password_b64, asym_padding.PKCS1v15())
    return base64.b64encode(ciphertext).decode("utf-8")


class UserAPI:
    """RAGFlow 用户认证 API — 独立于 API Key 鉴权体系"""

    def __init__(self, config: RAGFlowConfig):
        self._config = config
        self._logger = RequestLogger()
        self._base_url = config.base_url.rstrip("/") + "/v1/user"
        self._session_token: Optional[str] = None

    # ===========================================================
    # 公开接口
    # ===========================================================

    async def register(
        self,
        email: str,
        password: str,
        nickname: str,
    ) -> Dict[str, Any]:
        """注册新用户

        Args:
            email: 邮箱地址
            password: 明文密码（SDK 内部自动 RSA 加密）
            nickname: 用户昵称

        Returns:
            {"user": UserInfo, "token": str}
        """
        encrypted = encrypt_password(password)
        resp = await self._request_public(
            "POST", "/register",
            json_data={"email": email, "password": encrypted, "nickname": nickname},
        )
        return resp

    async def login(
        self,
        email: str,
        password: str,
    ) -> Dict[str, Any]:
        """用户登录

        Args:
            email: 邮箱地址
            password: 明文密码（SDK 内部自动 RSA 加密）

        Returns:
            {"user": UserInfo, "token": str}

        登录成功后 token 自动保存，后续调用 info/setting/logout 无需手动传入。
        """
        encrypted = encrypt_password(password)
        resp = await self._request_public(
            "POST", "/login",
            json_data={"email": email, "password": encrypted},
        )
        # 保存 session token
        if resp.get("token"):
            self._session_token = resp["token"]
        return resp

    async def logout(self) -> bool:
        """登出当前用户（需要先 login）"""
        resp = await self._request_authed("GET", "/logout")
        self._session_token = None
        return resp.get("data") is True

    async def info(self) -> UserInfo:
        """获取当前用户信息（需要先 login）"""
        resp = await self._request_authed("GET", "/info")
        data = resp.get("data", {})
        return UserInfo(**data)

    async def update_setting(self, **kwargs) -> bool:
        """更新用户设置（需要先 login）

        支持字段: nickname, avatar, language, timezone 等。
        修改密码需要传 password(旧密码) + new_password。
        """
        resp = await self._request_authed("POST", "/setting", json_data=kwargs)
        return resp.get("data") is True

    def set_token(self, token: str) -> None:
        """手动设置 session token（外部登录场景）"""
        self._session_token = token

    @property
    def token(self) -> Optional[str]:
        """当前 session token"""
        return self._session_token

    # ===========================================================
    # 内部方法
    # ===========================================================

    async def _request_public(
        self,
        method: str,
        path: str,
        *,
        json_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """无鉴权请求（login / register）— token 从 response header 获取"""
        request_id = generate_request_id()
        set_current_request_id(request_id)

        url = self._base_url + path
        start_time = self._logger.log_request(
            method=method, url=path, request_id=request_id,
            params=_safe_params(json_data),
        )

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(self._config.timeout, connect=10.0),
            ) as client:
                response = await client.request(
                    method, url,
                    json=json_data,
                    headers={"Content-Type": "application/json"},
                )

            body = response.json()
            code = body.get("code", 0)

            self._logger.log_response(
                method=method, url=path, request_id=request_id,
                status_code=response.status_code,
                start_time=start_time,
                response_code=code,
            )

            if code != 0:
                message = body.get("message", "Unknown error")
                self._raise_error(code, message, request_id)

            # 从 response header 提取 auth token
            token = response.headers.get("Authorization", "")
            result = {"data": body.get("data"), "token": token}

            if body.get("data") and isinstance(body["data"], dict):
                try:
                    result["user"] = UserInfo(**body["data"])
                except Exception:
                    pass

            return result

        except httpx.ConnectError as e:
            from rag_gateway.exceptions import ConnectionError
            raise ConnectionError(
                f"Failed to connect to RAGFlow: {e}",
                request_id=request_id,
            ) from e
        except httpx.TimeoutException as e:
            from rag_gateway.exceptions import TimeoutError
            raise TimeoutError(
                f"Request to RAGFlow timed out: {e}",
                request_id=request_id,
            ) from e

    async def _request_authed(
        self,
        method: str,
        path: str,
        *,
        json_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """带 session token 的请求（logout / info / setting）"""
        if not self._session_token:
            raise AuthenticationError(
                "Not logged in. Call login() first.",
                request_id="",
            )

        request_id = generate_request_id()
        set_current_request_id(request_id)

        url = self._base_url + path
        start_time = self._logger.log_request(
            method=method, url=path, request_id=request_id,
            params=_safe_params(json_data),
        )

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(self._config.timeout, connect=10.0),
            ) as client:
                headers = {
                    "Content-Type": "application/json",
                    "Authorization": self._session_token,
                }
                kwargs: Dict[str, Any] = {"headers": headers}
                if json_data is not None:
                    kwargs["json"] = json_data

                response = await client.request(method, url, **kwargs)

            body = response.json()
            code = body.get("code", 0)

            self._logger.log_response(
                method=method, url=path, request_id=request_id,
                status_code=response.status_code,
                start_time=start_time,
                response_code=code,
            )

            if code != 0:
                message = body.get("message", "Unknown error")
                self._raise_error(code, message, request_id)

            return body

        except httpx.ConnectError as e:
            from rag_gateway.exceptions import ConnectionError
            raise ConnectionError(
                f"Failed to connect to RAGFlow: {e}",
                request_id=request_id,
            ) from e
        except httpx.TimeoutException as e:
            from rag_gateway.exceptions import TimeoutError
            raise TimeoutError(
                f"Request to RAGFlow timed out: {e}",
                request_id=request_id,
            ) from e

    @staticmethod
    def _raise_error(code: int, message: str, request_id: str):
        if code in (401, 403, 109):
            raise AuthenticationError(message, status_code=code, request_id=request_id)
        elif code in (100, 101, 102):
            raise ValidationError(message, status_code=code, request_id=request_id)
        else:
            raise RAGGatewayError(message, status_code=code, request_id=request_id)


def _safe_params(data: Optional[Dict]) -> Optional[Dict]:
    """移除敏感字段后返回（日志安全）"""
    if not data:
        return data
    safe = dict(data)
    if "password" in safe:
        safe["password"] = "***"
    if "new_password" in safe:
        safe["new_password"] = "***"
    return safe
