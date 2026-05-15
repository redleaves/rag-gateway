"""抽象基类 — 所有 RAG 后端必须实现的接口

当前仅 RAGFlow 实现，未来可扩展 PGVector / Milvus / Weaviate 等。
策略模式：Gateway 持有 BaseRAGBackend 引用，运行时路由到具体实现。
"""

from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Dict, List, Optional

from rag_gateway.models import (
    Agent, AgentListResponse,
    ChatAssistant, ChatAssistantListResponse,
    Chunk, ChunkListResponse, MetadataSummary,
    CompletionResponse, CompletionChunk,
    Dataset, DatasetListResponse,
    Document, DocumentListResponse,
    FileInfo, FileListResponse,
    RelatedQuestion,
    RetrievalResponse,
    Session, SessionListResponse,
    SystemHealth,
)


class BaseRAGBackend(ABC):
    """RAG 后端抽象基类"""

    # ----------------------------------------------------------
    # Retrieval
    # ----------------------------------------------------------
    @abstractmethod
    async def retrieval(
        self,
        dataset_ids: List[str],
        query: str,
        *,
        top_k: int = 5,
        similarity_threshold: float = 0.0,
        keyword: bool = False,
        highlight: bool = False,
        doc_ids: Optional[List[str]] = None,
        metadata_condition: Optional[Dict[str, Any]] = None,
    ) -> RetrievalResponse: ...

    # ----------------------------------------------------------
    # Dataset CRUD
    # ----------------------------------------------------------
    @abstractmethod
    async def create_dataset(self, name: str, **kwargs) -> Dataset: ...
    @abstractmethod
    async def list_datasets(self, *, page: int = 1, page_size: int = 30, **kwargs) -> DatasetListResponse: ...
    @abstractmethod
    async def update_dataset(self, dataset_id: str, **kwargs) -> Dataset: ...
    @abstractmethod
    async def delete_datasets(self, dataset_ids: List[str]) -> None: ...

    # Knowledge Graph
    @abstractmethod
    async def get_knowledge_graph(self, dataset_id: str, **kwargs) -> Dict[str, Any]: ...
    @abstractmethod
    async def delete_knowledge_graph(self, dataset_id: str) -> None: ...
    @abstractmethod
    async def construct_knowledge_graph(self, dataset_id: str) -> None: ...
    @abstractmethod
    async def get_knowledge_graph_status(self, dataset_id: str) -> Dict[str, Any]: ...

    # RAPTOR
    @abstractmethod
    async def construct_raptor(self, dataset_id: str) -> None: ...
    @abstractmethod
    async def get_raptor_status(self, dataset_id: str) -> Dict[str, Any]: ...

    # ----------------------------------------------------------
    # Document CRUD
    # ----------------------------------------------------------
    @abstractmethod
    async def upload_documents(self, dataset_id: str, file_paths: List[str], **kwargs) -> List[Document]: ...
    @abstractmethod
    async def list_documents(self, dataset_id: str, *, page: int = 1, page_size: int = 30, **kwargs) -> DocumentListResponse: ...
    @abstractmethod
    async def update_document(self, dataset_id: str, document_id: str, **kwargs) -> Document: ...
    @abstractmethod
    async def download_document(self, dataset_id: str, document_id: str) -> bytes: ...
    @abstractmethod
    async def delete_documents(self, dataset_id: str, document_ids: List[str]) -> None: ...
    @abstractmethod
    async def parse_documents(self, dataset_id: str, document_ids: List[str]) -> None: ...
    @abstractmethod
    async def stop_parsing_documents(self, dataset_id: str, document_ids: List[str]) -> None: ...

    # ----------------------------------------------------------
    # Chunk CRUD
    # ----------------------------------------------------------
    @abstractmethod
    async def add_chunk(self, dataset_id: str, document_id: str, content: str, **kwargs) -> Chunk: ...
    @abstractmethod
    async def list_chunks(self, dataset_id: str, document_id: str, *, page: int = 1, page_size: int = 30, **kwargs) -> ChunkListResponse: ...
    @abstractmethod
    async def update_chunk(self, dataset_id: str, chunk_id: str, **kwargs) -> Chunk: ...
    @abstractmethod
    async def delete_chunks(self, dataset_id: str, chunk_ids: List[str]) -> None: ...
    @abstractmethod
    async def get_metadata_summary(self, dataset_id: str) -> MetadataSummary: ...
    @abstractmethod
    async def update_metadata(self, dataset_id: str, **kwargs) -> None: ...

    # ----------------------------------------------------------
    # Chat Assistant CRUD
    # ----------------------------------------------------------
    @abstractmethod
    async def create_chat(self, name: str, **kwargs) -> ChatAssistant: ...
    @abstractmethod
    async def list_chats(self, *, page: int = 1, page_size: int = 30, **kwargs) -> ChatAssistantListResponse: ...
    @abstractmethod
    async def update_chat(self, chat_id: str, **kwargs) -> ChatAssistant: ...
    @abstractmethod
    async def delete_chats(self, chat_ids: List[str]) -> None: ...

    # ----------------------------------------------------------
    # Session + Completion
    # ----------------------------------------------------------
    @abstractmethod
    async def create_session(self, chat_id: str, **kwargs) -> Session: ...
    @abstractmethod
    async def list_sessions(self, chat_id: str, *, page: int = 1, page_size: int = 30, **kwargs) -> SessionListResponse: ...
    @abstractmethod
    async def update_session(self, chat_id: str, session_id: str, **kwargs) -> Session: ...
    @abstractmethod
    async def delete_sessions(self, chat_id: str, session_ids: List[str]) -> None: ...
    @abstractmethod
    async def completion(self, chat_id: str, question: str, *, session_id: Optional[str] = None, **kwargs) -> CompletionResponse: ...
    @abstractmethod
    async def completion_stream(self, chat_id: str, question: str, *, session_id: Optional[str] = None, **kwargs) -> AsyncIterator[CompletionChunk]: ...

    # Agent sessions
    @abstractmethod
    async def create_agent_session(self, agent_id: str, **kwargs) -> Session: ...
    @abstractmethod
    async def agent_completion(self, agent_id: str, question: str, *, session_id: Optional[str] = None, **kwargs) -> CompletionResponse: ...
    @abstractmethod
    async def agent_completion_stream(self, agent_id: str, question: str, *, session_id: Optional[str] = None, **kwargs) -> AsyncIterator[CompletionChunk]: ...
    @abstractmethod
    async def list_agent_sessions(self, agent_id: str, **kwargs) -> SessionListResponse: ...
    @abstractmethod
    async def delete_agent_sessions(self, agent_id: str, session_ids: List[str]) -> None: ...

    # Related questions
    @abstractmethod
    async def related_questions(self, chat_id: str, question: str, **kwargs) -> List[RelatedQuestion]: ...

    # ----------------------------------------------------------
    # Agent CRUD
    # ----------------------------------------------------------
    @abstractmethod
    async def list_agents(self, **kwargs) -> AgentListResponse: ...
    @abstractmethod
    async def create_agent(self, **kwargs) -> Agent: ...
    @abstractmethod
    async def update_agent(self, agent_id: str, **kwargs) -> Agent: ...
    @abstractmethod
    async def delete_agent(self, agent_id: str) -> None: ...

    # ----------------------------------------------------------
    # System
    # ----------------------------------------------------------
    @abstractmethod
    async def health_check(self) -> SystemHealth: ...

    # ----------------------------------------------------------
    # File Management
    # ----------------------------------------------------------
    @abstractmethod
    async def upload_file(self, file_path: str, *, parent_id: Optional[str] = None) -> FileInfo: ...
    @abstractmethod
    async def create_file_or_folder(self, name: str, *, parent_id: Optional[str] = None, file_type: str = "folder") -> FileInfo: ...
    @abstractmethod
    async def list_files(self, *, parent_id: Optional[str] = None, page: int = 1, page_size: int = 30, **kwargs) -> FileListResponse: ...
    @abstractmethod
    async def get_root_folder(self) -> FileInfo: ...
    @abstractmethod
    async def get_parent_folder(self, file_id: str) -> FileInfo: ...
    @abstractmethod
    async def get_all_parent_folders(self, file_id: str) -> List[FileInfo]: ...
    @abstractmethod
    async def delete_files(self, file_ids: List[str]) -> None: ...
    @abstractmethod
    async def rename_file(self, file_id: str, new_name: str) -> FileInfo: ...
    @abstractmethod
    async def download_file(self, file_id: str) -> bytes: ...
    @abstractmethod
    async def move_files(self, file_ids: List[str], target_parent_id: str) -> None: ...
    @abstractmethod
    async def convert_files_to_documents(self, file_ids: List[str], dataset_ids: List[str]) -> List[Dict[str, Any]]: ...

    # ----------------------------------------------------------
    # Lifecycle
    # ----------------------------------------------------------
    @abstractmethod
    async def close(self) -> None: ...
