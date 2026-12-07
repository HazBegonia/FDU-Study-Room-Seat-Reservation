<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { dApi, errorMessage } from '../lib/http'
import { assessPassword, isValidUsername } from '../lib/registration'

interface Department {
  id: number
  code: string
  name: string
}

const departments = ref<Department[]>([])
const loading = ref(false)
const error = ref('')
const submitted = ref(false)
const requestId = ref<number | null>(null)

const form = reactive({
  username: '',
  displayName: '',
  departmentId: '',
  password: '',
  confirmPassword: '',
})

const assessment = computed(() => assessPassword(form.password))
const letterReady = computed(() => /[A-Za-z]/.test(form.password))
const digitReady = computed(() => /\d/.test(form.password))

onMounted(async () => {
  try {
    const response = await dApi.get('/api/v1/auth/registration-options')
    departments.value = response.data.departments
  } catch (err) {
    error.value = errorMessage(err)
  }
})

function validate(): string {
  if (!isValidUsername(form.username)) {
    return '用户名需为 3-64 位字母、数字、下划线、点或短横线'
  }
  if (!form.displayName.trim()) {
    return '请填写姓名'
  }
  if (!form.departmentId) {
    return '请选择所在院系'
  }
  if (!assessment.value.hasLength || !assessment.value.hasLetter || !assessment.value.hasDigit) {
    return '密码至少 8 位，并同时包含字母和数字'
  }
  if (form.password !== form.confirmPassword) {
    return '两次输入的密码不一致'
  }
  return ''
}

async function submit() {
  error.value = ''
  const validationError = validate()
  if (validationError) {
    error.value = validationError
    return
  }
  loading.value = true
  try {
    const response = await dApi.post('/api/v1/auth/register', {
      username: form.username.trim(),
      password: form.password,
      display_name: form.displayName.trim(),
      department_id: Number(form.departmentId),
    })
    requestId.value = response.data.request_id
    submitted.value = true
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}

function startOver() {
  submitted.value = false
  requestId.value = null
  form.username = ''
  form.displayName = ''
  form.departmentId = ''
  form.password = ''
  form.confirmPassword = ''
  error.value = ''
}
</script>

<template>
  <div class="register-page">
    <section class="register-visual">
      <div class="login-kicker">复旦大学 · 校园资源服务</div>

      <div class="register-headline">
        <h1>申请一个<br />校园身份</h1>
        <p>
          提交信息后由管理员审核。审核通过后，即可预约自习座位、申请整教室，并提交物业报修。
        </p>
      </div>

      <ol class="register-steps">
        <li>
          <span>01</span>
          <div>
            <strong>填写资料</strong>
            <p>使用学号或常用账号，选择所在院系。</p>
          </div>
        </li>
        <li>
          <span>02</span>
          <div>
            <strong>等待审核</strong>
            <p>管理员核对身份与院系信息，通常在一个工作日内处理。</p>
          </div>
        </li>
        <li>
          <span>03</span>
          <div>
            <strong>开始使用</strong>
            <p>审核通过后使用同一账号密码登录。</p>
          </div>
        </li>
      </ol>

      <div class="register-foot">
        已有账号？<RouterLink to="/login">返回登录</RouterLink>
      </div>
    </section>

    <section class="login-panel register-panel">
      <div class="login-card register-card">
        <template v-if="submitted">
          <div class="register-success">
            <span class="register-success-mark">已提交</span>
            <h2>申请已进入审核队列</h2>
            <p class="hint">
              申请编号 <strong>#{{ requestId }}</strong
              >。管理员审核通过后，你就可以使用刚才填写的账号和密码登录。
            </p>
            <div class="register-success-actions">
              <RouterLink class="button-link" to="/login">返回登录</RouterLink>
              <button class="secondary" @click="startOver">再提交一份</button>
            </div>
          </div>
        </template>

        <template v-else>
          <h2>注册申请</h2>
          <p class="hint">账号通过审核前不能登录，请如实填写个人信息。</p>

          <form @submit.prevent="submit">
            <div class="form-grid">
              <label>
                用户名
                <input
                  v-model="form.username"
                  autocomplete="username"
                  maxlength="64"
                  placeholder="学号或常用账号"
                />
              </label>
              <label>
                姓名
                <input
                  v-model="form.displayName"
                  autocomplete="name"
                  maxlength="128"
                  placeholder="例如：张三"
                />
              </label>
            </div>

            <label>
              所在院系
              <select v-model="form.departmentId">
                <option value="">请选择院系</option>
                <option
                  v-for="department in departments"
                  :key="department.id"
                  :value="String(department.id)"
                >
                  {{ department.name }}
                </option>
              </select>
            </label>

            <label>
              密码
              <input
                v-model="form.password"
                type="password"
                autocomplete="new-password"
                maxlength="128"
                placeholder="至少 8 位，包含字母和数字"
              />
            </label>

            <div class="password-meter" :data-tone="assessment.tone">
              <span
                v-for="index in 4"
                :key="index"
                class="password-meter-segment"
                :class="{ active: index <= assessment.score }"
              ></span>
            </div>
            <p class="password-hint" :data-tone="assessment.tone">
              密码强度：{{ assessment.label }}
              <span :class="{ ready: letterReady }">字母</span>
              <span :class="{ ready: digitReady }">数字</span>
              <span :class="{ ready: assessment.hasLength }">8 位</span>
            </p>

            <label>
              确认密码
              <input
                v-model="form.confirmPassword"
                type="password"
                autocomplete="new-password"
                maxlength="128"
                placeholder="再次输入密码"
              />
            </label>

            <p v-if="error" class="error">{{ error }}</p>

            <button type="submit" :disabled="loading">
              {{ loading ? '正在提交' : '提交注册申请' }}
            </button>
          </form>

          <p class="auth-switch">
            已有账号？
            <RouterLink to="/login">直接登录</RouterLink>
          </p>
        </template>
      </div>
    </section>
  </div>
</template>