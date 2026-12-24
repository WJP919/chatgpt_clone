"""Live DeepSeek Flash test: two high-effort turns, one control and two plain turns."""
from probe_deepseek import QUESTIONS, probe, run_suite


def flash_suite(client):
    first, second = ({"role": "user", "content": q} for q in QUESTIONS)
    for mode in ("enabled", "disabled"):
        effort = "high" if mode == "enabled" else None
        row = probe(client, [first], mode, 1, effort)
        yield row
        if row.get("error"):
            continue

        assistant = {"role": "assistant", "content": row["content"]}
        if mode == "enabled":
            # Only replay the upstream model's first-turn field, never a UI placeholder.
            reasoning = "".join(
                choice["delta"].get("reasoning_content") or ""
                for frame in row["frames"]
                for choice in frame["data"].get("choices", [])
                if choice["index"] == 0
            )
            assert len(reasoning) == row["reasoning_chars"]
            with_reasoning = {**assistant, "reasoning_content": reasoning}
            yield probe(client, [first, with_reasoning, second], mode, 2, effort)

        # Same follow-up, same answer, but omit the reasoning field.
        follow_up = probe(client, [first, assistant, second], mode, 2, effort)
        if mode == "enabled":
            follow_up["control"] = "omit_reasoning_content"
        yield follow_up


if __name__ == "__main__":
    raise SystemExit(run_suite(flash_suite))
