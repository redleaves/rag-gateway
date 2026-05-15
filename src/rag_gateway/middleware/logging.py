"""结构化日志中间件 — 记录每次请求/响应/耗时

日志自动携带:
- trace_id: 上游 NoeticAI 业务链路 ID
- request_id: SDK 内部请求 ID (rg-xxx)
- method, url, elapsed_ms 等标准字段

日志输出: structlog (默认 stdout)，支持通过 configure_file_logging() 输出到独立文件。
"""

import time
import logging
from pathlib import Path
from typing import Any, Dict, Optional

import structlog

from rag_gateway.middleware.tracing import get_upstream_trace_id

logger = structlog.get_logger("rag_gateway")

# SDK 独立文件日志 handler (可选)
_file_handler: Optional[logging.FileHandler] = None


def configure_file_logging(
    log_dir: str = "logs",
    filename: str = "rag_gateway.log",
    level: str = "DEBUG",
    max_bytes: int = 50 * 1024 * 1024,  # 50MB
    backup_count: int = 5,
) -> str:
    """配置 SDK 独立文件日志 — 方便排查 RAGFlow 交互问题

    Args:
        log_dir: 日志目录
        filename: 日志文件名
        level: 日志级别
        max_bytes: 单文件最大字节数
        backup_count: 保留备份数

    Returns:
        日志文件完整路径
    """
    global _file_handler
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)
    full_path = log_path / filename

    from logging.handlers import RotatingFileHandler
    _file_handler = RotatingFileHandler(
        str(full_path),
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    _file_handler.setLevel(getattr(logging, level.upper(), logging.DEBUG))
    _file_handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(trace_id)s] [%(levelname)-8s] rag_gateway - %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    ))

    # 给 rag_gateway logger 增加 handler
    py_logger = logging.getLogger("rag_gateway")
    py_logger.addHandler(_file_handler)
    py_logger.setLevel(getattr(logging, level.upper(), logging.DEBUG))

    return str(full_path)


class RequestLogger:
    """为每次 HTTP 请求记录结构化日志 — 自动携带 trace_id"""

    def __init__(self, log_level: str = "INFO"):
        self._log_level = log_level

    def log_request(
        self,
        *,
        method: str,
        url: str,
        request_id: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> float:
        """记录请求开始，返回 start_time"""
        start = time.monotonic()
        trace_id = get_upstream_trace_id() or "N/A"
        logger.info(
            "rag_gateway_request",
            trace_id=trace_id,
            method=method,
            url=url,
            request_id=request_id,
            params=_truncate_params(params),
        )
        return start

    def log_response(
        self,
        *,
        method: str,
        url: str,
        request_id: str,
        status_code: int,
        start_time: float,
        response_code: Optional[int] = None,
        error: Optional[str] = None,
    ) -> None:
        """记录响应结果"""
        elapsed_ms = round((time.monotonic() - start_time) * 1000, 2)
        trace_id = get_upstream_trace_id() or "N/A"
        log_data = {
            "trace_id": trace_id,
            "method": method,
            "url": url,
            "request_id": request_id,
            "status_code": status_code,
            "elapsed_ms": elapsed_ms,
        }
        if response_code is not None:
            log_data["response_code"] = response_code

        if error:
            log_data["error"] = error
            logger.error("rag_gateway_response_error", **log_data)
        elif status_code >= 400:
            logger.warning("rag_gateway_response_fail", **log_data)
        else:
            logger.info("rag_gateway_response_ok", **log_data)

    def log_retry(
        self,
        *,
        method: str,
        url: str,
        request_id: str,
        attempt: int,
        max_retries: int,
        error: str,
    ) -> None:
        """记录重试"""
        trace_id = get_upstream_trace_id() or "N/A"
        logger.warning(
            "rag_gateway_retry",
            trace_id=trace_id,
            method=method,
            url=url,
            request_id=request_id,
            attempt=attempt,
            max_retries=max_retries,
            error=error,
        )


def _truncate_params(params: Optional[Dict[str, Any]], max_len: int = 200) -> Optional[Dict[str, Any]]:
    """截断过长的参数值，避免日志膨胀"""
    if not params:
        return params
    result = {}
    for k, v in params.items():
        sv = str(v)
        result[k] = sv[:max_len] + "..." if len(sv) > max_len else v
    return result
