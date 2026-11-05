<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import { socketLabel } from '../lib/format'
import { dApi, errorMessage } from '../lib/http'

interface Space {
  id: number
  code: string
  name: string
  department_id: number | null
  category: string
  status: string
  version: number
}

interface Seat {
  id: number
  space_id: number
  code: string
  socket_types: string[]
  status: string
  version: number
}

interface Department {
  id: number
  code: string
  name: string
}

interface OpenRule {
  weekday: number
  open_time: string
  close_time: string
  valid_from: string | null
  valid_to: string | null
}

interface OpenException {
  date: string
  is_closed: boolean
  open_time: string | null
  close_time: string | null
}

const spaces = ref<Space[]>([])
const departments = ref<Department[]>([])
const seats = ref<Seat[]>([])
const rules = ref<OpenRule[]>([])
const exceptions = ref<OpenException[]>([])
const selectedSpaceId = ref(0)
const error = ref('')
const message = ref('')

const spaceForm = reactive({
  code: '',
  name: '',
  category: 'public',
  departmentId: '',
})

const seatForm = reactive({
  code: '',
  seatType: 'ordinary',
})

const selectedSpace = () => spaces.value.find((space) => space.id === selectedSpaceId.value)

function departmentName(departmentId: number | null) {
  if (departmentId === null) return '-'
  return (
    departments.value.find((item) => item.id === departmentId)?.name ??
    `院系 ${departmentId}`
  )
}

async function loadDepartments() {
  const response = await dApi.get('/api/v1/departments')
  departments.value = response.data
}

async function loadSpaces() {
  const response = await dApi.get('/api/v1/spaces', { params: { page_size: 100 } })
  spaces.value = response.data.items
  if (!spaces.value.some((space) => space.id === selectedSpaceId.value)) {
    selectedSpaceId.value = spaces.value[0]?.id ?? 0
  }
  if (selectedSpaceId.value) {
    await Promise.all([loadSeats(), loadRules()])
  }
}

async function loadSeats() {
  if (!selectedSpaceId.value) {
    seats.value = []
    return
  }
  const response = await dApi.get(
    `/api/v1/spaces/${selectedSpaceId.value}/seats`,
    { params: { page_size: 100 } },
  )
  seats.value = response.data.items
}

async function loadRules() {
  if (!selectedSpaceId.value) {
    rules.value = []
    exceptions.value = []
    return
  }
  const response = await dApi.get(
    `/api/v1/spaces/${selectedSpaceId.value}/open-rules`,
  )
  rules.value = response.data.rules
  exceptions.value = response.data.exceptions
}

async function selectSpace(space: Space) {
  selectedSpaceId.value = space.id
  error.value = ''
  seats.value = []
  try {
    await Promise.all([loadSeats(), loadRules()])
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function createSpace() {
  error.value = ''
  message.value = ''
  if (!spaceForm.code.trim() || !spaceForm.name.trim()) {
    error.value = '请填写空间编号和名称'
    return
  }
  try {
    await dApi.post('/api/v1/spaces', {
      code: spaceForm.code.trim(),
      name: spaceForm.name.trim(),
      category: spaceForm.category,
      department_id: spaceForm.departmentId
        ? Number(spaceForm.departmentId)
        : null,
    })
    message.value = `已创建空间 ${spaceForm.code}`
    spaceForm.code = ''
    spaceForm.name = ''
    spaceForm.category = 'public'
    spaceForm.departmentId = ''
    await loadSpaces()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function toggleSpaceStatus(space: Space) {
  const next = space.status === 'ENABLED' ? 'DISABLED' : 'ENABLED'
  if (!window.confirm(`确定${next === 'DISABLED' ? '停用' : '启用'}空间 ${space.name} 吗？`)) {
    return
  }
  try {
    await dApi.patch(`/api/v1/spaces/${space.id}`, {
      status: next,
      version: space.version,
    })
    message.value = '空间状态已更新'
    await loadSpaces()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function renameSpace(space: Space) {
  const name = window.prompt('新的空间名称', space.name)?.trim()
  if (!name || name === space.name) return
  try {
    await dApi.patch(`/api/v1/spaces/${space.id}`, {
      name,
      version: space.version,
    })
    message.value = '空间名称已更新'
    await loadSpaces()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function createSeat() {
  error.value = ''
  message.value = ''
  if (!selectedSpaceId.value) {
    error.value = '请先选择空间'
    return
  }
  if (!seatForm.code.trim()) {
    error.value = '请填写座位编号'
    return
  }
  const socketTypes =
    seatForm.seatType === 'both'
      ? ['fixed', 'rail']
      : seatForm.seatType === 'ordinary'
        ? []
        : [seatForm.seatType]
  try {
    await dApi.post(`/api/v1/spaces/${selectedSpaceId.value}/seats`, {
      code: seatForm.code.trim(),
      socket_types: socketTypes,
    })
    message.value = `已创建座位 ${seatForm.code}`
    seatForm.code = ''
    seatForm.seatType = 'ordinary'
    await loadSeats()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function toggleSeatStatus(seat: Seat) {
  const next = seat.status === 'ENABLED' ? 'DISABLED' : 'ENABLED'
  if (!window.confirm(`确定${next === 'DISABLED' ? '停用' : '启用'}座位 ${seat.code} 吗？`)) {
    return
  }
  try {
    await dApi.patch(`/api/v1/seats/${seat.id}`, {
      status: next,
      version: seat.version,
    })
    message.value = '座位状态已更新'
    await loadSeats()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

function addRule() {
  rules.value.push({
    weekday: 1,
    open_time: '08:00',
    close_time: '22:00',
    valid_from: null,
    valid_to: null,
  })
}

function removeRule(index: number) {
  rules.value.splice(index, 1)
}

function addException() {
  exceptions.value.push({
    date: new Date().toISOString().slice(0, 10),
    is_closed: true,
    open_time: null,
    close_time: null,
  })
}

function removeException(index: number) {
  exceptions.value.splice(index, 1)
}

async function saveRules() {
  error.value = ''
  message.value = ''
  if (!selectedSpaceId.value) {
    error.value = '请先选择空间'
    return
  }
  try {
    await dApi.put(`/api/v1/spaces/${selectedSpaceId.value}/open-rules`, {
      timezone: 'Asia/Shanghai',
      rules: rules.value.map((rule) => ({
        weekday: rule.weekday,
        open_time: rule.open_time,
        close_time: rule.close_time,
        valid_from: rule.valid_from || null,
        valid_to: rule.valid_to || null,
      })),
      exceptions: exceptions.value.map((item) => ({
        date: item.date,
        is_closed: item.is_closed,
        open_time: item.is_closed ? null : item.open_time || null,
        close_time: item.is_closed ? null : item.close_time || null,
      })),
    })
    message.value = '开放规则已保存'
    await loadRules()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

onMounted(async () => {
  try {
    await Promise.all([loadDepartments(), loadSpaces()])
  } catch (err) {
    error.value = errorMessage(err)
  }
})
</script>

<template>
  <p v-if="error" class="error">{{ error }}</p>
  <p v-if="message" class="success">{{ message }}</p>

  <div class="card">
    <h2>新建空间</h2>
    <div class="row">
      <label class="field">
        空间编号
        <input v-model="spaceForm.code" placeholder="例如 LIB-3F-02" />
      </label>
      <label class="field">
        空间名称
        <input v-model="spaceForm.name" placeholder="例如 图书馆三楼自习室" />
      </label>
      <label class="field">
        类型
        <select v-model="spaceForm.category">
          <option value="public">公共</option>
          <option value="department">院系</option>
        </select>
      </label>
      <label class="field">
        院系（院系空间必填）
        <select v-model="spaceForm.departmentId">
          <option value="">不指定</option>
          <option
            v-for="department in departments"
            :key="department.id"
            :value="String(department.id)"
          >
            {{ department.name }}
          </option>
        </select>
      </label>
      <button @click="createSpace">创建空间</button>
    </div>
  </div>

  <div class="card">
    <h2>空间列表</h2>
    <table>
      <thead>
        <tr>
          <th>ID</th>
          <th>编号 / 名称</th>
          <th>类型</th>
          <th>院系</th>
          <th>状态</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="space in spaces"
          :key="space.id"
          :class="{ selected: space.id === selectedSpaceId }"
        >
          <td>{{ space.id }}</td>
          <td>
            <strong>{{ space.name }}</strong>
            <div class="hint">{{ space.code }}</div>
          </td>
          <td>{{ space.category === 'department' ? '院系' : '公共' }}</td>
          <td>{{ departmentName(space.department_id) }}</td>
          <td>
            <span
              class="badge"
              :class="{ success: space.status === 'ENABLED', danger: space.status !== 'ENABLED' }"
            >
              {{ space.status === 'ENABLED' ? '启用' : '停用' }}
            </span>
          </td>
          <td>
            <button class="secondary" @click="selectSpace(space)">选择</button>
            <button class="secondary" @click="renameSpace(space)">改名</button>
            <button class="secondary" @click="toggleSpaceStatus(space)">
              {{ space.status === 'ENABLED' ? '停用' : '启用' }}
            </button>
          </td>
        </tr>
        <tr v-if="spaces.length === 0">
          <td colspan="6" class="hint">暂无空间</td>
        </tr>
      </tbody>
    </table>
  </div>

  <div v-if="selectedSpace()" class="card">
    <h2>{{ selectedSpace()?.name }} · 座位</h2>
    <div class="row">
      <label class="field">
        座位编号
        <input v-model="seatForm.code" placeholder="例如 A-05" />
      </label>
      <label class="field">
        座位类型
        <select v-model="seatForm.seatType">
          <option value="ordinary">普通座位（无插座）</option>
          <option value="fixed">固定插座</option>
          <option value="rail">移动导轨</option>
          <option value="both">固定 + 移动导轨</option>
        </select>
      </label>
      <button @click="createSeat">新增座位</button>
    </div>
    <table>
      <thead>
        <tr>
          <th>ID</th>
          <th>编号</th>
          <th>类型标记</th>
          <th>状态</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="seat in seats" :key="seat.id">
          <td>{{ seat.id }}</td>
          <td>{{ seat.code }}</td>
          <td>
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
          </td>
          <td>
            <span
              class="badge"
              :class="{ success: seat.status === 'ENABLED', danger: seat.status !== 'ENABLED' }"
            >
              {{ seat.status === 'ENABLED' ? '启用' : '停用' }}
            </span>
          </td>
          <td>
            <button class="secondary" @click="toggleSeatStatus(seat)">
              {{ seat.status === 'ENABLED' ? '停用' : '启用' }}
            </button>
          </td>
        </tr>
        <tr v-if="seats.length === 0">
          <td colspan="5" class="hint">该空间暂无座位</td>
        </tr>
      </tbody>
    </table>
  </div>

  <div v-if="selectedSpace()" class="card">
    <h2>{{ selectedSpace()?.name }} · 开放规则</h2>
    <h3>周期规则</h3>
    <table>
      <thead>
        <tr>
          <th>星期</th>
          <th>开放</th>
          <th>关闭</th>
          <th>生效日期</th>
          <th>失效日期</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(rule, index) in rules" :key="`rule-${index}`">
          <td>
            <select v-model.number="rule.weekday">
              <option v-for="day in 7" :key="day" :value="day">{{ day }}</option>
            </select>
          </td>
          <td><input v-model="rule.open_time" type="time" /></td>
          <td><input v-model="rule.close_time" type="time" /></td>
          <td><input v-model="rule.valid_from" type="date" /></td>
          <td><input v-model="rule.valid_to" type="date" /></td>
          <td><button class="danger" @click="removeRule(index)">删除</button></td>
        </tr>
        <tr v-if="rules.length === 0">
          <td colspan="6" class="hint">暂无周期规则</td>
        </tr>
      </tbody>
    </table>
    <button class="secondary" style="margin-top: 0.75rem" @click="addRule">新增周期规则</button>

    <h3 style="margin-top: 1.5rem">日期例外</h3>
    <table>
      <thead>
        <tr>
          <th>日期</th>
          <th>全天关闭</th>
          <th>开放</th>
          <th>关闭</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(item, index) in exceptions" :key="`exception-${index}`">
          <td><input v-model="item.date" type="date" /></td>
          <td><input v-model="item.is_closed" type="checkbox" /></td>
          <td>
            <input
              v-model="item.open_time"
              type="time"
              :disabled="item.is_closed"
            />
          </td>
          <td>
            <input
              v-model="item.close_time"
              type="time"
              :disabled="item.is_closed"
            />
          </td>
          <td><button class="danger" @click="removeException(index)">删除</button></td>
        </tr>
        <tr v-if="exceptions.length === 0">
          <td colspan="5" class="hint">暂无日期例外</td>
        </tr>
      </tbody>
    </table>
    <div class="row" style="margin-top: 0.75rem">
      <button class="secondary" @click="addException">新增日期例外</button>
      <button @click="saveRules">保存开放规则</button>
    </div>
  </div>
</template>
