<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import { errorMessage } from '../lib/http'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const form = reactive({ username: 'student1', password: 'ChangeMe123!' })
const error = ref('')
const loading = ref(false)

const filledSeats = new Set([
  3, 4, 5, 11, 12, 19, 20, 21, 28, 29, 30, 37, 38, 45, 46, 47, 53, 54, 55, 56, 62, 63, 69, 70,
])

async function submit() {
  error.value = ''
  loading.value = true
  try {
    await auth.login(form.username, form.password)
    router.push('/m1')
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <section class="login-visual">
      <div class="login-kicker">复旦大学 · 校园资源服务</div>
      <div>
        <h1>找到你的<br />位置。</h1>
        <p>自习座位、整教室申请、物业报修，一处办理。</p>
      </div>
      <div class="seat-map" aria-hidden="true">
        <span
          v-for="n in 72"
          :key="n"
          class="seat-cell"
          :class="{ filled: filledSeats.has(n) }"
        ></span>
      </div>
    </section>

    <section class="login-panel">
      <div class="login-card">
        <h2>登录</h2>
        <p class="hint">使用校园账号进入资源服务台。</p>
        <form @submit.prevent="submit">
          <label>
            用户名
            <input v-model="form.username" autocomplete="username" />
          </label>
          <label>
            密码
            <input v-model="form.password" type="password" autocomplete="current-password" />
          </label>
          <p v-if="error" class="error">{{ error }}</p>
          <button type="submit" :disabled="loading">
            {{ loading ? '正在登录' : '进入服务台' }}
          </button>
        </form>
        <p class="auth-switch">
          还没有账号？
          <RouterLink to="/register">提交注册申请</RouterLink>
        </p>
        <p class="hint" style="margin-top: 1.4rem">
          演示账号：student1 / roomadmin1 / ops1 / repair1 / admin，密码 ChangeMe123!
        </p>
      </div>
    </section>
  </div>
</template>
