// 类型定义

export interface Location {
  longitude: number
  latitude: number
}

export interface Attraction {
  name: string
  address: string
  location: Location
  visit_duration: number
  description: string
  category?: string
  rating?: number
  image_url?: string
  ticket_price?: number | null
  matched_preferences?: string[]
}

export interface Meal {
  type: 'breakfast' | 'lunch' | 'dinner' | 'snack'
  name: string
  address?: string
  location?: Location
  poi_id?: string | null
  description?: string
  estimated_cost?: number | null
}

export interface Hotel {
  name: string
  address: string
  location?: Location
  poi_id?: string | null
  price_range: string
  rating: string
  distance: string
  type: string
  estimated_cost?: number | null
}

export interface Budget {
  total_attractions: number
  total_hotels: number
  total_meals: number
  total_transportation: number
  total: number
  complete?: boolean
}

export interface DayPlan {
  date: string
  day_index: number
  description: string
  transportation: string
  transportation_cost?: number | null
  accommodation: string
  hotel?: Hotel
  attractions: Attraction[]
  meals: Meal[]
}

export interface WeatherInfo {
  date: string
  day_weather: string
  night_weather: string
  day_temp: number
  night_temp: number
  wind_direction: string
  wind_power: string
}

export interface TripPlan {
  city: string
  start_date: string
  end_date: string
  days: DayPlan[]
  weather_info: WeatherInfo[]
  overall_suggestions: string
  budget?: Budget
  planning_request?: TripFormData | null
  reference_estimates?: boolean
}

export interface TripFormData {
  city: string
  start_date: string
  end_date: string
  travel_days: number
  party_size?: number
  budget_limit?: number | null
  transportation: string
  accommodation: string
  preferences: string[]
  free_text_input: string
}

export interface TripPlanResponse {
  success: boolean
  message: string
  data?: TripPlan
  history_id?: number | null
}

export interface Account {
  id: number
  username: string
  role: 'user' | 'admin'
}

export interface TripSummary {
  id: number
  city: string
  start_date: string
  end_date: string
  created_at: string
}

export interface Page<T> {
  items: T[]
  has_more: boolean
}

export interface ManagedAccount extends Account {
  is_active: boolean
  created_at: string
  trip_count: number
}

export interface ManagedTrip extends TripSummary {
  username: string
}

export interface AdminPage<T> extends Page<T> {
  total: number
  page_size: number
}

export interface AdminOverview {
  total_users: number
  suspended_users: number
  total_trips: number
  recent_users: ManagedAccount[]
  recent_trips: ManagedTrip[]
}

