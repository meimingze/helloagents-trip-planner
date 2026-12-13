<template>
  <section aria-labelledby="users-title">
    <div class="admin-page-heading">
      <h1 id="users-title">用户管理</h1>
      <a-button :loading="loading" @click="refresh"><template #icon><ReloadOutlined /></template>刷新</a-button>
    </div>
    <a-alert v-if="error" class="admin-alert" type="error" :message="error" show-icon />
    <div class="admin-panel">
      <form class="admin-filters" aria-label="用户筛选" @submit.prevent="submit">
        <a-input v-model:value="draft.q" class="admin-search" :maxlength="100" allow-clear aria-label="搜索用户名" placeholder="搜索用户名">
          <template #prefix><SearchOutlined /></template>
        </a-input>
        <a-select v-model:value="draft.role" class="admin-filter-select" aria-label="账号角色" :options="roleOptions" />
        <a-select v-model:value="draft.status" class="admin-filter-select" aria-label="账号状态" :options="statusOptions" />
        <a-button html-type="submit" type="primary">搜索</a-button>
        <a-button :disabled="!draft.q && !draft.role && !draft.status && !filtersActive" @click="reset">重置</a-button>
      </form>
      <div v-if="!error" class="admin-results">
        <a-table
          :columns="columns"
          :data-source="data?.items ?? []"
          :loading="loading"
          :pagination="false"
          :scroll="{ x: 710 }"
          row-key="id"
        >
          <template #emptyText>
            <a-empty v-if="!loading" :image="Empty.PRESENTED_IMAGE_SIMPLE" :description="filtersActive ? '没有符合筛选条件的账号' : '暂无账号'" />
          </template>
          <template #bodyCell="{ column, record }">
            <span v-if="column.key === 'username'" class="admin-table-emphasis">{{ record.username }}</span>
            <a-tag v-else-if="column.key === 'role'" :color="record.role === 'admin' ? 'blue' : undefined">{{ record.role === 'admin' ? '管理员' : '普通用户' }}</a-tag>
            <a-tag v-else-if="column.key === 'status'" :color="record.is_active ? 'green' : 'orange'">{{ record.is_active ? '正常' : '已停用' }}</a-tag>
            <template v-else-if="column.key === 'trips'">
              <router-link v-if="record.trip_count" :to="{ name: 'AdminTrips', query: { owner: record.username } }" :aria-label="`查看 ${record.username} 的 ${record.trip_count} 条行程`">
                {{ record.trip_count }}
              </router-link>
              <span v-else class="admin-no-action">0</span>
            </template>
            <time v-else-if="column.key === 'created'" class="admin-table-date" :datetime="record.created_at">{{ formatAdminDate(record.created_at) }}</time>
            <template v-else-if="column.key === 'action'">
              <a-popconfirm
                v-if="record.role === 'user'"
                :title="record.is_active ? `停用账号 ${record.username}？` : `启用账号 ${record.username}？`"
                :description="record.is_active ? '现有登录会失效，已保存的行程会保留。' : '该用户将可以重新登录。'"
                :ok-text="record.is_active ? '停用' : '启用'"
                :ok-button-props="{ danger: record.is_active }"
                cancel-text="取消"
                @confirm="setStatus(record)"
              >
                <a-button size="small" :danger="record.is_active" :loading="updating === record.id" :disabled="updating !== null || loading">
                  {{ record.is_active ? '停用' : '启用' }}
                </a-button>
              </a-popconfirm>
              <span v-else class="admin-no-action" aria-label="管理员账号无法在此修改">—</span>
            </template>
          </template>
        </a-table>
      </div>
      <AdminPagination v-if="data" :page="page" :page-size="data.page_size" :total="data.total" @change="goToPage" />
    </div>
  </section>
</template>

<script setup lang="ts">
import { ReloadOutlined, SearchOutlined } from '@ant-design/icons-vue'
import { Empty, message, type TableColumnsType } from 'ant-design-vue'
import { computed, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import apiClient, { apiError } from '@/services/api'
import type { ManagedAccount } from '@/types'
import AdminPagination from './AdminPagination.vue'
import { formatAdminDate, queryText, useAdminPage } from './useAdminData'

const columns: TableColumnsType<ManagedAccount> = [
  { title: '用户名', key: 'username', dataIndex: 'username' },
  { title: '角色', key: 'role', width: 102 },
  { title: '状态', key: 'status', width: 100 },
  { title: '行程数', key: 'trips', width: 90, align: 'right' },
  { title: '注册日期', key: 'created', width: 142 },
  { title: '操作', key: 'action', width: 90, align: 'right' }
]
const roleOptions = [{ value: '', label: '全部角色' }, { value: 'user', label: '普通用户' }, { value: 'admin', label: '管理员' }]
const statusOptions = [{ value: '', label: '全部状态' }, { value: 'active', label: '正常' }, { value: 'suspended', label: '已停用' }]

const route = useRoute()
const draft = reactive({ q: '', role: '', status: '' })
const updating = ref<number | null>(null)
const filters = computed(() => ({
  q: queryText(route.query.q),
  role: roleOptions.find(option => option.value === route.query.role)?.value ?? '',
  status: statusOptions.find(option => option.value === route.query.status)?.value ?? ''
}))
const filtersActive = computed(() => Object.values(filters.value).some(Boolean))
watch(filters, current => Object.assign(draft, current), { immediate: true })

const { data, page, loading, error, refresh, goToPage, applyFilters } = useAdminPage<ManagedAccount>('/api/admin/users', () => ({
  q: filters.value.q || undefined,
  role: filters.value.role || undefined,
  status: filters.value.status || undefined
}))

function submit() {
  applyFilters({ q: draft.q.trim() || undefined, role: draft.role || undefined, status: draft.status || undefined })
}

function reset() {
  Object.assign(draft, { q: '', role: '', status: '' })
  applyFilters({})
}

async function setStatus(user: ManagedAccount) {
  if (updating.value !== null) return
  updating.value = user.id
  try {
    await apiClient.patch(`/api/admin/users/${user.id}`, { is_active: !user.is_active }, { timeout: 12000 })
    message.success(user.is_active ? '账号已停用' : '账号已启用')
    refresh()
  } catch (failure) {
    message.error(apiError(failure, '无法更新账号状态，请重试。'))
    refresh()
  } finally {
    updating.value = null
  }
}
</script>
