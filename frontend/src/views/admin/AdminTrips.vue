<template>
  <section aria-labelledby="trips-title">
    <div class="admin-page-heading">
      <h1 id="trips-title">行程管理</h1>
      <a-button :loading="loading" @click="refresh"><template #icon><ReloadOutlined /></template>刷新</a-button>
    </div>
    <a-alert v-if="error" class="admin-alert" type="error" :message="error" show-icon />
    <div class="admin-panel">
      <form class="admin-filters" aria-label="行程筛选" @submit.prevent="submit">
        <a-input v-model:value="draft" class="admin-search" :maxlength="100" allow-clear aria-label="搜索目的地或用户名" placeholder="搜索目的地或用户名">
          <template #prefix><SearchOutlined /></template>
        </a-input>
        <a-button html-type="submit" type="primary">搜索</a-button>
        <a-button :disabled="!draft && !q && !owner" @click="reset">重置</a-button>
        <a-tag v-if="owner" closable color="green" @close.prevent="applyFilters({ q: q || undefined })">所属账号：{{ owner }}</a-tag>
      </form>
      <div v-if="!error" class="admin-results">
        <a-table
          :columns="columns"
          :data-source="data?.items ?? []"
          :loading="loading"
          :pagination="false"
          :scroll="{ x: 650 }"
          row-key="id"
        >
          <template #emptyText>
            <a-empty v-if="!loading" :image="Empty.PRESENTED_IMAGE_SIMPLE" :description="q || owner ? '没有符合筛选条件的行程' : '暂无已保存行程'" />
          </template>
          <template #bodyCell="{ column, record }">
            <span v-if="column.key === 'city'" class="admin-table-emphasis">{{ record.city }}</span>
            <router-link v-else-if="column.key === 'owner'" :to="{ name: 'AdminUsers', query: { q: record.username } }">{{ record.username }}</router-link>
            <span v-else-if="column.key === 'dates'" class="admin-table-date">{{ record.start_date }} 至 {{ record.end_date }}</span>
            <time v-else-if="column.key === 'created'" class="admin-table-date" :datetime="record.created_at">{{ formatAdminDate(record.created_at) }}</time>
          </template>
        </a-table>
      </div>
      <AdminPagination v-if="data" :page="page" :page-size="data.page_size" :total="data.total" @change="goToPage" />
    </div>
  </section>
</template>

<script setup lang="ts">
import { ReloadOutlined, SearchOutlined } from '@ant-design/icons-vue'
import { Empty, type TableColumnsType } from 'ant-design-vue'
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import type { ManagedTrip } from '@/types'
import AdminPagination from './AdminPagination.vue'
import { formatAdminDate, queryText, useAdminPage } from './useAdminData'

const columns: TableColumnsType<ManagedTrip> = [
  { title: '目的地', key: 'city', dataIndex: 'city' },
  { title: '所属用户', key: 'owner', width: 150 },
  { title: '出行日期', key: 'dates', width: 235 },
  { title: '保存日期', key: 'created', width: 135 }
]
const route = useRoute()
const q = computed(() => queryText(route.query.q))
const owner = computed(() => queryText(route.query.owner, 32))
const draft = ref('')
watch(q, value => { draft.value = value }, { immediate: true })

const { data, loading, error, page, refresh, goToPage, applyFilters } = useAdminPage<ManagedTrip>('/api/admin/trips', () => ({
  q: q.value || undefined,
  owner: owner.value || undefined
}))

function submit() {
  applyFilters({ q: draft.value.trim() || undefined, owner: owner.value || undefined })
}

function reset() {
  draft.value = ''
  applyFilters({})
}
</script>
