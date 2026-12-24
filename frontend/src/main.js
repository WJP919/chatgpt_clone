import { createApp } from 'vue'

const path = window.location.pathname.replace(/\/$/, '')
let page
if (path === '/health') {
  document.title = '服务健康检查 · 轻舟 AI'
  page = import('./HealthPage.vue')
} else if (path === '/login') {
  document.title = '体验登录 · 轻舟 AI'
  page = import('./LoginPage.vue')
} else {
  page = import('./App.vue')
}

page.then(({ default: component }) => createApp(component).mount('#app'))
