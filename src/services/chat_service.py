"""Chat With Data 服务 — 会话管理和 NLQ 集成。"""

from __future__ import annotations

import json
from collections.abc import Generator
from typing import Any

from src.analysis.nlq_engine import NLQEngine
from src.core.database import Database


class ChatServiceError(Exception):
    """Raised when a chat operation fails."""


class ChatService:
    """Manages chat sessions and integrates the NLQ engine."""

    def __init__(self, db: Database) -> None:
        self._db = db
        self._nlq = NLQEngine(db)

    def ask(self, question: str, session_id: int | None = None) -> dict:
        """Process a question: create session if needed, run NLQ, store messages."""
        # 1. Create or get session
        if session_id is None:
            session_id = self._db.create_chat_session(title=question[:50])
        elif not self._db.get_chat_session(session_id):
            raise ChatServiceError(f"聊天会话 {session_id} 未找到")

        # 2. Store user message
        self._db.insert_chat_message({
            "session_id": session_id,
            "role": "user",
            "content": question,
        })

        # 3. Run NLQ engine
        result = self._nlq.ask(question)

        # 4. Store assistant message
        import json
        chart_json = (
            json.dumps(result["chart_config"], ensure_ascii=False)
            if result.get("chart_config")
            else None
        )
        msg_id = self._db.insert_chat_message({
            "session_id": session_id,
            "role": "assistant",
            "content": result["answer"],
            "sql_query": result.get("sql_query"),
            "chart_config": chart_json,
        })

        # 5. Update session title from first question + increment count
        self._db.update_chat_session(session_id, increment_messages=True)
        # Set title from first question if it's a new session (message_count was 0)
        session = self._db.get_chat_session(session_id)
        if session and (dict(session).get("message_count", 0) or 0) <= 2:
            self._db.update_chat_session(session_id, title=question[:50])

        return {
            "session_id": session_id,
            "message_id": msg_id,
            "answer": result["answer"],
            "sql_query": result.get("sql_query"),
            "data": result.get("data", []),
            "chart_config": result.get("chart_config"),
        }

    def list_sessions(self, limit: int = 50, offset: int = 0) -> list[dict]:
        return self._db.list_chat_sessions(limit, offset)

    def ask_stream(self, question: str, session_id: int | None = None) -> Generator[dict[str, Any], None, None]:
        """流式处理问题：创建 session、存储消息、转发 NLQ 事件、存储最终结果。

        产出的事件类型：status / token / result / done / error
        """
        # 1. 创建或获取 session
        try:
            if session_id is None:
                session_id = self._db.create_chat_session(title=question[:50])
            elif not self._db.get_chat_session(session_id):
                yield {"type": "error", "message": f"聊天会话 {session_id} 未找到"}
                return

            # 2. 存储用户消息
            self._db.insert_chat_message({
                "session_id": session_id,
                "role": "user",
                "content": question,
            })

            # 3. 流式转发 NLQ 事件，累积回答文本
            accumulated_text = ""
            for event in self._nlq.ask_stream(question):
                if event["type"] == "token":
                    accumulated_text += event["text"]
                    yield event
                elif event["type"] == "result":
                    # 存储 assistant 消息
                    chart_config = event.get("chart_config")
                    chart_json = (
                        json.dumps(chart_config, ensure_ascii=False)
                        if chart_config
                        else None
                    )
                    msg_id = self._db.insert_chat_message({
                        "session_id": session_id,
                        "role": "assistant",
                        "content": accumulated_text,
                        "sql_query": event.get("sql_query"),
                        "chart_config": chart_json,
                    })

                    # 更新 session
                    self._db.update_chat_session(session_id, increment_messages=True)
                    s = self._db.get_chat_session(session_id)
                    if s and (dict(s).get("message_count", 0) or 0) <= 2:
                        self._db.update_chat_session(session_id, title=question[:50])

                    # 附加 session/message 元信息后透传
                    event["session_id"] = session_id
                    event["message_id"] = msg_id
                    yield event
                else:
                    yield event  # status 等事件直接透传

            yield {"type": "done"}

        except Exception as exc:
            yield {"type": "error", "message": str(exc)}

    def get_session(self, session_id: int) -> dict | None:
        session = self._db.get_chat_session(session_id)
        if not session:
            return None
        messages = self._db.get_chat_messages(session_id)
        return {**dict(session), "messages": [dict(m) for m in messages]}

    def delete_session(self, session_id: int) -> bool:
        return self._db.delete_chat_session(session_id)

    @staticmethod
    def get_suggestions() -> list[dict]:
        return [
            {"text": "哪些项目花费最多？", "category": "cost"},
            {"text": "最近7天成本趋势怎么样？", "category": "trend"},
            {"text": "显示最近异常高成本的会话", "category": "anomaly"},
            {"text": "各模型成本分布如何？", "category": "cost"},
            {"text": "当前预算使用情况？", "category": "budget"},
            {"text": "总共花了多少钱？", "category": "cost"},
        ]
