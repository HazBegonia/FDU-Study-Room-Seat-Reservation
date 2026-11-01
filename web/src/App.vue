<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { allowedModules, MODULES } from './lib/access'
import { useAuthStore } from './stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const pageTitle = computed(() => {
  const titles: Record<string, string> = {
    '/m1': '自习座位',
    '/m2': '整教室申请',
    '/m3': '物业报修',
    '/notifications': '通知',
  }
  return titles[route.path] ?? '校园资源服务'
})

const pageSub = computed(() => {
  const subs: Record<string, string> = {
    '/m1': '按时间与插座找到合适座位，预约后按时签到。',
    '/m2': '提交整教室申请，跟踪每一级审批。',
    '/m3': '上报故障，跟踪派单、维修与验收。',
    '/notifications': '预约提醒、审批结果与工单状态。',
  }
  return subs[route.path] ?? ''
})

const userLabel = computed(() => {
  const user = auth.user
  if (!user) return '用户'
  const role = user.roles[0]?.name
  return role ? `${user.display_name} · ${role}` : user.display_name
})

const navModules = computed(() =>
  allowedModules(auth.roles).map((key) => MODULES[key]),
)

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
  <div v-if="auth.token" class="app-shell">
    <aside class="rail">
      <div class="brand-block">
        <span class="brand-mark">校</span>
        <div>
          <strong>校园资源</strong>
          <span>服务平台</span>
        </div>
      </div>
      <nav class="rail-nav">
        <RouterLink v-for="item in navModules" :key="item.key" :to="item.path">
          {{ item.label }}
        </RouterLink>
      </nav>
      <div class="rail-foot">2026 秋 · 资源服务台</div>
    </aside>
    <div class="workspace">
      <header class="masthead">
        <div>
          <div class="masthead-title">{{ pageTitle }}</div>
          <div class="masthead-sub">{{ pageSub }}</div>
        </div>
        <div class="masthead-user">
          <span>{{ userLabel }}</span>
          <button class="link" @click="logout">退出</button>
        </div>
      </header>
      <main class="content">
        <RouterView />
      </main>
    </div>
  </div>
  <RouterView v-else />
</template>
