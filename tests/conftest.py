"""Test fixtures — 真实连接 RAGFlow 116 测试环境

⚠️ 所有测试使用真实 RAGFlow 实例，不 mock
"""

import os
import pytest
import pytest_asyncio

from rag_gateway import RAGGateway

# 测试环境配置
RAGFLOW_BASE_URL = os.getenv("RAGFLOW_BASE_URL", "http://172.16.1.116:29480")
RAGFLOW_API_KEY = os.getenv("RAGFLOW_API_KEY", "ragflow-ZXbepWagMJHrlvnDgjnipA7PHwbh05NL14TJpOTj3sI")

# 已有数据集（用于只读测试）
EXISTING_DATASET_ID = "21ec31f607e811f19e6da13435370350"  # 年报(paper_parser), 5632 chunks
EXISTING_DATASET_NAME = "年报(paper_parser)"


@pytest_asyncio.fixture
async def gateway():
    """创建真实连接的 Gateway 实例"""
    gw = RAGGateway(
        backend="ragflow",
        base_url=RAGFLOW_BASE_URL,
        api_key=RAGFLOW_API_KEY,
        timeout=30.0,
        max_retries=2,
    )
    yield gw
    await gw.close()


@pytest_asyncio.fixture
async def gateway_bad_auth():
    """错误鉴权的 Gateway — 用于测试异常处理"""
    gw = RAGGateway(
        backend="ragflow",
        base_url=RAGFLOW_BASE_URL,
        api_key="ragflow-INVALID-KEY-000000000000",
        timeout=10.0,
        max_retries=1,
    )
    yield gw
    await gw.close()


@pytest_asyncio.fixture
async def gateway_bad_host():
    """不可达地址的 Gateway — 用于测试连接失败"""
    gw = RAGGateway(
        backend="ragflow",
        base_url="http://192.0.2.1:9999",  # RFC 5737 TEST-NET, unreachable
        api_key="test",
        timeout=3.0,
        max_retries=1,
    )
    yield gw
    await gw.close()
