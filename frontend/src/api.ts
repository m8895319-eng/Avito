export function apiBaseUrl(): string {
  if (typeof localStorage === 'undefined') return ''
  return (localStorage.getItem('avito_api_base') || '').trim().replace(/\/$/, '')
}

export function setApiBaseUrl(value: string): void {
  if (typeof localStorage === 'undefined') return
  localStorage.setItem('avito_api_base', value.trim().replace(/\/$/, ''))
}

export function apiAccessToken(): string {
  if (typeof localStorage === 'undefined') return ''
  return localStorage.getItem('avito_api_token') || ''
}

export function setApiAccessToken(value: string): void {
  if (typeof localStorage === 'undefined') return
  const token = value.trim()
  if (token) localStorage.setItem('avito_api_token', token)
  else localStorage.removeItem('avito_api_token')
}

async function req<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers || {})
  if (!(typeof FormData !== 'undefined' && options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const token = apiAccessToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const res = await fetch(`${apiBaseUrl()}${path}`, { ...options, headers })
  if (!res.ok) {
    let msg = `Ошибка ${res.status}`
    try {
      const data = await res.json()
      msg = data.detail || msg
    } catch { /* ignore */ }
    throw new Error(msg)
  }
  if (!(res.headers.get('content-type') || '').includes('application/json')) {
    throw new Error('Backend не отвечает API JSON. Проверьте URL сервера и подключение.')
  }
  return res.json() as Promise<T>
}

export const api = {
  listings: (params: Record<string, string | number | boolean> = {}) => {
    const q = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== '' && v !== undefined && v !== null) q.set(k, String(v))
    })
    return req<{ items: any[]; total: number }>(`/api/listings?${q.toString()}`)
  },
  listing: (id: number) => req<any>(`/api/listings/${id}`),
  createListing: (body: any) => req<any>('/api/listings', { method: 'POST', body: JSON.stringify(body) }),
  updateListing: (id: number, body: any) => req<any>(`/api/listings/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteListing: (id: number) => req<any>(`/api/listings/${id}`, { method: 'DELETE' }),
  reanalyze: (id: number) => req<any>(`/api/listings/${id}/reanalyze`, { method: 'POST' }),
  reanalyzeAll: () => req<any>('/api/listings/reanalyze-all', { method: 'POST' }),
  updatePrice: (id: number, price: number, note = '') => req<any>(`/api/listings/${id}/price`, { method: 'POST', body: JSON.stringify({ price, note }) }),
  toggleFavorite: (id: number) => req<{ is_favorite: boolean }>(`/api/listings/${id}/favorite`, { method: 'POST' }),
  favorites: () => req<{ items: any[]; total: number }>('/api/favorites'),
  importUrl: (url: string) => req<any>('/api/listings/import-url', { method: 'POST', body: JSON.stringify({ url }) }),
  importFile: async (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    const token = apiAccessToken()
    const headers = token ? { Authorization: `Bearer ${token}` } : undefined
    const res = await fetch(`${apiBaseUrl()}/api/listings/import-file`, { method: 'POST', body: fd, headers })
    if (!res.ok) {
      let msg = `Ошибка ${res.status}`
      try { msg = (await res.json()).detail || msg } catch { /* ignore */ }
      throw new Error(msg)
    }
    return res.json()
  },
  watchlists: () => req<any[]>('/api/watchlists'),
  createWatchlist: (body: any) => req<any>('/api/watchlists', { method: 'POST', body: JSON.stringify(body) }),
  updateWatchlist: (id: number, body: any) => req<any>(`/api/watchlists/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteWatchlist: (id: number) => req<any>(`/api/watchlists/${id}`, { method: 'DELETE' }),
  checkWatchlist: (id: number) => req<any>(`/api/watchlists/${id}/check`, { method: 'POST' }),
  monitorRun: () => req<any>('/api/monitor/run', { method: 'POST' }),
  notifications: () => req<{ items: any[]; unread: number }>('/api/notifications'),
  readNotification: (id: number) => req<any>(`/api/notifications/${id}/read`, { method: 'POST' }),
  readAllNotifications: () => req<any>('/api/notifications/read-all', { method: 'POST' }),
  naturalSearch: (query: string) => req<any>('/api/search/natural', { method: 'POST', body: JSON.stringify({ query }) }),
  searchHistory: () => req<any[]>('/api/search/history'),
  savedFilters: () => req<any[]>('/api/saved-filters'),
  saveFilter: (body: any) => req<any>('/api/saved-filters', { method: 'POST', body: JSON.stringify(body) }),
  deleteSavedFilter: (id: number) => req<any>(`/api/saved-filters/${id}`, { method: 'DELETE' }),
  categories: () => req<any[]>('/api/categories'),
  createCategory: (body: any) => req<any>('/api/categories', { method: 'POST', body: JSON.stringify(body) }),
  deleteCategory: (id: number) => req<any>(`/api/categories/${id}`, { method: 'DELETE' }),
  brands: () => req<any[]>('/api/brands'),
  createBrand: (body: any) => req<any>('/api/brands', { method: 'POST', body: JSON.stringify(body) }),
  deleteBrand: (id: number) => req<any>(`/api/brands/${id}`, { method: 'DELETE' }),
  analytics: () => req<any>('/api/analytics'),
  history: () => req<any[]>('/api/history'),
  settings: () => req<any>('/api/settings'),
  updateSettings: (values: any) => req<any>('/api/settings', { method: 'POST', body: JSON.stringify({ values }) }),
  testTelegram: () => req<any>('/api/settings/test-telegram', { method: 'POST' }),
  pushPublicKey: () => req<any>('/api/push/public-key'),
  subscribePush: (subscription: any) => req<any>('/api/push/subscribe', { method: 'POST', body: JSON.stringify(subscription) }),
  unsubscribePush: (endpoint: string) => req<any>('/api/push/unsubscribe', { method: 'POST', body: JSON.stringify({ endpoint }) }),
  seedDemo: () => req<any>('/api/seed-demo', { method: 'POST' }),
  deleteDemo: () => req<any>('/api/demo', { method: 'DELETE' }),
  wipeData: () => req<any>('/api/data', { method: 'DELETE' }),
}

export const fmt = (n: number | null | undefined) =>
  n === null || n === undefined ? '—' : Math.round(n).toLocaleString('ru-RU') + ' ₽'

export const riskLabel: Record<string, string> = { low: 'Низкий', medium: 'Средний', high: 'Высокий' }
export const confLabel: Record<string, string> = { high: 'высокая', medium: 'средняя', low: 'низкая (предварительная)' }
