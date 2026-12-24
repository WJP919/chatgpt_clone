<script setup>
import { ref } from 'vue'
import ParticleSea from './components/ParticleSea.vue'
import './style.css'
const dark = localStorage.getItem('boat:theme') !== 'light'
const nickname = ref(localStorage.getItem('boat:nickname') || '体验用户')

function login() {
  if (!nickname.value.trim()) return
  localStorage.setItem('boat:nickname', nickname.value.trim())
  window.location.replace('/')
}
</script>

<template>
  <main class="login" :class="{ dark }">
    <ParticleSea />
    <form @submit.prevent="login">
      <div class="sail"><img src="/mark.svg" alt="" /></div>
      <h1>登录轻舟 AI</h1>
      <p>使用本地昵称与 DeepSeek 对话，无需注册。</p>
      <label for="nickname">体验昵称</label>
      <input id="nickname" v-model="nickname" required maxlength="20" placeholder="输入昵称" autocomplete="off" />
      <button class="new-chat" :disabled="!nickname.trim()">登录并开始对话</button>
      <a href="/">返回对话</a>
      <small>昵称不验证身份。对话保存在本机，问题与相关上下文会发送给 DeepSeek，请勿输入敏感信息。</small>
    </form>
  </main>
</template>
