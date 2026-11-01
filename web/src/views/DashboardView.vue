<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { errorMessage, m1Api, m2Api, m3Api } from '../lib/http'
import { endOfDayIso, localDateTime, today, toIso } from '../lib/format'
import { useAuthStore } from '../stores/auth'

interface SpaceStat {
  space_id: number
  bookings: number
  violations: number
}

interface Application {
  status: string
}

interface Order {
  status: string
}

const auth = useAuthStore()
const spaces = ref<SpaceStat[]>([])
const applications = ref<Application[]>([])
const orders = ref<Order[]>([])
const from = ref(dateOffset(-7))
const to = ref(today())
const error = ref('')
const loading = ref(false)

const applicationLabels: Record<string, string> = {
  PENDING: '待审批',
  APPROVED: '已批准',
  REJECTED: '已驳回',
  EXPIRED: '已过期',
  CANCELLED: '已撤销',
}

const orderLabels: Record<string, string> = {
  REPORTED: '待派单',
  ASSIGNED: '已派单',
  IN_PROGRESS: '维修中',
  COMPLETED: '待验收',
  ACCEPTED: '已验收',
  RATED: '已评价',
  CANCELLED: '已取消',
}

function dateOffset(days: number): string {
  const value = new Date()
  value.setDate(value.getDate() + days)
  return value.toISOString().slice(0, 10)
}

const totalBookings = computed(() => spaces.value.reduce((sum, item) => sum + item.bookings, 0))
const totalViolations = computed(() =>
  spaces.value.reduce((sum, item) => sum + item.violations, 0),
)
const pendingApplications = computed(
  () => applications.value.filter((item) => item.status === 'PENDING').length,
)
const openOrders = computed(
  () =>
    orders.value.filter((item) =>
      ['REPORTED', 'ASSIGNED', 'IN_PROGRESS', 'COMPLETED'].includes(item.status),
    ).length,
)

const spaceBars = computed(() =>
  spaces.value.map((item) => ({ label: `空间 ${item.space_id}`, value: item.bookings })),
)

const applicationBars = computed(() =>
  Object.entries(applicationLabels).map(([status, label]) => ({
    label,
    value: applications.value.filter((item) => item.status === status).length,
  })),
)

const orderBars = computed(() =>
  Object.entries(orderLabels).map(([status, label]) => ({
    label,
    value: orders.value.filter((item) => item.status === status).length,
  })),
)

const maxSpace = computed(() => Math.max(1, ...spaceBars.value.map((item) => item.value)))
const maxApplication = computed(() =>
  Math.max(1, ...applicationBars.value.map((item) => item.value)),
)
const maxOrder = computed(() => Math.max(1, ...orderBars.value.map((item) => item.value)))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [statsResponse, applicationsResponse, ordersResponse] = await Promise.all([
      m1Api.get('/api/v1/admin/stats', {
        params: {
          from: toIso(localDateTime(from.value, 0)),
          to: endOfDayIso(to.value),
        },
      }),
      m2Api.get('/api/v1/applications', { params: { page_size: 100 } }),
      m3Api.get('/api/v1/orders', { params: { page_size: 100 } }),
    ])
    spaces.value = statsResponse.data.spaces
    applications.value = applicationsResponse.data.items
    orders.value = ordersResponse.data.items
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="card">
      <h2>运营概览</h2>
      <div class="row">
        <label class="field">
          开始日期
          <input v-model="from" type="date" />
        </label>
        <label class="field">
          结束日期
          <input v-model="to" type="date" />
        </label>
        <button :disabled="loading" @click="load">{{ loading ? '加载中' : '刷新' }}</button>
        <span class="hint">当前账号：{{ auth.user?.display_name }}</span>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
    </div>

    <div class="stat-strip">
      <div class="stat-cell">
        <span>预约总数</span>
        <strong>{{ totalBookings }}</strong>
      </div>
      <div class="stat-cell">
        <span>违约记录</span>
        <strong>{{ totalViolations }}</strong>
      </div>
      <div class="stat-cell">
        <span>待审批申请</span>
        <strong>{{ pendingApplications }}</strong>
      </div>
      <div class="stat-cell">
        <span>未完结工单</span>
        <strong>{{ openOrders }}</strong>
      </div>
    </div>

    <div class="card">
      <h2>各空间预约量</h2>
      <div v-if="spaceBars.length === 0" class="hint">该时段没有预约数据。</div>
      <div class="chart-list">
        <div v-for="item in spaceBars" :key="item.label" class="chart-row">
          <span class="chart-label">{{ item.label }}</span>
          <div class="chart-track">
            <div class="chart-fill" :style="{ width: `${(item.value / maxSpace) * 100}%` }"></div>
          </div>
          <span class="chart-value">{{ item.value }}</span>
        </div>
      </div>
    </div>

    <div class="card">
      <h2>整教室申请状态</h2>
      <div class="chart-list">
        <div v-for="item in applicationBars" :key="item.label" class="chart-row">
          <span class="chart-label">{{ item.label }}</span>
          <div class="chart-track">
            <div
              class="chart-fill"
              :style="{ width: `${(item.value / maxApplication) * 100}%` }"
            ></div>
          </div>
          <span class="chart-value">{{ item.value }}</span>
        </div>
      </div>
    </div>

    <div class="card">
      <h2>报修工单状态</h2>
      <div class="chart-list">
        <div v-for="item in orderBars" :key="item.label" class="chart-row">
          <span class="chart-label">{{ item.label }}</span>
          <div class="chart-track">
            <div class="chart-fill" :style="{ width: `${(item.value / maxOrder) * 100}%` }"></div>
          </div>
          <span class="chart-value">{{ item.value }}</span>
        </div>
      </div>
    </div>
  </div>
</template>
