<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { dApi, errorMessage } from '../lib/http'
import { roleLabel } from '../lib/roles'

interface Permission {
  code: string
  name: string
  module: string
}

interface Role {
  id: number
  code: string
  name: string
  permissions: Permission[]
}

const roles = ref<Role[]>([])
const permissions = ref<Permission[]>([])
const selectedRoleId = ref(0)
const selectedCodes = ref<string[]>([])
const error = ref('')
const message = ref('')

const roleForm = reactive({
  code: '',
  name: '',
})

const selectedRole = computed(
  () => roles.value.find((role) => role.id === selectedRoleId.value) ?? null,
)

const permissionGroups = computed(() => {
  const groups = new Map<string, Permission[]>()
  for (const permission of permissions.value) {
    const list = groups.get(permission.module) ?? []
    list.push(permission)
    groups.set(permission.module, list)
  }
  return [...groups.entries()].map(([module, items]) => ({
    module,
    permissions: items,
  }))
})

async function loadRoles() {
  const response = await dApi.get('/api/v1/roles')
  roles.value = response.data
  if (!roles.value.some((role) => role.id === selectedRoleId.value)) {
    selectedRoleId.value = roles.value[0]?.id ?? 0
  }
  const current = roles.value.find((role) => role.id === selectedRoleId.value)
  selectedCodes.value = current?.permissions.map((item) => item.code) ?? []
}

async function loadPermissions() {
  const response = await dApi.get('/api/v1/permissions')
  permissions.value = response.data
}

function selectRole(role: Role) {
  selectedRoleId.value = role.id
  selectedCodes.value = role.permissions.map((item) => item.code)
}

async function createRole() {
  error.value = ''
  message.value = ''
  if (!roleForm.code.trim() || !roleForm.name.trim()) {
    error.value = '请填写角色代码和名称'
    return
  }
  try {
    const response = await dApi.post('/api/v1/roles', {
      code: roleForm.code.trim(),
      name: roleForm.name.trim(),
      permission_codes: [],
    })
    message.value = `已创建角色 ${roleForm.code}`
    roleForm.code = ''
    roleForm.name = ''
    await loadRoles()
    selectRole(response.data)
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function savePermissions() {
  error.value = ''
  message.value = ''
  if (!selectedRole.value) {
    error.value = '请先选择角色'
    return
  }
  try {
    await dApi.put(`/api/v1/roles/${selectedRole.value.id}/permissions`, {
      permission_codes: selectedCodes.value,
    })
    message.value = `已保存角色 ${selectedRole.value.name} 的权限`
    await loadRoles()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

onMounted(async () => {
  try {
    await Promise.all([loadRoles(), loadPermissions()])
  } catch (err) {
    error.value = errorMessage(err)
  }
})
</script>

<template>
  <p v-if="error" class="error">{{ error }}</p>
  <p v-if="message" class="success">{{ message }}</p>

  <div class="card">
    <h2>新建角色</h2>
    <div class="row">
      <label class="field">
        角色代码
        <input v-model="roleForm.code" placeholder="例如 assistant_admin" />
      </label>
      <label class="field">
        角色名称
        <input v-model="roleForm.name" placeholder="例如 助理管理员" />
      </label>
      <button @click="createRole">创建角色</button>
    </div>
    <p class="hint">创建后，在下方选择角色并勾选权限点。</p>
  </div>

  <div class="card">
    <h2>角色列表</h2>
    <table>
      <thead>
        <tr>
          <th>ID</th>
          <th>代码</th>
          <th>名称</th>
          <th>权限数</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="role in roles" :key="role.id">
          <td>{{ role.id }}</td>
          <td>{{ role.code }}</td>
          <td>{{ roleLabel(role.code, role.name) }}</td>
          <td>{{ role.permissions.length }}</td>
          <td>
            <button class="secondary" @click="selectRole(role)">编辑权限</button>
          </td>
        </tr>
        <tr v-if="roles.length === 0">
          <td colspan="5" class="hint">暂无角色</td>
        </tr>
      </tbody>
    </table>
  </div>

  <div v-if="selectedRole" class="card">
    <h2>{{ selectedRole.name }} · 权限点</h2>
    <div v-for="group in permissionGroups" :key="group.module" style="margin-bottom: 1rem">
      <h3>{{ group.module }}</h3>
      <div class="row">
        <label
          v-for="permission in group.permissions"
          :key="permission.code"
          class="field"
          style="min-width: 220px"
        >
          <span>
            <input
              v-model="selectedCodes"
              type="checkbox"
              :value="permission.code"
            />
            {{ permission.name }}
          </span>
          <span class="hint">{{ permission.code }}</span>
        </label>
      </div>
    </div>
    <button @click="savePermissions">保存权限</button>
  </div>
</template>
