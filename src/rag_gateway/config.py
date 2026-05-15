"""配置管理 — 支持多 backend 路由"""

from typing import Optional
from pydantic import BaseModel, Field


class RAGFlowConfig(BaseModel):
    """RAGFlow 后端配置"""
    base_url: str = Field(..., description="RAGFlow API 地址, e.g. http://172.16.1.116:29480")
    api_key: str = Field(..., description="RAGFlow API Key")
    timeout: float = Field(default=30.0, description="默认请求超时(秒)")
    max_retries: int = Field(default=3, description="最大重试次数")
    retry_delay: float = Field(default=1.0, description="重试间隔(秒)")


class GatewayConfig(BaseModel):
    """网关总配置"""
    backend: str = Field(default="ragflow", description="后端类型: ragflow / pgvector / milvus")
    ragflow: Optional[RAGFlowConfig] = None
    request_id_header: str = Field(default="X-Request-ID", description="链路追踪 header")
    log_level: str = Field(default="INFO", description="日志级别")
