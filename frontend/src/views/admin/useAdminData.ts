import axios from 'axios'
import { computed, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { message } from 'ant-design-vue'
import { account } from '@/services/accounts'
import apiClient, { apiError } from '@/services/api'
import type { AdminPage } from '@/types'

type RequestParams = Record<string, string | number | undefined>

export function useAdminData<T>(endpoint: string, params: () => RequestParams = () => ({})) {
  const route = useRoute()
  const router = useRouter()
  const data = shallowRef<T | null>(null)
  const loading = ref(true)
  const error = ref('')
  const revision = ref(0)

  watch([params, revision], async ([query], _, onCleanup) => {
    const request = new AbortController()
    onCleanup(() => request.abort())
    loading.value = true
    data.value = null
    error.value = ''
    try {
      const response = await apiClient.get<T>(endpoint, { params: query, signal: request.signal, timeout: 12000 })
      if (!request.signal.aborted) data.value = response.data
    } catch (failure) {
      if (request.signal.aborted) return
      const status = axios.isAxiosError(failure) ? failure.response?.status : undefined
      if (status === 401) {
        account.value = null
        void router.replace({ name: 'Login', query: { next: route.fullPath } })
      } else if (status === 403) {
        message.warning('当前账号没有后台管理权限')
        void router.replace({ name: 'History' })
      } else {
        error.value = apiError(failure, '暂时无法加载后台数据，请重试。')
      }
    } finally {
      if (!request.signal.aborted) loading.value = false
    }
  }, { immediate: true })

  return { data, loading, error, refresh: () => { revision.value++ } }
}

export function useAdminPage<T>(endpoint: string, filters: () => RequestParams) {
  const route = useRoute()
  const router = useRouter()
  const page = computed(() => {
    const value = Number(route.query.page ?? 1)
    return Number.isInteger(value) && value >= 1 && value <= 100_000 ? value : 1
  })
  const result = useAdminData<AdminPage<T>>(endpoint, () => ({ ...filters(), page: page.value }))

  function goToPage(target: number, replace = false) {
    const location = { query: { ...route.query, page: target > 1 ? String(target) : undefined } }
    return replace ? router.replace(location) : router.push(location)
  }

  function applyFilters(query: LocationQueryRaw) {
    const location = router.resolve({ query })
    if (location.fullPath === route.fullPath) result.refresh()
    else void router.push(location)
  }

  watch(result.data, data => {
    if (!data) return
    const lastPage = Math.max(1, Math.ceil(data.total / data.page_size))
    if (page.value > lastPage) void goToPage(lastPage, true)
  })

  return { ...result, page, goToPage, applyFilters }
}

export function queryText(value: unknown, limit = 100) {
  return typeof value === 'string' ? value.trim().slice(0, limit) : ''
}

const adminDate = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium' })

export function formatAdminDate(value: string) {
  return adminDate.format(new Date(value))
}
