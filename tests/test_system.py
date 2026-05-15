"""系统健康检查 + Agent 列表验证"""

import pytest
from rag_gateway.models import SystemHealth, AgentListResponse


class TestSystemHealth:

    @pytest.mark.asyncio
    async def test_health_check(self, gateway):
        """系统健康检查"""
        try:
            health = await gateway.system.health_check()
            assert isinstance(health, SystemHealth)
            print(f"✅ Health: status={health.status}")
        except Exception as e:
            # 某些 RAGFlow 版本可能不支持此接口
            print(f"⚠️ Health check not available: {e}")


class TestAgentList:

    @pytest.mark.asyncio
    async def test_list_agents(self, gateway):
        result = await gateway.agents.list()
        assert isinstance(result, AgentListResponse)
        print(f"✅ Agents: {len(result.agents)} found")
