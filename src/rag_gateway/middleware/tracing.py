"""链路追踪中间件 — 与 NoeticAI trace_id 衔接

设计:
1. SDK 生成的 request_id 格式: rg-{trace_id[:8]}-{uuid[:8]}
2. 支持从 NoeticAI 上游 ContextVar 继承 trace_id
3. 支持手动设置 trace_id (跨服务调用场景)
4. 所有日志自动携带 trace_id + request_id
"""

import uuid
from contextvars import ContextVar

# SDK 自身的 request_id（标识单次 RAGFlow 请求）
_current_request_id: ContextVar[str] = ContextVar("rag_request_id", default="")

# 上游 trace_id（与 NoeticAI 业务链路衔接）
_upstream_trace_id: ContextVar[str] = ContextVar("rag_trace_id", default="")


def set_upstream_trace_id(trace_id: str) -> None:
    """设置上游 trace_id — 与 NoeticAI trace_id_var 衔接

    在 NoeticAI 业务代码中调用:
        from rag_gateway.middleware.tracing import set_upstream_trace_id
        set_upstream_trace_id(request.state.trace_id)  # 或 trace_id_var.get()
    """
    _upstream_trace_id.set(trace_id)


def get_upstream_trace_id() -> str:
    """获取上游 trace_id"""
    tid = _upstream_trace_id.get()
    if tid:
        return tid
    # 尝试自动从 NoeticAI 的 ContextVar 读取
    try:
        from app.utils.logger import trace_id_var  # NoeticAI 的 trace_id
        noeticai_tid = trace_id_var.get()
        if noeticai_tid and noeticai_tid != "N/A":
            return noeticai_tid
    except Exception:
        # SDK 独立运行时 (无 NoeticAI 上下文) 或环境变量缺失，静默跳过
        pass
    return ""


def generate_request_id() -> str:
    """生成 SDK request_id，自动携带上游 trace_id

    格式:
    - 有上游 trace_id: rg-{trace_id[:8]}-{random:8}
    - 无上游 trace_id: rg-{random:12}
    """
    upstream = get_upstream_trace_id()
    if upstream:
        short_trace = upstream[:8]
        short_rand = uuid.uuid4().hex[:8]
        return f"rg-{short_trace}-{short_rand}"
    return f"rg-{uuid.uuid4().hex[:12]}"


def get_current_request_id() -> str:
    """获取当前上下文的 request_id"""
    return _current_request_id.get()


def set_current_request_id(request_id: str) -> None:
    """设置当前上下文的 request_id"""
    _current_request_id.set(request_id)


def get_trace_context() -> dict:
    """获取完整链路上下文 — 用于日志/监控/告警附加字段

    返回:
        {"trace_id": "...", "request_id": "rg-..."}
    """
    return {
        "trace_id": get_upstream_trace_id() or "N/A",
        "request_id": get_current_request_id() or "N/A",
    }
