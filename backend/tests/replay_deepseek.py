"""Replay a captured DeepSeek report through the OpenAI SDK without network access."""
import json
import sys
from pathlib import Path

import httpx
import openai

from probe_deepseek import MODEL, QUESTIONS


def verify(row, history, model, effort=None):
    assert row["status"] == 200 and row["done"] and row["finish_reason"] == "stop"
    expected = {
        "model": model, "stream": True, "messages": history,
        "thinking": {"type": row["mode"]},
    }
    options = {"reasoning_effort": effort} if effort else {}
    expected.update(options)
    assert row["request"] == expected
    frames = row["frames"]

    def mock_response(request):
        assert json.loads(request.content) == expected
        lines = ["data: " + json.dumps(frame["data"]) for frame in frames]
        body = "\n\n".join([*lines, "data: [DONE]", ""])
        return httpx.Response(200, text=body, headers={"Content-Type": row["content_type"]})

    events = ["start"]
    answer, reasoning = [], []
    usage = None
    with httpx.Client(transport=httpx.MockTransport(mock_response)) as http, openai.OpenAI(
        base_url="https://replay.invalid", api_key="offline", http_client=http, max_retries=0,
    ) as client:
        stream = client.chat.completions.create(
            model=model, messages=history, stream=True, extra_body={"thinking": expected["thinking"]},
            **options,
        )
        for chunk in stream:
            if chunk.usage:
                usage = chunk.usage
            if not chunk.choices:
                continue
            choice = chunk.choices[0]
            delta = choice.delta
            thought = getattr(delta, "reasoning_content", None)
            if thought:
                reasoning.append(thought)
                events.append("reasoning")
            if delta.content:
                answer.append(delta.content)
                events.append("delta")
            if choice.finish_reason:
                assert choice.finish_reason == "stop"
                events.append("done")

    assert answer and "".join(answer) == row["content"]
    assert len("".join(reasoning)) == row["reasoning_chars"]
    assert bool(reasoning) == (row["mode"] == "enabled")
    assert events == ["start"] + ["reasoning"] * len(reasoning) + ["delta"] * len(answer) + ["done"]
    assert usage and usage.total_tokens == row["usage"]["total_tokens"]
    print(row["mode"], row["turn"], row.get("control", ""), "PASS", len(frames), "frames",
          len(reasoning), "reasoning", len(answer), "delta")
    return "".join(reasoning)


if __name__ == "__main__":
    report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    model = report["results"][0]["request"]["model"]
    assert model in (MODEL, "deepseek-chat")  # Historical report, offline only.
    control = [row for row in report["results"] if row.get("control")]
    high = report["results"][0]["request"].get("reasoning_effort") == "high"
    assert len(control) == int(high)
    for mode in ("enabled", "disabled"):
        rows = [row for row in report["results"] if row["mode"] == mode and not row.get("control")]
        assert [row["turn"] for row in rows] == [1, 2], "Expected two turns per mode"
        effort = "high" if high and mode == "enabled" else None
        messages = []
        for question, row in zip(QUESTIONS, rows):
            messages.append({"role": "user", "content": question})
            reasoning = verify(row, messages, model, effort)
            if row["turn"] == 1:
                assistant = {"role": "assistant", "content": row["content"]}
                if effort:
                    assistant["reasoning_content"] = reasoning
                messages.append(assistant)
        if effort:
            del messages[1]["reasoning_content"]
            verify(control[0], messages, model, effort)
