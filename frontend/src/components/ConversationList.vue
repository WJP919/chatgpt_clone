<script setup>
import { computed, ref } from 'vue'
import Icon from './Icon.vue'

const props = defineProps({ chats: Array, activeId: String, name: String })
const emit = defineEmits(['close', 'select', 'remove'])
const filter = ref('')
const dialog = ref(null)
const target = ref(null)

const groups = computed(() => {
  const today = new Date().setHours(0, 0, 0, 0)
  const result = { 今天: [], 昨天: [], '近 7 天': [], 更早: [] }
  const query = filter.value.trim().toLowerCase()
  for (const chat of [...props.chats].sort((a, b) => b.time - a.time)) {
    if (!chat.title.toLowerCase().includes(query)) continue
    const age = Math.ceil((today - chat.time) / 86400000)
    result[age <= 0 ? '今天' : age === 1 ? '昨天' : age < 7 ? '近 7 天' : '更早'].push(chat)
  }
  return Object.entries(result).filter(([, chats]) => chats.length)
})

function logout() {
  localStorage.removeItem('boat:nickname')
  window.location.assign('/login')
}
</script>

<template>
  <aside>
    <div class="brand">
      <img src="/mark.svg" width="36" height="36" alt="" />轻舟 AI
      <button class="icon-btn" title="收起侧栏" @click="emit('close')"><Icon name="panel" /></button>
    </div>
    <button class="new-chat" @click="filter = ''; emit('select', null)"><Icon name="plus" />新建对话</button>
    <label class="search"><Icon name="search" :size="18" />
      <input type="search" v-model="filter" placeholder="搜索对话" aria-label="搜索对话" />
    </label>
    <nav aria-label="历史会话">
      <section v-for="[title, items] in groups" :key="title">
        <h2>{{ title }}</h2>
        <div v-for="chat in items" :key="chat.id" class="history" :class="{ current: activeId === chat.id }">
          <button class="history-title" :title="chat.title" @click="emit('select', chat.id)">
            <Icon name="chat" :size="16" /><span>{{ chat.title }}</span>
          </button>
          <span v-if="chat.turns.at(-1)?.status === 'generating'" class="dot" title="生成中"></span>
          <button v-else class="icon-btn delete" :aria-label="'删除 ' + chat.title" title="删除会话" @click="target = chat; dialog.showModal()"><Icon name="trash" :size="16" /></button>
        </div>
      </section>
      <p v-if="!groups.length" class="no-results">
        <Icon :name="filter ? 'search' : 'history'" :size="24" />
        {{ filter ? '没有找到相关对话' : '还没有历史对话' }}
      </p>
    </nav>
    <div class="profile">
      <span class="avatar"><template v-if="name">{{ Array.from(name)[0] }}</template><Icon v-else name="account" /></span>
      <span>{{ name || '访客' }}</span>
      <button v-if="name" class="icon-btn" title="退出登录" @click="logout"><Icon name="exit" /></button>
      <a v-else href="/login">登录</a>
    </div>
  </aside>
  <dialog ref="dialog" aria-labelledby="delete-heading">
    <h2 id="delete-heading">删除这条对话？</h2>
    <p>“{{ target?.title }}” 和其中的消息将从本机删除，此操作无法撤销。</p>
    <form method="dialog">
      <button autofocus>取消</button>
      <button class="danger" @click="emit('remove', target.id)">确认删除</button>
    </form>
  </dialog>
</template>
