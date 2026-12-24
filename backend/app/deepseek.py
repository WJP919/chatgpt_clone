"""Translate the tested DeepSeek SSE fields into browser events."""
import json
from pathlib import Path

from dotenv import dotenv_values

MODEL = "deepseek-flash"
ENDPOINT = "https://api.deepseek.com/chat/completions"
ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


def api_key():
    return (dotenv_values(ENV_PATH, interpolate=False).get("DEEPSEEK_API_KEY") or "").strip()


class ModelError(Exception):
    pass


async def stream(client, key, messages, mode):
    thinking = mode == "reasoning"
    payload = {
        "model": MODEL, "messages": messages, "stream": True,
        "thinking": {"type": "enabled" if thinking else "disabled"},
    }
    if thinking:
        payload["reasoning_effort"] = "high"
    headers = {"Authorization": f"Bearer {key}", "Accept": "text/event-stream"}
    async with client.stream("POST", ENDPOINT, headers=headers, json=payload) as response:
        if response.status_code != 200:
            errors = {
                401: "DeepSeek 密钥无效，请检查后端配置。",
                402: "DeepSeek 账户余额不足。",
                429: "DeepSeek 请求过于频繁，请稍后重试。",
            }
            raise ModelError(errors.get(response.status_code, "DeepSeek 服务暂时不可用，请稍后重试。"))
        finish = None
        usage = None
        async for line in response.aiter_lines():
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                if finish != "stop":
                    raise ModelError("模型输出未完整结束，请重试。")
                yield {"type": "done", "usage": usage}
                return
            chunk = json.loads(data)
            if chunk.get("error"):
                raise ModelError("模型返回错误，请稍后重试。")
            if chunk.get("usage") is not None:
                usage = chunk["usage"]
            for choice in chunk.get("choices") or []:
                if choice.get("index", 0) != 0:
                    continue
                delta = choice.get("delta") or {}
                if thinking and delta.get("reasoning_content"):
                    yield {"type": "reasoning", "text": delta["reasoning_content"]}
                if delta.get("content"):
                    yield {"type": "delta", "text": delta["content"]}
                if choice.get("finish_reason"):
                    finish = choice["finish_reason"]
        raise ModelError("模型连接提前断开，请重试。")
