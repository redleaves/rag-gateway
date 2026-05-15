"""重试 & 熔断中间件"""

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)
import httpx

from rag_gateway.exceptions import ConnectionError, TimeoutError, ServerError


def create_retry_decorator(max_retries: int = 3, min_wait: float = 1.0, max_wait: float = 10.0):
    """创建带指数退避的重试装饰器

    仅对可重试错误重试（连接错误、超时、5xx），
    不对 4xx（鉴权/参数错误等）重试。
    """
    return retry(
        stop=stop_after_attempt(max_retries),
        wait=wait_exponential(multiplier=min_wait, max=max_wait),
        retry=retry_if_exception_type((
            ConnectionError,
            TimeoutError,
            ServerError,
            httpx.ConnectError,
            httpx.ConnectTimeout,
        )),
        reraise=True,
    )
