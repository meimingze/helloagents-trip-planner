import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import Antd, { message } from 'ant-design-vue'
import 'ant-design-vue/dist/reset.css'
import App from './App.vue'
import Home from './views/Home.vue'
import Result from './views/Result.vue'
import { account, restoreAccount } from './services/accounts'

const accountView = () => import('./views/Account.vue')

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return savedPosition
    if (to.hash === '#trip-planner') return { el: '#trip-planner' }
    if (to.path !== from.path) return { top: 0 }
  },
  routes: [
    {
      path: '/',
      name: 'Home',
      component: Home
    },
    {
      path: '/result',
      name: 'Result',
      component: Result
    },
    { path: '/login', name: 'Login', component: accountView, meta: { guest: true } },
    { path: '/register', name: 'Register', component: accountView, meta: { guest: true } },
    {
      path: '/history', name: 'History', component: () => import('./views/History.vue'),
      meta: { requiresAccount: true }
    },
    { path: '/history/:id(\\d+)', name: 'HistoryTrip', component: Result, meta: { requiresAccount: true } },
    {
      path: '/admin', component: () => import('./views/admin/AdminLayout.vue'),
      meta: { requiresAccount: true, admin: true },
      children: [
        { path: '', name: 'Admin', component: () => import('./views/admin/AdminOverview.vue'), meta: { title: '总览' } },
        { path: 'users', name: 'AdminUsers', component: () => import('./views/admin/AdminUsers.vue'), meta: { title: '用户管理' } },
        { path: 'trips', name: 'AdminTrips', component: () => import('./views/admin/AdminTrips.vue'), meta: { title: '行程管理' } }
      ]
    }
  ]
})

let restored = false
router.beforeEach(async (to, from) => {
  if (!restored || (to.meta.requiresAccount && to.path !== from.path) || to.meta.guest) {
    try {
      await restoreAccount()
      restored = true
    } catch {
      if (to.meta.requiresAccount) message.error('暂时无法验证登录状态，请稍后重试')
    }
  }
  if (to.meta.requiresAccount && !account.value) {
    return { name: 'Login', query: { next: to.fullPath } }
  }
  if (to.meta.admin && account.value?.role !== 'admin') {
    message.warning('需要管理员权限')
    return { name: 'History' }
  }
  if (to.meta.guest && account.value) return { name: 'Home' }
})

const app = createApp(App)

app.use(router)
app.use(Antd)

app.mount('#app')

