<template>
  <section aria-labelledby="overview-title">
    <div class="admin-page-heading">
      <h1 id="overview-title">总览</h1>
      <a-button :loading="loading" @click="refresh"><template #icon><ReloadOutlined /></template>刷新</a-button>
    </div>
    <a-alert v-if="error" class="admin-alert" type="error" :message="error" show-icon />
    <div v-else-if="loading" class="admin-loading" role="status" aria-label="正在加载总览"><a-spin /></div>
    <template v-else-if="data">
      <div class="admin-metrics">
        <router-link class="admin-panel admin-metric" :to="{ name: 'AdminUsers' }">
          <span class="admin-metric-label">注册账号 <span class="admin-metric-icon"><TeamOutlined /></span></span>
          <strong>{{ data.total_users.toLocaleString('zh-CN') }}</strong>
        </router-link>
        <router-link class="admin-panel admin-metric is-cool" :to="{ name: 'AdminTrips' }">
          <span class="admin-metric-label">已保存行程 <span class="admin-metric-icon"><EnvironmentOutlined /></span></span>
          <strong>{{ data.total_trips.toLocaleString('zh-CN') }}</strong>
        </router-link>
        <router-link class="admin-panel admin-metric is-warm" :to="{ name: 'AdminUsers', query: { status: 'suspended' } }">
          <span class="admin-metric-label">停用账号 <span class="admin-metric-icon"><StopOutlined /></span></span>
          <strong>{{ data.suspended_users.toLocaleString('zh-CN') }}</strong>
        </router-link>
      </div>
      <div class="admin-recent-grid">
        <section class="admin-panel">
          <header class="admin-panel-heading">
            <h2>最近保存的行程</h2>
            <router-link :to="{ name: 'AdminTrips' }">全部行程 <ArrowRightOutlined /></router-link>
          </header>
          <ul v-if="data.recent_trips.length" class="admin-recent">
            <li v-for="trip in data.recent_trips" :key="trip.id">
              <div class="admin-recent-label">
                <router-link :to="{ name: 'AdminTrips', query: { q: trip.city } }">{{ trip.city }}</router-link>
                <small>{{ trip.username }}</small>
              </div>
              <time :datetime="trip.created_at">{{ formatAdminDate(trip.created_at) }}</time>
            </li>
          </ul>
          <a-empty v-else class="admin-empty" :image="Empty.PRESENTED_IMAGE_SIMPLE" description="暂无已保存行程" />
        </section>
        <section class="admin-panel">
          <header class="admin-panel-heading">
            <h2>最近注册的账号</h2>
            <router-link :to="{ name: 'AdminUsers' }">全部用户 <ArrowRightOutlined /></router-link>
          </header>
          <ul v-if="data.recent_users.length" class="admin-recent">
            <li v-for="user in data.recent_users" :key="user.id">
              <div class="admin-recent-label">
                <router-link :to="{ name: 'AdminUsers', query: { q: user.username } }">{{ user.username }}</router-link>
                <small>{{ user.role === 'admin' ? '管理员' : user.is_active ? '正常' : '已停用' }}</small>
              </div>
              <time :datetime="user.created_at">{{ formatAdminDate(user.created_at) }}</time>
            </li>
          </ul>
          <a-empty v-else class="admin-empty" :image="Empty.PRESENTED_IMAGE_SIMPLE" description="暂无账号" />
        </section>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { Empty } from 'ant-design-vue'
import { ArrowRightOutlined, EnvironmentOutlined, ReloadOutlined, StopOutlined, TeamOutlined } from '@ant-design/icons-vue'
import type { AdminOverview } from '@/types'
import { formatAdminDate, useAdminData } from './useAdminData'

const { data, loading, error, refresh } = useAdminData<AdminOverview>('/api/admin/overview')
</script>
