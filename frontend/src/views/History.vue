<template>
  <section ref="motionRoot" class="account-page" aria-labelledby="history-title">
    <div class="account-heading">
      <h1 id="history-title">行程历史</h1>
      <router-link to="/#trip-planner">规划新行程</router-link>
    </div>
    <div class="account-panel">
      <a-alert v-if="errorText" type="error" :message="errorText" show-icon>
        <template #action>
          <router-link v-if="needsLogin" :to="{ name: 'Login', query: { next: '/history' } }">重新登录</router-link>
          <a-button v-else size="small" @click="load(page)">重试</a-button>
        </template>
      </a-alert>
      <a-empty v-if="!loading && !errorText && trips.length === 0" description="登录后生成的行程会显示在这里。" />
      <a-list v-else-if="loading || trips.length" :data-source="trips" :loading="loading">
        <template #renderItem="{ item }">
          <a-list-item>
            <div class="account-item">
              <div>
                <strong><router-link :to="{ name: 'HistoryTrip', params: { id: item.id } }">{{ item.city }}</router-link></strong>
                <p>{{ item.start_date }} 至 {{ item.end_date }} · 保存于 {{ new Date(item.created_at).toLocaleDateString() }}</p>
              </div>
              <a-space>
                <router-link :to="{ name: 'HistoryTrip', params: { id: item.id } }">查看行程</router-link>
                <a-popconfirm title="删除后无法恢复，确认删除这条行程？" ok-text="删除" cancel-text="取消" @confirm="remove(item.id)">
                  <a-button size="small" danger :loading="removing === item.id" :disabled="loading || removing !== null">删除</a-button>
                </a-popconfirm>
              </a-space>
            </div>
          </a-list-item>
        </template>
      </a-list>
      <div v-if="page > 1 || hasMore" class="account-pagination">
        <a-button :disabled="page === 1 || loading || removing !== null" @click="load(page - 1)">上一页</a-button>
        <span>第 {{ page }} 页</span>
        <a-button :disabled="!hasMore || loading || removing !== null" @click="load(page + 1)">下一页</a-button>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import axios from 'axios'
import { ref, onMounted, watch } from 'vue'
import { gsap } from 'gsap'
import { message } from 'ant-design-vue'
import apiClient, { apiError } from '@/services/api'
import { account } from '@/services/accounts'
import { useViewMotion } from '@/utils/viewMotion'
import type { Page, TripSummary } from '@/types'

const { motionRoot, animate } = useViewMotion(select => {
  gsap.from(select('.account-heading'), { y: 10, opacity: 0.65, duration: 0.34, ease: 'power2.out', clearProps: 'transform,opacity' })
})
const trips = ref<TripSummary[]>([])
const page = ref(1)
const hasMore = ref(false)
const loading = ref(false)
const removing = ref<number | null>(null)
const errorText = ref('')
const needsLogin = ref(false)

function showFailure(error: unknown, fallback: string) {
  errorText.value = apiError(error, fallback)
  needsLogin.value = axios.isAxiosError(error) && error.response?.status === 401
  if (needsLogin.value) {
    account.value = null
    trips.value = []
    hasMore.value = false
  }
}

async function load(targetPage: number) {
  loading.value = true
  errorText.value = ''
  try {
    const { data } = await apiClient.get<Page<TripSummary>>('/api/history', { params: { page: targetPage } })
    trips.value = data.items
    hasMore.value = data.has_more
    page.value = targetPage
  } catch (error) {
    showFailure(error, '无法加载行程历史，请重试')
  } finally {
    loading.value = false
  }
}

async function remove(id: number) {
  if (loading.value || removing.value !== null) return
  removing.value = id
  try {
    await apiClient.delete(`/api/history/${id}`)
    message.success('行程已删除')
    const previousPage = trips.value.length === 1 && page.value > 1
    trips.value = trips.value.filter(trip => trip.id !== id)
    await load(previousPage ? page.value - 1 : page.value)
  } catch (error) {
    showFailure(error, '删除失败，请重试')
  } finally {
    removing.value = null
  }
}

onMounted(() => load(1))

watch(trips, items => {
  if (!items.length || loading.value) return
  animate(select => {
    gsap.from(select('.account-item').slice(0, 10), {
      y: 8, opacity: 0.6, duration: 0.28, stagger: 0.035, ease: 'power2.out', clearProps: 'transform,opacity'
    })
  })
}, { flush: 'post' })
</script>
