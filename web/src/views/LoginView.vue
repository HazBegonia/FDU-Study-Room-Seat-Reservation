<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import AuthLayout from '../components/AuthLayout.vue'
import Icon from '../components/Icon.vue'
import { errorMessage } from '../lib/http'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const form = reactive({ username: 'student1', password: 'ChangeMe123!' })
const error = ref('')
const loading = ref(false)

const showPassword = ref(false)
const demoAccounts = {
  student1: '学生', roomadmin1: '教室管理员', ops1: '运营管理员',
  repair1: '维修人员', admin: '系统管理员',
}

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
  <AuthLayout>
    <h2>欢迎回来</h2>
    <p class="hint">使用校园账号登录，进入资源服务台</p>
    <form @submit.prevent="submit">
      <div class="auth-field">
        <label for="username">用户名</label>
        <div class="input-wrap">
          <Icon name="user" />
          <input id="username" v-model="form.username" autocomplete="username" placeholder="请输入用户名" required />
        </div>
      </div>
      <div class="auth-field">
        <label for="password">密码</label>
        <div class="input-wrap">
          <Icon name="lock" />
          <input id="password" v-model="form.password" :type="showPassword ? 'text' : 'password'"
            autocomplete="current-password" placeholder="请输入密码" required />
          <button class="link" type="button" :aria-label="showPassword ? '隐藏密码' : '显示密码'"
            @click="showPassword = !showPassword">
            <Icon :name="showPassword ? 'hidden' : 'eye'" />
          </button>
        </div>
      </div>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button type="submit" :disabled="loading">
        {{ loading ? '正在登录…' : '进入服务台' }} <Icon name="arrow" />
      </button>
    </form>
    <p class="auth-switch">还没有账号？ <RouterLink to="/register">提交注册申请</RouterLink></p>
    <details class="demo-accounts">
      <summary>演示账号 <Icon name="down" /></summary>
      <p class="hint">点击角色填入用户名，默认密码为 ChangeMe123!</p>
      <div class="actions">
        <button v-for="(label, account) in demoAccounts" :key="account" class="secondary"
          :title="account" :aria-pressed="form.username === account" @click="form.username = account">
          {{ label }}
        </button>
      </div>
    </details>
  </AuthLayout>
</template>
