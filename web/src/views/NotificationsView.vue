<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { dApi, errorMessage } from '../lib/http'
import { formatTime } from '../lib/format'

interface Notification {
  id: number
  event_id: string
  type: string
  status: string
  content: { title?: string; body?: string }
  created_at: string
}

const notifications = ref<Notification[]>([])
const error = ref('')

async function load() {
  try {
    const response = await dApi.get('/api/v1/me/notifications', {
      params: { page_size: 50 },
    })
    notifications.value = response.data.items
  } catch (err) {
    error.value = errorMessage(err)
  }
}

onMounted(load)
</script>

<template>
  <div class="card">
    <h2>我的通知</h2>
    <p v-if="error" class="error">{{ error }}</p>
    <table>
      <thead>
        <tr>
          <th>时间</th>
          <th>类型</th>
          <th>内容</th>
          <th>状态</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in notifications" :key="item.id">
          <td>{{ formatTime(item.created_at) }}</td>
          <td>{{ item.type }}</td>
          <td>
            <strong>{{ item.content.title }}</strong>
            <div class="hint">{{ item.content.body }}</div>
          </td>
          <td>
            <span class="badge" :class="{ success: item.status === 'ACCEPTED', danger: item.status === 'FAILED' }">
              {{ item.status }}
            </span>
          </td>
        </tr>
        <tr v-if="notifications.length === 0">
          <td colspan="4" class="hint">暂无通知</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
