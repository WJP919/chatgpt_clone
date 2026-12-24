import json
import sqlite3
from contextlib import aclosing
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from . import db, deepseek
from .conversations import Profile

router = APIRouter()


class ChatStream(StreamingResponse):
    media_type = "text/event-stream"

    async def __call__(self, scope, receive, send):
        # A disconnect can cancel ASGI send() while the generator is paused at yield.
        # Close it before returning so its transaction finishes before a retry arrives.
        async with aclosing(self.body_iterator):
            await super().__call__(scope, receive, send)


class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    conversation_id: UUID
    question_id: UUID
    request_id: UUID
    content: str = Field(min_length=1, max_length=16000)


class ChatQuestion(Question):
    mode: Literal["chat"] = "chat"


class ReasonQuestion(Question):
    mode: Literal["reasoning"] = "reasoning"


@router.post("/api/chat", response_class=ChatStream, summary="普通对话")
async def chat(body: ChatQuestion, profile: Profile, request: Request):
    return stream_answer(body, profile, request)


@router.post("/api/reason", response_class=ChatStream, summary="深度思考")
async def reason(body: ReasonQuestion, profile: Profile, request: Request):
    return stream_answer(body, profile, request)


def stream_answer(body: ChatQuestion | ReasonQuestion, profile: Profile, request: Request):
    key = deepseek.api_key()
    if not key:
        raise HTTPException(503, "请在后端 .env 中配置 DeepSeek 密钥。")
    try:
        aid, messages, saved = db.begin_turn(str(profile), body)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "消息或请求 ID 冲突，请刷新会话。") from None
    rid = str(body.request_id)

    def event(kind, **data):
        payload = json.dumps({"type": kind, "request_id": rid, **data}, ensure_ascii=False)
        return f"event: {kind}\ndata: {payload}\n\n"

    async def generate():
        answer, thoughts = [], []
        status = "interrupted"
        message = None
        try:
            yield event("start", answer_id=aid, mode=body.mode, model=deepseek.MODEL)
            if saved:
                if saved["reasoning_content"]:
                    yield event("reasoning", text=saved["reasoning_content"])
                yield event("delta", text=saved["content"])
                yield event("done", answer_id=aid, cached=True)
                return

            upstream = deepseek.stream(request.app.state.client, key, messages, body.mode)
            async with aclosing(upstream):
                async for part in upstream:
                    kind = part["type"]
                    if kind == "done":
                        if not "".join(answer).strip():
                            raise deepseek.ModelError("模型没有返回正文，请重试。")
                        db.finish_turn(aid, rid, "completed", "".join(answer), "".join(thoughts))
                        status = "completed"
                        yield event("done", answer_id=aid, usage=part["usage"])
                        return
                    (thoughts if kind == "reasoning" else answer).append(part["text"])
                    yield event(kind, text=part["text"])
            raise deepseek.ModelError("模型连接提前断开，请重试。")
        except deepseek.ModelError as exc:
            message = str(exc)
        except httpx.TimeoutException:
            message = "等待 DeepSeek 响应超时，请重试。"
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            message = "模型连接或响应异常，请重试。"
        finally:
            if not saved and status != "completed":
                db.finish_turn(aid, rid, "failed" if message else "interrupted",
                               "".join(answer), "".join(thoughts))
        yield event("error", message=message)

    return ChatStream(generate(), headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
