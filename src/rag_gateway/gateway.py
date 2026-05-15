"""RAG Gateway 主入口 — 路由到具体后端

用法:
    gw = RAGGateway(backend="ragflow", base_url="...", api_key="...")
    results = await gw.retrieval.search(dataset_ids=[...], query="...")
"""

from typing import Optional

from rag_gateway.config import GatewayConfig, RAGFlowConfig


class RAGGateway:
    """统一 RAG 网关 — 门面模式 + 策略路由"""

    def __init__(
        self,
        *,
        backend: str = "ragflow",
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 3,
        config: Optional[GatewayConfig] = None,
    ):
        """初始化网关

        两种创建方式:
        1. 快捷方式: RAGGateway(backend="ragflow", base_url="...", api_key="...")
        2. 配置对象: RAGGateway(config=GatewayConfig(...))
        """
        if config:
            self._config = config
        else:
            ragflow_config = RAGFlowConfig(
                base_url=base_url or "",
                api_key=api_key or "",
                timeout=timeout,
                max_retries=max_retries,
            ) if backend == "ragflow" else None

            self._config = GatewayConfig(
                backend=backend,
                ragflow=ragflow_config,
            )

        self._backend_name = self._config.backend

        # Lazy init
        self._http = None
        self._retrieval = None
        self._datasets = None
        self._documents = None
        self._chunks = None
        self._chats = None
        self._sessions = None
        self._agents = None
        self._files = None
        self._system = None
        self._user = None

    def _ensure_ragflow_http(self):
        """确保 RAGFlow HTTP 客户端已初始化"""
        if self._http is None:
            if self._backend_name != "ragflow":
                raise ValueError(f"Backend '{self._backend_name}' not supported yet")
            if not self._config.ragflow:
                raise ValueError("RAGFlow config is required")
            from rag_gateway.backends.ragflow.client import RAGFlowHTTPClient
            self._http = RAGFlowHTTPClient(self._config.ragflow)
        return self._http

    # ============================================================
    # 资源属性 — 懒加载
    # ============================================================

    @property
    def retrieval(self):
        """检索 API"""
        if self._retrieval is None:
            from rag_gateway.backends.ragflow.retrieval import RetrievalAPI
            self._retrieval = RetrievalAPI(self._ensure_ragflow_http())
        return self._retrieval

    @property
    def datasets(self):
        """知识库 CRUD"""
        if self._datasets is None:
            from rag_gateway.backends.ragflow.datasets import DatasetAPI
            self._datasets = DatasetAPI(self._ensure_ragflow_http())
        return self._datasets

    @property
    def documents(self):
        """文档管理"""
        if self._documents is None:
            from rag_gateway.backends.ragflow.documents import DocumentAPI
            self._documents = DocumentAPI(self._ensure_ragflow_http())
        return self._documents

    @property
    def chunks(self):
        """分块管理"""
        if self._chunks is None:
            from rag_gateway.backends.ragflow.chunks import ChunkAPI
            self._chunks = ChunkAPI(self._ensure_ragflow_http())
        return self._chunks

    @property
    def chats(self):
        """对话助手 CRUD"""
        if self._chats is None:
            from rag_gateway.backends.ragflow.chats import ChatAPI
            self._chats = ChatAPI(self._ensure_ragflow_http())
        return self._chats

    @property
    def sessions(self):
        """会话 + Completion"""
        if self._sessions is None:
            from rag_gateway.backends.ragflow.sessions import SessionAPI
            self._sessions = SessionAPI(self._ensure_ragflow_http())
        return self._sessions

    @property
    def agents(self):
        """智能体 CRUD"""
        if self._agents is None:
            from rag_gateway.backends.ragflow.agents import AgentAPI
            self._agents = AgentAPI(self._ensure_ragflow_http())
        return self._agents

    @property
    def files(self):
        """文件管理"""
        if self._files is None:
            from rag_gateway.backends.ragflow.files import FileAPI
            self._files = FileAPI(self._ensure_ragflow_http())
        return self._files

    @property
    def system(self):
        """系统 & OpenAI 兼容"""
        if self._system is None:
            from rag_gateway.backends.ragflow.system import SystemAPI
            self._system = SystemAPI(self._ensure_ragflow_http())
        return self._system

    @property
    def user(self):
        """用户认证（注册/登录/登出/信息/设置）"""
        if self._user is None:
            if self._backend_name != "ragflow":
                raise ValueError(f"Backend '{self._backend_name}' not supported yet")
            if not self._config.ragflow:
                raise ValueError("RAGFlow config is required")
            from rag_gateway.backends.ragflow.user import UserAPI
            self._user = UserAPI(self._config.ragflow)
        return self._user

    # ============================================================
    # Lifecycle
    # ============================================================

    async def close(self) -> None:
        """关闭网关，释放连接"""
        if self._http:
            await self._http.close()
            self._http = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
