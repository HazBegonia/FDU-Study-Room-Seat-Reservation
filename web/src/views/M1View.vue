<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'

import Icon from '../components/Icon.vue'
import { dApi, errorMessage, m1Api } from '../lib/http'
import {
  endOfDayIso,
  formatTime,
  localDateInput,
  localDateTime,
  socketLabel,
  today,
  toIso,
} from '../lib/format'
import { useAuthStore } from '../stores/auth'

interface Space {
  id: number
  code: string
  name: string
  category: string
  department_id: number | null
}

interface Department {
  id: number
  code: string
  name: string
}

interface Seat {
  id: number
  space_id: number
  code: string
  socket_types: string[]
  status: string
  bookable: boolean
}

interface Booking {
  id: number
  seat_id: number
  space_id: number
  start_at: string
  end_at: string
  status: string
  checked_in_at: string | null
}

interface CheckinCode {
  space_id: number
  code: string
  valid_date: string
}

const auth = useAuthStore()
const spaces = ref<Space[]>([])
const departments = ref<Department[]>([])
const departmentFilter = ref('')
const seats = ref<Seat[]>([])
const selectedSeatId = ref<number | null>(null)
const bookings = ref<Booking[]>([])
const error = ref('')
const message = ref('')
const loading = ref(false)
const searched = ref(false)
const checkinCodes = reactive<Record<number, string>>({})
const checkinCode = ref<CheckinCode | null>(null)

const form = reactive({
  spaceId: 0,
  date: today(),
  startHour: 10,
  endHour: 12,
  socketType: '',
})

const canManage = computed(
  () => auth.roles.has('room_admin') || auth.roles.has('super_admin'),
)

const canBook = computed(() => auth.roles.has('student'))

const canViewStats = computed(
  () =>
    auth.roles.has('room_admin') ||
    auth.roles.has('operations_admin') ||
    auth.roles.has('super_admin'),
)

const stats = ref<
  Array<{ space_id: number; bookings: number; violations: number; utilization: number }>
>([])
const seatStats = ref<
  Array<{
    seat_id: number
    space_id: number
    bookings: number
    violations: number
    utilization: number
  }>
>([])
const statsFrom = ref(today())
const statsTo = ref(today())

const selectedSpace = computed(() =>
  spaces.value.find((space) => space.id === form.spaceId),
)

const departmentOptions = computed(() => {
  if (auth.roles.has('student') && auth.user?.department_id) {
    return departments.value.filter(
      (department) => department.id === auth.user?.department_id,
    )
  }
  return departments.value
})

const selectedSeat = computed(
  () => seats.value.find((seat) => seat.id === selectedSeatId.value) ?? null,
)

function seatTypeText(seat: Seat) {
  return seat.socket_types.length
    ? seat.socket_types.map(socketLabel).join(' / ')
    : '普通座位'
}

const codeGroups = computed(() => {
  const code = checkinCode.value?.code
  return code ? `${code.slice(0, 3)} ${code.slice(3)}` : ''
})

watch(
  () => form.spaceId,
  () => {
    checkinCode.value = null
  },
)

watch(departmentFilter, async () => {
  error.value = ''
  seats.value = []
  searched.value = false
  selectedSeatId.value = null
  try {
    await loadSpaces()
  } catch (err) {
    error.value = errorMessage(err)
  }
})

const statusLabels: Record<string, string> = {
  PENDING_CHECKIN: '待签到',
  CHECKED_IN: '已签到',
  COMPLETED: '已完成',
  CANCELLED: '已取消',
  NO_SHOW: '违约',
}

function params() {
  return {
    start_at: toIso(localDateTime(form.date, form.startHour)),
    end_at: toIso(localDateTime(form.date, form.endHour)),
    socket_type: form.socketType || undefined,
  }
}

async function loadDepartments() {
  const response = await dApi.get('/api/v1/departments')
  departments.value = response.data
}

async function loadSpaces() {
  const params = departmentFilter.value
    ? { department_id: Number(departmentFilter.value) }
    : undefined
  const response = await m1Api.get('/api/v1/spaces', { params })
  spaces.value = response.data.items
  if (!spaces.value.some((space) => space.id === form.spaceId)) {
    form.spaceId = spaces.value[0]?.id ?? 0
  }
}

async function searchSeats() {
  error.value = ''
  message.value = ''
  loading.value = true
  searched.value = false
  try {
    const response = await m1Api.get(`/api/v1/spaces/${form.spaceId}/seats`, {
      params: params(),
    })
    seats.value = response.data.items
    searched.value = true
    if (!seats.value.some((seat) => seat.id === selectedSeatId.value)) {
      selectedSeatId.value = seats.value[0]?.id ?? null
    }
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}

async function loadBookings() {
  try {
    const response = await m1Api.get('/api/v1/bookings/me', { params: { page_size: 100 } })
    bookings.value = response.data.items
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function book(seat: Seat) {
  error.value = ''
  message.value = ''
  try {
    await m1Api.post('/api/v1/bookings', { seat_id: seat.id, ...params() })
    message.value = `已预约座位 ${seat.code}`
    await Promise.all([searchSeats(), loadBookings()])
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function bookSelected() {
  if (selectedSeat.value !== null) {
    await book(selectedSeat.value)
  }
}

async function cancelBooking(booking: Booking) {
  error.value = ''
  try {
    await m1Api.post(`/api/v1/bookings/${booking.id}/cancel`)
    message.value = '预约已取消'
    await Promise.all([searchSeats(), loadBookings()])
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function checkin(booking: Booking) {
  error.value = ''
  try {
    await m1Api.post(`/api/v1/bookings/${booking.id}/check-in`, {
      code: checkinCodes[booking.id] ?? '',
    })
    message.value = '签到成功'
    await loadBookings()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function loadStats() {
  error.value = ''
  const params = {
    from: toIso(localDateTime(statsFrom.value, 0)),
    to: endOfDayIso(statsTo.value),
  }
  try {
    const [spaceResponse, seatResponse] = await Promise.all([
      m1Api.get('/api/v1/admin/stats', { params }),
      m1Api.get('/api/v1/admin/seat-stats', { params }),
    ])
    stats.value = spaceResponse.data.spaces
    seatStats.value = seatResponse.data.seats
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function rebook(booking: Booking) {
  error.value = ''
  message.value = ''
  const start = new Date(booking.start_at)
  const end = new Date(booking.end_at)
  const duration = Math.max(1, Math.round((end.getTime() - start.getTime()) / 3_600_000))
  const target = new Date()
  target.setDate(target.getDate() + 1)
  form.spaceId = booking.space_id
  form.date = localDateInput(target)
  form.startHour = start.getHours()
  form.endHour = Math.min(23, start.getHours() + duration)
  try {
    await m1Api.post('/api/v1/bookings', {
      seat_id: booking.seat_id,
      start_at: toIso(localDateTime(form.date, form.startHour)),
      end_at: toIso(localDateTime(form.date, form.endHour)),
    })
    message.value = '已按明天同一时段再次预约'
    await Promise.all([loadBookings(), searchSeats()])
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function loadCheckinCode() {
  error.value = ''
  try {
    const response = await m1Api.get(`/api/v1/spaces/${form.spaceId}/checkin-code`)
    checkinCode.value = response.data
  } catch (err) {
    error.value = errorMessage(err)
  }
}

onMounted(async () => {
  try {
    if (canBook.value) {
      await Promise.all([loadDepartments(), loadSpaces(), loadBookings()])
    } else if (canManage.value) {
      await Promise.all([loadDepartments(), loadSpaces()])
    }
    if (canViewStats.value) {
      await loadStats()
    }
  } catch (err) {
    error.value = errorMessage(err)
  }
})
</script>

<template>
  <div>
    <template v-if="canBook">
    <div class="card">
      <h2><Icon name="search" />搜索可预约座位</h2>
      <div class="row seat-filters">
        <label class="field">
          院系
          <select v-model="departmentFilter">
            <option value="">全部院系</option>
            <option
              v-for="department in departmentOptions"
              :key="department.id"
              :value="String(department.id)"
            >
              {{ department.name }}
            </option>
          </select>
        </label>
        <label class="field">
          自习室
          <select v-model.number="form.spaceId">
            <option v-for="space in spaces" :key="space.id" :value="space.id">
              {{ space.name }}（{{ space.code }}）
            </option>
          </select>
        </label>
        <label class="field">
          日期
          <input v-model="form.date" type="date" />
        </label>
        <label class="field">
          开始
          <select v-model.number="form.startHour">
            <option v-for="hour in 15" :key="hour" :value="hour + 7">{{ hour + 7 }}:00</option>
          </select>
        </label>
        <label class="field">
          结束
          <select v-model.number="form.endHour">
            <option v-for="hour in 15" :key="hour" :value="hour + 7">{{ hour + 7 }}:00</option>
          </select>
        </label>
        <label class="field">
          插座
          <select v-model="form.socketType">
            <option value="">不限</option>
            <option value="fixed">固定插座</option>
            <option value="rail">移动导轨</option>
            <option value="ordinary">普通座位</option>
          </select>
        </label>
        <button :disabled="loading || !form.spaceId" @click="searchSeats">
          <Icon name="search" />{{ loading ? '搜索中…' : '搜索' }}
        </button>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <p v-if="message" class="success">{{ message }}</p>
    </div>

    <div class="card">
      <h2><Icon name="m1" />可预约座位 <span v-if="searched" class="badge">{{ seats.length }}</span></h2>
      <div v-if="searched && seats.length" class="row" style="margin-bottom: 1rem">
        <label class="field">
          座位号
          <select v-model.number="selectedSeatId">
            <option v-for="seat in seats" :key="seat.id" :value="seat.id">
              {{ seat.code }}（{{ seatTypeText(seat) }}）
            </option>
          </select>
        </label>
        <button @click="bookSelected">预约所选座位</button>
      </div>
      <div v-if="!searched || !seats.length" class="empty-seats" role="status">
        <Icon name="m1" />
        <span v-if="loading">正在查询可用座位…</span>
        <span v-else-if="searched">没有符合条件的座位，试试其他时段或自习室。</span>
        <span v-else>选择自习室和时段，点击搜索查看可用座位。</span>
      </div>
      <div v-else class="grid">
        <div v-for="seat in seats" :key="seat.id" class="seat" :class="{ selected: selectedSeatId === seat.id }">
          <strong><Icon name="m1" />{{ seat.code }}</strong>
          <div class="tag-row">
            <span v-if="seat.socket_types.length === 0" class="badge">普通座位</span>
            <span
              v-for="type in seat.socket_types"
              :key="type"
              class="badge"
            >
              {{ socketLabel(type) }}
            </span>
          </div>
          <button class="secondary" :aria-label="`预约 ${seat.code}`" @click="book(seat)">预约</button>
        </div>
      </div>
    </div>

    <div class="card">
      <h2><Icon name="calendar" />我的预约</h2>
      <table>
        <thead>
          <tr>
            <th>座位</th>
            <th>时间</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="booking in bookings" :key="booking.id">
            <td>{{ booking.seat_id }}</td>
            <td>{{ formatTime(booking.start_at) }} - {{ formatTime(booking.end_at) }}</td>
            <td>
              <span class="badge" :class="{ success: booking.status === 'CHECKED_IN', warning: booking.status === 'PENDING_CHECKIN', danger: booking.status === 'NO_SHOW' }">
                {{ statusLabels[booking.status] ?? booking.status }}
              </span>
            </td>
            <td>
              <div class="actions">
                <template v-if="booking.status === 'PENDING_CHECKIN'">
                  <input v-model="checkinCodes[booking.id]" placeholder="签到码" style="width: 6rem" />
                  <button @click="checkin(booking)">签到</button>
                  <button class="secondary" @click="cancelBooking(booking)">取消</button>
                </template>
                <button v-else-if="booking.status === 'CHECKED_IN'" class="secondary" @click="cancelBooking(booking)">
                  取消
                </button>
                <button
                  v-if="['COMPLETED', 'CANCELLED', 'NO_SHOW'].includes(booking.status)"
                  class="secondary"
                  @click="rebook(booking)"
                >
                  再次预约
                </button>
              </div>
            </td>
          </tr>
          <tr v-if="bookings.length === 0">
            <td colspan="4" class="hint">暂无预约</td>
          </tr>
        </tbody>
      </table>
    </div>

    </template>

    <div v-if="canViewStats" class="card">
      <h2>预约统计</h2>
      <div class="row">
        <label class="field">
          开始日期
          <input v-model="statsFrom" type="date" />
        </label>
        <label class="field">
          结束日期
          <input v-model="statsTo" type="date" />
        </label>
        <button class="secondary" @click="loadStats">查询</button>
      </div>
      <table style="margin-top: 1rem">
        <thead>
          <tr>
            <th>空间</th>
            <th>预约数</th>
            <th>违约数</th>
            <th>使用率</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in stats" :key="item.space_id">
            <td>{{ item.space_id }}</td>
            <td>{{ item.bookings }}</td>
            <td>{{ item.violations }}</td>
            <td>{{ (item.utilization * 100).toFixed(1) }}%</td>
          </tr>
          <tr v-if="stats.length === 0">
            <td colspan="4" class="hint">该时段暂无数据</td>
          </tr>
        </tbody>
      </table>

      <h3>座位预约统计</h3>
      <table>
        <thead>
          <tr>
            <th>座位</th>
            <th>空间</th>
            <th>预约数</th>
            <th>违约数</th>
            <th>使用率</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in seatStats" :key="item.seat_id">
            <td>{{ item.seat_id }}</td>
            <td>{{ item.space_id }}</td>
            <td>{{ item.bookings }}</td>
            <td>{{ item.violations }}</td>
            <td>{{ (item.utilization * 100).toFixed(1) }}%</td>
          </tr>
          <tr v-if="seatStats.length === 0">
            <td colspan="5" class="hint">该时段暂无数据</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="canManage" class="card">
      <h2>教室签到码</h2>
      <div class="row">
        <label class="field">
          自习室
          <select v-model.number="form.spaceId">
            <option v-for="space in spaces" :key="space.id" :value="space.id">
              {{ space.name }}（{{ space.code }}）
            </option>
          </select>
        </label>
        <button class="secondary" @click="loadCheckinCode">生成 / 刷新今日签到码</button>
      </div>

      <div class="checkin-board" :class="{ empty: !checkinCode }">
        <template v-if="checkinCode">
          <div class="checkin-space">{{ selectedSpace?.name }}</div>
          <div class="checkin-digits">{{ codeGroups }}</div>
          <div class="checkin-meta">
            {{ checkinCode.valid_date }} 有效 · 请在教室屏幕展示，学生签到需录入此码
          </div>
        </template>
        <div v-else class="checkin-empty">点击上方按钮生成今日签到码</div>
      </div>
    </div>
  </div>
</template>
