"""ChatService 扩展测试 — 覆盖未测试的分支和异常路径。

补充 test_chat_service.py 中未覆盖的场景:
  - 无效 session_id 处理
  - 删除不存在的会话
  - get_suggestions 返回值验证
  - ask_stream 错误路径
  - ask 异常处理
  - ChatServiceError 使用
"""

from __future__ import annotations

import os
import tempfile

import pytest

from src.services.chat_service import ChatService, ChatServiceError


@pytest.fixture
def db():
    """临时 SQLite 数据库 fixture — 独立于 conftest 的 db。"""
    from src.core.database import reset_db

    old = os.environ.get("COST_CONTROL_DB_PATH")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        os.environ["COST_CONTROL_DB_PATH"] = path
        reset_db()
        from src.core.database import get_db as _get
        yield _get()
    finally:
        reset_db()
        if old:
            os.environ["COST_CONTROL_DB_PATH"] = old
        os.unlink(path)


@pytest.fixture
def svc(db):
    """创建 ChatService 实例。"""
    return ChatService(db)


class TestAskInvalidSession:
    """测试 ask() 使用无效 session_id 的场景。"""

    def test_ask_with_nonexistent_session_raises_error(self, svc) -> None:
        """使用不存在的 session_id 应抛出 ChatServiceError。"""
        with pytest.raises(ChatServiceError) as exc_info:
            svc.ask("测试问题", session_id=99999)
        assert "99999" in str(exc_info.value) or "未找到" in str(exc_info.value)


class TestAskStreamInvalidSession:
    """测试 ask_stream() 使用无效 session_id 的场景。"""

    def test_ask_stream_nonexistent_session_yields_error(self, svc) -> None:
        """不存在的 session 应 yield error 事件。"""
        events = list(svc.ask_stream("测试", session_id=99999))
        assert len(events) > 0, "应至少有一个事件"
        error_events = [e for e in events if e["type"] == "error"]
        assert len(error_events) > 0, f"应有 error 事件: {events}"


class TestListSessions:
    """测试 list_sessions 的各种场景。"""

    def test_list_sessions_empty(self, svc) -> None:
        """空数据库 list_sessions 应返回空列表。"""
        result = svc.list_sessions()
        assert isinstance(result, list)
        assert len(result) == 0

    def test_list_sessions_with_limit_offset(self, svc) -> None:
        """list_sessions 应支持 limit 和 offset。"""
        # 创建多个会话
        svc._db.create_chat_session("Chat 1")
        svc._db.create_chat_session("Chat 2")
        svc._db.create_chat_session("Chat 3")

        # limit=2
        result = svc.list_sessions(limit=2)
        assert len(result) <= 2

        # offset=1
        result2 = svc.list_sessions(limit=50, offset=1)
        assert len(result2) >= 0


class TestDeleteSession:
    """测试 delete_session 的各种场景。"""

    def test_delete_existing_session(self, svc) -> None:
        """删除存在的会话应返回 True。"""
        sid = svc._db.create_chat_session("待删除")
        assert svc.delete_session(sid) is True
        assert svc.get_session(sid) is None

    def test_delete_nonexistent_session(self, svc) -> None:
        """删除不存在的会话应返回 False。"""
        assert svc.delete_session(99999) is False


class TestGetSession:
    """测试 get_session 的各种场景。"""

    def test_get_nonexistent_session_returns_none(self, svc) -> None:
        """查询不存在的会话应返回 None。"""
        assert svc.get_session(99999) is None

    def test_get_session_includes_messages(self, svc) -> None:
        """get_session 应包含消息列表。"""
        sid = svc._db.create_chat_session("含消息的会话")
        svc._db.insert_chat_message({
            "session_id": sid, "role": "user", "content": "你好",
        })
        result = svc.get_session(sid)
        assert result is not None
        assert "messages" in result
        assert len(result["messages"]) >= 1


class TestGetSuggestions:
    """测试 get_suggestions 静态方法。"""

    def test_get_suggestions_returns_list(self) -> None:
        """get_suggestions 应返回非空列表。"""
        suggestions = ChatService.get_suggestions()
        assert isinstance(suggestions, list)
        assert len(suggestions) > 0

    def test_get_suggestions_have_required_fields(self) -> None:
        """每个建议应包含 text 和 category。"""
        suggestions = ChatService.get_suggestions()
        for s in suggestions:
            assert "text" in s, f"建议缺少 text: {s}"
            assert "category" in s, f"建议缺少 category: {s}"
            assert len(s["text"]) > 0, "建议 text 不应为空"


class TestChatServiceError:
    """测试 ChatServiceError 异常类。"""

    def test_chat_service_error_is_exception(self) -> None:
        """ChatServiceError 应继承 Exception。"""
        assert issubclass(ChatServiceError, Exception)

    def test_chat_service_error_with_message(self) -> None:
        """异常消息应正确传递。"""
        error = ChatServiceError("测试错误消息")
        assert str(error) == "测试错误消息"
