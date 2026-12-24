export const ideas = [
  { icon: 'pen', label: '帮我写作', prompt: '帮我写一封简短的项目周报邮件' },
  { icon: 'code', label: '编写代码', prompt: '用 Python 写一个递归函数，演示如何计算阶乘' },
  { icon: 'bulb', label: '头脑风暴', prompt: '为一款专注学习的应用想三个创意功能' },
  { icon: 'book', label: '学习计划', prompt: '帮我制定一份为期一周的 Vue 3 学习计划' },
]

export const scenarios = {
  normal: '正常回答',
  fail: '模拟失败',
  long: '长回答',
  direct: '跳过思考片段',
}

const python = `递归是函数调用自身的过程。以**计算阶乘**为例，每次把问题缩小一级，直到遇到终止条件。

\`\`\`python
def factorial(n):
    if n < 0:
        raise ValueError("请输入非负整数")
    if n <= 1:
        return 1
    return n * factorial(n - 1)

print(factorial(5))  # 120
\`\`\`

调用 \`factorial(5)\` 时，函数会逐层计算，得到 **5 × 4 × 3 × 2 × 1 = 120**。`

const plan = `## 一周上手 Vue 3

每天安排 **45 分钟**，用一个小项目串起练习。

| 时间 | 学习重点 | 练习 |
| --- | --- | --- |
| 周一、周二 | 模板和响应式数据 | 做一个计数器 |
| 周三、周四 | 列表和表单 | 写待办清单 |
| 周五 | 组件通信 | 拆分列表项 |
| 周末 | 综合练习 | 完成一个聊天输入框 |

先让功能跑起来，再整理样式。每天结束时，试着不看笔记复述今天学到的一个概念。`

const examples = [
  ['Python 递归函数示例', ideas[1].prompt, python],
  ['Vue 3 一周学习计划', ideas[3].prompt, plan],
  ['杭州周末旅行攻略', '周末去杭州，两天怎么安排？', '建议第一天沿西湖散步，第二天去茶园。\n\n1. **周六**：北山街、断桥、白堤，傍晚在湖边看日落。\n2. **周日**：龙井村、九溪，留出返程时间。'],
  ['优化项目周报', ideas[0].prompt, '### 本周项目进展\n\n大家好，\n\n本周已完成前后端连通性验证，并搭建了聊天页面。下周将重点联调会话接口和流式回答。\n\n请大家在周五前反馈体验问题，谢谢！'],
  ['学习应用创意构思', ideas[2].prompt, '可以从这三个小功能开始：\n\n- **专注航程**：每完成一次专注，点亮一段航线。\n- **一分钟复述**：记录刚刚掌握的知识点。\n- **错题回访**：将上次卡住的问题放进明天的练习。'],
  ['理解 RESTful API', '什么是 RESTful API？', '可以把 API 理解为前后端约定好的沟通方式。比如操作会话：\n\n- `GET /conversations` 获取列表\n- `POST /conversations` 新建会话\n- `DELETE /conversations/1` 删除指定会话'],
]

export function sampleChats() {
  return examples.map(([title, question, answer], index) => {
    const date = new Date()
    date.setDate(date.getDate() - Math.floor(index / 2))
    return {
      id: crypto.randomUUID(), title, time: +date - index * 1000,
      turns: [{ id: crypto.randomUUID(), question, answer, mode: 'chat', status: 'done' }],
    }
  })
}

function answerFor(question, previous) {
  if (/递归|阶乘|python|代码/i.test(question)) return python
  if (/vue|学习计划/i.test(question)) return plan
  if (/杭州|旅行/.test(question)) return examples[2][2]
  if (/周报|邮件|写作/.test(question)) return examples[3][2]
  if (/创意|头脑风暴/.test(question)) return examples[4][2]
  if (/api/i.test(question)) return examples[5][2]
  if (/你好|hello|^hi\b/i.test(question)) return '你好！我是轻舟 AI。现在是**模拟对话**，试试问我“如何用 Python 写一个递归函数？”，或者打开深度思考，看看回答是怎样逐步显示的。'
  if (previous && /上一个|上一[轮个条]|刚才|之前|继续/.test(question)) {
    return '上一轮你问的是：\n\n' + previous.question + '\n\n这是该轮回答的开头：\n\n' + previous.answer.split('\n')[0]
  }
  return '已收到你的问题：\n\n' + question + '\n\n当前使用的是**本地模拟回答**。你可以试试下面的示例：\n\n- 用 Python 计算阶乘\n- 制定 Vue 3 学习计划\n- 写一封项目周报'
}

// 和计划中的 SSE 事件保持同一结构，便于后续替换成真实请求。
export async function* simulate(turn, previous, scenario, signal) {
  const pause = ms => new Promise(resolve => setTimeout(resolve, ms))
  yield { type: 'start' }
  await pause(350)
  const reply = scenario === 'long'
    ? [plan, python, ...examples.slice(2).map(([title,, text]) => '## ' + title + '\n\n' + text)].join('\n\n')
    : answerFor(turn.question, previous)
  const parts = []
  if (turn.mode === 'reasoning' && scenario !== 'direct') {
    parts.push(['reasoning', '模拟思考过程 · 识别问题主题，整理相关信息，并检查示例和输出格式。'])
  }
  parts.push(['delta', reply])
  for (const [type, text] of parts) {
    const chars = Array.from(text)
    const step = type === 'reasoning' ? 1 : 3
    for (let i = 0; i < chars.length; i += step) {
      await pause(46)
      if (signal.aborted) return
      if (scenario === 'fail' && i >= 9) {
        yield { type: 'error' }
        return
      }
      yield { type, text: chars.slice(i, i + step).join('') }
    }
  }
  yield { type: 'done' }
}
