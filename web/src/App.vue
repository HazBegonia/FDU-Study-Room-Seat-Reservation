<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'

import { useAuthStore } from './stores/auth'

const auth = useAuthStore()
const router = useRouter()

onMounted(async () => {
  if (auth.token && !auth.user) {
    try {
      await auth.fetchMe()
    } catch {
      auth.logout()
      router.push('/login')
    }
  }
})

function logout() {
  auth.logout()
  router.push('/login')
}
</script>

<template>
  <div v-if="auth.token" class="shell">
    <header class="topbar">
      <div class="brand">校园资源服务平台</div>
      <nav class="nav">
        <RouterLink to="/m1">自习座位</RouterLink>
        <RouterLink to="/m2">整教室申请</RouterLink>
        <RouterLink to="/m3">物业报修</RouterLink>
        <RouterLink to="/notifications">通知</RouterLink>
      </nav>
      <div class="user">
        <span>{{ auth.user?.display_name || auth.user?.username || '用户' }}</span>
        <button class="link" @click="logout">退出</button>
      </div>
    </header>
    <main class="page">
      <RouterView />
    </main>
  </div>
  <RouterView v-else />
</template>
