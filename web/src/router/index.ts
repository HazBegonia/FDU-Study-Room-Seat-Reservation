import { createRouter, createWebHistory } from 'vue-router'

import { allowedModules, homePath, type ModuleKey } from '../lib/access'
import { useAuthStore } from '../stores/auth'
import CatalogView from '../views/CatalogView.vue'
import DashboardView from '../views/DashboardView.vue'
import LoginView from '../views/LoginView.vue'
import M1View from '../views/M1View.vue'
import M2View from '../views/M2View.vue'
import M3View from '../views/M3View.vue'
import NotificationsView from '../views/NotificationsView.vue'
import RegisterView from '../views/RegisterView.vue'
import RolesView from '../views/RolesView.vue'
import UsersView from '../views/UsersView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: LoginView, meta: { public: true } },
    { path: '/register', component: RegisterView, meta: { public: true } },
    { path: '/', redirect: '/m1' },
    { path: '/dashboard', component: DashboardView, meta: { module: 'dashboard' } },
    { path: '/m1', component: M1View, meta: { module: 'm1' } },
    { path: '/m2', component: M2View, meta: { module: 'm2' } },
    { path: '/m3', component: M3View, meta: { module: 'm3' } },
    { path: '/admin/users', component: UsersView, meta: { module: 'users' } },
    { path: '/admin/catalog', component: CatalogView, meta: { module: 'catalog' } },
    { path: '/admin/roles', component: RolesView, meta: { module: 'roles' } },
    {
      path: '/notifications',
      component: NotificationsView,
      meta: { module: 'notifications' },
    },
  ],
})

router.beforeEach(async (to) => {
  if (to.meta.public) return true
  if (!localStorage.getItem('campus_token')) return '/login'

  const auth = useAuthStore()
  if (!auth.user) {
    try {
      await auth.fetchMe()
    } catch {
      auth.logout()
      return '/login'
    }
  }

  const moduleKey = to.meta.module as ModuleKey | undefined
  if (moduleKey && !allowedModules(auth.roles).includes(moduleKey)) {
    return homePath(auth.roles)
  }
  return true
})

export default router
