<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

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

const auth = useAuthStore()
const users = ref<User[]>([])
const roles = ref<Role[]>([])
const departments = ref<Department[]>([])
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

onMounted(async () => {
  await Promise.all([loadUsers(), loadRoles(), loadDepartments()])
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
