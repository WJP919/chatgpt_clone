import { request } from './conversations.js'

export async function* streamAnswer(chatId, turn, signal) {
  const requestId = crypto.randomUUID()
  const path = turn.mode === 'reasoning' ? '/reason' : '/chat'
  const response = await request(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    signal,
    body: JSON.stringify({
      conversation_id: chatId,
      question_id: turn.id,
      request_id: requestId,
      content: turn.question,
    }),
  })
  if (!response.headers.get('content-type')?.includes('text/event-stream')) {
    throw new Error('后端没有返回流式数据。')
  }

  // Decode across byte boundaries, then consume complete SSE events only.
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let pending = ''
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      const frames = (pending + value).split(/\r?\n\r?\n/)
      pending = frames.pop()
      for (const frame of frames) {
        const data = frame.split(/\r?\n/).filter(line => line.startsWith('data:'))
          .map(line => line.slice(5).trimStart()).join('\n')
        if (!data) continue
        const event = JSON.parse(data)
        if (event.request_id !== requestId) throw new Error('响应与本轮请求不匹配。')
        if (event.type === 'start' && event.mode !== turn.mode) {
          throw new Error('响应模式与本轮选择不匹配，请重试。')
        }
        yield event
        if (event.type === 'done' || event.type === 'error') return
      }
    }
    throw new Error('回答未完整接收，请重试。')
  } finally {
    await reader.cancel().catch(() => {})
  }
}
