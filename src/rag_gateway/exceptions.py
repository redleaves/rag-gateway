"""统一异常体系

异常层级:
    RAGGatewayError
    ├── ConnectionError      — 网络连接失败
    ├── AuthenticationError   — 鉴权失败 (401/403)
    ├── NotFoundError         — 资源不存在 (404)
    ├── ValidationError       — 请求参数校验失败 (400/422)
    ├── TimeoutError          — 请求超时
    ├── ServerError           — 服务端错误 (5xx)
    └── RateLimitError        — 限流 (429)
"""

from typing import Any, Optional


class RAGGatewayError(Exception):
    """SDK 根异常"""

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        response_body: Optional[Any] = None,
        request_id: Optional[str] = None,
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.response_body = response_body
        self.request_id = request_id

    def __str__(self) -> str:
        parts = [self.message]
        if self.status_code:
            parts.append(f"status={self.status_code}")
        if self.request_id:
            parts.append(f"request_id={self.request_id}")
        return " | ".join(parts)


class ConnectionError(RAGGatewayError):
    """网络连接失败"""
    pass


class AuthenticationError(RAGGatewayError):
    """鉴权失败 (401/403)"""
    pass


class NotFoundError(RAGGatewayError):
    """资源不存在 (404)"""
    pass


class ValidationError(RAGGatewayError):
    """请求参数校验失败 (400/422)"""
    pass


class TimeoutError(RAGGatewayError):
    """请求超时"""
    pass


class ServerError(RAGGatewayError):
    """服务端错误 (5xx)"""
    pass


class RateLimitError(RAGGatewayError):
    """限流 (429)"""
    pass
