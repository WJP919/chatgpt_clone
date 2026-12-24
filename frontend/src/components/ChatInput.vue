<script setup>
import { nextTick, ref, watch } from 'vue'
import { ideas, scenarios } from '../mocks/chat.js'
import Icon from './Icon.vue'

defineProps({ busy: Boolean, empty: Boolean, locked: Boolean, scenario: String, demo: Boolean })
const emit = defineEmits(['send', 'stop', 'reset'])
const text = defineModel({ type: String })
const mode = defineModel('mode', { type: String })
const field = ref(null)
const focus = () => field.value.focus()
defineExpose({ focus })

watch(text, async () => {
  await nextTick()
  if (!field.value) return
  field.value.style.height = 'auto'
  field.value.style.height = field.value.scrollHeight + 'px'
})

function keydown(event) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
    event.preventDefault()
    emit('send')
  }
}
</script>

<template>
  <div class="input-box">
    <textarea ref="field" v-model="text" rows="1" maxlength="16000" :readonly="locked" aria-label="输入消息" placeholder="给轻舟发送消息…" @keydown="keydown"></textarea>
    <div class="input-tools">
      <button v-if="!demo" class="mode" :aria-pressed="mode === 'chat'" :disabled="busy || locked"
        @click="mode = 'chat'; focus()">
        <Icon name="chat" :size="17" />普通对话
      </button>
      <button class="mode" :aria-pressed="mode === 'reasoning'" :disabled="busy || locked"
        @click="mode = demo && mode === 'reasoning' ? 'chat' : 'reasoning'; focus()">
        <Icon name="brain" :size="17" />深度思考
      </button>
      <button v-if="scenario !== 'normal'" class="scenario" title="取消测试选项" @click="emit('reset')">
        {{ scenarios[scenario] }} <Icon name="close" :size="14" />
      </button>
      <button v-if="busy" class="send" aria-label="停止生成" title="停止生成" @click="emit('stop')"><Icon name="stop" :size="21" /></button>
      <button v-else class="send" aria-label="发送" title="发送（Enter），换行（Shift + Enter）" :disabled="locked || !text?.trim()" @click="emit('send')"><Icon name="send" :size="22" /></button>
    </div>
  </div>
  <div v-if="empty" class="ideas">
    <button v-for="item in ideas" :key="item.icon" :title="item.prompt" @click="text = item.prompt; focus()">
      <Icon :name="item.icon" :size="17" />{{ item.label }}
    </button>
  </div>
</template>
