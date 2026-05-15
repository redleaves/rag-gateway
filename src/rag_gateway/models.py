"""统一数据模型 — 与具体 RAG 后端解耦

所有模型使用 Pydantic v2，字段命名统一使用 snake_case。
"""

from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field

# RAGFlow 时间戳可能是 int (epoch ms) 或 str
Timestamp = Optional[Union[str, int, float]]


# ============================================================
# 通用
# ============================================================

class PageInfo(BaseModel):
    """分页信息"""
    total: int = 0
    page: int = 1
    page_size: int = 30


# ============================================================
# Dataset (知识库)
# ============================================================

class Dataset(BaseModel):
    id: str
    name: str
    avatar: Optional[str] = None
    description: Optional[str] = None
    language: Optional[str] = None
    embedding_model: Optional[str] = None
    permission: Optional[str] = None
    chunk_method: Optional[str] = None
    parser_config: Optional[Dict[str, Any]] = None
    document_count: int = 0
    chunk_count: int = 0
    token_count: int = 0
    created_at: Timestamp = None
    updated_at: Timestamp = None


class DatasetListResponse(BaseModel):
    datasets: List[Dataset] = Field(default_factory=list)
    page_info: Optional[PageInfo] = None


# ============================================================
# Document (文档)
# ============================================================

class Document(BaseModel):
    id: str
    name: str
    dataset_id: Optional[str] = None
    thumbnail: Optional[str] = None
    type: Optional[str] = None
    size: int = 0
    token_count: int = 0
    chunk_count: int = 0
    progress: float = 0.0
    progress_msg: Optional[str] = None
    run: Optional[str] = None  # 解析状态: 0=未解析 1=解析中 2=已完成 3=失败
    status: Optional[str] = None
    meta_fields: Optional[Dict[str, Any]] = None
    created_at: Timestamp = None
    updated_at: Timestamp = None


class DocumentListResponse(BaseModel):
    documents: List[Document] = Field(default_factory=list)
    page_info: Optional[PageInfo] = None


# ============================================================
# Chunk (分块)
# ============================================================

class Chunk(BaseModel):
    id: str
    content: str
    document_id: Optional[str] = None
    document_name: Optional[str] = None
    dataset_id: Optional[str] = None
    image_id: Optional[str] = None
    positions: Optional[List[Any]] = None
    available: bool = True
    created_at: Timestamp = None


class ChunkListResponse(BaseModel):
    chunks: List[Chunk] = Field(default_factory=list)
    page_info: Optional[PageInfo] = None


class MetadataSummary(BaseModel):
    """数据集元数据摘要"""
    fields: Dict[str, Any] = Field(default_factory=dict)


# ============================================================
# Retrieval (检索)
# ============================================================

class RetrievalChunk(BaseModel):
    """检索返回的单个结果"""
    id: str = ""
    content: str = ""
    document_id: Optional[str] = None
    document_name: Optional[str] = None
    dataset_id: Optional[str] = None
    image_id: Optional[str] = None
    similarity: float = 0.0
    vector_similarity: float = 0.0
    term_similarity: float = 0.0
    positions: Optional[List[Any]] = None
    highlight: Optional[str] = None


class DocAgg(BaseModel):
    """文档聚合 — 检索命中的文档摘要"""
    doc_id: str = ""
    doc_name: str = ""
    count: int = 0


class RetrievalResponse(BaseModel):
    """检索响应"""
    chunks: List[RetrievalChunk] = Field(default_factory=list)
    doc_aggs: List[DocAgg] = Field(default_factory=list)
    total: int = 0


# ============================================================
# Chat Assistant (对话助手)
# ============================================================

class ChatAssistant(BaseModel):
    id: str
    name: str
    avatar: Optional[str] = None
    description: Optional[str] = None
    dataset_ids: List[str] = Field(default_factory=list)
    llm: Optional[Dict[str, Any]] = None
    prompt: Optional[Dict[str, Any]] = None
    created_at: Timestamp = None
    updated_at: Timestamp = None


class ChatAssistantListResponse(BaseModel):
    assistants: List[ChatAssistant] = Field(default_factory=list)
    page_info: Optional[PageInfo] = None


# ============================================================
# Session (会话)
# ============================================================

class Message(BaseModel):
    role: str  # "user" / "assistant"
    content: str


class Session(BaseModel):
    id: str
    name: Optional[str] = None
    chat_id: Optional[str] = None
    messages: List[Message] = Field(default_factory=list)
    created_at: Timestamp = None
    updated_at: Timestamp = None


class SessionListResponse(BaseModel):
    sessions: List[Session] = Field(default_factory=list)
    page_info: Optional[PageInfo] = None


class CompletionChunk(BaseModel):
    """流式响应的单个 chunk"""
    content: str = ""
    reference: Optional[Dict[str, Any]] = None
    audio: Optional[Dict[str, Any]] = None
    done: bool = False


class CompletionResponse(BaseModel):
    """同步完成响应"""
    answer: str = ""
    reference: Optional[Dict[str, Any]] = None
    audio: Optional[Dict[str, Any]] = None
    session_id: Optional[str] = None


class RelatedQuestion(BaseModel):
    question: str


# ============================================================
# Agent (智能体)
# ============================================================

class Agent(BaseModel):
    id: str
    title: Optional[str] = None
    description: Optional[str] = None
    avatar: Optional[str] = None
    dataset_ids: List[str] = Field(default_factory=list)
    dsl: Optional[Dict[str, Any]] = None
    created_at: Timestamp = None
    updated_at: Timestamp = None


class AgentListResponse(BaseModel):
    agents: List[Agent] = Field(default_factory=list)
    page_info: Optional[PageInfo] = None


# ============================================================
# File (文件管理)
# ============================================================

class FileInfo(BaseModel):
    id: str
    name: str
    parent_id: Optional[str] = None
    type: Optional[str] = None  # "folder" / file extension
    size: int = 0
    location: Optional[str] = None
    created_at: Timestamp = None


class FileListResponse(BaseModel):
    files: List[FileInfo] = Field(default_factory=list)
    page_info: Optional[PageInfo] = None


# ============================================================
# User (用户认证)
# ============================================================

class UserInfo(BaseModel):
    """用户信息"""
    model_config = {"extra": "allow"}  # RAGFlow 可能返回额外字段

    id: Optional[str] = None
    email: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None
    language: Optional[str] = None
    timezone: Optional[str] = None
    is_superuser: Optional[bool] = None
    is_active: Optional[str] = None
    login_channel: Optional[str] = None
    access_token: Optional[str] = None
    create_time: Timestamp = None
    update_time: Timestamp = None
    last_login_time: Optional[str] = None


# ============================================================
# System
# ============================================================

class SystemHealth(BaseModel):
    status: str = "ok"
    version: Optional[str] = None


# ============================================================
# OpenAI Compatible
# ============================================================

class OpenAIChatChoice(BaseModel):
    index: int = 0
    message: Optional[Dict[str, str]] = None
    delta: Optional[Dict[str, str]] = None
    finish_reason: Optional[str] = None


class OpenAIChatResponse(BaseModel):
    id: str = ""
    object: str = "chat.completion"
    choices: List[OpenAIChatChoice] = Field(default_factory=list)
    usage: Optional[Dict[str, int]] = None
