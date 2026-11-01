import { createRouter, createWebHistory } from 'vue-router'

import LoginView from '../views/LoginView.vue'
import M1View from '../views/M1View.vue'
import M2View from '../views/M2View.vue'
import M3View from '../views/M3View.vue'
import NotificationsView from '../views/NotificationsView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: LoginView, meta: { public: true } },
    { path: '/', redirect: '/m1' },
    { path: '/m1', component: M1View },
    { path: '/m2', component: M2View },
    { path: '/m3', component: M3View },
    { path: '/notifications', component: NotificationsView },
  ],
})

router.beforeEach((to) => {
  if (to.meta.public) return true
  if (!localStorage.getItem('campus_token')) return '/login'
  return true
})

export default router
