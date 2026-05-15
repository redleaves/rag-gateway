"""RAGFlow HTTP 基础客户端

职责：
- httpx async 连接管理（连接池 / keep-alive）
- Authorization header 注入
- 超时配置
- 统一响应解析（code=0 → 成功，其他 → 异常映射）
- 中间件集成（日志 / 重试 / 链路追踪）
"""

import json
from typing import Any, AsyncIterator, Dict, Optional

import httpx
import structlog

from rag_gateway.config import RAGFlowConfig
from rag_gateway.exceptions import (
    AuthenticationError,
    ConnectionError,
    NotFoundError,
    RAGGatewayError,
    RateLimitError,
    ServerError,
    TimeoutError,
    ValidationError,
)
from rag_gateway.middleware.logging import RequestLogger
from rag_gateway.middleware.tracing import generate_request_id, set_current_request_id

logger = structlog.get_logger("rag_gateway.ragflow")


class RAGFlowHTTPClient:
    """RAGFlow HTTP 基础客户端 — 所有资源模块共享"""

    API_PREFIX = "/api/v1"

    def __init__(self, config: RAGFlowConfig):
        self._config = config
        self._logger = RequestLogger()
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self._config.base_url.rstrip("/") + self.API_PREFIX,
                headers={
                    "Authorization": f"Bearer {self._config.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=httpx.Timeout(self._config.timeout, connect=10.0),
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    # ===========================================================
    # 核心请求方法
    # ===========================================================

    async def request(
        self,
        method: str,
        path: str,
        *,
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
        files: Optional[Any] = None,
        content_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """统一请求入口 — 带日志/重试/异常映射

        Returns:
            RAGFlow 响应 body（已解析 JSON）
        Raises:
            RAGGatewayError 系列异常
        """
        request_id = generate_request_id()
        set_current_request_id(request_id)

        url = path
        start_time = self._logger.log_request(
            method=method, url=url, request_id=request_id,
            params=json_data or params,
        )

        last_error: Optional[Exception] = None
        max_attempts = self._config.max_retries

        for attempt in range(1, max_attempts + 1):
            try:
                request_kwargs: Dict[str, Any] = {}
                if json_data is not None and files is None:
                    request_kwargs["json"] = json_data
                if params is not None:
                    request_kwargs["params"] = params
                if files is not None:
                    request_kwargs["files"] = files
                if timeout:
                    request_kwargs["timeout"] = timeout

                # 文件上传时需要移除 Content-Type，让 httpx 自动设置
                headers = {}
                if content_type:
                    headers["Content-Type"] = content_type
                if headers:
                    request_kwargs["headers"] = headers

                response = await self.client.request(method, url, **request_kwargs)

                # 解析响应
                result = self._parse_response(response, request_id)

                self._logger.log_response(
                    method=method, url=url, request_id=request_id,
                    status_code=response.status_code,
                    start_time=start_time,
                    response_code=result.get("code"),
                )
                return result

            except (ConnectionError, TimeoutError, ServerError) as e:
                last_error = e
                if attempt < max_attempts:
                    self._logger.log_retry(
                        method=method, url=url, request_id=request_id,
                        attempt=attempt, max_retries=max_attempts,
                        error=str(e),
                    )
                    import asyncio
                    await asyncio.sleep(self._config.retry_delay * attempt)
                    continue
                raise

            except httpx.ConnectError as e:
                last_error = e
                exc = ConnectionError(
                    f"Failed to connect to RAGFlow: {e}",
                    request_id=request_id,
                )
                if attempt < max_attempts:
                    self._logger.log_retry(
                        method=method, url=url, request_id=request_id,
                        attempt=attempt, max_retries=max_attempts,
                        error=str(e),
                    )
                    import asyncio
                    await asyncio.sleep(self._config.retry_delay * attempt)
                    continue
                self._logger.log_response(
                    method=method, url=url, request_id=request_id,
                    status_code=0, start_time=start_time,
                    error=str(e),
                )
                raise exc from e

            except httpx.TimeoutException as e:
                last_error = e
                exc = TimeoutError(
                    f"Request to RAGFlow timed out: {e}",
                    request_id=request_id,
                )
                if attempt < max_attempts:
                    self._logger.log_retry(
                        method=method, url=url, request_id=request_id,
                        attempt=attempt, max_retries=max_attempts,
                        error=str(e),
                    )
                    import asyncio
                    await asyncio.sleep(self._config.retry_delay * attempt)
                    continue
                self._logger.log_response(
                    method=method, url=url, request_id=request_id,
                    status_code=0, start_time=start_time,
                    error=str(e),
                )
                raise exc from e

            except (AuthenticationError, NotFoundError, ValidationError, RateLimitError):
                # 4xx 错误不重试，直接抛出
                raise

        # Should not reach here, but just in case
        raise last_error  # type: ignore

    async def request_raw(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ) -> bytes:
        """下载文件等场景 — 返回原始 bytes"""
        request_id = generate_request_id()
        set_current_request_id(request_id)

        try:
            response = await self.client.request(
                method, path,
                params=params,
                timeout=timeout or self._config.timeout,
            )
            response.raise_for_status()
            return response.content
        except httpx.HTTPStatusError as e:
            self._map_http_error(e.response, request_id)
            raise  # fallback

    async def request_stream(
        self,
        method: str,
        path: str,
        *,
        json_data: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        """SSE 流式请求 — 用于 completion 流式响应

        Yields:
            解析后的 JSON 对象（每个 data: 行一个）
        """
        request_id = generate_request_id()
        set_current_request_id(request_id)

        start_time = self._logger.log_request(
            method=method, url=path, request_id=request_id,
            params=json_data,
        )

        try:
            async with self.client.stream(
                method, path,
                json=json_data,
                timeout=timeout or 120.0,
            ) as response:
                if response.status_code != 200:
                    body = await response.aread()
                    self._map_http_error_from_parts(
                        response.status_code, body, request_id,
                    )

                self._logger.log_response(
                    method=method, url=path, request_id=request_id,
                    status_code=response.status_code,
                    start_time=start_time,
                )

                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line or not line.startswith("data:"):
                        continue
                    data_str = line[len("data:"):].strip()
                    if data_str == "[DONE]":
                        break
                    if not data_str:
                        continue
                    try:
                        yield json.loads(data_str)
                    except json.JSONDecodeError:
                        logger.warning(
                            "sse_parse_error",
                            request_id=request_id,
                            raw=data_str[:200],
                        )

        except httpx.ConnectError as e:
            raise ConnectionError(
                f"Stream connect failed: {e}", request_id=request_id,
            ) from e
        except httpx.TimeoutException as e:
            raise TimeoutError(
                f"Stream timed out: {e}", request_id=request_id,
            ) from e

    # ===========================================================
    # 内部方法
    # ===========================================================

    def _parse_response(self, response: httpx.Response, request_id: str) -> Dict[str, Any]:
        """解析 RAGFlow 响应 — code=0 为成功，其他映射到异常"""
        # 先检查 HTTP 状态码
        if response.status_code >= 400:
            self._map_http_error(response, request_id)

        try:
            body = response.json()
        except (json.JSONDecodeError, ValueError):
            # 部分接口可能返回空 body
            if response.status_code == 200:
                return {"code": 0, "data": None}
            raise ServerError(
                f"Invalid JSON response",
                status_code=response.status_code,
                request_id=request_id,
            )

        # RAGFlow 业务码
        code = body.get("code", 0)
        if code != 0:
            message = body.get("message", "Unknown error")
            self._map_business_error(code, message, body, request_id)

        return body

    def _map_http_error(self, response: httpx.Response, request_id: str) -> None:
        """HTTP 状态码 → SDK 异常"""
        try:
            body = response.json()
            message = body.get("message", response.text[:200])
        except Exception:
            body = None
            message = response.text[:200] if response.text else f"HTTP {response.status_code}"

        self._map_http_error_from_parts(
            response.status_code, message, request_id, body,
        )

    def _map_http_error_from_parts(
        self,
        status_code: int,
        message: Any,
        request_id: str,
        body: Any = None,
    ) -> None:
        if isinstance(message, bytes):
            message = message.decode("utf-8", errors="replace")[:200]
        msg = str(message)

        if status_code in (401, 403):
            raise AuthenticationError(msg, status_code=status_code, response_body=body, request_id=request_id)
        elif status_code == 404:
            raise NotFoundError(msg, status_code=status_code, response_body=body, request_id=request_id)
        elif status_code in (400, 422):
            raise ValidationError(msg, status_code=status_code, response_body=body, request_id=request_id)
        elif status_code == 429:
            raise RateLimitError(msg, status_code=status_code, response_body=body, request_id=request_id)
        elif status_code >= 500:
            raise ServerError(msg, status_code=status_code, response_body=body, request_id=request_id)
        else:
            raise RAGGatewayError(msg, status_code=status_code, response_body=body, request_id=request_id)

    def _map_business_error(
        self,
        code: int,
        message: str,
        body: Dict[str, Any],
        request_id: str,
    ) -> None:
        """RAGFlow 业务错误码 → SDK 异常"""
        if code in (401, 403):
            raise AuthenticationError(message, status_code=code, response_body=body, request_id=request_id)
        elif code == 109:
            # RAGFlow 专用: API key 无效
            raise AuthenticationError(message, status_code=code, response_body=body, request_id=request_id)
        elif code == 404:
            raise NotFoundError(message, status_code=code, response_body=body, request_id=request_id)
        elif code in (100, 101, 102):
            # RAGFlow 常见参数校验错误码
            raise ValidationError(message, status_code=code, response_body=body, request_id=request_id)
        else:
            raise RAGGatewayError(message, status_code=code, response_body=body, request_id=request_id)

    # ===========================================================
    # 便捷方法
    # ===========================================================

    async def get(self, path: str, *, params: Optional[Dict[str, Any]] = None, **kwargs) -> Dict[str, Any]:
        return await self.request("GET", path, params=params, **kwargs)

    async def post(self, path: str, *, json_data: Optional[Dict[str, Any]] = None, **kwargs) -> Dict[str, Any]:
        return await self.request("POST", path, json_data=json_data, **kwargs)

    async def put(self, path: str, *, json_data: Optional[Dict[str, Any]] = None, **kwargs) -> Dict[str, Any]:
        return await self.request("PUT", path, json_data=json_data, **kwargs)

    async def delete(self, path: str, *, json_data: Optional[Dict[str, Any]] = None, **kwargs) -> Dict[str, Any]:
        return await self.request("DELETE", path, json_data=json_data, **kwargs)
