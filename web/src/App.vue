<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import Icon from './components/Icon.vue'
import { allowedModules, MODULES, type ModuleKey } from './lib/access'
import { roleLabel } from './lib/roles'
import { useAuthStore } from './stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const pageTitle = computed(() => MODULES[route.meta.module as ModuleKey]?.label ?? '校园资源服务')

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

const userRole = computed(() => {
  const role = auth.user?.roles[0]
  return role ? roleLabel(role.code, role.name) : ''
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
  <div v-if="auth.token && !route.meta.public" class="app-shell">
    <aside class="rail">
      <div class="brand-block">
        <img src="./brand.svg" alt="" width="42" height="42" />
        <div>
          <strong>校园资源服务</strong>
          <small>FUDAN UNIVERSITY</small>
        </div>
      </div>
      <nav class="rail-nav" aria-label="校园服务">
        <RouterLink v-for="item in navModules" :key="item.key" :to="item.path">
          <Icon :name="item.key" />{{ item.label }}
        </RouterLink>
      </nav>
      <div class="rail-foot">
        <span class="avatar" aria-hidden="true">{{ auth.user?.display_name.slice(0, 1) }}</span>
        <div><strong>{{ auth.user?.display_name }}</strong><small>{{ userRole }}</small></div>
        <button class="link" aria-label="退出登录" title="退出登录" @click="logout"><Icon name="exit" /></button>
      </div>
    </aside>
    <div class="workspace">
      <header class="masthead">
        <div>
          <h1>{{ pageTitle }}</h1>
          <p>{{ pageSub }}</p>
        </div>
      </header>
      <main class="content">
        <RouterView />
      </main>
    </div>
  </div>
  <RouterView v-else />
</template>
