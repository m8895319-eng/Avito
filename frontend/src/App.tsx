import { useCallback, useEffect, useState } from 'react'
import { api, apiAccessToken, apiBaseUrl, setApiAccessToken, setApiBaseUrl } from './api'
import { Listing } from './types'
import DealCard from './components/DealCard'
import DetailModal from './components/DetailModal'
import ImportModal from './components/ImportModal'
import SettingsModal from './components/SettingsModal'
import { WatchlistPanel, AnalyticsPanel, RecentHistoryPanel, SearchHistoryPanel, NotificationsPanel } from './components/Panels'

type Tab = 'best' | 'tech' | 'clothing' | 'favorites' | 'monitor' | 'history' | 'notifications'

const TABS: Array<{ id: Tab; label: string }> = [
  { id: 'best', label: '🔥 Лучшие' },
  { id: 'tech', label: '💻 Техника' },
  { id: 'clothing', label: '👕 Одежда' },
  { id: 'favorites', label: '★ Избранное' },
  { id: 'monitor', label: '📡 Мониторинг' },
  { id: 'history', label: '📊 История' },
  { id: 'notifications', label: '🔔 Уведомления' },
]
const MOBILE_TABS: Tab[] = ['best', 'favorites', 'monitor', 'history', 'notifications']

export default function App() {
  const [tab, setTab] = useState<Tab>('best')
  const [items, setItems] = useState<Listing[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [nlQuery, setNlQuery] = useState('')
  const [nlResult, setNlResult] = useState<any>(null)
  const [filters, setFilters] = useState({ category: '', min_price: '', max_price: '', min_savings_pct: '', min_rating: '', region: '', brand: '', condition: '', risk_level: '', sort: 'rating' })
  const [detailId, setDetailId] = useState<number | null>(null)
  const [showImport, setShowImport] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [favIds, setFavIds] = useState<Set<number>>(new Set())
  const [unread, setUnread] = useState(0)
  const [savedFilters, setSavedFilters] = useState<any[]>([])
  const [catalogCategories, setCatalogCategories] = useState<any[]>([])
  const [filterMsg, setFilterMsg] = useState('')
  const [serverUrl, setServerUrl] = useState(apiBaseUrl())
  const [serverToken, setServerToken] = useState(apiAccessToken())

  const loadFavs = useCallback(() => {
    api.favorites().then((r) => setFavIds(new Set(r.items.map((i: any) => i.id)))).catch(() => {})
    api.notifications().then((r) => setUnread(r.unread)).catch(() => {})
  }, [])

  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const params: Record<string, any> = { sort: filters.sort, limit: 100 }
      if (tab === 'tech') params.group = 'tech'
      if (tab === 'clothing') params.group = 'clothing'
      if (tab === 'favorites') params.favorites_only = true
      if (filters.category) params.category = filters.category
      if (tab === 'best') params.min_rating = filters.min_rating || 60
      else if (filters.min_rating) params.min_rating = filters.min_rating
      if (filters.min_price) params.min_price = filters.min_price
      if (filters.max_price) params.max_price = filters.max_price
      if (filters.min_savings_pct) params.min_savings_pct = filters.min_savings_pct
      if (filters.brand) params.brand = filters.brand
      if (filters.region) params.region = filters.region
      if (filters.condition) params.condition = filters.condition
      if (filters.risk_level) params.risk_level = filters.risk_level
      if (search) params.query = search
      const r = await api.listings(params)
      setItems(r.items); setTotal(r.total)
    } catch (e: any) {
      setError(e.message)
    } finally { setLoading(false) }
  }, [tab, filters, search])

  useEffect(() => { load(); loadFavs() }, [load, loadFavs])
  useEffect(() => { api.savedFilters().then(setSavedFilters).catch(() => {}) }, [])
  useEffect(() => { api.categories().then(setCatalogCategories).catch(() => {}) }, [])
  useEffect(() => {
    const refreshUnread = () => api.notifications().then((r) => setUnread(r.unread)).catch(() => {})
    const timer = window.setInterval(refreshUnread, 60_000)
    return () => window.clearInterval(timer)
  }, [])
  useEffect(() => {
    const id = Number(new URLSearchParams(window.location.search).get('listing'))
    if (Number.isInteger(id) && id > 0) setDetailId(id)
  }, [])

  const saveCurrentFilter = async () => {
    const name = prompt('Название сохранённого фильтра:')
    if (!name?.trim()) return
    try {
      await api.saveFilter({ name: name.trim(), filters: { ...filters, search } })
      setSavedFilters(await api.savedFilters())
      setFilterMsg('Фильтр сохранён ✓')
    } catch (e: any) { setError(e.message) }
  }
  const applySavedFilter = (id: string) => {
    const saved = savedFilters.find((f) => String(f.id) === id)
    if (!saved) return
    const f = saved.filters || {}
    setFilters({
      category: f.category || '', min_price: f.min_price || '', max_price: f.max_price || '',
      min_savings_pct: f.min_savings_pct || '', min_rating: f.min_rating || '',
      region: f.region || '', brand: f.brand || '', condition: f.condition || '',
      risk_level: f.risk_level || '', sort: f.sort || 'rating',
    })
    setSearch(f.search || '')
    setFilterMsg(`Применён фильтр «${saved.name}»`)
  }
  const removeSavedFilter = async () => {
    if (!savedFilters.length) return
    const target = savedFilters[0]
    if (!confirm(`Удалить сохранённый фильтр «${target.name}»?`)) return
    await api.deleteSavedFilter(target.id)
    setSavedFilters(await api.savedFilters())
  }

  const toggleFav = async (l: Listing) => {
    const r = await api.toggleFavorite(l.id)
    setFavIds((prev) => {
      const next = new Set(prev)
      if (r.is_favorite) next.add(l.id); else next.delete(l.id)
      return next
    })
    if (tab === 'favorites') load()
  }

  const runNlSearch = async () => {
    if (!nlQuery.trim()) return
    setError('')
    try {
      const r = await api.naturalSearch(nlQuery)
      setNlResult(r)
    } catch (e: any) { setError(e.message) }
  }

  const isFeedTab = ['best', 'tech', 'clothing', 'favorites'].includes(tab)
  const visibleCategories = catalogCategories.filter((c) => tab === 'tech' ? c.group === 'tech' : tab === 'clothing' ? c.group === 'clothing' : true)
  const connectionError = /failed to fetch|networkerror|load failed|backend не отвечает api json|ключ доступа|не авторизован|ошибка 404/i.test(error)

  return (
    <div className="min-h-screen">
      {/* Шапка */}
      <header className="sticky top-0 z-40 bg-graphite/95 backdrop-blur border-b border-line">
        <div className="max-w-6xl mx-auto px-3 py-3 flex items-center gap-2">
          <div className="flex items-center gap-2 shrink-0">
            <span className="text-2xl">💰</span>
            <div className="leading-tight">
              <div className="font-extrabold text-[15px] sm:text-lg">AVITO <span className="text-accent">AI</span> DEAL FINDER</div>
              <div className="text-[11px] text-gray-500 hidden sm:block">анализ объявлений из вашего импорта</div>
            </div>
          </div>
          <div className="flex-1" />
          <button className="btn-ghost relative" onClick={() => setTab('notifications')} title="Уведомления">
            🔔{unread > 0 && <span className="absolute -top-1.5 -right-1.5 bg-danger text-white text-[10px] font-bold rounded-full px-1.5 py-0.5">{unread}</span>}
          </button>
          <button className="btn-ghost" onClick={() => setShowSettings(true)} title="Настройки">⚙️</button>
        </div>
        {/* Поиск */}
        <div className="max-w-6xl mx-auto px-3 pb-3 flex flex-col sm:flex-row gap-2">
          <input className="input flex-1" placeholder="🔍 Поиск по названию/описанию…" value={search}
                 onChange={(e) => setSearch(e.target.value)} />
          <div className="flex gap-2 flex-1">
            <input className="input flex-1" placeholder="🤖 Запрос языком: «iPhone 13 Pro до 25000, дешевле рынка на 20%»"
                   value={nlQuery} onChange={(e) => setNlQuery(e.target.value)}
                   onKeyDown={(e) => e.key === 'Enter' && runNlSearch()} />
            <button className="btn-green shrink-0" onClick={runNlSearch}>Найти</button>
          </div>
        </div>
        {/* Вкладки */}
        <nav className="max-w-6xl mx-auto px-3 pb-2 flex gap-1 overflow-x-auto scrollbar-hide">
          {TABS.map((t) => (
            <button key={t.id} onClick={() => { setTab(t.id); setNlResult(null) }}
                    className={`tab-btn ${tab === t.id ? 'active' : ''}`}>{t.label}</button>
          ))}
        </nav>
      </header>

      <main className="max-w-6xl mx-auto px-3 py-4 pb-24">
        {error && <div className="card p-3 text-danger text-sm mb-3">{error}</div>}
        {connectionError && (
          <div className="card p-4 mb-4 border-warn/50">
            <h3 className="font-semibold text-warn">Backend недоступен</h3>
            <p className="text-sm text-gray-400 mt-1">GitHub Pages размещает только интерфейс: для работы нужен отдельный FastAPI backend. На HTTPS-сайте backend тоже должен быть HTTPS. Ключ доступа хранится только в этом браузере; не вводите сюда пароль Avito.</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-3">
              <input className="input" type="url" placeholder="Backend URL, например https://api.example.com" value={serverUrl} onChange={(e) => setServerUrl(e.target.value)} />
              <input className="input" type="password" autoComplete="new-password" placeholder="Ключ доступа к backend (не токен Avito)" value={serverToken} onChange={(e) => setServerToken(e.target.value)} />
            </div>
            <div className="flex gap-2 mt-2">
              <button className="btn-green" onClick={() => {
                const value = serverUrl.trim().replace(/\/+$/, '')
                if (value && !/^https?:\/\//i.test(value)) { setError('URL должен начинаться с http:// или https://'); return }
                if (value && window.location.protocol === 'https:' && !value.toLowerCase().startsWith('https://')) {
                  setError('На HTTPS-сайте нужен HTTPS-адрес backend.'); return
                }
                setApiBaseUrl(value); setApiAccessToken(serverToken); setError(''); load(); loadFavs()
              }}>Подключить</button>
              <button className="btn-ghost" onClick={() => {
                setServerUrl(''); setServerToken(''); setApiBaseUrl(''); setApiAccessToken(''); setError(''); load(); loadFavs()
              }}>Сбросить</button>
            </div>
          </div>
        )}

        {/* Результат NL-поиска */}
        {nlResult && (
          <div className="card p-4 mb-4 fade-in">
            <div className="flex justify-between items-start">
              <div>
                <h3 className="font-bold">🤖 {nlResult.filters.explanation}</h3>
                <p className="text-sm text-gray-400">Найдено: {nlResult.total}</p>
              </div>
              <button className="btn-ghost" onClick={() => setNlResult(null)}>✕</button>
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 mt-3">
              {nlResult.items.map((l: Listing) => (
                <DealCard key={l.id} item={l} onOpen={(x) => setDetailId(x.id)} onFavorite={toggleFav} isFav={favIds.has(l.id)} />
              ))}
            </div>
          </div>
        )}

        {isFeedTab && !nlResult && (
          <>
            {/* Фильтры */}
            <div className="card p-3 mb-4 flex flex-wrap gap-2 items-center">
              <span className="text-sm font-semibold">Фильтры:</span>
              <select className="input !w-44" value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value })}>
                <option value="">Все категории</option>
                {visibleCategories.map((c) => <option key={c.id} value={c.name}>{c.name}</option>)}
              </select>
              <input className="input !w-32" placeholder="Мин. цена ₽" value={filters.min_price}
                     onChange={(e) => setFilters({ ...filters, min_price: e.target.value })} />
              <input className="input !w-32" placeholder="Макс. цена ₽" value={filters.max_price}
                     onChange={(e) => setFilters({ ...filters, max_price: e.target.value })} />
              <input className="input !w-32" placeholder="Мин. экономия %" value={filters.min_savings_pct}
                     onChange={(e) => setFilters({ ...filters, min_savings_pct: e.target.value })} />
              <input className="input !w-32" placeholder="Мин. рейтинг" value={filters.min_rating}
                     onChange={(e) => setFilters({ ...filters, min_rating: e.target.value })} />
              <input className="input !w-32" placeholder="Бренд" value={filters.brand}
                     onChange={(e) => setFilters({ ...filters, brand: e.target.value })} />
              <input className="input !w-32" placeholder="Регион" value={filters.region}
                     onChange={(e) => setFilters({ ...filters, region: e.target.value })} />
              <select className="input !w-36" value={filters.condition} onChange={(e) => setFilters({ ...filters, condition: e.target.value })}>
                <option value="">Любое состояние</option><option>Новое</option><option>Отличное</option>
                <option>Хорошее</option><option>Б/у</option><option>Не указано</option>
              </select>
              <select className="input !w-36" value={filters.risk_level} onChange={(e) => setFilters({ ...filters, risk_level: e.target.value })}>
                <option value="">Любой риск</option><option value="low">Низкий</option>
                <option value="medium">Средний</option><option value="high">Высокий</option>
              </select>
              <select className="input !w-40" value={filters.sort} onChange={(e) => setFilters({ ...filters, sort: e.target.value })}>
                <option value="rating">Сначала по рейтингу</option>
                <option value="savings">Сначала по экономии ₽</option>
                <option value="savings_pct">Сначала по экономии %</option>
                <option value="price_asc">Цена: по возрастанию</option>
                <option value="price_desc">Цена: по убыванию</option>
                <option value="new">Сначала новые</option>
              </select>
              <button className="btn-ghost text-xs" onClick={saveCurrentFilter}>💾 Сохранить фильтр</button>
              <select className="input !w-44" defaultValue="" onChange={(e) => applySavedFilter(e.target.value)}>
                <option value="">Применить фильтр…</option>
                {savedFilters.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
              </select>
              <button className="btn-ghost text-xs" disabled={!savedFilters.length} onClick={removeSavedFilter}>Удалить последний</button>
              <button className="btn-green ml-auto" onClick={() => setShowImport(true)}>➕ Добавить объявление</button>
              {filterMsg && <span className="text-xs text-accent">{filterMsg}</span>}
            </div>

            {loading && <p className="text-gray-400">Загрузка…</p>}
            {!loading && items.length === 0 && (
              <div className="card p-8 text-center">
                <div className="text-4xl mb-2">🔎</div>
                <p className="font-semibold">Пока нет предложений</p>
                <p className="text-sm text-gray-400 mt-1">Официальный API не предоставляет найденный нами общий поиск объявлений. Добавьте объявление вручную, по публичной ссылке или из CSV/JSON; демо-данные в настройках отдельно помечены как демо.</p>
                <button className="btn-green mt-4" onClick={() => setShowImport(true)}>➕ Добавить объявление</button>
              </div>
            )}
            <p className="text-sm text-gray-500 mb-3">Найдено: {total}</p>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {items.map((l) => (
                <DealCard key={l.id} item={l} onOpen={(x) => setDetailId(x.id)} onFavorite={toggleFav} isFav={favIds.has(l.id)} />
              ))}
            </div>
          </>
        )}

        {tab === 'monitor' && <WatchlistPanel onOpen={(id) => setDetailId(id)} />}
        {tab === 'history' && <div className="space-y-4"><AnalyticsPanel /><RecentHistoryPanel onOpen={(id) => setDetailId(id)} /><SearchHistoryPanel onSearch={(query) => {
          setNlQuery(query); setTab('best'); setError('')
          api.naturalSearch(query).then(setNlResult).catch((e) => setError(e.message))
        }} /></div>}
        {tab === 'notifications' && <NotificationsPanel onOpen={(id) => setDetailId(id)} onChanged={loadFavs} />}
      </main>

      {/* Мобильная нижняя навигация */}
      <nav className="fixed bottom-0 inset-x-0 z-40 bg-graphite/95 backdrop-blur border-t border-line sm:hidden">
        <div className="flex justify-around py-1">
          {MOBILE_TABS.map((id) => {
            const t = TABS.find((item) => item.id === id)!
            return (
              <button key={t.id} onClick={() => setTab(t.id)} className={`px-2 py-1.5 rounded-lg text-[11px] ${tab === t.id ? 'text-accent font-bold' : 'text-gray-400'}`}>
                {t.label.split(' ')[0]}<br />{t.label.split(' ').slice(1).join(' ')}
              </button>
            )
          })}
        </div>
      </nav>

      {detailId !== null && <DetailModal id={detailId} onClose={() => setDetailId(null)} onChanged={() => { load(); loadFavs() }} />}
      {showImport && <ImportModal onClose={() => setShowImport(false)} onDone={() => { load(); loadFavs() }} />}
      {showSettings && <SettingsModal onClose={() => setShowSettings(false)} onChanged={() => { load(); loadFavs(); api.categories().then(setCatalogCategories).catch(() => {}) }} />}
    </div>
  )
}
