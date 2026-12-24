<script setup>
import { computed } from 'vue'
import Icon from './Icon.vue'
const props = defineProps({ turn: Object })
const label = computed(() => {
  if (props.turn.answer) return '思考完成'
  if (props.turn.status === 'failed') return '思考中断'
  if (props.turn.status === 'stopped') return '已停止思考'
  return '思考中…'
})
</script>
<template>
  <details open>
    <summary><Icon name="brain" :size="17" />{{ label }}<Icon name="down" :size="15" /></summary>
    <div>{{ turn.thinking }}</div>
  </details>
</template>
