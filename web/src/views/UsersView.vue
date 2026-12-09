<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { formatTime } from '../lib/format'
import { dApi, errorMessage } from '../lib/http'
import { roleLabel } from '../lib/roles'
import { useAuthStore } from '../stores/auth'

interface RoleSummary {
  id: number
  code: string
  name: string
}

interface User {
  id: number
  username: string
  display_name: string
  department_id: number | null
  status: string
  roles: RoleSummary[]
}

interface Role {
  id: number
  code: string
  name: string
}

interface Department {
  id: number
  code: string
  name: string
}

interface RegistrationRequest {
  id: number
  username: string
  display_name: string
  department_id: number | null
  department_name: string | null
  status: string
  review_note: string | null
  created_at: string
  reviewed_at: string | null
}

const auth = useAuthStore()
const users = ref<User[]>([])
const roles = ref<Role[]>([])
const departments = ref<Department[]>([])
const registrations = ref<RegistrationRequest[]>([])
const registrationTotal = ref(0)
const registrationPage = ref(1)
const registrationPageSize = 20
const registrationPages = computed(() =>
  Math.max(1, Math.ceil(registrationTotal.value / registrationPageSize)),
)
const rejectingId = ref<number | null>(null)
const rejectReason = ref('')
const error = ref('')
const message = ref('')

const createForm = reactive({
  username: '',
  password: '',
  displayName: '',
  departmentId: '',
})

const assignForm = reactive({
  userId: '',
  roleId: '',
})

const currentUserId = computed(() => auth.user?.id)

async function loadUsers() {
  try {
    const response = await dApi.get('/api/v1/users', {
      params: { page_size: 100 },
    })
    users.value = response.data.items
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function loadRoles() {
  try {
    const response = await dApi.get('/api/v1/roles')
    roles.value = response.data
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function loadDepartments() {
  try {
    const response = await dApi.get('/api/v1/departments')
    departments.value = response.data
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function loadRegistrations() {
  try {
    const response = await dApi.get('/api/v1/registrations', {
      params: {
        status: 'PENDING',
        page: registrationPage.value,
        page_size: registrationPageSize,
      },
    })
    registrations.value = response.data.items
    registrationTotal.value = response.data.total
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function refreshRegistrations() {
  await loadRegistrations()
  if (registrations.value.length === 0 && registrationPage.value > 1) {
    registrationPage.value -= 1
    await loadRegistrations()
  }
}

async function changeRegistrationPage(delta: number) {
  const next = registrationPage.value + delta
  if (next < 1 || next > registrationPages.value) return
  registrationPage.value = next
  await loadRegistrations()
}

onMounted(async () => {
  await Promise.all([loadUsers(), loadRoles(), loadDepartments(), loadRegistrations()])
})

function departmentName(departmentId: number | null) {
  if (departmentId === null) return '-'
  return (
    departments.value.find((item) => item.id === departmentId)?.name ??
    `院系 ${departmentId}`
  )
}

async function createUser() {
  error.value = ''
  message.value = ''
  if (createForm.username.trim().length < 3) {
    error.value = '用户名至少 3 位'
    return
  }
  if (createForm.password.length < 8) {
    error.value = '密码至少 8 位'
    return
  }
  if (!createForm.displayName.trim()) {
    error.value = '请填写显示名称'
    return
  }
  try {
    await dApi.post('/api/v1/users', {
      username: createForm.username.trim(),
      password: createForm.password,
      display_name: createForm.displayName.trim(),
      department_id: createForm.departmentId
        ? Number(createForm.departmentId)
        : null,
    })
    message.value = `已创建账号 ${createForm.username}`
    createForm.username = ''
    createForm.password = ''
    createForm.displayName = ''
    createForm.departmentId = ''
    await loadUsers()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function toggleStatus(user: User) {
  const next = user.status === 'ENABLED' ? 'DISABLED' : 'ENABLED'
  const verb = next === 'DISABLED' ? '停用' : '启用'
  if (!window.confirm(`确定${verb}账号 ${user.username} 吗？`)) return
  error.value = ''
  message.value = ''
  try {
    await dApi.patch(`/api/v1/users/${user.id}`, { status: next })
    message.value = `已${verb}账号 ${user.username}`
    await loadUsers()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function approveRegistration(item: RegistrationRequest) {
  if (!window.confirm(`通过 ${item.display_name}（${item.username}）的注册申请？`)) return
  error.value = ''
  message.value = ''
  try {
    await dApi.post(`/api/v1/registrations/${item.id}/approve`, {
      note: '管理员审核通过',
    })
    message.value = `已通过 ${item.username} 的注册申请，账号已启用`
    await Promise.all([loadUsers(), refreshRegistrations()])
  } catch (err) {
    error.value = errorMessage(err)
  }
}

function beginReject(item: RegistrationRequest) {
  rejectingId.value = item.id
  rejectReason.value = ''
  error.value = ''
  message.value = ''
}

function cancelReject() {
  rejectingId.value = null
  rejectReason.value = ''
}

async function submitReject(item: RegistrationRequest) {
  const reason = rejectReason.value.trim()
  if (reason.length < 2) {
    error.value = '请填写驳回原因（至少 2 个字）'
    return
  }
  error.value = ''
  message.value = ''
  try {
    await dApi.post(`/api/v1/registrations/${item.id}/reject`, { reason })
    message.value = `已驳回 ${item.username} 的注册申请`
    rejectingId.value = null
    rejectReason.value = ''
    await refreshRegistrations()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function assignRole() {
  error.value = ''
  message.value = ''
  if (!assignForm.userId || !assignForm.roleId) {
    error.value = '请选择用户和角色'
    return
  }
  try {
    await dApi.post(`/api/v1/users/${assignForm.userId}/roles`, {
      role_id: Number(assignForm.roleId),
      scope_type: 'global',
      scope_id: null,
    })
    message.value = '角色已分配'
    assignForm.userId = ''
    assignForm.roleId = ''
    await loadUsers()
  } catch (err) {
    error.value = errorMessage(err)
  }
}
</script>

<template>
  <p v-if="error" class="error">{{ error }}</p>
  <p v-if="message" class="success">{{ message }}</p>

  <div class="card">
    <h2>创建账号</h2>
    <div class="row">
      <label class="field">
        用户名
        <input v-model="createForm.username" autocomplete="off" placeholder="至少 3 位" />
      </label>
      <label class="field">
        初始密码
        <input
          v-model="createForm.password"
          type="password"
          autocomplete="new-password"
          placeholder="至少 8 位"
        />
      </label>
      <label class="field">
        显示名称
        <input v-model="createForm.displayName" placeholder="例如：张三" />
      </label>
      <label class="field">
        院系（可选）
        <select v-model="createForm.departmentId">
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
      <button @click="createUser">创建账号</button>
    </div>
    <p class="hint">账号创建后，可在下方列表启停账号或分配角色。</p>
  </div>

  <div class="card approval-card">
    <div class="card-head">
      <h2>注册审批</h2>
      <span class="badge warning">{{ registrationTotal }} 待处理</span>
    </div>
    <p class="hint">通过后自动创建启用账号，并授予“普通学生”角色。</p>

    <table v-if="registrations.length > 0">
      <thead>
        <tr>
          <th>申请人</th>
          <th>院系</th>
          <th>提交时间</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in registrations" :key="item.id">
          <td>
            <strong>{{ item.display_name }}</strong>
            <div class="hint">{{ item.username }} · #{{ item.id }}</div>
          </td>
          <td>{{ item.department_name ?? '-' }}</td>
          <td>{{ formatTime(item.created_at) }}</td>
          <td>
            <div class="actions">
              <button @click="approveRegistration(item)">通过</button>
              <button class="danger" @click="beginReject(item)">驳回</button>
            </div>
            <div v-if="rejectingId === item.id" class="reject-panel">
              <input
                v-model="rejectReason"
                maxlength="255"
                placeholder="驳回原因（至少 2 个字）"
              />
              <div class="actions">
                <button class="danger" @click="submitReject(item)">确认驳回</button>
                <button class="secondary" @click="cancelReject">取消</button>
              </div>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
    <div v-if="registrations.length > 0 && registrationPages > 1" class="pager">
      <button
        class="secondary"
        :disabled="registrationPage === 1"
        @click="changeRegistrationPage(-1)"
      >
        上一页
      </button>
      <span class="hint">第 {{ registrationPage }} / {{ registrationPages }} 页</span>
      <button
        class="secondary"
        :disabled="registrationPage === registrationPages"
        @click="changeRegistrationPage(1)"
      >
        下一页
      </button>
    </div>
    <p v-else-if="registrations.length === 0" class="hint">暂无待审核的注册申请。</p>
  </div>

  <div class="card">
    <h2>分配角色</h2>
    <div class="row">
      <label class="field">
        用户
        <select v-model="assignForm.userId">
          <option value="">选择用户</option>
          <option v-for="user in users" :key="user.id" :value="String(user.id)">
            {{ user.display_name }}（{{ user.username }}）
          </option>
        </select>
      </label>
      <label class="field">
        角色
        <select v-model="assignForm.roleId">
          <option value="">选择角色</option>
          <option v-for="role in roles" :key="role.id" :value="String(role.id)">
            {{ roleLabel(role.code, role.name) }}（{{ role.code }}）
          </option>
        </select>
      </label>
      <button @click="assignRole">分配角色</button>
    </div>
    <p class="hint">
      所有角色统一使用全局范围。教室管理员统一负责自习室和整教室申请，不区分“自习室管理员”和“教室管理员”。
    </p>
  </div>

  <div class="card">
    <h2>账号列表</h2>
    <p class="hint">共 {{ users.length }} 个账号</p>
    <table>
      <thead>
        <tr>
          <th>ID</th>
          <th>账号</th>
          <th>院系</th>
          <th>状态</th>
          <th>角色</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="user in users" :key="user.id">
          <td>{{ user.id }}</td>
          <td>
            <strong>{{ user.display_name }}</strong>
            <div class="hint">{{ user.username }}</div>
          </td>
          <td>{{ departmentName(user.department_id) }}</td>
          <td>
            <span
              class="badge"
              :class="{ success: user.status === 'ENABLED', danger: user.status !== 'ENABLED' }"
            >
              {{ user.status === 'ENABLED' ? '启用' : '停用' }}
            </span>
          </td>
          <td>
            <span
              v-for="(role, index) in user.roles"
              :key="`${role.id}-${index}`"
              class="badge"
            >
              {{ roleLabel(role.code, role.name) }}
            </span>
            <span v-if="user.roles.length === 0" class="hint">未分配</span>
          </td>
          <td>
            <button
              class="secondary"
              :disabled="user.id === currentUserId"
              :title="user.id === currentUserId ? '不能停用当前登录账号' : ''"
              @click="toggleStatus(user)"
            >
              {{ user.status === 'ENABLED' ? '停用' : '启用' }}
            </button>
          </td>
        </tr>
        <tr v-if="users.length === 0">
          <td colspan="6" class="hint">暂无账号</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
