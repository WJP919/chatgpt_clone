<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import ConversationList from './components/ConversationList.vue'
import MessageList from './components/MessageList.vue'
import ChatInput from './components/ChatInput.vue'
import ParticleSea from './components/ParticleSea.vue'
import Icon from './components/Icon.vue'
import { sampleChats, scenarios, simulate } from './mocks/chat.js'
import { createChat, deleteChat, listChats, loadTurns } from './api/conversations.js'
import { streamAnswer } from './api/chat.js'
import './style.css'

const name = localStorage.getItem('boat:nickname')
const key = 'boat:chats:' + JSON.stringify(name)
const demo = location.pathname.replace(/\/$/, '') === '/demo'
const selectionKey = demo ? key : 'live:' + key
const loading = ref(!demo)
const creating = ref(false)
const notice = ref('')
function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(key))
    if (Array.isArray(saved)) {
      for (const chat of saved) {
        for (const turn of chat.turns) {
          if (turn.status === 'generating') turn.status = 'stopped'
        }
      }
      return saved
    }
  } catch {
    notice.value = '本地记录无法读取，已载入示例。'
  }
  return sampleChats()
}

const chats = ref(demo ? load() : [])
const activeId = ref(sessionStorage.getItem(selectionKey))
const current = computed(() => chats.value.find(c => c.id === activeId.value))
const streaming = computed(() => current.value?.turns.at(-1)?.status === 'generating')
const mode = ref(demo ? 'chat' : 'reasoning')
// A retry or a background conversation can be running in a different mode.
const inputMode = computed(() => streaming.value ? current.value.turns.at(-1).mode : mode.value)
const scenario = ref('normal')
const menu = ref(null)
const input = ref(null)
const narrow = matchMedia('(max-width: 760px)')
const showSidebar = ref(!narrow.matches)
const dark = ref(localStorage.getItem('boat:theme') !== 'light')
const requests = new Map()
const drafts = ref({})
const draftKey = computed(() => current.value?.id || 'new')

function save() {
  if (!demo) return
  try {
    localStorage.setItem(key, JSON.stringify(chats.value))
  } catch {
    notice.value = '浏览器存储空间不足或不可用，本次更改仅在当前页面保留。'
  }
}

async function refreshTurns(chat) {
  if (requests.has(chat.id) || chat.fetching) return
  chat.fetching = true
  try {
    const turns = await loadTurns(chat.id)
    if (!requests.has(chat.id)) {
      chat.turns = turns
      chat.loaded = true
    }
  } catch (err) {
    notice.value = err.message
  } finally {
    chat.fetching = false
  }
}

function selectChat(id) {
  notice.value = ''
  if (!id && !current.value) drafts.value.new = ''
  activeId.value = id
  if (id) sessionStorage.setItem(selectionKey, id)
  else sessionStorage.removeItem(selectionKey)
  if (!demo && current.value && !current.value.loaded) refreshTurns(current.value)
  if (narrow.matches) showSidebar.value = false
  if (!narrow.matches) nextTick(() => input.value?.focus())
}

async function removeChat(id) {
  if (requests.has(id)) return
  try {
    if (!demo) await deleteChat(id)
  } catch (err) {
    notice.value = err.message
    return
  }
  chats.value = chats.value.filter(chat => chat.id !== id)
  delete drafts.value[id]
  if (activeId.value === id) selectChat(null)
  save()
}

async function send() {
  const question = drafts.value[draftKey.value]?.trim()
  if (!question || streaming.value || creating.value || loading.value) return
  if (current.value && !demo && !current.value.loaded) return
  notice.value = ''
  const selectedMode = mode.value
  const title = Array.from(question.replace(/\s+/g, ' ')).slice(0, 28).join('')
  let chat = current.value
  if (!chat) {
    creating.value = true
    try {
      const created = demo ? { id: crypto.randomUUID(), turns: [] } : await createChat()
      chats.value.unshift({ ...created, title, loaded: true })
      chat = chats.value[0]
      if (!current.value) selectChat(chat.id)
    } catch (err) {
      notice.value = err.message
      return
    } finally {
      creating.value = false
    }
    drafts.value.new = ''
  } else {
    drafts.value[chat.id] = ''
  }
  if (!chat.turns.length) chat.title = title
  chat.turns.push({ id: crypto.randomUUID(), question, mode: selectedMode })
  generate(chat, scenario.value)
  scenario.value = 'normal'
}

async function generate(chat, preset = 'normal') {
  if (requests.has(chat.id)) return
  const controller = new AbortController()
  requests.set(chat.id, controller)
  const turn = chat.turns.at(-1)
  const previous = chat.turns.findLast(item => item.status === 'done')
  chat.time = Date.now()
  Object.assign(turn, { answer: '', thinking: '', status: 'generating', error: '' })
  save()
  try {
    const events = demo
      ? simulate(turn, previous, preset, controller.signal)
      : streamAnswer(chat.id, turn, controller.signal)
    for await (const event of events) {
      if (controller.signal.aborted) return
      if (event.type === 'reasoning' && turn.mode === 'reasoning') turn.thinking += event.text
      if (event.type === 'delta') turn.answer += event.text
      if (event.type === 'done') turn.status = 'done'
      if (event.type === 'error') {
        turn.status = 'failed'
        turn.error = event.message || '回答生成失败，请重试。'
      }
    }
  } catch (err) {
    if (!controller.signal.aborted) {
      turn.status = 'failed'
      turn.error = err instanceof TypeError ? '后端连接失败，请重试。' : err.message
    }
  } finally {
    if (requests.get(chat.id) === controller) {
      requests.delete(chat.id)
      if (turn.status === 'generating') turn.status = 'failed'
      save()
    }
  }
}

function stop() {
  const chat = current.value
  if (!requests.has(chat.id)) return
  requests.get(chat.id).abort()
  requests.delete(chat.id)
  chat.turns.at(-1).status = 'stopped'
  save()
}

function resize() { showSidebar.value = !narrow.matches }
function changeTheme() {
  dark.value = !dark.value
  localStorage.setItem('boat:theme', dark.value ? 'dark' : 'light')
}
function leave() {
  for (const request of requests.values()) request.abort()
  if (requests.size) save()
}

let poll
async function initialize() {
  if (demo) {
    if (localStorage.getItem(key) === null) save()
    return
  }
  try {
    chats.value = await listChats()
    if (current.value) await refreshTurns(current.value)
  } catch {
    notice.value = '未能加载会话列表，请检查后端服务后刷新。'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  initialize()
  // A reload or a second tab may see a turn before the server finishes cleanup.
  if (!demo) poll = setInterval(() => {
    for (const chat of chats.value) {
      if (chat.turns.at(-1)?.status === 'generating' && !requests.has(chat.id)) refreshTurns(chat)
    }
  }, 1800)
  narrow.addEventListener('change', resize)
  window.addEventListener('pagehide', leave)
})
onUnmounted(() => {
  narrow.removeEventListener('change', resize)
  clearInterval(poll)
  window.removeEventListener('pagehide', leave)
  for (const request of requests.values()) request.abort()
})
</script>

<template>
  <div class="shell" :class="{ dark, 'sidebar-open': showSidebar }" @keydown.esc="narrow.matches && (showSidebar = false)">
    <button v-if="showSidebar" class="scrim" aria-label="关闭侧栏" @click="showSidebar = false"></button>
    <ConversationList v-if="showSidebar" :name="name" :chats="chats" :active-id="activeId"
      @select="selectChat" @remove="removeChat" @close="showSidebar = false" />

    <main class="workspace">
      <ParticleSea :quiet="!!current" />
      <header class="bar">
        <button v-if="!showSidebar" class="icon-btn" aria-label="展开侧栏" @click="showSidebar = true"><Icon name="panel" /></button>
        <strong>DeepSeek</strong><span class="tag"><Icon v-if="!demo" name="bolt" :size="13" />{{ demo ? '模拟' : 'Flash' }}</span>
        <div class="actions">
          <button class="icon-btn" :title="dark ? '浅色模式' : '深色模式'" @click="changeTheme"><Icon :name="dark ? 'sun' : 'moon'" /></button>
          <a v-if="!demo" class="icon-btn" href="/health" title="服务健康检查"><Icon name="pulse" /></a>
          <button v-else class="test-btn" @click="menu.showModal()"><Icon name="tune" :size="17" />测试选项</button>
        </div>
      </header>
      <div v-if="notice" class="notice" role="alert">{{ notice }}</div>
      <p v-if="loading || (current?.fetching && !current.loaded)" class="disclaimer">正在加载会话…</p>
      <MessageList v-if="current" :key="current.id" :turns="current.turns" @retry="generate(current)" />
      <div class="composer-area" :class="{ welcome: !current }">
        <div v-if="!current" class="welcome-art">
          <div class="sail"><img src="/mark.svg" alt="" /></div>
          <h1>你好，我是<span>轻舟</span></h1>
          <p>今天想聊点什么？</p>
        </div>
        <ChatInput ref="input" v-model="drafts[draftKey]" :mode="inputMode" @update:mode="mode = $event" :busy="streaming" :demo="demo"
          :locked="loading || creating || (!demo && current && !current.loaded)" :empty="!current" :scenario="scenario" @send="send" @stop="stop" @reset="scenario = 'normal'" />
      </div>
      <p class="disclaimer">{{ demo ? '当前为本地模拟对话，仅供功能测试' : '回答由 DeepSeek 生成，请核实重要信息' }}</p>
    </main>

    <dialog v-if="demo" ref="menu" aria-labelledby="test-title">
      <div class="dialog-header"><h2 id="test-title">测试选项</h2>
        <button class="icon-btn" aria-label="关闭" @click="menu.close()"><Icon name="close" /></button>
      </div>
      <p>仅对下一条新消息生效，重试时恢复正常回答。</p>
      <button v-for="(label, option) in scenarios" :key="option" class="option" :class="{ selected: scenario === option }"
        @click="scenario = option; menu.close(); input.focus()">
        {{ label }}<Icon v-if="scenario === option" name="check" />
      </button>
      <a class="health-link" href="/health"><Icon name="pulse" />服务健康检查</a>
    </dialog>
  </div>
</template>
