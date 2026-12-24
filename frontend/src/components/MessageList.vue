<script setup>
import { onMounted, ref, watch } from 'vue'
import MarkdownIt from 'markdown-it'
import ThinkingPanel from './ThinkingPanel.vue'
import Icon from './Icon.vue'

const props = defineProps({ turns: Array })
defineEmits(['retry'])
const md = new MarkdownIt({ html: false, breaks: true }).disable('image')
const scroller = ref(null)
const follow = ref(true)

function scrollDown() {
  const el = scroller.value
  el.scrollTop = el.scrollHeight
  follow.value = true
}
function onScroll() {
  const el = scroller.value
  follow.value = el.scrollHeight - el.scrollTop - el.clientHeight < 60
}
onMounted(scrollDown)
watch(() => props.turns.length, scrollDown, { flush: 'post' })
watch(() => props.turns.at(-1), () => {
  if (follow.value) scrollDown()
}, { deep: true, flush: 'post' })
</script>

<template>
  <div class="thread" ref="scroller" @scroll="onScroll">
    <div class="messages">
      <article v-for="(turn, index) in turns" :key="turn.id"
        v-memo="[turn.answer, turn.thinking, turn.status, index === turns.length - 1]">
        <div class="question">{{ turn.question }}</div>
        <div class="response">
          <img src="/mark.svg" width="32" height="32" alt="轻舟 AI" />
          <div class="reply">
            <ThinkingPanel v-if="turn.thinking" :turn="turn" />
            <div v-if="turn.answer" class="markdown" v-html="md.render(turn.answer)"></div>
            <span v-if="turn.status === 'generating'" class="dot" role="status" aria-label="生成中"></span>
            <div v-if="turn.status === 'failed' || turn.status === 'stopped'" class="interrupted" role="status">
              {{ turn.status === 'failed' ? (turn.error || '回答生成失败') : '已停止生成' }}
              <button v-if="index === turns.length - 1" @click="$emit('retry')"><Icon name="retry" :size="15" />重试</button>
            </div>
          </div>
        </div>
      </article>
    </div>
    <button v-if="!follow" class="jump" title="回到底部" @click="scrollDown"><Icon name="down" /></button>
  </div>
</template>
