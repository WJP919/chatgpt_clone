from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import chat, conversations, db


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.initialize()
    async with httpx.AsyncClient(timeout=httpx.Timeout(90, connect=15)) as client:
        app.state.client = client
        yield


app = FastAPI(title="AI 对话系统", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
app.include_router(conversations.router)
app.include_router(chat.router)


@app.get("/api/health")
def health(response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    return {"status": "ok"}
