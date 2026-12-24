"""Local integration tests. No network, real API key or persistent database required."""
import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx

from app import db, deepseek
from app.chat import ReasonQuestion
from app.main import app


def events(response):
    return [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")]


def sse(delta, finish=None):
    choice = {"index": 0, "delta": delta, "finish_reason": finish}
    return "data: " + json.dumps({"choices": [choice]}) + "\n\n"


class IntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(db, "DB_PATH", Path(temp.name) / "test.db"))
        self.enterContext(patch.object(deepseek, "api_key", return_value="local-test-key"))
        db.initialize()
        self.calls = []
        self.reply = (
            ": keep-alive\n\n" + sse({"role": "assistant", "reasoning_content": "", "content": None})
            + sse({"reasoning_content": "思考", "content": "你"})
            + sse({"content": "好\n", "reasoning_content": None})
            + sse({"content": ""}, "stop")
            + 'data: {"choices":[],"usage":{"total_tokens":12}}\n\ndata: [DONE]\n\n'
        )

        async def upstream(request):
            self.assertEqual(str(request.url), "https://api.deepseek.com/chat/completions")
            self.calls.append(json.loads(request.content))
            if isinstance(self.reply, int):
                return httpx.Response(self.reply, text="sensitive upstream error")
            return httpx.Response(200, text=self.reply, headers={"content-type": "text/event-stream"})

        app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(upstream))
        self.addAsyncCleanup(app.state.client.aclose)
        self.profile = str(uuid4())
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                        base_url="http://testserver", headers={"X-Profile-Id": self.profile})
        self.addAsyncCleanup(self.client.aclose)
        self.cid = (await self.client.post("/api/conversations")).json()["id"]
        self.path = f"/api/conversations/{self.cid}"

    def body(self, text="你好"):
        return {"conversation_id": self.cid, "question_id": str(uuid4()),
                "request_id": str(uuid4()), "content": text}

    async def ask(self, body, path="/api/reason"):
        return await self.client.post(path, json=body)

    async def history(self):
        return (await self.client.get(self.path + "/messages")).json()

    async def test_stream_context_and_duplicate(self):
        body = self.body()
        reply = events(await self.ask(body))
        self.assertEqual([x["type"] for x in reply], ["start", "reasoning", "delta", "delta", "done"])
        self.assertEqual(reply[-1]["usage"]["total_tokens"], 12)
        self.assertTrue(all(x["request_id"] == body["request_id"] for x in reply))
        self.assertEqual(self.calls[0]["model"], "deepseek-flash")
        self.assertEqual(self.calls[0]["thinking"]["type"], "enabled")
        self.assertEqual(self.calls[0]["reasoning_effort"], "high")
        self.assertEqual((await self.history())[1]["reasoning_content"], "思考")
        self.assertTrue(events(await self.ask(body))[-1]["cached"])
        self.assertEqual(len(self.calls), 1)
        other = (await self.client.post("/api/conversations")).json()["id"]
        await self.ask({**self.body("别的会话"), "conversation_id": other})
        self.assertEqual(len(self.calls[-1]["messages"]), 1)
        plain = events(await self.ask({**self.body("追问"), "mode": "chat"}, "/api/chat"))
        self.assertNotIn("reasoning", [x["type"] for x in plain])
        self.assertEqual(self.calls[-1]["thinking"]["type"], "disabled")
        self.assertNotIn("reasoning_effort", self.calls[-1])
        self.assertEqual(self.calls[-1]["messages"], [
            {"role": "user", "content": "你好"}, {"role": "assistant", "content": "你好\n"},
            {"role": "user", "content": "追问"},
        ])

    async def test_switch_modes_in_one_conversation(self):
        history = []
        for path, mode in [("/api/chat", "chat"), ("/api/reason", "reasoning"), ("/api/chat", "chat")]:
            thinking = mode == "reasoning"
            body = self.body(f"问题 {len(history)}")
            response = await self.ask(body, path)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.headers["content-type"].startswith("text/event-stream"))
            stream = events(response)
            self.assertEqual(stream[0]["mode"], mode)
            self.assertEqual([e["type"] for e in stream],
                             ["start"] + (["reasoning"] if thinking else []) + ["delta", "delta", "done"])
            history.append({"role": "user", "content": body["content"]})
            self.assertEqual(self.calls[-1], {
                "model": "deepseek-flash", "stream": True, "messages": history,
                "thinking": {"type": "enabled" if thinking else "disabled"},
                **({"reasoning_effort": "high"} if thinking else {}),
            })
            history.append({"role": "assistant", "content": "你好\n"})
        answers = (await self.history())[1::2]
        self.assertEqual([a["mode"] for a in answers], ["chat", "reasoning", "chat"])
        self.assertEqual([a["reasoning_content"] for a in answers], ["", "思考", ""])

    async def test_mode_conflicts_and_failure_isolation(self):
        for path, wrong in [("/api/chat", "reasoning"), ("/api/reason", "chat")]:
            self.assertEqual((await self.ask({**self.body(), "mode": wrong}, path)).status_code, 422)
        self.assertEqual(await self.history(), [])
        self.assertEqual(self.calls, [])
        good, self.reply = self.reply, 429
        self.assertEqual(events(await self.ask(self.body(), "/api/chat"))[-1]["type"], "error")
        self.reply = good
        self.assertEqual(events(await self.ask(self.body("新问题")))[-1]["type"], "done")
        self.assertEqual(self.calls[-1]["messages"], [{"role": "user", "content": "新问题"}])

    async def test_concurrent_routes(self):
        started, release = asyncio.Event(), asyncio.Event()

        async def paused_stream(*args):
            started.set()
            await release.wait()
            yield {"type": "delta", "text": "普通回答"}
            yield {"type": "done", "usage": None}

        with patch.object(deepseek, "stream", paused_stream):
            body = self.body()
            first = asyncio.create_task(self.ask(body, "/api/chat"))
            try:
                await asyncio.wait_for(started.wait(), 3)
                self.assertEqual((await self.ask(body, "/api/chat")).status_code, 409)
                self.assertEqual((await self.ask(self.body())).status_code, 409)
            finally:
                release.set()
                response = await first
        self.assertEqual(events(response)[-1]["type"], "done")
        self.assertEqual(len(await self.history()), 2)

    async def test_retry_and_late_write(self):
        body = self.body()
        good = self.reply
        self.reply = sse({"reasoning_content": "片段"})
        self.assertEqual(events(await self.ask(body))[-1]["type"], "error")
        answer = (await self.history())[1]
        self.assertEqual(answer["status"], "failed")
        self.reply = good
        self.assertEqual((await self.ask(body)).status_code, 409)
        retry = {**body, "request_id": str(uuid4())}
        self.assertEqual((await self.ask(retry, "/api/chat")).status_code, 409)
        self.assertEqual(events(await self.ask(retry))[-1]["type"], "done")
        db.finish_turn(answer["id"], body["request_id"], "interrupted", "旧回答", "")
        rows = await self.history()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["content"], "你好\n")
        self.assertEqual(rows[1]["id"], answer["id"])

    async def test_busy_restart_and_delete(self):
        body = self.body()
        db.begin_turn(self.profile, ReasonQuestion(**body))
        self.assertEqual((await self.ask(self.body())).status_code, 409)
        self.assertEqual((await self.client.delete(self.path)).status_code, 409)
        db.initialize()
        self.assertEqual((await self.history())[1]["status"], "interrupted")
        await self.ask(self.body("新问题"))
        self.assertEqual(self.calls[-1]["messages"], [{"role": "user", "content": "新问题"}])
        self.assertEqual((await self.client.delete(self.path)).status_code, 204)
        self.assertEqual((await self.client.get(self.path + "/messages")).status_code, 404)
        self.assertEqual((await self.ask(body)).status_code, 404)
        self.assertEqual((await self.ask(body, "/api/chat")).status_code, 404)
        with db.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 0)

    async def test_disconnect_while_thinking_or_answering(self):
        async def slow_stream(*args):
            yield {"type": "reasoning", "text": "思考片段"}
            yield {"type": "delta", "text": "部分正文"}
            await asyncio.Event().wait()

        for target in ("reasoning", "delta"):
            body = self.body()
            incoming = asyncio.Queue()
            incoming.put_nowait({"type": "http.request", "body": json.dumps(body).encode()})
            scope = {
                "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
                "method": "POST", "path": "/api/reason", "scheme": "http", "query_string": b"",
                "headers": [(b"host", b"testserver"), (b"content-type", b"application/json"),
                            (b"x-profile-id", self.profile.encode())],
            }

            async def send(event):
                if event.get("body", b"").startswith(f"event: {target}\n".encode()):
                    incoming.put_nowait({"type": "http.disconnect"})
                    await asyncio.Event().wait()

            with patch.object(deepseek, "stream", slow_stream):
                await asyncio.wait_for(app(scope, incoming.get, send), timeout=3)
            await asyncio.sleep(0)
            last = (await self.history())[-1]
            self.assertEqual(last["status"], "interrupted")
            self.assertEqual(last["reasoning_content"], "思考片段")
            self.assertEqual(last["content"], "部分正文" if target == "delta" else "")
            retry = await self.ask({**body, "request_id": str(uuid4())})
            self.assertEqual(events(retry)[-1]["type"], "done")
            self.assertEqual((await self.history())[-1]["id"], last["id"])

    async def test_validation_and_profile(self):
        headers = {"X-Profile-Id": str(uuid4())}
        self.assertEqual((await self.client.get("/api/conversations", headers=headers)).json(), [])
        self.assertEqual((await self.client.get(self.path + "/messages", headers=headers)).status_code, 404)
        self.assertEqual((await self.client.delete(self.path, headers=headers)).status_code, 404)
        self.assertEqual((await self.client.post("/api/reason", headers=headers, json=self.body())).status_code, 404)
        self.assertEqual((await self.ask(self.body("  "))).status_code, 422)
        self.assertEqual((await self.ask({**self.body(), "model": "override"})).status_code, 422)
        with patch.object(deepseek, "api_key", return_value=""):
            self.assertEqual((await self.ask(self.body())).status_code, 503)
        self.assertEqual(await self.history(), [])
        self.assertEqual(self.calls, [])

    async def test_incomplete_and_provider_errors(self):
        for self.reply in (401, 402, 429, 500, "data: invalid\n\n",
                           sse({"content": "partial"}, "length") + "data: [DONE]\n\n",
                           sse({"content": "partial"}, "stop"),
                           sse({"reasoning_content": "only"}, "stop") + "data: [DONE]\n\n"):
            response = await self.ask(self.body())
            self.assertEqual(events(response)[-1]["type"], "error")
            self.assertNotIn("sensitive upstream error", response.text)
            self.assertNotIn("local-test-key", response.text)
            self.assertEqual((await self.history())[-1]["status"], "failed")
