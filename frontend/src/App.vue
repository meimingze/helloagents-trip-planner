<template>
  <router-view v-slot="{ Component, route }">
    <component v-if="route.meta.admin" :is="Component" :signing-out="signingOut" @logout="logout" />
    <div v-else class="app-shell">
      <TravelEffects />
      <header class="site-header">
        <router-link to="/" class="site-brand"><CompassOutlined /> 智能旅行助手</router-link>
        <nav class="account-nav" aria-label="账号导航">
          <template v-if="account">
            <router-link to="/history">行程历史</router-link>
            <router-link v-if="account.role === 'admin'" to="/admin">后台管理</router-link>
            <span class="account-name">{{ account.username }}</span>
            <a-button size="small" :loading="signingOut" @click="logout">退出登录</a-button>
          </template>
          <template v-else>
            <router-link to="/login">登录</router-link>
            <router-link to="/register">注册</router-link>
          </template>
        </nav>
      </header>
      <main><component :is="Component" :key="route.path" /></main>
      <footer class="site-footer">Powered by HelloAgents</footer>
    </div>
  </router-view>
</template>

<script setup lang="ts">
import { CompassOutlined } from '@ant-design/icons-vue'
import { message } from 'ant-design-vue'
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { account, signOut } from '@/services/accounts'
import { apiError } from '@/services/api'
import TravelEffects from '@/components/TravelEffects.vue'

const router = useRouter()
const signingOut = ref(false)

async function logout() {
  signingOut.value = true
  try {
    await signOut()
    await router.replace('/')
  } catch (error) {
    message.error(apiError(error, '退出失败，请重试'))
  } finally {
    signingOut.value = false
  }
}
</script>

<style>
#app {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei', 'PingFang SC', sans-serif;
}
.app-shell { position: relative; isolation: isolate; min-height: 100vh; background: #f8f6f1; }
.site-header {
  width: min(1200px, calc(100% - 48px));
  margin: 0 auto;
  min-height: 62px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 20px;
  padding: 10px 0;
}
.site-brand { display: inline-flex; align-items: center; gap: 8px; color: #232d27; font-size: 17px; font-weight: 700; }
.site-brand .anticon { color: #a5442b; font-size: 21px; }
.site-footer { padding: 18px; text-align: center; color: #59625c; font-size: 13px; }
.account-nav { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 18px; }
.account-nav a, .account-page a { color: #9b3d27; }
.account-nav .router-link-active { font-weight: 700; }
.account-name { color: #59625c; overflow-wrap: anywhere; }
.account-page { width: min(980px, calc(100% - 36px)); margin: 26px auto 50px; color: #232d27; }
.account-page h1 { margin: 0 0 16px; font-size: clamp(24px, 5vw, 34px); }
.account-panel { padding: clamp(16px, 4vw, 28px); background: #fffdf8; border: 1px solid #e5dfd2; border-radius: 16px; }
.account-heading, .account-pagination { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
.account-heading { margin-bottom: 12px; }
.account-heading h1 { margin: 0; }
.account-pagination { justify-content: flex-end; margin-top: 16px; }
.account-item { width: 100%; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px 16px; }
.account-item strong { display: block; overflow-wrap: anywhere; }
.account-item p { margin: 4px 0 0; color: #59625c; overflow-wrap: anywhere; }
@media (max-width: 760px) {
  .site-header { width: calc(100% - 36px); min-height: 56px; }
}
</style>
