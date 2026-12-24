<script setup>
import './health.css'
import { computed, onMounted, onUnmounted, ref } from 'vue'

const host = window.location.host
const checking = ref(false)
const auto = ref(true)
const checkedAt = ref('')
const latency = ref(null)
const frontendOK = ref(null)
const error = ref('')
const failed = computed(() => Boolean(error.value))
const pending = computed(() => !checkedAt.value)
let timer

async function checkHealth() {
  if (checking.value) return
  checking.value = true
  const start = performance.now()
  const options = { cache: 'no-store', signal: AbortSignal.timeout(4000) }
  try {
    const response = await fetch('/api/health', options)
    if (!response.ok) throw new Error('HTTP ' + response.status)
    const data = await response.json()
    if (data.status !== 'ok') throw new Error('响应异常')
    latency.value = Math.round(performance.now() - start)
    frontendOK.value = true
    error.value = ''
  } catch (err) {
    latency.value = null
    // 代理请求失败时，单独确认前端服务器是否仍可访问。
    frontendOK.value = await fetch('/', {
      method: 'HEAD', cache: 'no-store', signal: AbortSignal.timeout(2000),
    }).then(response => response.ok).catch(() => false)
    if (!frontendOK.value) error.value = '请检查 Vite 是否正在运行。'
    else if (err.name === 'TimeoutError') error.value = '请求超过 4 秒，请检查后端后重试。'
    else if (err instanceof SyntaxError || err.message === '响应异常') error.value = '健康接口返回格式异常，请检查代理配置。'
    else error.value = '请确认 FastAPI 已在 8000 端口启动。'
  } finally {
    checkedAt.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
    checking.value = false
  }
}

onMounted(() => {
  checkHealth()
  timer = setInterval(() => {
    if (auto.value && !document.hidden) checkHealth()
  }, 10000)
})
onUnmounted(() => clearInterval(timer))
</script>

<template>
  <header>
    <a class="brand" href="/"><img src="/mark.svg" alt="" width="36" height="36" />返回对话</a>
    <span class="env">
      <svg viewBox="0 0 24 24"><path d="m5 7 5 5-5 5m8 0h6"/></svg>
      本地开发环境
    </span>
  </header>
  <main>
    <div class="heading">
      <h1>服务健康检查</h1>
      <button type="button" :disabled="checking" @click="checkHealth">
        <svg viewBox="0 0 24 24" :class="{ spin: checking }">
          <path d="M20 11a8 8 0 0 0-14-4l-2 3m0-6v6h6M4 13a8 8 0 0 0 14 4l2-3m0 6v-6h-6"/>
        </svg>
        {{ checking ? '检查中…' : failed ? '重试连接' : '重新检查' }}
      </button>
    </div>

    <section :class="{ failed, pending }" aria-label="健康检查结果">
      <div class="summary" role="status">
        <div class="status-icon">
          <svg viewBox="0 0 24 24">
            <path v-if="pending" d="M5 12h.1m6.9 0h.1m6.9 0h.1"/>
            <path v-else-if="failed" d="M12 6v7m0 4v.2"/>
            <path v-else d="m5 12 4.5 4.5L19 7"/>
          </svg>
        </div>
        <div>
          <h2>{{ pending ? '正在检查连接' : failed ? (frontendOK ? '后端连接失败' : '前端服务不可用') : '服务运行正常' }}</h2>
          <p>{{ pending ? '正在请求健康检查接口…' : error || '前后端已连接，健康检查通过。' }}</p>
        </div>
        <img src="/layers.svg" class="layers" alt="" />
      </div>

      <div class="services">
        <div class="service">
          <div class="icon"><svg viewBox="0 0 24 24">
            <rect x="2" y="4" width="20" height="14" rx="2"/><path d="M8 21h8m-4-3v3"/>
          </svg></div>
          <div><h3>前端服务</h3><p>Vue 3 + Vite</p></div>
          <code>{{ host }}</code>
          <span class="badge" :class="{ bad: frontendOK === false, idle: pending }">
            {{ pending ? '检查中' : frontendOK ? '正常' : '不可用' }}
          </span>
        </div>
        <div class="service">
          <div class="icon"><svg viewBox="0 0 24 24">
            <rect x="3" y="3" width="18" height="7" rx="2"/><rect x="3" y="14" width="18" height="7" rx="2"/>
            <path d="M7 6.5h.5M7 17.5h.5"/>
          </svg></div>
          <div><h3>后端服务</h3><p>Python + FastAPI</p></div>
          <code>GET /api/health</code>
          <span class="badge" :class="{ bad: failed && frontendOK, idle: !frontendOK }">
            {{ pending ? '检查中' : !frontendOK ? '未知' : failed ? '异常' : '正常' }}
          </span>
        </div>
      </div>

      <footer>
        <span>上次检查 <b>{{ checkedAt || '—' }}</b></span>
        <span>响应耗时 <b>{{ latency === null ? '—' : latency + ' ms' }}</b></span>
        <label><input type="checkbox" role="switch" v-model="auto" />每 10 秒自动检查</label>
      </footer>
    </section>
  </main>
</template>
