"""NoeticAI RAG Gateway SDK — 统一 RAG 网关"""

from rag_gateway.gateway import RAGGateway
from rag_gateway.config import GatewayConfig, RAGFlowConfig
from rag_gateway.exceptions import (
    RAGGatewayError,
    ConnectionError,
    AuthenticationError,
    NotFoundError,
    ValidationError,
    TimeoutError,
    ServerError,
)
from rag_gateway.backends.ragflow.user import encrypt_password
from rag_gateway.middleware.tracing import (
    set_upstream_trace_id,
    get_upstream_trace_id,
    get_trace_context,
)
from rag_gateway.middleware.logging import configure_file_logging

__version__ = "0.1.0"

__all__ = [
    "RAGGateway",
    "GatewayConfig",
    "RAGFlowConfig",
    "RAGGatewayError",
    "ConnectionError",
    "AuthenticationError",
    "NotFoundError",
    "ValidationError",
    "TimeoutError",
    "ServerError",
    "encrypt_password",
    "set_upstream_trace_id",
    "get_upstream_trace_id",
    "get_trace_context",
    "configure_file_logging",
]
