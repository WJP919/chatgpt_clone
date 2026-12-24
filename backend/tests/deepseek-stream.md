# DeepSeek 流式接口实测与前端对接

> 这是早期 `deepseek-chat` 的历史记录。当前接入使用 [DeepSeek Flash 实测与对接规范](deepseek-flash.md)。下方离线回放仍可用，重新运行真实测试会使用 `deepseek-flash`。

四次真实请求全部成功。请求模型统一为 `deepseek-chat`，四次响应的 `model` 均为 `deepseek-flash`。思考开关生效。仅凭请求名无法确认服务使用 V3.2，界面应根据本轮选择和实际收到的事件决定是否展示思考区。

本次采集时间为 2026-12-23 23:23:58（本机 UTC+8），使用 Python 3.13.9、OpenAI Python SDK 3.22.1 和 httpx 0.28.1。[逐帧报告](reports/deepseek-20261223-232358.json) 包含实发请求体、完整响应 JSON 帧和耗时，不含请求头或密钥。该文件仅供本地查看。

## 实测结果

两种模式分别以独立历史运行两轮。第一问比较 9.11 与 9.8，第二问统计 strawberry 中的 R。两种模式均答对了这两道题。

| 模式与轮次 | 最终回答摘要 | JSON 帧 | 非空思考片段 | 非空正文片段 | 首个思考 / 正文（ms） | 总耗时（ms） | 输入 / 输出 / 总 token |
| --- | --- | ---: | ---: | ---: | --- | ---: | --- |
| 开启 1 | 按小数比较，9.8 更大 | 309 | 231 | 76 | 605 / 1421 | 1589 | 43 / 308 / 351 |
| 开启 2 | 3 个 R | 132 | 115 | 15 | 272 / 710 | 759 | 137 / 131 / 268 |
| 关闭 1 | 9.8 更大 | 93 | 0 | 91 | — / 296 | 639 | 17 / 91 / 108 |
| 关闭 2 | 3 个 R | 72 | 0 | 70 | — / 309 | 654 | 126 / 70 / 196 |

合计 606 个 JSON 帧，923 个 token。每轮另有一个 `data: [DONE]` 结束标记，不计入 JSON 帧。表中的耗时从发送请求前开始计算，仅代表这次测试。片段数和 token 数含义不同，计量以 `usage` 为准。

## 请求格式

发送到 `POST https://api.deepseek.com/chat/completions`。后端通过 Bearer 方式提供 API 密钥，浏览器无需持有。首轮开启思考时实际发出的 JSON 如下。

```json
{
  "messages": [{"role": "user", "content": "9.11 and 9.8, which is greater?"}],
  "model": "deepseek-chat",
  "stream": true,
  "thinking": {"type": "enabled"}
}
```

- `model` 为字符串，四次固定使用 `deepseek-chat`。`stream` 为布尔值 `true`。
- 在 OpenAI SDK 中使用 `extra_body={"thinking":{"type":"enabled"}}`，普通对话改为 `disabled`。实际 HTTP 请求体包含顶层 `thinking`，没有 `extra_body` 字段。
- `messages` 是按时序排列的对象数组。第二轮实发角色顺序为 `user → assistant → user`。中间一项仅包含首轮最终正文和角色，未传入思考文本。第二问原文为 `How many Rs are there in the word 'strawberry'?`。这是无工具的纯文本场景。
- 对照 [DeepSeek 思考模式](https://api-docs.deepseek.com/zh-cn/guides/thinking_mode/) 和 [Chat Completions 参数说明](https://api-docs.deepseek.com/zh-cn/api/create-chat-completion/)。本次兼容名称能否长期使用还需以后续服务响应为准。

## 响应字段

四次均为 HTTP 200，`Content-Type` 为 `text/event-stream; charset=utf-8`。SSE 的每条 `data:` 中是一个 JSON 对象或结束标记。网络接收的一批字节与完整事件没有一一对应关系。

| JSON 路径 | 实测类型 | 出现位置与用途 |
| --- | --- | --- |
| `id` | string | 每帧都有。同一轮的上游响应标识，供排查问题。应用自己的会话 ID 和请求 ID 单独管理。 |
| `object` | string | 每帧为 `chat.completion.chunk`。 |
| `created` | integer | 上游给出的 Unix 秒级时间戳。 |
| `model` | string | 每帧为 `deepseek-flash`。与请求名分开记录。 |
| `system_fingerprint` | string | 上游指纹，仅用于诊断。 |
| `choices` | array | 本次每帧一项。解析时先检查是否为空。 |
| `choices[].index` | integer | 本次为 0，表示第一条候选回答。 |
| `choices[].delta` | object | 当前增量，不是累计全文。 |
| `choices[].delta.role` | string 或缺失 | 只在每轮首帧出现，值为 `assistant`。 |
| `choices[].delta.reasoning_content` | string、null 或缺失 | 思考模式首帧为空串，思考阶段为增量字符串，正文阶段为 null。普通模式完全缺失。 |
| `choices[].delta.content` | string 或 null | 思考期间为 null。普通模式首帧和两种模式末帧均为空串，正文期间为增量字符串。 |
| `choices[].logprobs` | null | 本次全部为 null。 |
| `choices[].finish_reason` | null 或 string | 生成中为 null，四次最后一个 JSON 帧均为 `stop`。 |
| `usage` | object 或缺失 | 本次只在最后一个 JSON 帧出现，同帧可读取结束原因。 |

### 各阶段的 delta 对照

| 阶段 | 开启思考 | 普通对话 |
| --- | --- | --- |
| 首帧 | `{"role":"assistant","content":null,"reasoning_content":""}` | `{"role":"assistant","content":""}` |
| 思考 | `{"content":null,"reasoning_content":"<非空片段>"}` | 没有此类帧 |
| 第一轮首个正文 | `{"content":"As","reasoning_content":null}` | `{"content":"9"}` |
| 末帧 | `{"content":"","reasoning_content":null}` | `{"content":""}` |

### 用量对象

下表数值取自开启思考的第一轮，均为整数。思考 token 已包含在输出中。

| 路径 | 值 | 含义 |
| --- | ---: | --- |
| `usage.prompt_tokens` | 43 | 总输入 |
| `usage.completion_tokens` | 308 | 总输出 |
| `usage.total_tokens` | 351 | 输入加输出 |
| `usage.prompt_tokens_details.cached_tokens` | 0 | 输入明细中的缓存量 |
| `usage.completion_tokens_details.reasoning_tokens` | 231 | 推理用量 |
| `usage.completion_tokens_details.safety_tokens` | 0 | 服务端单列的安全相关用量 |
| `usage.prompt_cache_hit_tokens` | 0 | 输入缓存命中 |
| `usage.prompt_cache_miss_tokens` | 43 | 输入缓存未命中 |

## 和当前 Vue 页面如何对接

下表为后续 FastAPI 层的转换建议。现有 [模拟流](../../frontend/src/mocks/chat.js) 使用 `type` 和 `text`，[App.vue](../../frontend/src/App.vue) 已按事件追加思考内容和回答正文。本次没有改动前端或增加后端业务路由。

| 上游信号 | 建议给 Vue 的事件 | 页面行为 |
| --- | --- | --- |
| 首帧 | `{"type":"start"}` | 建立本轮消息，记录请求 ID 和模式。 |
| 非空 `reasoning_content` | `{"type":"reasoning","text":"…"}` | 追加到 `turn.thinking`，显示可折叠思考区。 |
| 非空 `content` | `{"type":"delta","text":"As"}` | 追加到 `turn.answer`，以 Markdown 渲染。 |
| `finish_reason="stop"`、有正文且流正常结束 | `{"type":"done"}` | 结束生成。可附加 `usage` 和实际模型名。 |
| 上游错误、异常断流、截断、仅思考无正文 | `{"type":"error"}` | 标记本轮未完成，允许重试。此行为是设计建议，本次真实请求均成功。 |

**不要用互斥的 if/else 拼接。** 思考模式的首帧里思考字段是空串，正文是 null，直接执行 `content += delta.content` 会报错。普通模式直接访问不存在的扩展属性也可能报错。两个字段分别判断，并保留空格与换行。

```python
if chunk.choices:
    delta = chunk.choices[0].delta
    thought = getattr(delta, "reasoning_content", None)
    if thought:
        reasoning_content += thought
    if delta.content:
        content += delta.content
```

底层读取 SSE 时检查 `[DONE]`。OpenAI SDK 的普通迭代器会消费该标记，应结合迭代正常结束、结束原因和非空正文确认完成。停止或重试时通过应用自己的请求 ID 排除旧片段。

## 复测

在项目根目录使用本机已安装 OpenAI SDK 和 httpx 的系统 Python。项目的 FastAPI 虚拟环境仍只包含原来的后端依赖。

```powershell
# 离线回放样本，检查四条请求体、上下文、事件顺序、内容与用量，不需要密钥
python -B backend/tests/replay_deepseek.py backend/tests/reports/deepseek-20261223-232358.json

# 重新发起真实测试，按提示输入密钥，或使用 DEEPSEEK_API_KEY 环境变量
python -B backend/tests/probe_deepseek.py
```

真实测试会产生 API 用量。新报告输出到 `backend/tests/reports/`。每个 `results[]` 元素包含请求体、模式、状态、首片段时间、结束原因、最终正文、用量和字段统计。每个 `frames[]` 元素用 `ms` 记录相对时间，`data` 保留该帧 JSON。`fields` 按字段路径统计类型次数，`null` 单独计数，缺失不计。报告含模型返回的思考片段，不记录鉴权头。
