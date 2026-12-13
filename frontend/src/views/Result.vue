<template>
  <div class="result-container">
    <!-- 页面头部 -->
    <div class="page-header">
      <a-button class="back-button" size="large" @click="goBack">
        ← {{ historyId ? '行程历史' : '返回首页' }}
      </a-button>
      <a-space v-if="tripPlan" size="middle">
        <a-button v-if="!editMode && canCompleteRecommendations" type="primary" :loading="completingPlaces" @click="completePlaces">
          补齐具体餐厅和酒店
        </a-button>
        <a-button v-if="!editMode" :disabled="completingPlaces" @click="regenerate">调整预算与偏好</a-button>
        <a-button v-if="!editMode" :disabled="completingPlaces" @click="toggleEditMode" type="default">
          ✏️ 编辑行程
        </a-button>
        <a-button v-else @click="saveChanges" type="primary" :loading="saving">
          💾 保存修改
        </a-button>
        <a-button v-if="editMode" @click="cancelEdit" type="default" :disabled="saving">
          ❌ 取消编辑
        </a-button>

        <!-- 导出按钮 -->
        <a-dropdown v-if="!editMode">
          <template #overlay>
            <a-menu>
              <a-menu-item key="image" @click="exportAsImage">
                📷 导出为图片
              </a-menu-item>
              <a-menu-item key="pdf" @click="exportAsPDF">
                📄 导出为PDF
              </a-menu-item>
            </a-menu>
          </template>
          <a-button type="default">
            📥 导出行程 <DownOutlined />
          </a-button>
        </a-dropdown>
      </a-space>
    </div>

    <div v-if="tripPlan" class="content-wrapper">
      <div class="main-content">
        <section id="overview" class="trip-heading">
          <div><p class="eyebrow">YOUR NEXT JOURNEY · 专属旅行计划</p>
            <h1>{{ tripPlan.city }}，出发吧</h1>
            <p class="trip-date">
              {{ tripPlan.start_date }} — {{ tripPlan.end_date }}
              <template v-if="tripPlan.planning_request"> · {{ tripPlan.planning_request.party_size ?? 1 }} 人</template>
            </p>
            <a-space v-if="tripPlan.planning_request?.preferences.length" wrap size="small" aria-label="所选兴趣">
              <a-tag v-for="preference in tripPlan.planning_request.preferences" :key="preference" color="green">{{ preference }}</a-tag>
            </a-space>
          </div>
          <nav class="section-links" aria-label="行程导航">
            <a href="#days" @click.prevent="scrollToSection({ key: 'days' })">每日行程</a>
            <a v-if="tripPlan.budget" href="#budget" @click.prevent="scrollToSection({ key: 'budget' })">预算</a>
            <a href="#suggestions" @click.prevent="scrollToSection({ key: 'suggestions' })">出行建议</a>
          </nav>
        </section>
        <section class="trip-stats" aria-label="行程概览">
          <div><span>旅行天数</span><strong>{{ tripPlan.days.length }}<small> 天</small></strong></div>
          <div><span>计划景点</span><strong>{{ attractionCount }}<small> 处</small></strong></div>
          <div><span>交通方式</span><strong class="transport-stat">{{ tripPlan.days[0]?.transportation || '自由安排' }}</strong></div>
          <div><span>{{ tripPlan.budget?.complete === false ? '已知费用' : '预计费用' }}</span><strong>{{ tripPlan.budget ? `¥${tripPlan.budget.total.toLocaleString()}` : '待估算' }}</strong></div>
        </section>
        <div class="trip-workspace">
          <div class="itinerary-column">
        <a-card id="days" title="📅 每日行程" :bordered="false" class="days-card">
          <a-tabs v-model:activeKey="selectedDay" class="day-tabs" :animated="false">
            <a-tab-pane
              v-for="(day, index) in tripPlan.days"
              :key="index"
              :id="`day-${index}`"
            >
              <template #tab>
                <div class="day-header">
                  <span class="day-title">第{{ day.day_index + 1 }}天</span>
                  <span class="day-date">{{ day.date }}</span>
                </div>
              </template>

              <!-- 行程基本信息 -->
              <div class="day-info">
                <div class="info-row">
                  <span class="label">📝 行程描述:</span>
                  <span class="value">{{ day.description }}</span>
                </div>
                <div class="info-row">
                  <span class="label">🚗 交通方式:</span>
                  <span class="value">{{ day.transportation }}</span>
                </div>
                <div class="info-row">
                  <span class="label">🏨 住宿:</span>
                  <span class="value">{{ day.accommodation }}</span>
                </div>
              </div>

              <!-- 景点安排 -->
              <a-divider orientation="left">🎯 景点安排</a-divider>
              <a-list
                :data-source="day.attractions"
                :grid="{ gutter: 16, xs: 1, sm: 1, md: 1, lg: 2, xl: 2, xxl: 2 }"
              >
                <template #renderItem="{ item, index }">
                  <a-list-item>
                    <a-card :title="item.name" size="small" class="attraction-card">
                      <!-- 编辑模式下的操作按钮 -->
                      <template #extra v-if="editMode">
                        <a-space>
                          <a-button
                            size="small"
                            @click="moveAttraction(selectedDay, index, 'up')"
                            :disabled="index === 0"
                          >
                            ↑
                          </a-button>
                          <a-button
                            size="small"
                            @click="moveAttraction(selectedDay, index, 'down')"
                            :disabled="index === day.attractions.length - 1"
                          >
                            ↓
                          </a-button>
                          <a-button
                            size="small"
                            danger
                            @click="deleteAttraction(selectedDay, index)"
                          >
                            🗑️
                          </a-button>
                        </a-space>
                      </template>

                      <!-- 景点图片 -->
                      <div class="attraction-image-wrapper">
                        <img
                          :src="getAttractionImage(item.name, index)"
                          :alt="item.name"
                          class="attraction-image"
                          @error="handleImageError"
                        />
                        <div class="attraction-badge">
                          <span class="badge-number">{{ index + 1 }}</span>
                        </div>
                        <div v-if="item.ticket_price" class="price-tag">
                          ¥{{ item.ticket_price }}
                        </div>
                      </div>

                      <!-- 编辑模式下可编辑的字段 -->
                      <div v-if="editMode">
                        <p><strong>地址:</strong></p>
                        <a-input v-model:value="item.address" size="small" style="margin-bottom: 8px" />

                        <p><strong>游览时长(分钟):</strong></p>
                        <a-input-number v-model:value="item.visit_duration" :min="10" :max="480" size="small" style="width: 100%; margin-bottom: 8px" />

                        <p><strong>描述:</strong></p>
                        <a-textarea v-model:value="item.description" :rows="2" size="small" style="margin-bottom: 8px" />
                      </div>

                      <!-- 查看模式 -->
                      <div v-else>
                        <a-space v-if="item.matched_preferences?.length" wrap size="small" aria-label="匹配兴趣">
                          <a-tag v-for="preference in item.matched_preferences" :key="preference" color="green">{{ preference }}</a-tag>
                        </a-space>
                        <p><strong>地址:</strong> {{ item.address }}</p>
                        <p><strong>游览时长:</strong> {{ item.visit_duration }}分钟</p>
                        <details class="attraction-details"><summary>景点介绍</summary><p>{{ item.description }}</p></details>
                        <p v-if="item.rating"><strong>评分:</strong> {{ item.rating }}⭐</p>
                      </div>
                      <a-button v-if="!editMode" type="link" class="locate-button" @click="focusAttraction(selectedDay, index)">📍 在地图中查看</a-button>
                    </a-card>
                  </a-list-item>
                </template>
              </a-list>

              <!-- 酒店推荐 -->
              <a-divider v-if="index < tripPlan.days.length - 1 || day.hotel" orientation="left">🏨 住宿推荐</a-divider>
              <a-card v-if="day.hotel && day.hotel.name !== '住宿预算预留'" size="small" class="hotel-card">
                <template #title>
                  <span class="hotel-title">{{ day.hotel.name }}</span>
                </template>
                <a-descriptions :column="2" size="small">
                  <a-descriptions-item v-if="day.hotel.address" label="地址">{{ day.hotel.address }}</a-descriptions-item>
                  <a-descriptions-item v-if="day.hotel.type" label="类型">{{ day.hotel.type }}</a-descriptions-item>
                  <a-descriptions-item v-if="day.hotel.price_range" label="价格范围">{{ day.hotel.price_range }}</a-descriptions-item>
                  <a-descriptions-item v-else-if="day.hotel.estimated_cost != null" label="每间每晚参考">¥{{ day.hotel.estimated_cost }}</a-descriptions-item>
                  <a-descriptions-item v-if="day.hotel.rating" label="评分">{{ day.hotel.rating }}⭐</a-descriptions-item>
                  <a-descriptions-item v-if="day.hotel.distance" label="距离" :span="2">{{ day.hotel.distance }}</a-descriptions-item>
                  <a-descriptions-item v-if="placeLink(day.hotel)" label="地图">
                    <a :href="placeLink(day.hotel)" target="_blank" rel="noopener noreferrer">在高德查看酒店</a>
                  </a-descriptions-item>
                </a-descriptions>
              </a-card>
              <a-alert
                v-else-if="index < tripPlan.days.length - 1"
                type="info"
                show-icon
                :message="`可在 ${day.attractions[day.attractions.length - 1]?.name || tripPlan.city} 周边查找${tripPlan.planning_request?.accommodation || '酒店'}`"
              />
              <p v-if="(index < tripPlan.days.length - 1 || day.hotel) && (tripPlan.planning_request?.transportation || day.transportation).includes('自驾')"
                class="service-note">订房前请向酒店确认停车位、停车费及进出时间。</p>

              <!-- 餐饮安排 -->
              <a-divider orientation="left">🍽️ 餐饮安排</a-divider>
              <a-descriptions v-if="day.meals.length" :column="1" bordered size="small">
                <a-descriptions-item
                  v-for="meal in day.meals"
                  :key="`${meal.type}-${meal.name}`"
                  :label="getMealLabel(meal.type)"
                >
                  {{ meal.name }}
                  <span v-if="meal.address"> · {{ meal.address }}</span>
                  <span v-if="meal.estimated_cost != null"> · 约 ¥{{ meal.estimated_cost }}/人</span>
                  <span v-if="meal.description"> - {{ meal.description }}</span>
                  <a v-if="placeLink(meal)" class="place-link" :href="placeLink(meal)" target="_blank" rel="noopener noreferrer">在高德查看餐厅</a>
                </a-descriptions-item>
              </a-descriptions>
              <a-alert v-else type="info" show-icon message="此行程缺少具体餐饮建议，可在景点周边找餐馆，或调整条件重新生成。" />
            </a-tab-pane>
          </a-tabs>
        </a-card>


          </div>
          <aside class="map-column" aria-label="当天景点地图">
<a-card id="map" :title="`📍 第${selectedDay + 1}天 · 景点地图`" :bordered="false" class="map-card">
              <div class="map-wrapper">
                <div id="amap-container"></div>
                <div v-if="mapLoading || mapError" class="map-status" role="status">
                  <template v-if="mapError">
                    <a-alert type="error" show-icon message="地图加载失败" :description="mapError" />
                    <a-button style="margin-top: 12px" @click="initMap">重新加载地图</a-button>
                  </template>
                  <a-spin v-else tip="正在加载景点地图..." />
                </div>
              </div>
            </a-card>
            <p class="map-caption">图中连线显示游览顺序。点击景点卡片可定位。</p>
            <ul v-if="dailyRoutes.length" class="route-links" aria-label="当天分段路线">
              <li v-for="(segment, index) in dailyRoutes" :key="index">
                <a :href="segment.href" target="_blank" rel="noopener noreferrer">在高德查看 {{ segment.name }} 的路线</a>
              </li>
            </ul>
          </aside>
        </div>
        <div class="trip-extras">
<a-card id="budget" v-if="tripPlan.budget" title="💰 预算明细" :bordered="false" class="budget-card">
              <p v-if="tripPlan.planning_request" class="budget-note">全团 {{ tripPlan.planning_request.party_size ?? 1 }} 人。住宿按每间最多 2 人、按过夜天数估算，交通费用为市内交通。</p>
              <p v-if="tripPlan.reference_estimates" class="budget-note">部分费用采用学生出游参考金额，实际价格以景区或商家为准。</p>
              <p v-if="tripPlan.budget.complete === false" class="budget-note">部分费用待估算，下方金额仅汇总已知费用。</p>
              <div class="budget-grid">
                <div class="budget-item">
                  <div class="budget-label">景点门票</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_attractions }}</div>
                </div>
                <div class="budget-item">
                  <div class="budget-label">酒店住宿</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_hotels }}</div>
                </div>
                <div class="budget-item">
                  <div class="budget-label">餐饮费用</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_meals }}</div>
                </div>
                <div class="budget-item">
                  <div class="budget-label">交通费用</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_transportation }}</div>
                </div>
              </div>
              <div class="budget-total">
                <span class="total-label">{{ budgetTotalLabel }}</span>
                <span class="total-value">¥{{ tripPlan.budget.total }}</span>
              </div>
              <div v-if="budgetLimit != null" class="budget-limit">
                <span>全团预算上限 ¥{{ budgetLimit.toLocaleString() }}</span>
                <a-tag v-if="tripPlan.budget.total > budgetLimit" color="red">
                  {{ tripPlan.budget.complete === false ? '已知费用超预算' : '超出预算' }} ¥{{ (tripPlan.budget.total - budgetLimit).toLocaleString() }}
                </a-tag>
                <a-tag v-else-if="tripPlan.budget.complete === false" color="orange">待确认是否超预算</a-tag>
                <a-tag v-else color="green">预算内 · 余 ¥{{ (budgetLimit - tripPlan.budget.total).toLocaleString() }}</a-tag>
              </div>
            </a-card>
          <a-card id="suggestions" title="💡 出行建议" :bordered="false" class="suggestions-card">
            <p class="suggestions-text" :class="{ 'is-collapsed': !suggestionsExpanded }">{{ tripPlan.overall_suggestions || '暂无额外建议，出发前请确认开放时间与天气。' }}</p>
            <a-button v-if="tripPlan.overall_suggestions" type="link" @click="suggestionsExpanded = !suggestionsExpanded">{{ suggestionsExpanded ? '收起建议 ↑' : '展开全部建议 ↓' }}</a-button>
          </a-card>
        </div>
        <a-card id="weather" v-if="tripPlan.weather_info && tripPlan.weather_info.length > 0" title="天气信息" class="weather-section" :bordered="false">
        <a-list
          :data-source="tripPlan.weather_info"
          :grid="{ gutter: 16, xs: 1, sm: 2, md: 3, lg: 3, xl: 3, xxl: 3 }"
        >
          <template #renderItem="{ item }">
            <a-list-item>
              <a-card size="small" class="weather-card">
                <div class="weather-date">{{ item.date }}</div>
                <div class="weather-info-row">
                  <span class="weather-icon">☀️</span>
                  <div>
                    <div class="weather-label">白天</div>
                    <div class="weather-value">{{ item.day_weather }} {{ item.day_temp }}°C</div>
                  </div>
                </div>
                <div class="weather-info-row">
                  <span class="weather-icon">🌙</span>
                  <div>
                    <div class="weather-label">夜间</div>
                    <div class="weather-value">{{ item.night_weather }} {{ item.night_temp }}°C</div>
                  </div>
                </div>
                <div class="weather-wind">
                  💨 {{ item.wind_direction }} {{ item.wind_power }}
                </div>
              </a-card>
            </a-list-item>
          </template>
        </a-list>
        </a-card>
      </div>
    </div>

    <a-spin v-else-if="loadingPlan" tip="正在读取行程…" />
    <a-alert v-else-if="loadError" type="error" :message="loadError" show-icon>
      <template #action>
        <router-link v-if="needsLogin" :to="{ name: 'Login', query: { next: route.fullPath } }">重新登录</router-link>
        <a-button v-else size="small" @click="loadPlan">重试</a-button>
      </template>
    </a-alert>
    <a-empty v-else description="没有找到旅行计划数据">
      <template #image>
        <div style="font-size: 80px;">🗺️</div>
      </template>
      <template #description>
        <span style="color: #999;">暂无旅行计划数据,请先创建行程</span>
      </template>
      <a-button type="primary" @click="goBack">返回首页创建行程</a-button>
    </a-empty>

    <!-- 回到顶部按钮 -->
    <a-back-top :visibility-height="300">
      <div class="back-top-button">
        ↑
      </div>
    </a-back-top>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import axios from 'axios'
import { message } from 'ant-design-vue'
import { DownOutlined } from '@ant-design/icons-vue'
import AMapLoader from '@amap/amap-jsapi-loader'
import html2canvas from 'html2canvas'
import jsPDF from 'jspdf'
import type { Location, TripPlan } from '@/types'
import apiClient, { apiError } from '@/services/api'
import { account } from '@/services/accounts'
import { recalculateTripBudget } from '@/services/tripBudget'
import { setTripDraft } from '@/services/tripDraft'

const router = useRouter()
const route = useRoute()
const historyId = typeof route.params.id === 'string' ? route.params.id : null
const tripPlan = ref<TripPlan | null>(null)
const loadingPlan = ref(false)
const loadError = ref('')
const needsLogin = ref(false)
const saving = ref(false)
const completingPlaces = ref(false)
const editMode = ref(false)
const originalPlan = ref<TripPlan | null>(null)
const attractionPhotos = ref<Record<string, string>>({})
const selectedDay = ref(0)
const suggestionsExpanded = ref(false)
const attractionCount = computed(() => tripPlan.value?.days.reduce((total, day) => total + day.attractions.length, 0) ?? 0)
const budgetLimit = computed(() => tripPlan.value?.planning_request?.budget_limit)
const budgetTotalLabel = computed(() => {
  if (tripPlan.value?.budget?.complete === false) return '已知费用小计'
  return tripPlan.value?.planning_request ? '全团预计总费用' : '预估总费用'
})
const selectedAttractions = computed(() => tripPlan.value?.days[selectedDay.value]?.attractions ?? [])
const mealKinds = ['breakfast', 'lunch', 'dinner']
const snackOnly = /咖啡|奶茶|冷饮|甜品|茶艺|酒吧|糕饼/u
const canCompleteRecommendations = computed(() => {
  const plan = tripPlan.value
  if (!historyId || !plan?.planning_request) return false
  return plan.days.some((day, index) =>
    (index < plan.days.length - 1 && (!day.hotel || !placeLink(day.hotel))) ||
    mealKinds.some(kind => !day.meals.some(meal =>
      meal.type === kind && placeLink(meal) && (kind === 'breakfast' || !snackOnly.test(meal.name))
    ))
  )
})

function validLocation(location?: Location | null): location is Location {
  return !!location && Number.isFinite(location.longitude) && Number.isFinite(location.latitude) &&
    Math.abs(location.longitude) <= 180 && Math.abs(location.latitude) <= 90 &&
    (location.longitude !== 0 || location.latitude !== 0)
}

function placeLink(place: { name: string; location?: Location | null; poi_id?: string | null }) {
  const params = new URLSearchParams({ src: 'helloagents-trip-planner' })
  if (place.poi_id) {
    params.set('poiid', place.poi_id)
  } else if (validLocation(place.location)) {
    params.set('position', `${place.location.longitude},${place.location.latitude}`)
    params.set('name', place.name)
  } else {
    return undefined
  }
  return `https://uri.amap.com/marker?${params}`
}

const dailyRoutes = computed(() => {
  const mode = tripPlan.value?.planning_request?.transportation ?? tripPlan.value?.days[selectedDay.value]?.transportation
  const routeMode = mode === '自驾' ? 'car' : mode === '公共交通' ? 'bus' : 'walk'
  return selectedAttractions.value.slice(1).flatMap((destination, index) => {
    const origin = selectedAttractions.value[index]
    if (!validLocation(origin.location) || !validLocation(destination.location)) return []
    const params = new URLSearchParams({
      from: `${origin.location.longitude},${origin.location.latitude}`,
      to: `${destination.location.longitude},${destination.location.latitude}`,
      mode: routeMode
    })
    return [{ href: `https://uri.amap.com/navigation?${params}`, name: `${origin.name} → ${destination.name}` }]
  })
})
let mapSdk: any = null
const attractionMarkers = new Map<string, any>()
let map: any = null
const mapLoading = ref(false)
const mapError = ref('')
let mapLoadId = 0
let mounted = true

async function loadPlan() {
  loadingPlan.value = true
  loadError.value = ''
  try {
    if (historyId) {
      const { data } = await apiClient.get<TripPlan>(`/api/history/${historyId}`)
      if (!mounted) return
      tripPlan.value = data
    } else {
      const data = sessionStorage.getItem('tripPlan')
      if (data) tripPlan.value = JSON.parse(data)
    }
  } catch (error) {
    loadError.value = apiError(error, '无法读取行程，请重试')
    needsLogin.value = axios.isAxiosError(error) && error.response?.status === 401
    if (needsLogin.value && mounted) account.value = null
  } finally {
    loadingPlan.value = false
  }
  if (mounted && tripPlan.value) {
    void loadAttractionPhotos()
    await nextTick()
    if (mounted) void initMap()
  }
}

onMounted(loadPlan)

onBeforeUnmount(() => {
  mounted = false
  mapLoadId += 1
  map?.destroy()
  map = null
})

const goBack = () => {
  router.push(historyId ? '/history' : '/')
}

async function completePlaces() {
  if (!historyId || completingPlaces.value) return
  completingPlaces.value = true
  try {
    const { data } = await apiClient.post<TripPlan>(`/api/history/${historyId}/recommendations`, undefined, { timeout: 40000 })
    if (mounted) {
      tripPlan.value = data
      if (canCompleteRecommendations.value) message.info('已补齐查到的店名，其余安排待确认')
      else message.success('已更新餐厅和酒店推荐')
    }
  } catch (error) {
    if (mounted) message.error(apiError(error, '暂时无法补齐餐厅和酒店，请稍后重试'))
  } finally {
    completingPlaces.value = false
  }
}

function regenerate() {
  if (!tripPlan.value) return
  const plan = tripPlan.value
  setTripDraft(plan.planning_request ?? {
    city: plan.city, start_date: plan.start_date, end_date: plan.end_date, travel_days: plan.days.length,
    transportation: plan.days[0]?.transportation || '公共交通',
    accommodation: plan.days[0]?.accommodation || '经济型酒店',
    preferences: [], free_text_input: ''
  })
  void router.push({ name: 'Home', hash: '#trip-planner' })
}

// 滚动到指定区域
const scrollToSection = ({ key }: { key: string }) => {
  const element = document.getElementById(key)
  if (element) {
    element.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
}

// 切换编辑模式
const toggleEditMode = () => {
  editMode.value = true
  // 保存原始数据用于取消编辑
  originalPlan.value = JSON.parse(JSON.stringify(tripPlan.value))
  message.info('进入编辑模式')
}

// 保存修改
const saveChanges = async () => {
  if (!tripPlan.value || saving.value) return
  saving.value = true
  try {
    if (historyId) {
      await apiClient.put(`/api/history/${historyId}`, tripPlan.value)
    } else {
      sessionStorage.setItem('tripPlan', JSON.stringify(tripPlan.value))
    }
  } catch (error) {
    message.error(apiError(error, '保存失败，修改仍保留在当前页面'))
    return
  } finally {
    saving.value = false
  }
  if (!mounted) return
  editMode.value = false
  message.success('修改已保存')
}

// 取消编辑
const cancelEdit = () => {
  if (originalPlan.value) {
    tripPlan.value = JSON.parse(JSON.stringify(originalPlan.value))
  }
  editMode.value = false
  message.info('已取消编辑')
}

// 删除景点
const deleteAttraction = (dayIndex: number, attrIndex: number) => {
  if (!tripPlan.value || saving.value) return

  const day = tripPlan.value.days[dayIndex]
  if (day.attractions.length <= 1) {
    message.warning('每天至少需要保留一个景点')
    return
  }

  day.attractions.splice(attrIndex, 1)
  recalculateTripBudget(tripPlan.value)
  message.success('景点已删除')
}

// 移动景点顺序
const moveAttraction = (dayIndex: number, attrIndex: number, direction: 'up' | 'down') => {
  if (!tripPlan.value || saving.value) return

  const day = tripPlan.value.days[dayIndex]
  const attractions = day.attractions

  if (direction === 'up' && attrIndex > 0) {
    [attractions[attrIndex], attractions[attrIndex - 1]] = [attractions[attrIndex - 1], attractions[attrIndex]]
  } else if (direction === 'down' && attrIndex < attractions.length - 1) {
    [attractions[attrIndex], attractions[attrIndex + 1]] = [attractions[attrIndex + 1], attractions[attrIndex]]
  }
}

const getMealLabel = (type: string): string => {
  const labels: Record<string, string> = {
    breakfast: '早餐',
    lunch: '午餐',
    dinner: '晚餐',
    snack: '小吃'
  }
  return labels[type] || type
}

// 加载所有景点图片
const loadAttractionPhotos = async () => {
  if (!tripPlan.value) return

  const promises: Promise<void>[] = []

  tripPlan.value.days.forEach(day => {
    day.attractions.forEach(attraction => {
      const promise = apiClient.get('/api/poi/photo', { params: { name: attraction.name }, timeout: 15000 })
        .then(res => res.data)
        .then(data => {
          if (data.success && data.data.photo_url) {
            attractionPhotos.value[attraction.name] = data.data.photo_url
          }
        })
        .catch(err => {
          console.error(`获取${attraction.name}图片失败:`, err)
        })

      promises.push(promise)
    })
  })

  await Promise.all(promises)
}

// 获取景点图片
const getAttractionImage = (name: string, index: number): string => {
  // 如果已加载真实图片,返回真实图片
  if (attractionPhotos.value[name]) {
    return attractionPhotos.value[name]
  }

  // 返回一个纯色占位图(避免跨域问题)
  const colors = [
    { start: '#667eea', end: '#764ba2' },
    { start: '#f093fb', end: '#f5576c' },
    { start: '#4facfe', end: '#00f2fe' },
    { start: '#43e97b', end: '#38f9d7' },
    { start: '#fa709a', end: '#fee140' }
  ]
  const colorIndex = index % colors.length
  const { start, end } = colors[colorIndex]

  // 使用base64编码避免中文问题
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300">
    <defs>
      <linearGradient id="grad${index}" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" style="stop-color:${start};stop-opacity:1" />
        <stop offset="100%" style="stop-color:${end};stop-opacity:1" />
      </linearGradient>
    </defs>
    <rect width="400" height="300" fill="url(#grad${index})"/>
    <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" font-family="sans-serif" font-size="24" font-weight="bold" fill="white">${name}</text>
  </svg>`

  return `data:image/svg+xml;base64,${btoa(unescape(encodeURIComponent(svg)))}`
}

// 图片加载失败时的处理
const handleImageError = (event: Event) => {
  const img = event.target as HTMLImageElement
  // 使用灰色占位图
  img.src = 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="400" height="300"%3E%3Crect width="400" height="300" fill="%23f0f0f0"/%3E%3Ctext x="50%25" y="50%25" dominant-baseline="middle" text-anchor="middle" font-family="sans-serif" font-size="18" fill="%23999"%3E图片加载失败%3C/text%3E%3C/svg%3E'
}



// 导出为图片
const exportAsImage = async () => {
  try {
    message.loading({ content: '正在生成图片...', key: 'export', duration: 0 })

    const element = document.querySelector('.main-content') as HTMLElement
    if (!element) {
      throw new Error('未找到内容元素')
    }

    // 创建一个独立的容器
    const exportContainer = document.createElement('div')
    exportContainer.style.width = element.offsetWidth + 'px'
    exportContainer.style.backgroundColor = '#f5f7fa'
    exportContainer.style.padding = '20px'

    // 复制所有内容
    exportContainer.innerHTML = element.innerHTML

    // 处理地图截图
    const mapContainer = document.getElementById('amap-container')
    if (mapContainer && map) {
      const mapCanvas = mapContainer.querySelector('canvas')
      if (mapCanvas) {
        const mapSnapshot = mapCanvas.toDataURL('image/png')
        const exportMapContainer = exportContainer.querySelector('#amap-container')
        if (exportMapContainer) {
          exportMapContainer.innerHTML = `<img src="${mapSnapshot}" style="width:100%;height:100%;object-fit:cover;" />`
        }
      }
    }

    // 移除所有ant-card类,替换为纯div
    const cards = exportContainer.querySelectorAll('.ant-card')
    cards.forEach((card) => {
      const cardEl = card as HTMLElement
      try {
        cardEl.className = '' // 移除所有类
        cardEl.style.setProperty('background-color', '#ffffff')
        cardEl.style.setProperty('border-radius', '12px')
        cardEl.style.setProperty('box-shadow', '0 4px 12px rgba(0, 0, 0, 0.1)')
        cardEl.style.setProperty('margin-bottom', '20px')
        cardEl.style.setProperty('overflow', 'hidden')
      } catch (err) {
        console.error('设置卡片样式失败:', err)
      }
    })

    // 处理卡片头部
    const cardHeads = exportContainer.querySelectorAll('.ant-card-head')
    cardHeads.forEach((head) => {
      const headEl = head as HTMLElement
      try {
        headEl.style.setProperty('background-color', '#667eea')
        headEl.style.setProperty('color', '#ffffff')
        headEl.style.setProperty('padding', '16px 24px')
        headEl.style.setProperty('font-size', '18px')
        headEl.style.setProperty('font-weight', '600')
      } catch (err) {
        console.error('设置卡片头部样式失败:', err)
      }
    })

    // 处理卡片内容
    const cardBodies = exportContainer.querySelectorAll('.ant-card-body')
    cardBodies.forEach((body) => {
      const bodyEl = body as HTMLElement
      bodyEl.style.setProperty('background-color', '#ffffff')
      bodyEl.style.setProperty('padding', '24px')
    })

    // 处理酒店卡片头部
    const hotelCards = exportContainer.querySelectorAll('.hotel-card')
    hotelCards.forEach((card) => {
      const head = card.querySelector('.ant-card-head') as HTMLElement
      if (head) {
        head.style.setProperty('background-color', '#1976d2')
      }
      (card as HTMLElement).style.setProperty('background-color', '#e3f2fd')
    })

    // 处理天气卡片
    const weatherCards = exportContainer.querySelectorAll('.weather-card')
    weatherCards.forEach((card) => {
      (card as HTMLElement).style.setProperty('background-color', '#e0f7fa')
    })

    // 处理预算总计
    const budgetTotal = exportContainer.querySelector('.budget-total')
    if (budgetTotal) {
      const el = budgetTotal as HTMLElement
      el.style.setProperty('background-color', '#667eea')
      el.style.setProperty('color', '#ffffff')
      el.style.setProperty('padding', '20px')
      el.style.setProperty('border-radius', '12px')
      el.style.setProperty('margin-bottom', '20px')
    }

    // 处理预算项
    const budgetItems = exportContainer.querySelectorAll('.budget-item')
    budgetItems.forEach((item) => {
      const el = item as HTMLElement
      el.style.setProperty('background-color', '#f5f7fa')
      el.style.setProperty('padding', '16px')
      el.style.setProperty('border-radius', '8px')
      el.style.setProperty('margin-bottom', '12px')
    })

    // 添加到body(隐藏)
    exportContainer.style.position = 'absolute'
    exportContainer.style.left = '-9999px'
    document.body.appendChild(exportContainer)

    const canvas = await html2canvas(exportContainer, {
      backgroundColor: '#f5f7fa',
      scale: 2,
      logging: false,
      useCORS: true,
      allowTaint: true
    })

    // 移除容器
    document.body.removeChild(exportContainer)

    // 转换为图片并下载
    const link = document.createElement('a')
    link.download = `旅行计划_${tripPlan.value?.city}_${new Date().getTime()}.png`
    link.href = canvas.toDataURL('image/png')
    link.click()

    message.success({ content: '图片导出成功!', key: 'export' })
  } catch (error: any) {
    console.error('导出图片失败:', error)
    message.error({ content: `导出图片失败: ${error.message}`, key: 'export' })
  }
}

// 导出为PDF
const exportAsPDF = async () => {
  try {
    message.loading({ content: '正在生成PDF...', key: 'export', duration: 0 })

    const element = document.querySelector('.main-content') as HTMLElement
    if (!element) {
      throw new Error('未找到内容元素')
    }

    // 创建一个独立的容器
    const exportContainer = document.createElement('div')
    exportContainer.style.width = element.offsetWidth + 'px'
    exportContainer.style.backgroundColor = '#f5f7fa'
    exportContainer.style.padding = '20px'

    // 复制所有内容
    exportContainer.innerHTML = element.innerHTML

    // 处理地图截图
    const mapContainer = document.getElementById('amap-container')
    if (mapContainer && map) {
      const mapCanvas = mapContainer.querySelector('canvas')
      if (mapCanvas) {
        const mapSnapshot = mapCanvas.toDataURL('image/png')
        const exportMapContainer = exportContainer.querySelector('#amap-container')
        if (exportMapContainer) {
          exportMapContainer.innerHTML = `<img src="${mapSnapshot}" style="width:100%;height:100%;object-fit:cover;" />`
        }
      }
    }

    // 移除所有ant-card类,替换为纯div
    const cards = exportContainer.querySelectorAll('.ant-card')
    cards.forEach((card) => {
      const cardEl = card as HTMLElement
      try {
        cardEl.className = ''
        cardEl.style.setProperty('background-color', '#ffffff')
        cardEl.style.setProperty('border-radius', '12px')
        cardEl.style.setProperty('box-shadow', '0 4px 12px rgba(0, 0, 0, 0.1)')
        cardEl.style.setProperty('margin-bottom', '20px')
        cardEl.style.setProperty('overflow', 'hidden')
      } catch (err) {
        console.error('设置卡片样式失败:', err)
      }
    })

    // 处理卡片头部
    const cardHeads = exportContainer.querySelectorAll('.ant-card-head')
    cardHeads.forEach((head) => {
      const headEl = head as HTMLElement
      try {
        headEl.style.setProperty('background-color', '#667eea')
        headEl.style.setProperty('color', '#ffffff')
        headEl.style.setProperty('padding', '16px 24px')
        headEl.style.setProperty('font-size', '18px')
        headEl.style.setProperty('font-weight', '600')
      } catch (err) {
        console.error('设置卡片头部样式失败:', err)
      }
    })

    // 处理卡片内容
    const cardBodies = exportContainer.querySelectorAll('.ant-card-body')
    cardBodies.forEach((body) => {
      const bodyEl = body as HTMLElement
      bodyEl.style.setProperty('background-color', '#ffffff')
      bodyEl.style.setProperty('padding', '24px')
    })

    // 处理酒店卡片头部
    const hotelCards = exportContainer.querySelectorAll('.hotel-card')
    hotelCards.forEach((card) => {
      const head = card.querySelector('.ant-card-head') as HTMLElement
      if (head) {
        head.style.setProperty('background-color', '#1976d2')
      }
      (card as HTMLElement).style.setProperty('background-color', '#e3f2fd')
    })

    // 处理天气卡片
    const weatherCards = exportContainer.querySelectorAll('.weather-card')
    weatherCards.forEach((card) => {
      (card as HTMLElement).style.setProperty('background-color', '#e0f7fa')
    })

    // 处理预算总计
    const budgetTotal = exportContainer.querySelector('.budget-total')
    if (budgetTotal) {
      const el = budgetTotal as HTMLElement
      el.style.setProperty('background-color', '#667eea')
      el.style.setProperty('color', '#ffffff')
      el.style.setProperty('padding', '20px')
      el.style.setProperty('border-radius', '12px')
      el.style.setProperty('margin-bottom', '20px')
    }

    // 处理预算项
    const budgetItems = exportContainer.querySelectorAll('.budget-item')
    budgetItems.forEach((item) => {
      const el = item as HTMLElement
      el.style.setProperty('background-color', '#f5f7fa')
      el.style.setProperty('padding', '16px')
      el.style.setProperty('border-radius', '8px')
      el.style.setProperty('margin-bottom', '12px')
    })

    // 添加到body(隐藏)
    exportContainer.style.position = 'absolute'
    exportContainer.style.left = '-9999px'
    document.body.appendChild(exportContainer)

    const canvas = await html2canvas(exportContainer, {
      backgroundColor: '#f5f7fa',
      scale: 2,
      logging: false,
      useCORS: true,
      allowTaint: true
    })

    // 移除容器
    document.body.removeChild(exportContainer)

    const imgData = canvas.toDataURL('image/png')
    const pdf = new jsPDF({
      orientation: 'portrait',
      unit: 'mm',
      format: 'a4'
    })

    const imgWidth = 210 // A4宽度(mm)
    const imgHeight = (canvas.height * imgWidth) / canvas.width

    // 如果内容高度超过一页,分页处理
    let heightLeft = imgHeight
    let position = 0

    pdf.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight)
    heightLeft -= 297 // A4高度

    while (heightLeft > 0) {
      position = heightLeft - imgHeight
      pdf.addPage()
      pdf.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight)
      heightLeft -= 297
    }

    pdf.save(`旅行计划_${tripPlan.value?.city}_${new Date().getTime()}.pdf`)

    message.success({ content: 'PDF导出成功!', key: 'export' })
  } catch (error: any) {
    console.error('导出PDF失败:', error)
    message.error({ content: `导出PDF失败: ${error.message}`, key: 'export' })
  }
}

// 初始化地图
const initMap = async () => {
  const loadId = ++mapLoadId
  mapLoading.value = true
  mapError.value = ''
  let timeoutId: ReturnType<typeof setTimeout> | undefined
  try {
    const key = import.meta.env.VITE_AMAP_WEB_JS_KEY?.trim()
    const securityJsCode = import.meta.env.VITE_AMAP_SECURITY_JS_CODE?.trim()
    if (!key || key.startsWith('your_')) {
      throw new Error('请在 frontend/.env 中填写 VITE_AMAP_WEB_JS_KEY（Web端 JS API 类型的 Key），然后重启前端服务。后端 Web服务 Key 不能用于此处。')
    }
    if (!securityJsCode || securityJsCode.startsWith('your_')) {
      throw new Error('请在 frontend/.env 中填写 VITE_AMAP_SECURITY_JS_CODE（与 JS API Key 配套的安全密钥），然后重启前端服务。')
    }

    // 安全配置必须在加载高德 SDK 之前设置。
    window._AMapSecurityConfig = { securityJsCode }
    const AMap = await Promise.race([
      AMapLoader.load({ key, version: '2.0' }),
      new Promise<never>((_, reject) => {
        timeoutId = setTimeout(() => reject(new Error('地图脚本加载超时，请检查网络是否能访问 webapi.amap.com，然后重试。')), 20000)
      })
    ])
    if (loadId !== mapLoadId) return
    map?.destroy()

    // 创建地图实例
    map = new AMap.Map('amap-container', {
      zoom: 12,
      center: [116.397128, 39.916527], // 默认中心点(北京)
      viewMode: '2D'
    })

    // 添加当天景点标记
    mapSdk = AMap
    addAttractionMarkers(AMap)

  } catch (error) {
    if (loadId !== mapLoadId) return
    map?.destroy()
    map = null
    const detail = error instanceof Error ? error.message : String(error)
    mapError.value = `${detail} 如配置已填写，请核对 Key 类型、安全密钥和高德控制台的域名白名单。`
  } finally {
    if (timeoutId !== undefined) clearTimeout(timeoutId)
    if (loadId === mapLoadId) mapLoading.value = false
  }
}

// 添加景点标记
const addAttractionMarkers = (AMap: any) => {
  if (!tripPlan.value) return

  map.clearMap()
  attractionMarkers.clear()
  const markers: any[] = []
  const allAttractions: any[] = []

  // 收集所有景点
  tripPlan.value.days.forEach((day, dayIndex) => {
    if (dayIndex !== selectedDay.value) return
    day.attractions.forEach((attraction, attrIndex) => {
      if (validLocation(attraction.location)) {
        allAttractions.push({
          ...attraction,
          dayIndex,
          attrIndex
        })
      }
    })
  })

  // 创建标记
  allAttractions.forEach((attraction, index) => {
    const marker = new AMap.Marker({
      position: [attraction.location.longitude, attraction.location.latitude],
      title: attraction.name,
      label: {
        content: `<div style="background: #4CAF50; color: white; padding: 4px 8px; border-radius: 4px; font-size: 12px;">${index + 1}</div>`,
        offset: new AMap.Pixel(0, -30)
      }
    })

    // 地图 SDK 接受 DOM 节点，行程文本由浏览器按纯文本渲染。
    const content = document.createElement('div')
    content.style.padding = '10px'
    const title = document.createElement('h4')
    title.textContent = attraction.name
    title.style.margin = '0 0 8px'
    content.append(title)
    for (const text of [
      `地址：${attraction.address}`,
      `游览时长：${attraction.visit_duration} 分钟`,
      `描述：${attraction.description}`,
      `第 ${attraction.dayIndex + 1} 天 · 景点 ${attraction.attrIndex + 1}`
    ]) {
      const line = document.createElement('p')
      line.style.margin = '4px 0'
      line.textContent = text
      content.append(line)
    }
    const infoWindow = new AMap.InfoWindow({
      content,
      offset: new AMap.Pixel(0, -30)
    })

    // 点击标记显示信息窗口
    marker.on('click', () => {
      infoWindow.open(map, marker.getPosition())
    })

    attractionMarkers.set(`${attraction.dayIndex}:${attraction.attrIndex}`, marker)
    markers.push(marker)
  })

  // 添加标记到地图
  map.add(markers)

  // 自动调整视野以包含所有标记
  if (allAttractions.length > 0) {
    map.setFitView(markers)
  }

  // 绘制路线
  drawRoutes(AMap, allAttractions)
}

watch(() => selectedAttractions.value.slice(), () => {
  if (map && mapSdk) addAttractionMarkers(mapSdk)
})

const focusAttraction = (dayIndex: number, attrIndex: number) => {
  const marker = attractionMarkers.get(`${dayIndex}:${attrIndex}`)
  if (!map || !marker) {
    message.info('地图尚未就绪，或该景点没有有效坐标')
    return
  }
  map.setZoomAndCenter(15, marker.getPosition())
  marker.emit('click', { target: marker })
  if (window.innerWidth < 1000) document.getElementById('map')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

// 绘制路线
const drawRoutes = (AMap: any, attractions: any[]) => {
  if (attractions.length < 2) return

  // 按天分组绘制路线
  const dayGroups: any = {}
  attractions.forEach(attr => {
    if (!dayGroups[attr.dayIndex]) {
      dayGroups[attr.dayIndex] = []
    }
    dayGroups[attr.dayIndex].push(attr)
  })

  // 为每天的景点绘制路线
  Object.values(dayGroups).forEach((dayAttractions: any) => {
    if (dayAttractions.length < 2) return

    const path = dayAttractions.map((attr: any) => [
      attr.location.longitude,
      attr.location.latitude
    ])

    const polyline = new AMap.Polyline({
      path: path,
      strokeColor: '#1890ff',
      strokeWeight: 4,
      strokeOpacity: 0.8,
      strokeStyle: 'solid',
      showDir: true // 显示方向箭头
    })

    map.add(polyline)
  })
}
</script>

<style scoped>
.result-container {
  min-height: 100vh;
  background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
  padding: 40px 20px;
}

.page-header {
  max-width: 1200px;
  margin: 0 auto 30px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  animation: fadeInDown 0.6s ease-out;
}

.back-button {
  border-radius: 8px;
  font-weight: 500;
}

/* 内容布局 */
.content-wrapper {
  max-width: 1400px;
  margin: 0 auto;
  display: flex;
  gap: 24px;
}

.side-nav {
  width: 240px;
  flex-shrink: 0;
}

.side-nav :deep(.ant-menu) {
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  background: white;
}

.side-nav :deep(.ant-menu-item) {
  margin: 4px 8px;
  border-radius: 8px;
  transition: all 0.3s ease;
}

.side-nav :deep(.ant-menu-item-selected) {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
}

.side-nav :deep(.ant-menu-item:hover) {
  background: rgba(102, 126, 234, 0.1);
}

.main-content {
  flex: 1;
  min-width: 0;
}

/* 景点图片样式 */
.attraction-image-wrapper {
  position: relative;
  margin-bottom: 12px;
  border-radius: 8px;
  overflow: hidden;
}

.attraction-image {
  width: 100%;
  height: 200px;
  object-fit: cover;
  transition: transform 0.3s ease;
}

.attraction-image-wrapper:hover .attraction-image {
  transform: scale(1.05);
}

.attraction-badge {
  position: absolute;
  top: 12px;
  left: 12px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: bold;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
}

.badge-number {
  font-size: 18px;
}

.price-tag {
  position: absolute;
  top: 12px;
  right: 12px;
  background: rgba(255, 77, 79, 0.9);
  color: white;
  padding: 4px 12px;
  border-radius: 12px;
  font-weight: bold;
  font-size: 14px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
}

/* 天气卡片样式 */
.weather-card {
  background: linear-gradient(135deg, #e0f7fa 0%, #b2ebf2 100%);
  border: none !important;
  transition: all 0.3s ease;
}

.weather-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 16px rgba(0, 0, 0, 0.15);
}

.weather-date {
  font-size: 16px;
  font-weight: bold;
  color: #00796b;
  margin-bottom: 12px;
  text-align: center;
}

.weather-info-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}

.weather-icon {
  font-size: 24px;
}

.weather-label {
  font-size: 12px;
  color: #666;
}

.weather-value {
  font-size: 16px;
  font-weight: 600;
  color: #00796b;
}

.weather-wind {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid rgba(0, 121, 107, 0.2);
  text-align: center;
  color: #00796b;
  font-size: 14px;
}

/* 回到顶部按钮 */
.back-top-button {
  width: 50px;
  height: 50px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  font-weight: bold;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
  cursor: pointer;
  transition: all 0.3s ease;
}

.back-top-button:hover {
  transform: scale(1.1);
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.4);
}

/* 酒店卡片样式 */
.hotel-card {
  background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%);
  border: none !important;
}

.hotel-card :deep(.ant-card-head) {
  background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
}

.hotel-title {
  color: white !important;
  font-weight: 600;
}

/* 顶部信息区布局 */
.top-info-section {
  display: flex;
  gap: 20px;
  margin-bottom: 20px;
}

.left-info {
  flex: 0 0 400px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.right-map {
  flex: 1;
}

/* 行程概览卡片 */
.overview-card {
  height: fit-content;
}

.overview-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.info-label {
  font-size: 14px;
  font-weight: 600;
  color: #666;
}

.info-value {
  font-size: 15px;
  color: #333;
  line-height: 1.6;
}

/* 预算卡片 */
.budget-card {
  height: fit-content;
}
.budget-note { margin: 0 0 12px; color: #59625c; }
.service-note { margin: 10px 0 0; color: #59625c; }
.place-link { display: inline-block; margin-left: 8px; }
.budget-limit { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 12px; margin-top: 12px; }
.route-links { display: grid; gap: 6px; padding-left: 18px; overflow-wrap: anywhere; }

.budget-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
  margin-bottom: 16px;
}

.budget-item {
  text-align: center;
  padding: 12px;
  background: linear-gradient(135deg, #f5f7fa 0%, #ffffff 100%);
  border-radius: 8px;
  border: 1px solid #e8e8e8;
}

.budget-label {
  font-size: 13px;
  color: #666;
  margin-bottom: 8px;
}

.budget-value {
  font-size: 20px;
  font-weight: 700;
  color: #1890ff;
}

.budget-total {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 8px;
  color: white;
}

.total-label {
  font-size: 16px;
  font-weight: 600;
}

.total-value {
  font-size: 28px;
  font-weight: 700;
}

/* 地图卡片 */
.map-card {
  height: 100%;
  min-height: 500px;
  display: flex;
  flex-direction: column;
}

.map-card :deep(.ant-card-body) {
  flex: 1;
  min-height: 440px;
  padding: 0;
}

.map-wrapper {
  position: relative;
  height: 500px;
}

#amap-container {
  width: 100%;
  height: 100%;
}

.map-status {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: #f8fafc;
}

/* 每日行程卡片 */
.days-card {
  margin-top: 20px;
}

.day-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
}

.day-title {
  font-size: 18px;
  font-weight: 600;
  color: #333;
}

.day-date {
  font-size: 14px;
  color: #999;
}

.day-info {
  margin-bottom: 20px;
  padding: 16px;
  background: linear-gradient(135deg, #f5f7fa 0%, #ffffff 100%);
  border-radius: 8px;
  border: 1px solid #e8e8e8;
}

.info-row {
  display: flex;
  gap: 12px;
  margin-bottom: 8px;
}

.info-row:last-child {
  margin-bottom: 0;
}

.info-row .label {
  font-weight: 600;
  color: #666;
  min-width: 100px;
}

.info-row .value {
  color: #333;
  flex: 1;
}

/* 卡片样式优化 */
:deep(.ant-card) {
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  margin-bottom: 20px;
  transition: all 0.3s ease;
  animation: fadeInUp 0.6s ease-out;
}

:deep(.ant-card:hover) {
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
}

:deep(.ant-card-head) {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white !important;
  border-radius: 12px 12px 0 0;
  font-weight: 600;
}

:deep(.ant-card-head-title) {
  color: white !important;
  font-size: 18px;
}

:deep(.ant-card-head-title span) {
  color: white !important;
}

/* Collapse样式 */
:deep(.ant-collapse) {
  border: none;
  background: transparent;
}

:deep(.ant-collapse-item) {
  margin-bottom: 16px;
  border: 1px solid #e8e8e8;
  border-radius: 12px;
  overflow: hidden;
}

:deep(.ant-collapse-header) {
  background: linear-gradient(135deg, #f5f7fa 0%, #ffffff 100%);
  padding: 16px 20px !important;
  font-weight: 600;
}

:deep(.ant-collapse-content) {
  border-top: 1px solid #e8e8e8;
}

:deep(.ant-collapse-content-box) {
  padding: 20px;
}

/* 统计卡片样式 */
:deep(.ant-statistic-title) {
  font-size: 14px;
  color: #666;
  margin-bottom: 8px;
}

:deep(.ant-statistic-content) {
  font-size: 24px;
  font-weight: 600;
  color: #1890ff;
}

/* 景点卡片样式 */
:deep(.ant-list-item) {
  transition: all 0.3s ease;
}

:deep(.ant-list-item:hover) {
  transform: scale(1.02);
}

/* 动画 */
@keyframes fadeInDown {
  from {
    opacity: 0;
    transform: translateY(-20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 以每日行程为主的双栏布局 */
.result-container { background: #f4f6fb; padding: 28px 32px 64px; }
.page-header { max-width: 1400px; margin-bottom: 28px; flex-wrap: wrap; gap: 16px; }
.page-header :deep(.ant-space) { flex-wrap: wrap; }
.content-wrapper { display: block; }
.main-content { width: 100%; }
.trip-heading { display: flex; align-items: center; justify-content: space-between; gap: 24px; margin-bottom: 28px; }
.eyebrow { color: #7563bd; font-size: 12px; letter-spacing: 1.6px; margin-bottom: 10px; }
.trip-heading h1 { margin: 0 0 8px; color: #23304a; font-size: clamp(28px, 3vw, 40px); font-weight: 750; }
.trip-date { margin: 0; color: #737e93; }
.section-links { display: flex; gap: 8px; flex-wrap: wrap; }
.section-links a { padding: 9px 16px; border-radius: 20px; background: white; color: #62539c; font-weight: 500; }
.section-links a:hover { background: #eeeafa; }
.trip-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; margin-bottom: 28px; }
.trip-stats > div { background: white; border: 1px solid #e9edf5; border-radius: 14px; padding: 20px 24px; min-width: 0; }
.trip-stats span { display: block; color: #7a8395; font-size: 13px; margin-bottom: 8px; }
.trip-stats strong { display: block; color: #344166; font-size: 28px; line-height: 1.3; overflow-wrap: anywhere; }
.trip-stats small { font-size: 14px; font-weight: 400; }
.trip-stats .transport-stat { font-size: 19px; padding-top: 7px; }
.trip-workspace { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); align-items: start; gap: 24px; }
.itinerary-column { min-width: 0; }
.map-column { position: sticky; top: 24px; min-width: 0; }
.days-card { margin-top: 0; }
.map-card { height: auto; min-height: 0; margin-bottom: 12px !important; }
.map-card :deep(.ant-card-body) { min-height: 0; }
.map-wrapper { height: 500px; }
.map-caption { text-align: center; color: #8a92a4; font-size: 12px; line-height: 1.8; margin: 0 12px; }
.day-tabs :deep(.ant-tabs-nav) { margin-bottom: 20px; }
.day-tabs .day-header { flex-direction: column; align-items: flex-start; gap: 3px; }
.day-title { font-size: 15px; }
.day-date { font-size: 12px; }
.day-info { background: #f8f9fd; border: 0; padding: 16px; }
.info-row { gap: 8px; }
.info-row .label { min-width: 92px; font-size: 13px; }
.info-row .value { font-size: 13px; line-height: 1.7; }
.attraction-image { height: 150px; display: block; }
.attraction-details { margin: 12px 0; color: #6c7588; line-height: 1.8; }
.attraction-details summary { cursor: pointer; color: #6a59a4; }
.attraction-details p { margin-top: 8px; }
.locate-button { padding-left: 0; }
.trip-extras { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; align-items: start; }
.suggestions-text { line-height: 1.95; color: #59657a; white-space: pre-line; overflow-wrap: anywhere; }
.suggestions-text.is-collapsed { display: -webkit-box; -webkit-line-clamp: 5; -webkit-box-orient: vertical; overflow: hidden; }
.suggestions-card :deep(.ant-btn) { padding-left: 0; }
.budget-total { background: #f0edfa; color: #62519b; }
.budget-value { color: #62519b; }
.weather-section { margin-top: 4px; }
:deep(.ant-card) { box-shadow: 0 3px 16px rgba(40, 52, 86, 0.04); animation: none; }
:deep(.ant-card-head) { background: white; border-bottom: 1px solid #edf0f6; color: #344166 !important; }
:deep(.ant-card-head-title), :deep(.ant-card-head-title span) { color: #344166 !important; font-size: 16px; }
:deep(.ant-card-small .ant-card-head-title) { white-space: normal; }
:deep(.ant-list-item:hover) { transform: none; }
:deep(.ant-card-body) { overflow-wrap: anywhere; }
:deep([id]) { scroll-margin-top: 24px; }
@media (max-width: 1100px) {
  .trip-workspace { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
  .trip-stats > div { padding: 18px; }
}
@media (max-width: 999px) {
  .trip-workspace, .trip-extras { grid-template-columns: minmax(0, 1fr); }
  .map-column { position: static; margin-bottom: 24px; }
  .map-wrapper { height: 380px; }
  .trip-heading { align-items: flex-start; flex-direction: column; gap: 16px; }
}
/* 响应式设计 */
@media (max-width: 768px) {
  .result-container {
    padding: 20px 10px;
  }

  .page-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
  }
  .trip-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .trip-stats strong { font-size: 24px; }
  .trip-stats .transport-stat { font-size: 17px; }
  .trip-stats > div { padding: 16px; }
  .section-links a { padding: 8px 12px; }
  .map-wrapper { height: 320px; }
  :deep(.ant-card-body) { padding: 16px; }
  .map-card :deep(.ant-card-body) { padding: 0; }
  .day-info .info-row { flex-direction: column; gap: 2px; }
}
</style>

