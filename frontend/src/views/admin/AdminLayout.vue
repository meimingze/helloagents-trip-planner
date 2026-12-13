<template>
  <a-config-provider :theme="{ token: { colorPrimary: '#24664f', borderRadius: 8, controlHeight: 36 } }">
    <div class="admin-shell">
      <aside class="admin-sidebar">
        <router-link :to="{ name: 'Admin' }" class="admin-brand">
          <span class="admin-brand-icon"><CompassOutlined /></span>
          <span>旅行助手 <strong>管理后台</strong></span>
        </router-link>
        <nav class="admin-nav" aria-label="后台导航">
          <router-link v-for="item in navigation" :key="item.name" :to="{ name: item.name }">
            <component :is="item.icon" />
            {{ item.label }}
          </router-link>
        </nav>
        <router-link to="/" class="admin-back"><ArrowLeftOutlined /> 返回旅行首页</router-link>
      </aside>
      <div class="admin-workspace">
        <header class="admin-topbar">
          <div class="admin-location"><span>管理后台</span><RightOutlined /><strong>{{ route.meta.title }}</strong></div>
          <div class="admin-profile">
            <span class="admin-profile-avatar"><UserOutlined /></span>
            <span class="admin-profile-name">{{ account?.username }}</span>
            <a-button type="text" size="small" :loading="signingOut" @click="$emit('logout')">退出登录</a-button>
          </div>
        </header>
        <main class="admin-main"><router-view /></main>
      </div>
    </div>
  </a-config-provider>
</template>

<script setup lang="ts">
import {
  ArrowLeftOutlined, CompassOutlined, DashboardOutlined, EnvironmentOutlined,
  RightOutlined, TeamOutlined, UserOutlined
} from '@ant-design/icons-vue'
import { useRoute } from 'vue-router'
import { account } from '@/services/accounts'

defineProps<{ signingOut: boolean }>()
defineEmits<{ logout: [] }>()

const route = useRoute()
const navigation = [
  { name: 'Admin', label: '总览', icon: DashboardOutlined },
  { name: 'AdminUsers', label: '用户管理', icon: TeamOutlined },
  { name: 'AdminTrips', label: '行程管理', icon: EnvironmentOutlined }
]
</script>

<style src="./admin.css"></style>
