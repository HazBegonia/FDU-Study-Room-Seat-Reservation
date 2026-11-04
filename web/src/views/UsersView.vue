<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { dApi, errorMessage } from '../lib/http'
import { useAuthStore } from '../stores/auth'

interface RoleSummary {
  id: number
  code: string
  name: string
  scope_type: string
  scope_id: number | null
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

const auth = useAuthStore()
const users = ref<User[]>([])
const roles = ref<Role[]>([])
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
  scopeType: 'global',
  scopeId: '',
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

onMounted(async () => {
  await Promise.all([loadUsers(), loadRoles()])
})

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
  if (assignForm.scopeType !== 'global' && !assignForm.scopeId) {
    error.value = '院系或空间范围需要填写对应 ID'
    return
  }
  try {
    await dApi.post(`/api/v1/users/${assignForm.userId}/roles`, {
      role_id: Number(assignForm.roleId),
      scope_type: assignForm.scopeType,
      scope_id:
        assignForm.scopeType === 'global'
          ? null
          : Number(assignForm.scopeId),
    })
    message.value = '角色已分配'
    assignForm.userId = ''
    assignForm.roleId = ''
    assignForm.scopeType = 'global'
    assignForm.scopeId = ''
    await loadUsers()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

function scopeLabel(role: RoleSummary) {
  if (role.scope_type === 'global') return '全局'
  if (role.scope_type === 'department') return `院系 ${role.scope_id ?? '-'}`
  return `空间 ${role.scope_id ?? '-'}`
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
        院系 ID（可选）
        <input v-model="createForm.departmentId" type="number" min="1" placeholder="留空表示不指定" />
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
            {{ role.name }}（{{ role.code }}）
          </option>
        </select>
      </label>
      <label class="field">
        范围
        <select v-model="assignForm.scopeType">
          <option value="global">全局</option>
          <option value="department">院系</option>
          <option value="space">空间</option>
        </select>
      </label>
      <label v-if="assignForm.scopeType !== 'global'" class="field">
        范围 ID
        <input v-model="assignForm.scopeId" type="number" min="1" placeholder="院系或空间 ID" />
      </label>
      <button @click="assignRole">分配角色</button>
    </div>
    <p class="hint">全局范围无需填写 ID；院系/空间范围需要填写对应主数据 ID。</p>
  </div>

  <div class="card">
    <h2>账号列表</h2>
    <p class="hint">共 {{ users.length }} 个账号</p>
    <table>
      <thead>
        <tr>
          <th>ID</th>
          <th>账号</th>
          <th>院系 ID</th>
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
          <td>{{ user.department_id ?? '-' }}</td>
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
              v-for="role in user.roles"
              :key="`${role.id}-${role.scope_type}-${role.scope_id}`"
              class="badge"
            >
              {{ role.name }} · {{ scopeLabel(role) }}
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
