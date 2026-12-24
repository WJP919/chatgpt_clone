// Local profile partitioning only. The nickname itself never leaves the browser.
const profileKey = 'boat:profile:' + JSON.stringify(localStorage.getItem('boat:nickname'))
let profile = localStorage.getItem(profileKey)
if (!profile) {
  profile = crypto.randomUUID()
  localStorage.setItem(profileKey, profile)
}

export async function request(path, options = {}) {
  const response = await fetch('/api' + path, {
    cache: 'no-store',
    ...options,
    headers: { 'X-Profile-Id': profile, ...options.headers },
  })
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    const detail = typeof data?.detail === 'string' ? data.detail : '请求失败，请检查后端服务。'
    throw new Error(detail)
  }
  return response
}

function conversation(item) {
  return { id: item.id, title: item.title, time: Date.parse(item.updated_at), turns: [] }
}

export async function listChats() {
  const response = await request('/conversations')
  return (await response.json()).map(conversation)
}

export async function createChat() {
  const response = await request('/conversations', { method: 'POST' })
  return conversation(await response.json())
}

export function deleteChat(id) {
  return request('/conversations/' + id, { method: 'DELETE' })
}

export async function loadTurns(id) {
  const response = await request('/conversations/' + id + '/messages')
  const messages = await response.json()
  const questions = new Map()
  const turns = []
  for (const message of messages) {
    if (message.role === 'user') {
      questions.set(message.id, message.content)
    } else {
      const status = { completed: 'done', interrupted: 'stopped' }[message.status] || message.status
      turns.push({
        id: message.question_id,
        question: questions.get(message.question_id),
        answer: message.content,
        thinking: message.reasoning_content,
        mode: message.mode,
        status,
      })
    }
  }
  return turns
}
