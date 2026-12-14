<script setup lang="ts">
import Icon from './Icon.vue'

defineProps<{ register?: boolean }>()
</script>

<template>
  <main class="auth-page" :class="{ registering: register }">
    <div class="auth-sky" aria-hidden="true"></div>
    <div class="brand-block">
      <img src="../brand.svg" alt="" width="46" height="46" />
      <div><strong>复旦大学</strong><small>FUDAN UNIVERSITY</small></div>
    </div>
    <section class="auth-visual">
      <h1>{{ register ? '申请校园账号' : '校园资源服务平台' }}</h1>
      <ol v-if="register" class="register-steps">
        <li>填写资料</li><li>管理员审核</li><li>登录使用</li>
      </ol>
      <div v-else class="services">
        <span><Icon name="m1" />自习座位</span>
        <span><Icon name="m2" />教室申请</span>
        <span><Icon name="m3" />物业报修</span>
      </div>
    </section>
    <section class="login-card">
      <slot />
    </section>
    <div class="scene-caption"><Icon name="pin" />邯郸校区 · 光华楼</div>
  </main>
</template>
