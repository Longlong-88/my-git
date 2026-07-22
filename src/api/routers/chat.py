"""Chat With Data API 端点 — 自然语言查询接口。"""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from fastapi.responses import StreamingResponse

from src.api.dependencies import get_db
from src.core.rate_limiter import rate_limit
from src.core.structured_logging import get_structured_logger
from src.schemas.chat import (
    ChatAskRequest,
    ChatAskResponse,
    ChatSessionDetail,
    ChatSessionItem,
    ChatSuggestionList,
    DiagnosisReport,
)

router = APIRouter()
logger = get_structured_logger("chat")


def _get_service(db=Depends(get_db)):
    from src.services.chat_service import ChatService

    return ChatService(db)


@router.post("/chat/ask", response_model=ChatAskResponse)
def api_ask(body: ChatAskRequest, svc=Depends(_get_service), _rate: None = Depends(rate_limit("chat"))):
    try:
        result = svc.ask(body.question, body.session_id)
        logger.info("对话查询已应答（session_id=%s）", body.session_id or "new")
        return result
    except Exception as exc:
        logger.warning("对话查询失败：%s", exc)
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/chat/ask/stream", summary="流式智能问答 (SSE)")
async def api_ask_stream(
    body: ChatAskRequest,
    svc=Depends(_get_service),
    _rate: None = Depends(rate_limit("chat")),
):
    """以 Server-Sent Events 形式流式返回 NLQ 处理过程和回答文本。

    事件类型: status → token (逐段) → result → done
    前端使用 fetch + ReadableStream 消费该端点。
    """

    def generate():
        try:
            for event in svc.ask_stream(body.question, body.session_id):
                event_type = event.pop("type", "message")
                yield f"event: {event_type}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception as exc:
            logger.warning("对话流失败：%s", exc)
            yield f"event: error\ndata: {json.dumps({'message': str(exc)})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/chat/sessions", response_model=list[ChatSessionItem])
def api_list_sessions(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    svc=Depends(_get_service),
    _rate: None = Depends(rate_limit("chat")),
):
    return [dict(s) for s in svc.list_sessions(limit, offset)]


@router.get("/chat/sessions/{session_id}", response_model=ChatSessionDetail)
def api_get_session(session_id: Annotated[int, Path(ge=1, le=2_147_483_647)], svc=Depends(_get_service), _rate: None = Depends(rate_limit("chat"))):
    result = svc.get_session(session_id)
    if not result:
        raise HTTPException(status_code=404, detail="聊天会话未找到")
    return result


@router.delete("/chat/sessions/{session_id}")
def api_delete_session(session_id: Annotated[int, Path(ge=1, le=2_147_483_647)], svc=Depends(_get_service), _rate: None = Depends(rate_limit("chat"))):
    if not svc.delete_session(session_id):
        raise HTTPException(status_code=404, detail="聊天会话未找到")
    return {"detail": "Session deleted"}


@router.get("/chat/suggestions", response_model=ChatSuggestionList)
def api_suggestions(svc=Depends(_get_service), _rate: None = Depends(rate_limit("chat"))):
    return {"suggestions": svc.get_suggestions()}


@router.get("/chat/diagnosis", response_model=DiagnosisReport)
def api_diagnosis(db=Depends(get_db), _rate: None = Depends(rate_limit("chat"))):
    """主动诊断 — 在聊天页面加载时运行，返回异常检测 + 优化建议 + 预算预警 + 趋势分析。"""
    from src.services.diagnosis_service import DiagnosisService

    svc = DiagnosisService(db)
    return svc.run()
