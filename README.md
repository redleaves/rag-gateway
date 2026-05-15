# RAG Gateway SDK

统一的 RAG 网关 SDK，封装 RAGFlow 等 RAG 平台全量 API。

## 特性

- **全量 API 覆盖** — 封装 RAGFlow 56 个官方 API 接口
- **策略模式** — 可插拔后端（RAGFlow / PGVector / Milvus ...）
- **零业务逻辑** — 纯封装透传，业务逻辑在上层处理
- **中间件链** — 结构化日志 / 重试熔断 / 链路追踪
- **类型安全** — Pydantic 模型，完整类型标注

## 快速开始

```python
from rag_gateway import RAGGateway

gw = RAGGateway(
    backend="ragflow",
    base_url="http://172.16.1.116:29480",
    api_key="ragflow-xxx",
)

# 检索
results = await gw.retrieval.search(
    dataset_ids=["ds_id"], query="格林美 注册地址", top_k=5
)

# 知识库 CRUD
ds = await gw.datasets.create(name="年报")
await gw.documents.upload(dataset_id=ds.id, file_path="report.pdf")

# 对话
chat = await gw.chats.create(name="问答助手", dataset_ids=[ds.id])
answer = await gw.sessions.completion(chat_id=chat.id, question="注册地址？")
```

## API 覆盖

| 模块 | 接口数 | 状态 |
|------|--------|------|
| Retrieval | 1 | ✅ |
| Datasets | 10 | ✅ |
| Documents | 7 | ✅ |
| Chunks | 7 | ✅ |
| Chats | 4 | ✅ |
| Sessions | 10 | ✅ |
| Agents | 4 | ✅ |
| System | 1 | ✅ |
| Files | 11 | ✅ |
| OpenAI-Compatible | 2 | ✅ |
