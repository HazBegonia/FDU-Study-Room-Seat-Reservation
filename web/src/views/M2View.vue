<script setup lang="ts">
import Icon from '../components/Icon.vue'
import { computed, onMounted, reactive, ref } from 'vue'

import { dApi, errorMessage, m2Api } from '../lib/http'
import { formatTime, localDateTime, today, toIso } from '../lib/format'
import { useAuthStore } from '../stores/auth'

interface Space {
  id: number
  code: string
  name: string
}

interface Step {
  step_no: number
  approver_role: string
  decision: string
  comment: string | null
}

interface Application {
  id: number
  applicant_id: number
  space_id: number
  start_at: string
  end_at: string
  purpose: string
  status: string
  current_step: number
  steps: Step[]
}

const auth = useAuthStore()
const spaces = ref<Space[]>([])
const applications = ref<Application[]>([])
const pending = ref<Application[]>([])
const allApplications = ref<Application[]>([])
const reviewed = ref<Application[]>([])
const error = ref('')
const message = ref('')

const form = reactive({
  spaceId: 0,
  date: today(),
  startHour: 14,
  endHour: 16,
  purpose: '小组讨论',
  expectedPeople: 20,
})

const canApply = computed(() => auth.roles.has('student'))

const canApprove = computed(
  () => auth.roles.has('room_admin') || auth.roles.has('super_admin'),
)

const canViewAll = computed(
  () => auth.roles.has('operations_admin') || auth.roles.has('super_admin'),
)

function canCancel(application: Application) {
  if (application.status === 'APPROVED') {
    return auth.roles.has('room_admin') || auth.roles.has('super_admin')
  }
  if (application.status === 'PENDING') {
    return (
      application.applicant_id === auth.user?.id || auth.roles.has('super_admin')
    )
  }
  return false
}

const statusLabels: Record<string, string> = {
  PENDING: '待审批',
  APPROVED: '已批准',
  REJECTED: '已驳回',
  EXPIRED: '已过期',
  CANCELLED: '已撤销',
}

function params() {
  return {
    start_at: toIso(localDateTime(form.date, form.startHour)),
    end_at: toIso(localDateTime(form.date, form.endHour)),
  }
}

async function loadSpaces() {
  const response = await dApi.get('/api/v1/spaces', { params: { page_size: 100 } })
  spaces.value = response.data.items
  if (!form.spaceId && spaces.value.length > 0) form.spaceId = spaces.value[0].id
}

async function loadApplications() {
  if (canApply.value) {
    const response = await m2Api.get('/api/v1/applications/me', { params: { page_size: 100 } })
    applications.value = response.data.items
  }
  if (canApprove.value) {
    const [pendingResponse, reviewedResponse] = await Promise.all([
      m2Api.get('/api/v1/applications/pending', { params: { page_size: 100 } }),
      m2Api.get('/api/v1/applications/reviewed', { params: { page_size: 100 } }),
    ])
    pending.value = pendingResponse.data.items
    reviewed.value = reviewedResponse.data.items
  }
  if (canViewAll.value) {
    const allResponse = await m2Api.get('/api/v1/applications', {
      params: { page_size: 100 },
    })
    allApplications.value = allResponse.data.items
  }
}

async function createApplication() {
  error.value = ''
  message.value = ''
  try {
    await m2Api.post('/api/v1/applications', {
      space_id: form.spaceId,
      ...params(),
      purpose: form.purpose,
      expected_people: form.expectedPeople,
    })
    message.value = '申请已提交'
    await loadApplications()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function decide(application: Application, decision: 'approve' | 'reject') {
  error.value = ''
  try {
    const comment = window.prompt('审批意见（可留空）') ?? ''
    await m2Api.post(`/api/v1/applications/${application.id}/${decision}`, { comment })
    message.value = decision === 'approve' ? '已批准' : '已驳回'
    await loadApplications()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function cancel(application: Application) {
  error.value = ''
  try {
    await m2Api.post(`/api/v1/applications/${application.id}/cancel`)
    message.value = '申请已撤销'
    await loadApplications()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

onMounted(async () => {
  try {
    if (canApply.value) {
      await loadSpaces()
    }
    await loadApplications()
  } catch (err) {
    error.value = errorMessage(err)
  }
})
</script>

<template>
  <div>
    <template v-if="canApply">
    <div class="card">
      <h2><Icon name="m2" />提交整教室申请</h2>
      <div class="row room-form">
        <label class="field">
          空间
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
          用途
          <input v-model="form.purpose" placeholder="例如：小组研讨" />
        </label>
        <label class="field">
          人数
          <input v-model.number="form.expectedPeople" type="number" min="1" />
        </label>
        <button @click="createApplication">提交申请</button>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <p v-if="message" class="success">{{ message }}</p>
    </div>

    <div class="card">
      <h2>我的申请</h2>
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>时间</th>
            <th>用途</th>
            <th>状态</th>
            <th>审批进度</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="application in applications" :key="application.id">
            <td>{{ application.id }}</td>
            <td>{{ formatTime(application.start_at) }} - {{ formatTime(application.end_at) }}</td>
            <td>{{ application.purpose }}</td>
            <td>
              <span class="badge" :class="{ success: application.status === 'APPROVED', danger: application.status === 'REJECTED' }">
                {{ statusLabels[application.status] ?? application.status }}
              </span>
            </td>
            <td>
              <span v-for="step in application.steps" :key="step.step_no" class="badge" style="margin-right: 0.3rem">
                {{ step.step_no }}. {{ step.approver_role }} / {{ step.decision }}
              </span>
            </td>
            <td>
              <button
                v-if="canCancel(application)"
                class="secondary"
                @click="cancel(application)"
              >
                撤销
              </button>
            </td>
          </tr>
          <tr v-if="applications.length === 0">
            <td colspan="6" class="hint">暂无申请</td>
          </tr>
        </tbody>
      </table>
    </div>

    </template>

    <div v-if="canViewAll" class="card">
      <h2>全部申请</h2>
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>申请人</th>
            <th>空间</th>
            <th>时间</th>
            <th>用途</th>
            <th>状态</th>
            <th>审批进度</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="application in allApplications" :key="application.id">
            <td>{{ application.id }}</td>
            <td>{{ application.applicant_id }}</td>
            <td>{{ application.space_id }}</td>
            <td>{{ formatTime(application.start_at) }} - {{ formatTime(application.end_at) }}</td>
            <td>{{ application.purpose }}</td>
            <td>
              <span class="badge" :class="{ success: application.status === 'APPROVED', danger: application.status === 'REJECTED' }">
                {{ statusLabels[application.status] ?? application.status }}
              </span>
            </td>
            <td>
              <span v-for="step in application.steps" :key="step.step_no" class="badge" style="margin-right: 0.3rem">
                {{ step.step_no }}. {{ step.approver_role }} / {{ step.decision }}
              </span>
            </td>
          </tr>
          <tr v-if="allApplications.length === 0">
            <td colspan="7" class="hint">暂无申请</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="canApprove" class="card">
      <h2>我的审批</h2>
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>申请人</th>
            <th>空间</th>
            <th>时间</th>
            <th>用途</th>
            <th>状态</th>
            <th>审批进度</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="application in reviewed" :key="application.id">
            <td>{{ application.id }}</td>
            <td>{{ application.applicant_id }}</td>
            <td>{{ application.space_id }}</td>
            <td>{{ formatTime(application.start_at) }} - {{ formatTime(application.end_at) }}</td>
            <td>{{ application.purpose }}</td>
            <td>
              <span class="badge" :class="{ success: application.status === 'APPROVED', danger: application.status === 'REJECTED' }">
                {{ statusLabels[application.status] ?? application.status }}
              </span>
            </td>
            <td>
              <span v-for="step in application.steps" :key="step.step_no" class="badge" style="margin-right: 0.3rem">
                {{ step.step_no }}. {{ step.approver_role }} / {{ step.decision }}
              </span>
            </td>
          </tr>
          <tr v-if="reviewed.length === 0">
            <td colspan="7" class="hint">还没有审批记录</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="canApprove" class="card">
      <h2>待我审批</h2>
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>空间</th>
            <th>时间</th>
            <th>用途</th>
            <th>当前步骤</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="application in pending" :key="application.id">
            <td>{{ application.id }}</td>
            <td>{{ application.space_id }}</td>
            <td>{{ formatTime(application.start_at) }} - {{ formatTime(application.end_at) }}</td>
            <td>{{ application.purpose }}</td>
            <td>{{ application.current_step }}</td>
            <td>
              <div class="actions">
                <button @click="decide(application, 'approve')">批准</button>
                <button class="danger" @click="decide(application, 'reject')">驳回</button>
              </div>
            </td>
          </tr>
          <tr v-if="pending.length === 0">
            <td colspan="6" class="hint">没有待审批申请</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
