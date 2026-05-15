"""对话助手 + 会话闭环真实联调测试 — P3

验证链路: create_chat → create_session → completion → list → delete
含流式 SSE 验证
"""

import pytest
import uuid

from rag_gateway.models import (
    ChatAssistant,
    ChatAssistantListResponse,
    CompletionResponse,
    Session,
    SessionListResponse,
)
from tests.conftest import EXISTING_DATASET_ID


class TestChatList:
    """对话助手列表 — 只读"""

    @pytest.mark.asyncio
    async def test_list_chats(self, gateway):
        result = await gateway.chats.list(page_size=5)
        assert isinstance(result, ChatAssistantListResponse)
        print(f"✅ List chats: {len(result.assistants)} assistants")


class TestChatSessionFullLoop:
    """对话闭环: chat → session → completion → cleanup"""

    @pytest.mark.asyncio
    async def test_full_conversation_loop(self, gateway):
        tag = uuid.uuid4().hex[:8]

        # 1. 创建 Chat Assistant
        chat = await gateway.chats.create(
            name=f"sdk-test-chat-{tag}",
            dataset_ids=[EXISTING_DATASET_ID],
        )
        assert isinstance(chat, ChatAssistant)
        assert chat.id
        print(f"✅ Create chat: {chat.id}")

        try:
            # 2. 创建 Session
            session = await gateway.sessions.create(chat.id)
            assert isinstance(session, Session)
            assert session.id
            print(f"✅ Create session: {session.id}")

            # 3. Completion（同步）
            answer = await gateway.sessions.completion(
                chat.id,
                "格林美的注册地址是什么？",
                session_id=session.id,
            )
            assert isinstance(answer, CompletionResponse)
            assert answer.answer, "应返回回答内容"
            print(f"✅ Completion: answer={answer.answer[:80]}...")

            # 4. 列表验证
            sessions = await gateway.sessions.list(chat.id)
            assert isinstance(sessions, SessionListResponse)
            found = [s for s in sessions.sessions if s.id == session.id]
            assert len(found) >= 1, "应能查到刚创建的 session"
            print(f"✅ List sessions: {len(sessions.sessions)} total")

            # 5. 流式 Completion
            chunks_collected = []
            async for chunk in gateway.sessions.completion_stream(
                chat.id,
                "格林美的企业简称是什么？",
                session_id=session.id,
            ):
                chunks_collected.append(chunk.content)
            full_answer = "".join(chunks_collected)
            assert full_answer, "流式应返回内容"
            print(f"✅ Stream: {len(chunks_collected)} chunks, answer={full_answer[:80]}...")

            # 6. Delete session
            await gateway.sessions.delete(chat.id, [session.id])
            print(f"✅ Delete session: {session.id}")

        finally:
            # 7. Delete chat
            await gateway.chats.delete([chat.id])
            print(f"✅ Delete chat: {chat.id}")


class TestCompletionWithoutSession:
    """无 session 的一次性问答"""

    @pytest.mark.asyncio
    async def test_completion_no_session(self, gateway):
        tag = uuid.uuid4().hex[:8]
        chat = await gateway.chats.create(
            name=f"sdk-test-oneshot-{tag}",
            dataset_ids=[EXISTING_DATASET_ID],
        )
        try:
            answer = await gateway.sessions.completion(
                chat.id,
                "这个知识库包含哪些年报？",
            )
            assert isinstance(answer, CompletionResponse)
            print(f"✅ One-shot: {answer.answer[:80]}...")
        finally:
            await gateway.chats.delete([chat.id])
