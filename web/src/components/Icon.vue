<script setup lang="ts">
const paths = {
  dashboard: 'M3 3h7v9H3zM14 3h7v5h-7zM3 16h7v5H3zM14 12h7v9h-7z',
  m1: 'M5 11V6a3 3 0 0 1 3-3h8a3 3 0 0 1 3 3v5M5 18v3m14-3v3M3 16v-4a2 2 0 0 1 4 0v2h10v-2a2 2 0 0 1 4 0v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z',
  m2: 'M3 21h18M5 21V5l11-2v18m0-13h4v13m-8-9v2',
  m3: 'M21 7.5a6 6 0 0 1-7.8 7.3l-6.1 6.1a2.8 2.8 0 0 1-4-4l6.1-6.1A6 6 0 0 1 16.5 3L13 6.5l.8 3.7 3.7.8Z',
  users: 'M15 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M12.5 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M16 4a3.5 3.5 0 0 1 0 7m2 4q4 1 4 6',
  catalog: 'm12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',
  roles: 'M12 2 3.5 5v6c0 6 6 10 8.5 11 2.5-1 8.5-5 8.5-11V5zM8 12l3 3 5-6',
  notifications: 'M3 17h18c-2-2-2.5-4-2.5-8a6.5 6.5 0 0 0-13 0C5.5 13 5 15 3 17Zm7 3a2.4 2.4 0 0 0 4 0',
  user: 'M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1',
  lock: 'M7 10V7a5 5 0 0 1 10 0v3M6 10h12q2 0 2 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 2-2Zm6 4v3',
  eye: 'M2 12c5-9 15-9 20 0-5 9-15 9-20 0Zm13 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  hidden: 'M3 3l18 18M6 6.5A15 15 0 0 0 2 12q6 10 15 5M10 5.5q7-1.5 12 6.5l-2 3',
  arrow: 'M3 12h17m-7-7 7 7-7 7',
  exit: 'M10 3H5q-2 0-2 2v14q0 2 2 2h5m0-9h11m-5-5 5 5-5 5',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
  calendar: 'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM3 10h18M8 3v4m8-4v4m-8 8h2m4 0h2',
  pin: 'M20 10q0 5-8 12-8-7-8-12a8 8 0 1 1 16 0Zm-5 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  down: 'm6 9 6 6 6-6',
  alert: 'M12 3 2 21h20zm0 7v4m0 3v.1',
}
defineProps<{ name: keyof typeof paths }>()
</script>

<template>
  <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
    stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path :d="paths[name]" />
  </svg>
</template>
