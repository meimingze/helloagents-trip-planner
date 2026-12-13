import axios from 'axios'
import { ref } from 'vue'
import apiClient from './api'
import type { Account } from '@/types'

export const account = ref<Account | null>(null)

export async function restoreAccount() {
  try {
    const { data } = await apiClient.get<Account>('/api/auth/me', { timeout: 5000 })
    account.value = data
  } catch (error) {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      account.value = null
    } else {
      throw error
    }
  }
}

export async function signIn(action: 'login' | 'register', credentials: { username: string; password: string }) {
  const { data } = await apiClient.post<Account>(`/api/auth/${action}`, credentials, { timeout: 15000 })
  sessionStorage.removeItem('tripPlan')
  account.value = data
}

export async function signOut() {
  await apiClient.post('/api/auth/logout', undefined, { timeout: 10000 })
  sessionStorage.removeItem('tripPlan')
  account.value = null
}
