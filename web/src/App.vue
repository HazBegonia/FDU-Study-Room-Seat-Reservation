<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { allowedModules, MODULES } from './lib/access'
import { roleLabel } from './lib/roles'
import { useAuthStore } from './stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const pageTitle = computed(() => {
  const titles: Record<string, string> = {
    '/dashboard': '运营概览',
    '/m1': '自习座位',
    '/m2': '整教室申请',
    '/m3': '物业报修',
    '/admin/users': '账号管理',
    '/admin/catalog': '空间配置',
    '/admin/roles': '角色权限',
    '/notifications': '通知',
  }
  return titles[route.path] ?? '校园资源服务'
})

const pageSub = computed(() => {
  const isStudent = auth.roles.has('student')
  if (route.path === '/dashboard') return '预约、审批与工单的运营数据。'
  if (route.path === '/m1') {
    return isStudent
      ? '按时间与插座找到合适座位，预约后按时签到。'
      : '管理座位与签到，查看预约统计。'
  }
  if (route.path === '/m2') {
    return isStudent
      ? '提交整教室申请，跟踪每一级审批。'
      : '审批整教室申请，查看申请进度。'
  }
  if (route.path === '/m3') {
    if (auth.roles.has('repair_staff')) return '接收派单，处理维修并提交完工。'
    if (isStudent) return '上报故障，跟踪派单、维修与验收。'
    return '查看工单、派单、维修与验收。'
  }
  if (route.path === '/admin/users') return '创建账号、启停账号并分配角色。'
  if (route.path === '/admin/catalog') return '维护自习室、座位和开放时间。'
  if (route.path === '/admin/roles') return '创建角色并调整权限点。'
  if (route.path === '/notifications') return '预约提醒、审批结果与工单状态。'
  return ''
})

const userLabel = computed(() => {
  const user = auth.user
  if (!user) return '用户'
  const role = user.roles[0]
  if (!role) return user.display_name
  return `${user.display_name} · ${roleLabel(role.code, role.name)}`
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
