"""Run explicitly with system Python. Makes real requests to DeepSeek, never on import."""
import json
import os
import re
from collections import Counter
from datetime import datetime
from getpass import getpass
from pathlib import Path
from time import monotonic

import httpx
import openai

BASE = "https://api.deepseek.com"
MODEL = "deepseek-flash"
QUESTIONS = (
    "9.11 and 9.8, which is greater?",
    "How many Rs are there in the word 'strawberry'?",
)


def inspect_fields(obj, counts, path=""):
    """Count JSON types on the wire, including nulls; absent fields are not counted."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            inspect_fields(value, counts, f"{path}.{key}" if path else key)
    elif isinstance(obj, list):
        for item in obj:
            inspect_fields(item, counts, path + "[]")
    if path:
        kind = "null" if obj is None else type(obj).__name__
        counts.setdefault(path, Counter())[kind] += 1


def read_stream(lines, result, start):
    parts = {"reasoning_content": [], "content": []}
    frames = result["frames"] = []
    fields = result["fields"] = {}
    result.update(done=False, finish_reason=None, usage=None, comments=0)
    for line in lines:
        if line.startswith(":"):
            result["comments"] += 1
            continue
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            result["done"] = True
            break
        chunk = json.loads(payload)
        ms = round((monotonic() - start) * 1000)
        frames.append({"ms": ms, "data": chunk})
        inspect_fields(chunk, fields)
        if chunk.get("error"):
            result["error"] = chunk["error"]
            break
        if chunk.get("model"):
            result["returned_model"] = chunk["model"]
        if chunk.get("usage") is not None:
            result["usage"] = chunk["usage"]
        for choice in chunk.get("choices") or []:
            if choice.get("index", 0) != 0:
                continue
            delta = choice.get("delta") or {}
            # Independent checks: a frame can contain both, neither, or null.
            for field in parts:
                text = delta.get(field)
                if text:
                    result.setdefault("first_" + field + "_ms", ms)
                    parts[field].append(text)
            if choice.get("finish_reason") is not None:
                result["finish_reason"] = choice["finish_reason"]

    result["content"] = "".join(parts["content"])
    result["reasoning_chars"] = sum(map(len, parts["reasoning_content"]))
    result["chunks"] = {key: len(value) for key, value in parts.items()}
    if not result["done"] or result["finish_reason"] != "stop" or not result["content"].strip():
        result.setdefault("error", "Incomplete response: check finish_reason, content and [DONE].")


def probe(client, messages, mode, turn, effort=None):
    start = monotonic()
    options = {"reasoning_effort": effort} if effort else {}
    result = {"turn": turn, "mode": mode, "request": {
        "model": MODEL, "messages": list(messages), "stream": True,
        "thinking": {"type": mode}, **options,
    }}
    try:
        # Parse raw SSE so SDK defaults do not hide the difference between null and absent.
        with client.chat.completions.with_streaming_response.create(
            model=MODEL, messages=messages, stream=True,
            extra_body={"thinking": {"type": mode}},
            **options,
        ) as response:
            result["status"] = response.status_code
            result["content_type"] = response.headers.get("content-type")
            result["request"] = json.loads(response.http_response.request.content)
            read_stream(response.iter_lines(), result, start)
    except openai.APIStatusError as exc:
        result["status"] = exc.status_code
        result["request"] = json.loads(exc.response.request.content)
        try:
            result["error"] = exc.response.json()
        except ValueError:
            result["error"] = str(exc)[:350]
    except (openai.APIError, httpx.HTTPError, ValueError) as exc:
        result["error"] = f"{type(exc).__name__}: {exc.__cause__ or exc}"
    result["elapsed_ms"] = round((monotonic() - start) * 1000)
    return result


def run_suite(suite):
    key = (os.getenv("DEEPSEEK_API_KEY") or getpass("DeepSeek API key: ")).strip()
    if not key:
        raise SystemExit("Missing API key.")
    now = datetime.now().astimezone()
    path = Path(__file__).parent / "reports" / f"{MODEL}-{now:%Y%m%d-%H%M%S}.json"
    path.parent.mkdir(exist_ok=True)
    report = {"at": now.isoformat(), "sdk": openai.__version__,
              "endpoint": BASE + "/chat/completions", "results": []}

    def save():
        text = json.dumps(report, ensure_ascii=False, indent=2).replace(key, "[REDACTED]")
        path.write_text(re.sub(r"sk-[A-Za-z0-9_*.-]{6,}", "[REDACTED]", text), encoding="utf-8")

    print("Report:", path.name, flush=True)
    with httpx.Client(follow_redirects=False, timeout=90) as transport, openai.OpenAI(
        api_key=key, base_url=BASE, max_retries=0, http_client=transport, timeout=90,
    ) as client:
        for row in suite(client):
            report["results"].append(row)
            save()
            print(row["mode"], row["turn"], "HTTP", row.get("status"),
                  "model", row.get("returned_model"), "frames", len(row.get("frames", [])),
                  "finish", row.get("finish_reason"), "done", row.get("done"),
                  "error", bool(row.get("error")), flush=True)
            if row.get("error") and row.get("status") not in (200, 400, 404, 422):
                return 1
    return int(any(row.get("error") for row in report["results"]))


def basic_suite(client):
    for mode in ("enabled", "disabled"):
        messages = []
        for turn, question in enumerate(QUESTIONS, 1):
            messages.append({"role": "user", "content": question})
            row = probe(client, messages, mode, turn)
            yield row
            if row.get("error"):
                break
            messages.append({"role": "assistant", "content": row["content"]})


if __name__ == "__main__":
    raise SystemExit(run_suite(basic_suite))
