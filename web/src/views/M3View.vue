<script setup lang="ts">
import Icon from '../components/Icon.vue'
import { computed, onMounted, reactive, ref, watch } from 'vue'

import { dApi, errorMessage, m3Api } from '../lib/http'
import { useAuthStore } from '../stores/auth'

interface Space {
  id: number
  code: string
  name: string
}

interface RepairSeat {
  id: number
  code: string
}

interface OrderEvent {
  event_type: string
  created_at: string
}

interface Order {
  id: number
  reporter_id: number
  space_id: number
  seat_id: number | null
  description: string
  status: string
  priority: string
  assignee_id: number | null
  created_at: string
  events: OrderEvent[]
  rating: { score: number } | null
}

const auth = useAuthStore()
const spaces = ref<Space[]>([])
const repairSeats = ref<RepairSeat[]>([])
const myOrders = ref<Order[]>([])
const allOrders = ref<Order[]>([])
const repairStaff = ref<Array<{ id: number; display_name: string }>>([])
const assigneeChoices = reactive<Record<number, number>>({})
const error = ref('')
const message = ref('')

const form = reactive({
  spaceId: 0,
  seatId: null as number | null,
  description: '',
  priority: 'NORMAL',
})

const isStaff = computed(
  () => auth.roles.has('repair_staff') || auth.roles.has('super_admin'),
)
const isAdmin = computed(() => auth.roles.has('super_admin'))

const canReport = computed(() => auth.roles.has('student'))

const canViewAll = computed(
  () =>
    auth.roles.has('repair_staff') ||
    auth.roles.has('operations_admin') ||
    auth.roles.has('super_admin'),
)

const myAssignments = computed(() =>
  allOrders.value.filter(
    (order) =>
      order.assignee_id === auth.user?.id &&
      !['ACCEPTED', 'RATED', 'CANCELLED'].includes(order.status),
  ),
)

const statusLabels: Record<string, string> = {
  REPORTED: '待派单',
  ASSIGNED: '已派单',
  IN_PROGRESS: '维修中',
  COMPLETED: '待验收',
  ACCEPTED: '已验收',
  RATED: '已评价',
  CANCELLED: '已取消',
}

async function loadSpaces() {
  const response = await dApi.get('/api/v1/spaces', { params: { page_size: 100 } })
  spaces.value = response.data.items
  if (!form.spaceId && spaces.value.length > 0) form.spaceId = spaces.value[0].id
}

async function loadRepairStaff() {
  const response = await dApi.get('/api/v1/users', { params: { page_size: 100 } })
  repairStaff.value = response.data.items
    .filter((user: { roles?: Array<{ code: string }> }) =>
      user.roles?.some((role) => role.code === 'repair_staff'),
    )
    .map((user: { id: number; display_name: string }) => ({
      id: user.id,
      display_name: user.display_name,
    }))
}

async function loadRepairSeats(spaceId: number) {
  const response = await dApi.get(`/api/v1/spaces/${spaceId}/seats`, {
    params: { page_size: 100 },
  })
  repairSeats.value = response.data.items.map((seat: { id: number; code: string }) => ({
    id: seat.id,
    code: seat.code,
  }))
}

watch(
  () => form.spaceId,
  (spaceId) => {
    form.seatId = null
    if (spaceId) {
      loadRepairSeats(spaceId).catch((err) => {
        error.value = errorMessage(err)
      })
    } else {
      repairSeats.value = []
    }
  },
)

async function loadOrders() {
  if (canReport.value) {
    const my = await m3Api.get('/api/v1/orders/me', { params: { page_size: 100 } })
    myOrders.value = my.data.items
  }
  if (canViewAll.value) {
    const all = await m3Api.get('/api/v1/orders', { params: { page_size: 100 } })
    allOrders.value = all.data.items
    for (const order of allOrders.value) {
      if (
        order.status === 'REPORTED' &&
        !assigneeChoices[order.id] &&
        repairStaff.value.length > 0
      ) {
        assigneeChoices[order.id] = repairStaff.value[0].id
      }
    }
  }
}

async function createOrder() {
  error.value = ''
  message.value = ''
  try {
    await m3Api.post('/api/v1/orders', {
      space_id: form.spaceId,
      seat_id: form.seatId,
      description: form.description,
      priority: form.priority,
    })
    message.value = '工单已提交'
    form.description = ''
    await loadOrders()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function act(order: Order, action: string, body: Record<string, unknown> = {}) {
  error.value = ''
  try {
    await m3Api.post(`/api/v1/orders/${order.id}/${action}`, body)
    message.value = '操作成功'
    await loadOrders()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function assign(order: Order) {
  const assigneeId = assigneeChoices[order.id]
  if (!assigneeId) {
    error.value = '没有可派单的维修人员'
    return
  }
  await act(order, 'assign', { assignee_id: assigneeId })
}

async function complete(order: Order) {
  const note = window.prompt('完工说明（可留空）') ?? ''
  await act(order, 'complete', { note })
}

async function accept(order: Order) {
  const comment = window.prompt('验收意见（可留空）') ?? ''
  await act(order, 'accept', { comment })
}

async function rate(order: Order) {
  const value = window.prompt('评分 1-5')
  if (!value) return
  await act(order, 'rate', { score: Number(value) })
}

function canStart(order: Order) {
  return order.status === 'ASSIGNED' && order.assignee_id === auth.user?.id
}

function canComplete(order: Order) {
  return order.status === 'IN_PROGRESS' && order.assignee_id === auth.user?.id
}

function canAccept(order: Order) {
  return (
    order.status === 'COMPLETED' &&
    (order.reporter_id === auth.user?.id || isAdmin.value)
  )
}

function canRate(order: Order) {
  return order.status === 'ACCEPTED' && order.reporter_id === auth.user?.id
}

function canCancel(order: Order) {
  if (['ACCEPTED', 'RATED', 'CANCELLED'].includes(order.status)) return false
  return isAdmin.value || (order.reporter_id === auth.user?.id && order.status === 'REPORTED')
}

onMounted(async () => {
  try {
    if (canReport.value) {
      await loadSpaces()
    }
    if (isAdmin.value) {
      await loadRepairStaff()
    }
    await loadOrders()
  } catch (err) {
    error.value = errorMessage(err)
  }
})
</script>

<template>
  <div>
    <template v-if="canReport">
    <div class="card">
      <h2><Icon name="m3" />上报故障</h2>
      <div class="row repair-form">
        <label class="field">
          空间
          <select v-model.number="form.spaceId">
            <option v-for="space in spaces" :key="space.id" :value="space.id">
              {{ space.name }}（{{ space.code }}）
            </option>
          </select>
        </label>
        <label class="field">
          座位（可选）
          <select v-model.number="form.seatId">
            <option :value="null">不指定座位</option>
            <option v-for="seat in repairSeats" :key="seat.id" :value="seat.id">
              {{ seat.code }}
            </option>
          </select>
        </label>
        <label class="field">
          故障描述
          <input v-model="form.description" placeholder="例如：插座无法通电" />
        </label>
        <label class="field">
          优先级
          <select v-model="form.priority">
            <option value="LOW">低</option>
            <option value="NORMAL">普通</option>
            <option value="HIGH">高</option>
          </select>
        </label>
        <button @click="createOrder">提交工单</button>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <p v-if="message" class="success">{{ message }}</p>
    </div>

    <div class="card">
      <h2>我的工单</h2>
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>描述</th>
            <th>状态</th>
            <th>维修人</th>
            <th>最近事件</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="order in myOrders" :key="order.id">
            <td>{{ order.id }}</td>
            <td>{{ order.description }}</td>
            <td>
              <span class="badge" :class="{ success: order.status === 'ACCEPTED' || order.status === 'RATED', warning: order.status === 'IN_PROGRESS' }">
                {{ statusLabels[order.status] ?? order.status }}
              </span>
            </td>
            <td>{{ order.assignee_id ?? '-' }}</td>
            <td>{{ order.events.at(-1)?.event_type ?? '-' }}</td>
            <td>
              <div class="actions">
                <button v-if="canAccept(order)" @click="accept(order)">验收</button>
                <button v-if="canRate(order)" class="secondary" @click="rate(order)">评价</button>
                <button v-if="canCancel(order)" class="danger" @click="act(order, 'cancel')">取消</button>
              </div>
            </td>
          </tr>
          <tr v-if="myOrders.length === 0">
            <td colspan="6" class="hint">暂无工单</td>
          </tr>
        </tbody>
      </table>
    </div>

    </template>

    <div v-if="auth.roles.has('repair_staff')" class="card">
      <h2>我的接单</h2>
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>上报人</th>
            <th>描述</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="order in myAssignments" :key="order.id">
            <td>{{ order.id }}</td>
            <td>{{ order.reporter_id }}</td>
            <td>{{ order.description }}</td>
            <td>
              <span class="badge" :class="{ warning: order.status === 'IN_PROGRESS' }">
                {{ statusLabels[order.status] ?? order.status }}
              </span>
            </td>
            <td>
              <div class="actions">
                <button v-if="canStart(order)" @click="act(order, 'start')">开始维修</button>
                <button v-if="canComplete(order)" class="secondary" @click="complete(order)">
                  提交完工
                </button>
              </div>
            </td>
          </tr>
          <tr v-if="myAssignments.length === 0">
            <td colspan="5" class="hint">当前没有派给你的工单</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="canViewAll" class="card">
      <h2>全部工单</h2>
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>上报人</th>
            <th>描述</th>
            <th>状态</th>
            <th>维修人</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="order in allOrders" :key="order.id">
            <td>{{ order.id }}</td>
            <td>{{ order.reporter_id }}</td>
            <td>{{ order.description }}</td>
            <td>
              <span class="badge" :class="{ success: order.status === 'ACCEPTED' || order.status === 'RATED', warning: order.status === 'IN_PROGRESS' }">
                {{ statusLabels[order.status] ?? order.status }}
              </span>
            </td>
            <td>{{ order.assignee_id ?? '-' }}</td>
            <td>
              <div class="actions">
                <template v-if="isAdmin && order.status === 'REPORTED'">
                  <select v-model.number="assigneeChoices[order.id]" class="assign-select">
                    <option v-for="staff in repairStaff" :key="staff.id" :value="staff.id">
                      {{ staff.display_name }}（{{ staff.id }}）
                    </option>
                  </select>
                  <button @click="assign(order)">派单</button>
                </template>
                <button v-if="canStart(order)" @click="act(order, 'start')">开始维修</button>
                <button v-if="canComplete(order)" class="secondary" @click="complete(order)">提交完工</button>
                <button v-if="isAdmin && order.status === 'COMPLETED'" @click="accept(order)">
                  验收
                </button>
                <button v-if="canCancel(order)" class="danger" @click="act(order, 'cancel')">取消</button>
              </div>
            </td>
          </tr>
          <tr v-if="allOrders.length === 0">
            <td colspan="6" class="hint">暂无工单</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
