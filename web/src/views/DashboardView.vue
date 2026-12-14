<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { dApi, errorMessage, m1Api, m2Api, m3Api } from '../lib/http'
import { endOfDayIso, localDateTime, today, toIso } from '../lib/format'
import Icon from '../components/Icon.vue'

interface SpaceStat {
  space_id: number
  bookings: number
  violations: number
}

interface Space {
  id: number
  name: string
}

interface Application {
  status: string
}

interface Order {
  status: string
}

interface ChartItem {
  key: string
  label: string
  value: number
  color: string
}

const spaces = ref<SpaceStat[]>([])
const spacesCatalog = ref<Space[]>([])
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

const applicationColors: Record<string, string> = {
  PENDING: '#5954e7',
  APPROVED: '#15b89b',
  REJECTED: '#ed527e',
  EXPIRED: '#ffb34a',
  CANCELLED: '#a8b2ce',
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

const orderColors: Record<string, string> = {
  REPORTED: '#5954e7',
  ASSIGNED: '#4099ef',
  IN_PROGRESS: '#ffb34a',
  COMPLETED: '#b682f4',
  ACCEPTED: '#15b89b',
  RATED: '#157a83',
  CANCELLED: '#a8b2ce',
}

function dateOffset(days: number): string {
  const value = new Date()
  value.setDate(value.getDate() + days)
  return value.toISOString().slice(0, 10)
}

function spaceLabel(id: number): string {
  return spacesCatalog.value.find((space) => space.id === id)?.name ?? `空间 ${id}`
}

function donutGradient(items: ChartItem[]): string {
  const visible = items.filter((item) => item.value > 0)
  const total = visible.reduce((sum, item) => sum + item.value, 0)
  if (total === 0) return '#edf0fc'
  let accumulated = 0
  const parts = visible.map((item) => {
    const start = (accumulated / total) * 100
    accumulated += item.value
    const end = (accumulated / total) * 100
    return `${item.color} ${start}% ${end}%`
  })
  return `conic-gradient(${parts.join(', ')})`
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
  spaces.value.map((item) => ({ label: spaceLabel(item.space_id), value: item.bookings })),
)
const maxSpace = computed(() => Math.max(1, ...spaceBars.value.map((item) => item.value)))

const applicationBars = computed<ChartItem[]>(() =>
  Object.entries(applicationLabels).map(([status, label]) => ({
    key: status,
    label,
    color: applicationColors[status],
    value: applications.value.filter((item) => item.status === status).length,
  })),
)

const orderBars = computed<ChartItem[]>(() =>
  Object.entries(orderLabels).map(([status, label]) => ({
    key: status,
    label,
    color: orderColors[status],
    value: orders.value.filter((item) => item.status === status).length,
  })),
)

const applicationDonut = computed(() => donutGradient(applicationBars.value))
const orderDonut = computed(() => donutGradient(orderBars.value))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [statsResponse, applicationsResponse, ordersResponse, spacesResponse] =
      await Promise.all([
        m1Api.get('/api/v1/admin/stats', {
          params: {
            from: toIso(localDateTime(from.value, 0)),
            to: endOfDayIso(to.value),
          },
        }),
        m2Api.get('/api/v1/applications', { params: { page_size: 100 } }),
        m3Api.get('/api/v1/orders', { params: { page_size: 100 } }),
        dApi.get('/api/v1/spaces', { params: { page_size: 100 } }),
      ])
    spaces.value = statsResponse.data.spaces
    applications.value = applicationsResponse.data.items
    orders.value = ordersResponse.data.items
    spacesCatalog.value = spacesResponse.data.items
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
      <h2><Icon name="calendar" />预约统计时段</h2>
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
      </div>
      <p v-if="error" class="error">{{ error }}</p>
    </div>

    <div class="stat-strip">
      <div class="stat-cell">
        <Icon name="calendar" />
        <span>预约总数</span>
        <strong>{{ totalBookings }}</strong>
      </div>
      <div class="stat-cell">
        <Icon name="alert" />
        <span>违约记录</span>
        <strong>{{ totalViolations }}</strong>
      </div>
      <div class="stat-cell">
        <Icon name="m2" />
        <span>待审批申请</span>
        <strong>{{ pendingApplications }}</strong>
      </div>
      <div class="stat-cell">
        <Icon name="m3" />
        <span>未完结工单</span>
        <strong>{{ openOrders }}</strong>
      </div>
    </div>

    <div class="card">
      <h2>各空间预约量</h2>
      <div v-if="spaceBars.length === 0" class="hint">该时段没有预约数据。</div>
      <div v-else class="vchart">
        <div v-for="item in spaceBars" :key="item.label" class="vbar">
          <span class="vbar-value">{{ item.value }}</span>
          <div class="vbar-track">
            <div
              class="vbar-fill"
              :style="{ height: `${(item.value / maxSpace) * 100}%` }"
            ></div>
          </div>
          <span class="vbar-label">{{ item.label }}</span>
        </div>
      </div>
    </div>

    <div class="dashboard-grid">
      <div class="card">
        <h2>整教室申请状态</h2>
        <div class="donut-wrap">
          <div class="donut" :style="{ background: applicationDonut }">
            <strong>{{ applications.length }}<small>份申请</small></strong>
          </div>
          <ul class="legend">
            <li v-for="item in applicationBars" :key="item.key">
              <span class="legend-dot" :style="{ background: item.color }"></span>
              <span>{{ item.label }}</span>
              <strong>{{ item.value }}</strong>
            </li>
          </ul>
        </div>
      </div>

      <div class="card">
        <h2>报修工单状态</h2>
        <div class="donut-wrap">
          <div class="donut" :style="{ background: orderDonut }">
            <strong>{{ orders.length }}<small>张工单</small></strong>
          </div>
          <ul class="legend">
            <li v-for="item in orderBars" :key="item.key">
              <span class="legend-dot" :style="{ background: item.color }"></span>
              <span>{{ item.label }}</span>
              <strong>{{ item.value }}</strong>
            </li>
          </ul>
        </div>
      </div>
    </div>
  </div>
</template>
