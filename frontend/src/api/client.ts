import axios, { AxiosError } from 'axios'

// All requests go to /api; in development Vite proxies them to Django (vite.config.ts).
export const api = axios.create({ baseURL: '/api' })

const ACCESS_KEY = 'access_token'
const REFRESH_KEY = 'refresh_token'

export const tokens = {
  get access() { return localStorage.getItem(ACCESS_KEY) },
  get refresh() { return localStorage.getItem(REFRESH_KEY) },
  save(access: string, refresh?: string) {
    localStorage.setItem(ACCESS_KEY, access)
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

// Attach the JWT access token to every request
api.interceptors.request.use((config) => {
  if (tokens.access) config.headers.Authorization = `Bearer ${tokens.access}`
  return config
})

// When the access token expires (401), get a new one with the refresh token and repeat the request once.
let refreshing: Promise<string> | null = null

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as (typeof error.config & { _retried?: boolean }) | undefined
    const isAuthCall = original?.url?.startsWith('/auth/token')
    if (error.response?.status !== 401 || !original || original._retried || isAuthCall || !tokens.refresh) {
      return Promise.reject(error)
    }
    original._retried = true
    try {
      refreshing ??= axios
        .post('/api/auth/token/refresh/', { refresh: tokens.refresh })
        .then((res) => res.data.access as string)
      const access = await refreshing
      tokens.save(access)
      original.headers.Authorization = `Bearer ${access}`
      return api(original)
    } catch {
      tokens.clear()
      window.dispatchEvent(new Event('auth:logout'))
      return Promise.reject(error)
    } finally {
      refreshing = null
    }
  },
)

/** Human-readable error text from a DRF response ({detail}, field errors or a list). */
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data
    if (!error.response) return 'Сервер недоступний. Перевірте, чи запущено бекенд.'
    if (typeof data === 'string') return `Помилка ${error.response.status}`
    if (Array.isArray(data)) return String(data[0])
    if (data && typeof data === 'object') {
      if ('detail' in data) return String(data.detail)
      const [field, value] = Object.entries(data)[0] ?? []
      const text = Array.isArray(value) ? value[0] : value
      if (field === 'non_field_errors') return String(text)
      return field ? `${FIELD_NAMES[field] ?? field}: ${typeof text === 'object' ? JSON.stringify(text) : text}` : ''
    }
  }
  return 'Щось пішло не так. Спробуйте ще раз.'
}

const FIELD_NAMES: Record<string, string> = {
  email: 'Email',
  password: 'Пароль',
  first_name: "Ім'я",
  last_name: 'Прізвище',
  title: 'Назва',
  rating: 'Оцінка',
}
