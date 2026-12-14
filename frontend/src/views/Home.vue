<template>
  <div ref="motionRoot" class="travel-home">
    <section class="hero" aria-labelledby="home-title">
      <div class="hero-copy">
        <p class="hero-label"><CompassOutlined /> AI 旅行规划</p>
        <h1 id="home-title" :aria-label="heroTitle">
          <span v-for="(character, index) in heroTitle" :key="index" class="hero-letter" aria-hidden="true">{{ character }}</span>
        </h1>
        <p class="hero-description">选好目的地和日期，把景点、住宿与路线排进一份行程。</p>
        <a href="#trip-planner" class="hero-link">开始规划 <ArrowDownOutlined /></a>
      </div>
    </section>

    <section id="trip-planner" class="planner" aria-labelledby="planner-title">
      <div class="planner-heading">
        <div><h2 id="planner-title">{{ draft ? '调整规划条件' : '规划你的旅行' }}</h2><p>选择一座城市和 1 至 {{ MAX_TRAVEL_DAYS }} 天的日期，再填写人数与全团预算。</p></div>
        <span v-if="formData.start_date && formData.end_date" class="day-count"><span :key="travelDays" class="day-count-value">{{ travelDays }}</span> 天</span>
      </div>

      <a-config-provider :theme="{ token: { colorPrimary: '#a5442b', borderRadius: 10, controlHeightLG: 48 } }">
        <a-form :model="formData" layout="vertical" :disabled="loading" @finish="handleSubmit">
          <div class="travel-dates">
            <a-form-item class="city-field" label="目的地城市" name="city" :rules="[{ required: true, whitespace: true, message: '请输入目的地城市' }]">
              <a-input v-model:value="formData.city" :maxlength="64" size="large" placeholder="例如：杭州">
                <template #prefix><EnvironmentOutlined /></template>
              </a-input>
            </a-form-item>
            <a-form-item label="出发日期" name="start_date" :rules="[{ required: true, message: '请选择出发日期' }]">
              <a-date-picker v-model:value="formData.start_date" size="large" placeholder="选择出发日期" />
            </a-form-item>
            <a-form-item label="返回日期" name="end_date" :rules="[{ required: true, message: '请选择返回日期' }]">
              <a-date-picker v-model:value="formData.end_date" size="large" placeholder="选择返回日期" :disabled-date="isEndDateDisabled" />
            </a-form-item>
          </div>

          <div class="preference-grid">
            <a-form-item label="出游人数" name="party_size" :rules="[{ required: true, type: 'number', message: '请输入出游人数' }]">
              <a-input-number v-model:value="formData.party_size" :min="1" :step="1" size="large" addon-after="人" />
            </a-form-item>
            <a-form-item label="全团预算" name="budget_limit" :rules="[{ required: true, type: 'number', message: '请输入全团预算' }]">
              <a-input-number v-model:value="formData.budget_limit" :min="0" :step="1" size="large" addon-after="元" placeholder="例如：1600" />
            </a-form-item>
          </div>

          <details class="preferences" :open="draft ? true : undefined">
            <summary>旅行偏好 <span>选填</span></summary>
            <div class="preferences-content">
              <div class="preference-grid">
                <a-form-item label="交通方式" name="transportation">
                  <a-select v-model:value="formData.transportation" size="large" :options="transportOptions" />
                </a-form-item>
                <a-form-item label="住宿偏好" name="accommodation">
                  <a-select v-model:value="formData.accommodation" size="large" :options="hotelOptions" />
                </a-form-item>
              </div>
              <a-form-item label="想体验什么？" name="preferences">
                <a-checkbox-group v-model:value="formData.preferences" class="interest-list">
                  <a-checkbox v-for="interest in interests" :key="interest" :value="interest">{{ interest }}</a-checkbox>
                </a-checkbox-group>
              </a-form-item>
              <a-form-item
                label="其他要求"
                name="free_text_input"
                extra="用于本次规划。规划会使用模型和地图服务，请只填写出行需求，例如「少走路」，避免填写联系方式或私人地址。"
              >
                <a-textarea v-model:value="formData.free_text_input" :rows="3" placeholder="例如：想去看升旗，或希望路线适合带孩子出行" />
              </a-form-item>
            </div>
          </details>

          <div class="form-actions">
            <a-button type="primary" html-type="submit" size="large" :loading="loading" class="submit-button">
              {{ loading ? '正在生成行程' : draft ? '重新生成方案' : '生成我的行程' }}
              <ArrowRightOutlined v-if="!loading" />
            </a-button>
            <p v-if="loading" class="loading-status" role="status">已等待 {{ elapsedSeconds }} 秒，请保持页面开启。</p>
            <p v-else class="loading-status">
              <template v-if="account">
                <a-checkbox v-model:checked="saveToHistory">保存本次行程到历史</a-checkbox>
                <span v-if="!saveToHistory"> 仅在当前标签页查看</span>
              </template>
              <template v-else><router-link to="/login">登录</router-link>后可保存规划并在行程历史中查看。</template>
            </p>
          </div>
        </a-form>
      </a-config-provider>
    </section>

    <section class="inspiration" aria-labelledby="inspiration-title">
      <h2 id="inspiration-title">目的地灵感</h2>
      <div class="destinations">
        <button v-for="destination in destinations" :key="destination.city" type="button" class="destination" :disabled="loading" @click="chooseCity(destination.city)">
          <span><strong>{{ destination.city }}</strong><span class="destination-note">{{ destination.note }}</span></span>
          <ArrowRightOutlined />
        </button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { gsap } from 'gsap'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import { ArrowDownOutlined, ArrowRightOutlined, CompassOutlined, EnvironmentOutlined } from '@ant-design/icons-vue'
import { generateTripPlan } from '@/services/api'
import { account } from '@/services/accounts'
import { takeTripDraft } from '@/services/tripDraft'
import { useViewMotion } from '@/utils/viewMotion'
import type { TripFormData } from '@/types'
import dayjs, { type Dayjs } from 'dayjs'

type TripFormState = Omit<TripFormData, 'start_date' | 'end_date' | 'travel_days' | 'party_size' | 'budget_limit'> & {
  start_date: Dayjs | null
  end_date: Dayjs | null
  party_size: number | null
  budget_limit: number | null
}

const router = useRouter()
const heroTitle = '下一站，去哪里？'
const { motionRoot } = useViewMotion(select => {
  const entrance = gsap.timeline({ defaults: { ease: 'power2.out', clearProps: 'transform,opacity' } })
  entrance.from(select('.hero-label'), { y: 8, opacity: 0.45, duration: 0.35 }, 0)
  entrance.from(select('.hero-letter'), { y: 20, opacity: 0.22, duration: 0.5, stagger: 0.038 }, 0.04)
  entrance.from(select('.hero-description, .hero-link'), { y: 9, opacity: 0.55, duration: 0.38, stagger: 0.07 }, 0.25)
  entrance.from(select('.planner'), { y: 14, duration: 0.52 }, 0.16)
  entrance.from(select('.destination'), { y: 10, opacity: 0.65, duration: 0.34, stagger: 0.07 }, 0.32)
})
const MAX_TRAVEL_DAYS = 30
const draft = takeTripDraft()
const loading = ref(false)
const saveToHistory = ref(true)
const elapsedSeconds = ref(0)
let elapsedTimer: ReturnType<typeof setInterval> | undefined
let active = true
const formData = reactive<TripFormState>({
  city: draft?.city ?? '',
  start_date: draft ? dayjs(draft.start_date) : null,
  end_date: draft ? dayjs(draft.end_date) : null,
  party_size: draft?.party_size ?? 1,
  budget_limit: draft?.budget_limit ?? null,
  transportation: draft?.transportation ?? '公共交通',
  accommodation: draft?.accommodation ?? '经济型酒店',
  preferences: draft?.preferences ?? [],
  free_text_input: ''
})

const interests = ['历史文化', '自然风光', '美食', '购物', '艺术', '休闲']
const transportOptions = ['公共交通', '自驾', '步行', '混合'].map(value => ({ label: value, value }))
const hotelOptions = ['经济型酒店', '舒适型酒店', '豪华酒店', '民宿'].map(value => ({ label: value, value }))
const destinations = [
  { city: '杭州', note: '西湖漫步 · 江南茶香' },
  { city: '成都', note: '街巷美食 · 慢生活' },
  { city: '西安', note: '古城探索 · 历史文化' }
]

const travelDays = computed(() => {
  const { start_date: start, end_date: end } = formData
  return start && end ? end.startOf('day').diff(start.startOf('day'), 'day') + 1 : 0
})

const isEndDateDisabled = (date: Dayjs) => {
  const start = formData.start_date
  return !!start && (date.isBefore(start, 'day') || date.isAfter(start.add(MAX_TRAVEL_DAYS - 1, 'day'), 'day'))
}

watch(() => formData.start_date, () => {
  if (formData.end_date && isEndDateDisabled(formData.end_date)) formData.end_date = null
})

function chooseCity(city: string) {
  formData.city = city
  document.getElementById('trip-planner')?.scrollIntoView({ block: 'start' })
}

function stopTimer() {
  if (elapsedTimer !== undefined) clearInterval(elapsedTimer)
  elapsedTimer = undefined
}

onBeforeUnmount(() => {
  active = false
  stopTimer()
})

async function handleSubmit() {
  if (loading.value) return
  const { city, start_date: start, end_date: end, party_size: partySize, budget_limit: budgetLimit } = formData
  if (!city.trim() || !start?.isValid() || !end?.isValid() || isEndDateDisabled(end)) {
    message.error(`请填写目的地，并选择 1 至 ${MAX_TRAVEL_DAYS} 天的旅行日期`)
    return
  }
  if (/[、,，;；/／|→]/u.test(city)) {
    message.error('每次只填写一座目的地城市')
    return
  }
  if (partySize === null || !Number.isSafeInteger(partySize) || partySize < 1 ||
      budgetLimit === null || !Number.isSafeInteger(budgetLimit) || budgetLimit < 0) {
    message.error('请填写正整数人数和非负整数预算（元）')
    return
  }

  loading.value = true
  const planningAccount = account.value?.id
  const shouldSave = Boolean(planningAccount) && saveToHistory.value
  elapsedSeconds.value = 0
  const startedAt = Date.now()
  elapsedTimer = setInterval(() => {
    elapsedSeconds.value = Math.floor((Date.now() - startedAt) / 1000)
  }, 1000)

  try {
    const response = await generateTripPlan({
      ...formData,
      city: city.trim(),
      start_date: start.format('YYYY-MM-DD'),
      end_date: end.format('YYYY-MM-DD'),
      party_size: partySize,
      budget_limit: budgetLimit,
      travel_days: travelDays.value
    }, shouldSave)
    if (!active || planningAccount !== account.value?.id) return
    if (!response.success || !response.data) {
      message.error(response.message || '生成行程失败')
      return
    }
    if (response.history_id) {
      sessionStorage.removeItem('tripPlan')
      await router.push({ name: 'HistoryTrip', params: { id: response.history_id } })
      return
    }
    if (shouldSave) message.warning('登录会话已失效，这次行程暂存在当前标签页')
    sessionStorage.setItem('tripPlan', JSON.stringify(response.data))
    await router.push('/result')
  } catch (error: unknown) {
    if (active) message.error(error instanceof Error ? error.message : '生成行程失败，请稍后重试')
  } finally {
    stopTimer()
    loading.value = false
  }
}
</script>

<style scoped>
.travel-home {
  --ink: #232d27;
  --muted: #59625c;
  --accent: #a5442b;
  width: min(1200px, calc(100% - 48px));
  margin: 0 auto;
  padding: 20px 0 64px;
  color: var(--ink);
}

.hero {
  display: grid;
  align-items: center;
  min-height: 430px;
  padding: 48px clamp(25px, 6vw, 82px) 76px;
  border-radius: 24px;
  background: linear-gradient(90deg, #14221de8, #14221d8c 58%, #14221d19),
    #293a30 url('/images/travel-mountains.jpg') center 55% / cover no-repeat;
  color: #fff;
}

.hero-copy { max-width: 620px; }
.hero-label { display: flex; align-items: center; gap: 8px; color: #f5dfc5; font-size: 14px; }
.hero h1 {
  margin: 16px 0;
  color: inherit;
  font-family: 'Noto Serif SC', 'Songti SC', 'SimSun', Georgia, serif;
  font-size: clamp(38px, 6vw, 76px);
  font-weight: 700;
  line-height: 1.12;
}

.hero-description { margin: 0; color: #f3f1ea; font-size: clamp(15px, 2vw, 18px); line-height: 1.8; }
.hero-link { display: inline-flex; gap: 10px; align-items: center; margin-top: 22px; color: #fff; text-underline-offset: 4px; }
.hero-link:hover { color: #f5dfc5; }
.planner {
  position: relative;
  width: min(100% - 64px, 1040px);
  margin: -46px auto 0;
  padding: clamp(20px, 4vw, 38px);
  border: 1px solid #e8e4dc;
  border-radius: 20px;
  background: #fff;
  box-shadow: 0 14px 40px #31302710;
  scroll-margin-top: 16px;
}

.planner-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 22px; }
.planner-heading h2, .inspiration h2 { margin: 0 0 8px; color: var(--ink); font-size: 24px; font-weight: 700; }
.planner-heading p { margin: 0; color: var(--muted); line-height: 1.6; }
.day-count { flex: none; border-radius: 30px; padding: 6px 12px; color: #3e5846; background: #edf3eb; }
.hero-letter, .day-count-value { display: inline-block; }
.travel-dates { display: grid; grid-template-columns: 1.35fr 1fr 1fr; gap: 16px; }
.preference-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.preference-grid :deep(.ant-input-number-group-wrapper) { width: 100%; }
.planner :deep(.ant-picker), .planner :deep(.ant-select) { width: 100%; }
.planner :deep(.ant-form-item-label > label) { color: var(--ink); font-weight: 600; }
.planner :deep(.ant-input-prefix) { color: var(--accent); margin-inline-end: 9px; }
.preferences { border-block: 1px solid #ece8e0; }
.preferences summary { padding: 14px 0; cursor: pointer; font-weight: 600; }
.preferences summary span { margin-left: 8px; color: var(--muted); font-size: 13px; font-weight: 400; }
.preferences-content { padding-top: 8px; }
.interest-list { display: flex; flex-wrap: wrap; gap: 8px; }
.interest-list :deep(.ant-checkbox-wrapper) { margin: 0; padding: 7px 10px; border: 1px solid #e8e4dc; border-radius: 8px; }
.interest-list :deep(.ant-checkbox-wrapper-checked) { border-color: #cb8e7c; background: #fff5f0; }
.form-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 14px; margin-top: 20px; }
.submit-button { min-width: 180px; font-weight: 650; }
.loading-status { margin: 0; color: var(--muted); }
.inspiration { width: min(100% - 64px, 1040px); margin: 34px auto 0; }
.inspiration h2 { margin-bottom: 14px; }
.destinations { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.destination {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  text-align: left;
  padding: 16px 18px;
  border: 1px solid #e8e4dc;
  border-radius: 12px;
  background: #fff;
  color: var(--ink);
  cursor: pointer;
}
.destination:hover:not(:disabled) { border-color: var(--accent); background: #fffaf6; }
.destination:disabled { cursor: default; opacity: .6; }
.destination strong, .destination-note { display: block; }
.destination strong { margin-bottom: 4px; font-size: 16px; }
.destination-note { color: var(--muted); font-size: 13px; }
.destination > .anticon { color: var(--accent); }
@media (prefers-reduced-motion: no-preference) {
  .day-count-value, .preferences[open] .preferences-content { animation: reveal-detail 260ms ease-out; }
  .destination > .anticon { transition: transform 180ms ease-out; }
  .destination:hover:not(:disabled) > .anticon { transform: translateX(3px); }
}
@keyframes reveal-detail {
  from { transform: translateY(5px); opacity: 0.55; }
  to { transform: translateY(0); opacity: 1; }
}
.hero-link:focus-visible, summary:focus-visible, .destination:focus-visible { outline: 2px solid #b95d41; outline-offset: 3px; }

@media (max-width: 760px) {
  .travel-home { width: calc(100% - 24px); padding-top: 8px; }
  .hero { min-height: 350px; padding-bottom: 60px; border-radius: 18px; }
  .planner, .inspiration { width: calc(100% - 20px); }
  .planner { margin-top: -28px; }
  .travel-dates { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 12px; }
  .city-field { grid-column: 1 / -1; }
  .destinations { grid-template-columns: 1fr; }
}

@media (max-width: 380px) {
  .travel-dates, .preference-grid { grid-template-columns: 1fr; gap: 0; }
  .submit-button { width: 100%; }
}
</style>
