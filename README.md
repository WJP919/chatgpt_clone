# 轻舟 AI 对话系统 · Phase 4

打开 [体验登录页](http://127.0.0.1:5173/login)，用昵称进入，或访问 [聊天首页](http://127.0.0.1:5173/) 以访客身份使用。首页会通过 FastAPI 调用真实的 DeepSeek 服务，产生 API 用量。模型固定为 `deepseek-flash`，默认开启深度思考，强度为 `high`。

本机体验登录不验证身份。每个浏览器昵称和访客各有一个本地标识，退出登录不会清除记录，清空浏览器网站数据会丢失标识。请只在本机使用。问题和所需历史会发送给 DeepSeek，避免输入敏感信息。

首次安装请先看[新环境安装](#新环境安装)，再按[本机启动](#本机启动)运行前后端。

## Phase 4 双模式接口

| 输入框选项 | 接口 | 模式 | DeepSeek 参数 |
| --- | --- | --- | --- |
| 普通对话 | `POST /api/chat` | `chat` | `thinking.type=disabled`，省略强度 |
| 深度思考 | `POST /api/reason` | `reasoning` | `thinking.type=enabled`，`reasoning_effort=high` |

两条接口共用模型客户端。请求头带 `X-Profile-Id`，JSON 正文包含 `conversation_id`、`question_id`、`request_id`（均为 UUID）和 `content`。路径决定模式。Phase 3 中使用 `/api/reason` 发送普通对话的调用方需改用 `/api/chat`。如保留可选的 `mode` 字段，它必须与路径匹配，否则返回 422。

前端通过 Fetch 读取 SSE。每个事件都带 `request_id`。首个事件 `start` 返回模式、模型和回答 ID。深度思考有思考片段时发送 `reasoning`，两种模式都通过 `delta` 发送正文。成功以 `done` 结束，流内失败以 `error` 结束。详见[接口文档](http://127.0.0.1:8000/docs)和 [DeepSeek 字段实测](backend/tests/deepseek-flash.md)。

### 双模式验收

1. 在同一会话先选“普通对话”，再选“深度思考”，分别发送“记住代号青柠27，只回复代号”。检查浏览器网络面板中的两条请求路径。普通对话只显示正文，深度思考的思考区可以折叠。
2. 切回“普通对话”，追问“刚才的代号是什么？”。检查上下文连续，刷新后仍能看到三轮记录。
3. 生成时两个模式按钮锁定。停止后切换模式，再点击原回答的“重试”，检查重试仍走原接口。完成后下一轮应使用刚选的模式。
4. 生成期间新建另一条会话并发送问题，检查两个回答分别保留在各自会话中。同一会话生成期间再次提交或删除返回 409。删除后再次向原会话提问返回 404。

## Phase 3 会话与数据

- 配置文件为 `backend/.env`，只需要 `DEEPSEEK_API_KEY`。新环境可从 `backend/.env.example` 复制，填写密钥后保存。后端每次请求读取配置，前端无需密钥。请勿把密钥放入 Vite 环境变量。
- 单进程启动时自动创建 `backend/data/chat.db`，保存会话、问题、回答、思考片段、模式和状态。删除会话会清理关联消息。启动时遗留的生成中状态会转为中断。
- 追问只携带当前会话内最近的已完成问答和本次问题，最多 20 轮、合计 32000 字符。单次输入上限 16000 字符。既往思考片段和未完成的轮次不参与上下文。
- Vue 使用 `X-Profile-Id` 请求头传递本地 UUID。会话接口包括 `GET /api/conversations`、`POST /api/conversations`、`GET /api/conversations/{id}/messages` 和 `DELETE /api/conversations/{id}`。
- 同一会话一次只生成一条回答。重试沿用原问题、内容和模式，更新请求 ID。等待模型时不占用写事务。上游读取采用 90 秒空闲超时。

### 会话验收与离线回归

1. 开启深度思考，发送“记住代号青柠27，只回复代号”。确认思考区可以折叠，正文独立显示。
2. 刷新后追问“刚才的代号是什么？”，检查历史和回答。新建会话后检查上下文互不影响。
3. 生成期间点击停止，刷新后检查已中断状态。点击重试，原问题应只有一条。删除会话后再刷新，确认该会话消失。
4. 在项目根目录运行以下离线测试。使用临时 SQLite 数据库和模拟上游，不读取实际密钥，不消耗额度。

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py" -v
```

## Phase 2 验收

[模拟演示页](http://127.0.0.1:5173/demo) 保留原有测试选项和浏览器里的旧模拟会话。此页无需启动后端，模拟数据不会自动导入 SQLite 或发送给 DeepSeek。

1. 点击“编写代码”，用 Enter 发送示例，检查逐段输出与 Python 代码块。Shift + Enter 可换行。
2. 开启“深度思考”后发送新问题，展开和收起思考区。再关闭深度思考，普通回答应单独显示正文。
3. 在“测试选项”选择“模拟失败”，发送后点击“重试”。检查同一个问题只有一条回答。“跳过思考片段”用于检查推理模式没有思考内容时的显示。
4. 选择“长回答”，生成时向上滚动、切换会话、返回原会话并停止生成。重试后旧内容不应继续追加。
5. 搜索会话标题，分别检查取消删除、确认删除和刷新后恢复。窄屏使用左上角按钮打开侧栏。右上角可以切换深浅主题。

## 本机启动

确认已安装依赖并填写 `backend/.env`。用两个 PowerShell 终端分别从项目根目录执行以下命令，保持两个终端运行。

**终端一 · 后端**

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**终端二 · 前端**

```powershell
Set-Location frontend
npm.cmd run dev
```

通过首页右上角的心跳图标或直接打开 [服务健康检查](http://127.0.0.1:5173/health)。Vite 将同源的 `/api` 请求转发到 `http://127.0.0.1:8000`。页面在打开时检查一次，默认每 10 秒检查一次，切到后台时暂停。可以关闭自动检查或手动重试。响应耗时包含代理转发时间。

在各自启动服务的终端按 Ctrl+C 可以停止服务。若提示端口被占用，请先检查上述地址是否已经可以打开。

## Phase 1 健康检查

在项目根目录运行 `.\check-health.ps1`，以下三项均应显示 PASS。

| 检查路径 | 预期结果 |
| --- | --- |
| [前端首页](http://127.0.0.1:5173/) | HTTP 200，包含 Vue 挂载节点 |
| [后端直连](http://127.0.0.1:8000/api/health) | HTTP 200，返回 `{"status":"ok"}` |
| [前端代理](http://127.0.0.1:5173/api/health) | HTTP 200，返回相同 JSON |

1. 页面应显示“服务运行正常”。停止后端，在页面点击“重新检查”，应显示“后端连接失败”，前端仍正常。
2. 在后端终端重新执行上面的启动命令。服务启动完成后点击“重试连接”，状态应恢复。也可以等待自动检查。
3. 直连成功但代理失败时，检查 `frontend/vite.config.js` 的代理端口并重启 Vite。前端构建可在 `frontend` 目录运行 `npm.cmd run build` 验证。

## 新环境安装

本机验证环境为 Node.js 24、Python 3.13 和 uv。在新环境中从项目根目录执行一次，再按上面的步骤启动。

```powershell
uv venv backend/.venv --python 3.13
uv pip install --python backend/.venv/Scripts/python.exe -r backend/requirements.txt
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
Set-Location frontend
npm.cmd ci --cache "$env:LOCALAPPDATA\npm-cache"
npm.cmd run build
```

npm 使用当前用户的缓存目录，以避免全局缓存没有写入权限。请在本机填写 `backend/.env` 中的 `DEEPSEEK_API_KEY`。分享项目时排除密钥文件、`backend/data/*.db*`、`backend/tests/reports/*.json`、虚拟环境、依赖和构建目录，保留空白配置模板。
