# DeepSeek Flash 流式问答实测与前端对接

**5 次 HTTP 200，全部正常结束。** 实际发出的模型名和返回的模型名均为 `deepseek-flash`。开启思考时，SDK 在请求顶层发送 `reasoning_effort: "high"`，并将 `extra_body` 中的 `thinking` 合并到同一层。普通对话显式关闭思考。

[完整逐帧 JSON](reports/deepseek-flash-20261223-233846.json) · [真实请求脚本](probe_deepseek_flash.py) · [采集逻辑](probe_deepseek.py) · [离线回放](replay_deepseek.py)

## 实测范围

2026-12-23 23:38:46（本机 UTC+8）。Python 3.13.9、OpenAI SDK 3.22.1、httpx 0.28.1。调用 `POST https://api.deepseek.com/chat/completions`，不传工具。响应只给出模型名，具体版本 V4.1-Flash-1214 来自 [DeepSeek 官方说明](https://api-docs.deepseek.com/zh-cn/)。响应没有给出实际生效的推理强度字段。

| JSON 数组下标 | 场景 | 结果 | JSON 帧 | 思考 / 正文非空片段 | 首思考 / 首正文 / 结束（ms） | 输入 / 输出 / 合计 token |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 0 | high 第一轮 | 按小数比较，9.8 更大 | 142 | 70 / 70 | 1472 / 1834 / 1844 | 43 / 141 / 184 |
| 1 | high 第二轮，回传思考 | 3 个 R | 126 | 94 / 30 | 451 / 25751 / 55321 | 131 / 125 / 256 |
| 2 | high 第二轮，省略思考 | 3 个 R | 117 | 96 / 19 | 487 / 1001 / 1043 | 131 / 116 / 247 |
| 3 | 普通第一轮 | 按小数比较，9.8 更大 | 275 | 0 / 273 | — / 990 / 2641 | 17 / 273 / 290 |
| 4 | 普通第二轮 | 3 个 R | 137 | 0 / 135 | — / 1228 / 2005 | 308 / 135 / 443 |

合计 797 个 JSON 帧，输入 630、输出 790，共 1420 个 token。每轮另有一个 `[DONE]` 标记。片段数仅反映本次拆包情况，计量请用 `usage`。

**对照结果。** 下标 1 和 2 使用相同的第一轮问题、正文和第二轮问题。唯一的请求差异是下标 1 在 assistant 消息中回传了首轮 236 个字符的思考内容。两次输入计数都是 131。按 [官方思考模式说明](https://api-docs.deepseek.com/zh-cn/guides/thinking_mode/)，本次无工具问答可省略历史思考内容。将来若加工具调用，需要重新核对回传要求。两次时延差异不能归因于回传字段。

## 输入

```json
{
  "model": "deepseek-flash",
  "messages": [
    {"role": "user", "content": "9.11 and 9.8, which is greater?"}
  ],
  "stream": true,
  "reasoning_effort": "high",
  "thinking": {"type": "enabled"}
}
```

| 字段 | 类型 | 传法 |
| --- | --- | --- |
| `model` | string | 固定为 `deepseek-flash`。 |
| `stream` | boolean | `true`，按 SSE 读取。 |
| `messages[]` | object | 按时间排序。第一轮只有 user，第二轮为 user、assistant、user。 |
| `messages[].role` | string | 本次为 `user` 或 `assistant`。 |
| `messages[].content` | string | 问题或已拼接的最终正文。第二问原文为 `How many Rs are there in the word 'strawberry'?`。 |
| `messages[].reasoning_content` | string，选填 | 对照测试中仅下标 1 的 `messages[1]` 传此字段。 |
| `thinking.type` | string | SDK 写作 `extra_body={"thinking":{"type":"enabled"}}` 或 `disabled`，HTTP 请求里没有 `extra_body` 外壳。 |
| `reasoning_effort` | string | 本次推理用 `high`，普通模式省略。官方列出的其他强度和别名映射未逐个发起真实测试。 |

请求头由 SDK 生成，密钥只在后端使用。实发请求体见每个 `results[i].request`。

## 输出

HTTP 响应类型为 `text/event-stream; charset=utf-8`。每个 `data:` 事件包含 JSON 或结束标记。逐帧报告中的 `results[i].frames[j].data` 是上游 JSON，`ms` 是本地从调用起算的相对毫秒数。字段统计在 `fields` 中，未出现的字段不计数，显式 null 单独计数。

| 上游路径 | 类型 | 实际取值或用途 |
| --- | --- | --- |
| `id` | string | 每轮稳定的上游响应 ID，可用于日志关联。应用自身另用会话 ID 和请求 ID。 |
| `object` | string | `chat.completion.chunk`。 |
| `created` | integer | Unix 秒级时间戳，同一轮各帧一致。 |
| `model` | string | 全部为 `deepseek-flash`。 |
| `system_fingerprint` | string | 服务端指纹，供诊断。 |
| `choices` | array | 本次每帧一项，代码仍需兼容空数组。 |
| `choices[].index` | integer | 本次为 0。 |
| `choices[].delta` | object | 当前增量。仅拼接新增片段。 |
| `choices[].delta.role` | string 或缺失 | 首帧为 `assistant`，后续省略。 |
| `choices[].delta.reasoning_content` | string、null 或缺失 | 开启思考时先为空串，再为思考片段，正文阶段为 null。普通模式下整个字段缺失。 |
| `choices[].delta.content` | string 或 null | 思考阶段为 null，正文阶段为字符串，末帧为空串。普通模式首帧也是空串。 |
| `choices[].logprobs` | null | 本次所有帧均为 null。 |
| `choices[].finish_reason` | null 或 string | 中途为 null，末帧为 `stop`。 |
| `usage` | object 或缺失 | 本次仅最后一个 JSON 帧出现，与结束原因同帧。 |

### 增量样本

| 时点 | 思考开启 | 普通对话 |
| --- | --- | --- |
| 首帧 | `{"role":"assistant","content":null,"reasoning_content":""}` | `{"role":"assistant","content":""}` |
| 思考中 | `{"content":null,"reasoning_content":"<思考片段>"}` | 无 |
| 第一轮首个正文片段 | `{"content":"As","reasoning_content":null}` | `{"content":"Alright"}` |
| 末帧 | `{"content":"","reasoning_content":null}` | `{"content":""}` |

### usage 字段

以下值取自推理第一轮和普通第二轮。所有明细值均为整数。推理 token 已计入输出，缓存命中量已计入输入。

| 路径 | 推理 1 | 普通 2 | 含义 |
| --- | ---: | ---: | --- |
| `usage.prompt_tokens` | 43 | 308 | 输入 |
| `usage.completion_tokens` | 141 | 135 | 输出 |
| `usage.total_tokens` | 184 | 443 | 输入与输出合计 |
| `usage.prompt_tokens_details.cached_tokens` | 0 | 128 | 命中缓存的输入 |
| `usage.completion_tokens_details.reasoning_tokens` | 70 | 0 | 推理输出 |
| `usage.completion_tokens_details.safety_tokens` | 0 | 0 | 上游返回的安全相关计数 |
| `usage.prompt_cache_hit_tokens` | 0 | 128 | 缓存命中 |
| `usage.prompt_cache_miss_tokens` | 43 | 180 | 缓存未命中 |

## Vue 对接建议

保留当前 [模拟流](../../frontend/src/mocks/chat.js) 和 [页面](../../frontend/src/App.vue) 的事件名。未来 FastAPI 按请求 ID 隔离各轮，前端用当前请求的 ID 匹配增量。

| 条件 | 前端事件示意 | 行为 |
| --- | --- | --- |
| 首帧 | `{"type":"start"}` | 创建一条待生成回答。 |
| 非空思考片段 | `{"type":"reasoning","text":"…"}` | 追加到 `turn.thinking`，有内容才显示思考区。 |
| 非空正文 | `{"type":"delta","text":"As"}` | 追加到 `turn.answer`，保留空白、换行和 Markdown。 |
| 正文非空、结束原因为 stop 且正常结束 | `{"type":"done"}` | 结束生成。可附带实际模型名和 usage。 |
| 断流、报错、截断或仅有思考 | `{"type":"error"}` | 标记未完成并允许重试。这一行是异常处理建议，五次实测未触发。 |

**首帧处理。** 直接沿用互斥的 `if/else` 会在思考首帧尝试将 null 拼接进字符串。普通模式的 SDK 对象也可能没有思考属性。应独立判断两种增量，不能对片段调用 `strip()`。先读 usage，再跳过空 choices。

```python
if chunk.usage:
    usage = chunk.usage
if chunk.choices:
    delta = chunk.choices[0].delta
    thought = getattr(delta, "reasoning_content", None)
    if thought:
        reasoning_content += thought
    if delta.content:
        content += delta.content
```

**超时处理。** 下标 1 在 451 ms 收到第一段思考，25.751 秒才有正文，55.321 秒正常结束。相邻 JSON 帧最大间隔为 8.364 秒。建议依据最近收到数据的时间判定空闲超时，等待正文时保留停止按钮。底层 SSE 要识别 `data: [DONE]`，SDK 普通迭代器会消费这个标记。

## 复测方法

在项目根目录用已安装 OpenAI SDK 和 httpx 的系统 Python 执行。未修改 FastAPI 虚拟环境。

```powershell
# 离线校验本次五组请求体、消息顺序、首轮思考回传、响应拼接和用量，无需密钥
python -B backend/tests/replay_deepseek.py backend/tests/reports/deepseek-flash-20261223-233846.json

# 重新执行五次真实请求，会产生 API 用量
python -B backend/tests/probe_deepseek_flash.py
```

真实测试从 `DEEPSEEK_API_KEY` 或隐藏输入读取密钥，默认关闭 SDK 自动重试。报告保存到 `backend/tests/reports/`，含完整问答及模型返回的思考片段，已通过 `.gitignore` 排除。当前只测试接口，没有替换前端模拟数据。
