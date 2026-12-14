<template>
  <section ref="motionRoot" class="account-page auth-page" aria-labelledby="account-title">
    <div class="account-panel">
      <h1 id="account-title">{{ registering ? '创建账号' : '登录' }}</h1>
      <p>登录后生成的行程会自动保存到行程历史。</p>
      <a-alert v-if="errorText" class="auth-error" type="error" :message="errorText" show-icon />
      <a-config-provider :theme="{ token: { colorPrimary: '#a5442b' } }">
        <a-form :model="form" layout="vertical" :disabled="submitting" @finish="submit">
          <a-form-item label="用户名" name="username" :rules="[usernameRule]">
            <a-input v-model:value="form.username" autocomplete="username" :maxlength="32" />
          </a-form-item>
          <a-form-item label="密码" name="password"
            :rules="[{ required: true, min: 12, max: 128, message: '请输入 12–128 个字符的密码' }]">
            <a-input-password v-model:value="form.password" :autocomplete="registering ? 'new-password' : 'current-password'" />
          </a-form-item>
          <a-button type="primary" html-type="submit" block :loading="submitting">
            {{ registering ? '注册并登录' : '登录' }}
          </a-button>
        </a-form>
      </a-config-provider>
      <p class="auth-switch">
        {{ registering ? '已有账号？' : '还没有账号？' }}
        <router-link :to="{ name: registering ? 'Login' : 'Register', query: route.query }">
          {{ registering ? '去登录' : '去注册' }}
        </router-link>
      </p>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { gsap } from 'gsap'
import { useRoute, useRouter } from 'vue-router'
import { signIn } from '@/services/accounts'
import { apiError } from '@/services/api'
import { useViewMotion } from '@/utils/viewMotion'

const { motionRoot } = useViewMotion(select => {
  gsap.from(select('.account-panel'), { y: 12, opacity: 0.6, duration: 0.38, ease: 'power2.out', clearProps: 'transform,opacity' })
})
const route = useRoute()
const router = useRouter()
const registering = computed(() => route.name === 'Register')
const form = reactive({ username: '', password: '' })
const submitting = ref(false)
const errorText = ref('')
const usernameRule = {
  required: true,
  pattern: /^[\p{L}\p{N}_-]{3,32}$/u,
  transform: (value: string) => value.trim(),
  message: '请输入 3–32 个字母、汉字、数字、下划线或连字符'
}

async function submit() {
  if (submitting.value) return
  submitting.value = true
  errorText.value = ''
  try {
    await signIn(registering.value ? 'register' : 'login', { ...form, username: form.username.trim() })
    const next = route.query.next
    const target = typeof next === 'string' && next.startsWith('/') && !next.startsWith('//')
      ? router.resolve(next)
      : null
    await router.replace(target?.meta.requiresAccount ? target.fullPath : '/')
  } catch (error) {
    errorText.value = apiError(error, '暂时无法连接服务器，请稍后重试')
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.auth-page { max-width: 420px; margin-top: clamp(24px, 8vh, 80px); }
.auth-page p { color: #59625c; }
.auth-error { margin-bottom: 16px; }
.auth-switch { margin: 16px 0 0; text-align: center; }
</style>
