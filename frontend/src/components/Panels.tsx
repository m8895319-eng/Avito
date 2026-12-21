import { useEffect, useState } from 'react'
import { api, fmt } from '../api'
import { Watchlist, Analytics, NotificationItem } from '../types'

export function WatchlistPanel({ onOpen }: { onOpen: (id: number) => void }) {
  const [items, setItems] = useState<Watchlist[]>([])
  const emptyForm = { name: '', query: '', category: '', brand: '', model: '', storage: '', min_price: '', max_price: '', min_savings_pct: '', min_battery_pct: '', no_repair: false, condition: '', region: '', min_rating: '' }
  const [form, setForm] = useState(emptyForm)
  const [msg, setMsg] = useState('')

  const load = () => api.watchlists().then(setItems)
  useEffect(() => { void load() }, [])

  const create = async () => {
    if (!form.name) return
    await api.createWatchlist({
      name: form.name, query: form.query, category: form.category, brand: form.brand, model: form.model,
      storage: form.storage,
      min_price: form.min_price ? parseFloat(form.min_price) : null,
      max_price: form.max_price ? parseFloat(form.max_price) : null,
      min_savings_pct: parseFloat(form.min_savings_pct) || 0,
      min_battery_pct: form.min_battery_pct ? parseInt(form.min_battery_pct) : null,
      no_repair: form.no_repair,
      condition: form.condition, region: form.region, min_rating: parseInt(form.min_rating) || 0,
    })
    setForm(emptyForm)
    load()
  }
  const check = async (id: number) => {
    setMsg('Проверка…')
    const r = await api.checkWatchlist(id)
    setMsg(`Совпадений: ${r.matches}`)
    load()
  }
  const toggle = async (w: Watchlist) => {
    await api.updateWatchlist(w.id, { is_active: !w.is_active })
    load()
  }
  const del = async (id: number) => {
    await api.deleteWatchlist(id)
    load()
  }

  return (
    <div className="space-y-4 fade-in">
      <div className="card p-4">
        <h3 className="font-bold">➕ Новый отслеживаемый запрос</h3>
        <p className="text-xs text-warn mt-1">Мониторинг автоматически проверяет только импортированные объявления. Автоматический поиск по Avito не включён: для него нужен официальный API/разрешённый источник.</p>
        <div className="grid sm:grid-cols-2 gap-2 mt-3">
          <input className="input" placeholder="Название *" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <input className="input" placeholder="Модель (например iPhone 13 Pro)" value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })} />
          <input className="input" placeholder="Память / размер (256 GB, 42)" value={form.storage} onChange={(e) => setForm({ ...form, storage: e.target.value })} />
          <input className="input" placeholder="Бренд" value={form.brand} onChange={(e) => setForm({ ...form, brand: e.target.value })} />
          <input className="input" placeholder="Категория" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
          <input className="input" placeholder="Мин. цена, ₽" value={form.min_price} onChange={(e) => setForm({ ...form, min_price: e.target.value })} />
          <input className="input" placeholder="Макс. цена, ₽" value={form.max_price} onChange={(e) => setForm({ ...form, max_price: e.target.value })} />
          <input className="input" placeholder="Мин. экономия, %" value={form.min_savings_pct} onChange={(e) => setForm({ ...form, min_savings_pct: e.target.value })} />
          <input className="input" placeholder="Мин. аккумулятор, %" value={form.min_battery_pct} onChange={(e) => setForm({ ...form, min_battery_pct: e.target.value })} />
          <label className="flex items-center gap-2 text-sm text-gray-300"><input type="checkbox" checked={form.no_repair} onChange={(e) => setForm({ ...form, no_repair: e.target.checked })} />Только без ремонта (если указано)</label>
          <input className="input" placeholder="Состояние" value={form.condition} onChange={(e) => setForm({ ...form, condition: e.target.value })} />
          <input className="input" placeholder="Регион" value={form.region} onChange={(e) => setForm({ ...form, region: e.target.value })} />
          <input className="input" placeholder="Мин. рейтинг (0–100)" value={form.min_rating} onChange={(e) => setForm({ ...form, min_rating: e.target.value })} />
          <input className="input" placeholder="Ключевые слова в названии/описании" value={form.query} onChange={(e) => setForm({ ...form, query: e.target.value })} />
        </div>
        <button className="btn-green mt-3" onClick={create}>Создать мониторинг</button>
        <button className="btn-ghost ml-2" onClick={async () => { await api.monitorRun(); setMsg('Мониторинг запущен ✓') }}>▶ Проверить все сейчас</button>
        {msg && <p className="text-sm text-accent mt-2">{msg}</p>}
      </div>
      {items.map((w) => (
        <div key={w.id} className="card p-4">
          <div className="flex justify-between items-start gap-2">
            <div>
              <h4 className="font-semibold">{w.name}</h4>
              <p className="text-sm text-gray-400">
                {[w.brand, w.model, w.storage, w.category].filter(Boolean).join(' · ') || 'Любые товары'}
                {w.min_price ? ` · от ${fmt(w.min_price)}` : ''}
                {w.max_price ? ` · до ${fmt(w.max_price)}` : ''}
                {w.min_savings_pct ? ` · экономия от ${w.min_savings_pct}%` : ''}
                {w.min_battery_pct ? ` · батарея ≥${w.min_battery_pct}%` : ''}
                {w.no_repair ? ' · без ремонта' : ''}
                {w.min_rating ? ` · рейтинг ≥ ${w.min_rating}` : ''}
              </p>
              <p className="text-xs text-gray-500 mt-1">
                Совпадений: {w.last_matches} · Последняя проверка: {w.last_check_at ? new Date(w.last_check_at).toLocaleString('ru-RU') : '—'}
              </p>
            </div>
            <span className={`chip ${w.is_active ? 'text-accent border-accent/50' : 'text-gray-500'}`}>{w.is_active ? 'Активен' : 'Пауза'}</span>
          </div>
          <div className="flex gap-2 mt-3">
            <button className="btn-ghost text-[13px]" onClick={() => check(w.id)}>Проверить</button>
            <button className="btn-ghost text-[13px]" onClick={() => toggle(w)}> {w.is_active ? '⏸ Пауза' : '▶ Включить'}</button>
            <button className="btn-ghost text-[13px] text-danger" onClick={() => del(w.id)}>🗑 Удалить</button>
          </div>
        </div>
      ))}
      {items.length === 0 && <p className="text-gray-400 text-sm">Мониторингов пока нет. Создайте первый выше.</p>}
    </div>
  )
}

export function AnalyticsPanel() {
  const [a, setA] = useState<Analytics | null>(null)
  useEffect(() => {
    const load = () => api.analytics().then(setA)
    void load()
    const timer = window.setInterval(load, 60_000)
    return () => window.clearInterval(timer)
  }, [])
  if (!a) return <p className="text-gray-400">Загрузка аналитики…</p>
  const maxTrend = Math.max(...a.price_trend.map((t) => t.avg_price), 1)
  const maxCat = Math.max(...Object.values(a.by_category), 1)
  return (
    <div className="space-y-4 fade-in">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="card p-4"><div className="text-xs text-gray-400">Всего объявлений</div><div className="text-2xl font-bold">{a.total_listings}</div></div>
        <div className="card p-4"><div className="text-xs text-gray-400">Выгодных (≥60)</div><div className="text-2xl font-bold text-accent">{a.good_deals}</div></div>
        <div className="card p-4"><div className="text-xs text-gray-400">Средняя экономия</div><div className="text-2xl font-bold text-accent">{fmt(a.avg_savings)}</div></div>
        <div className="card p-4"><div className="text-xs text-gray-400">Подозрительных (риск)</div><div className="text-2xl font-bold text-danger">{(a.by_risk.high || 0) + (a.by_risk.medium || 0)}</div></div>
      </div>
      <div className="card p-4">
        <h3 className="font-bold">📂 По категориям</h3>
        {Object.entries(a.by_category).map(([k, v]) => (
          <div key={k} className="flex items-center gap-2 mt-2">
            <span className="w-36 text-sm text-gray-300 truncate">{k}</span>
            <div className="flex-1 bg-panel2 rounded h-5 overflow-hidden">
              <div className="bg-accent h-full" style={{ width: `${(v / maxCat) * 100}%` }} />
            </div>
            <span className="text-sm w-8 text-right">{v}</span>
          </div>
        ))}
      </div>
      <div className="card p-4">
        <h3 className="font-bold">📈 Средняя цена по дням</h3>
        {a.price_trend.length === 0 ? <p className="text-sm text-gray-400 mt-2">История пока пуста</p> : (
          <div className="flex items-end gap-1 h-28 mt-3">
            {a.price_trend.map((t, i) => (
              <div key={i} className="flex-1 flex flex-col items-center gap-1" title={`${t.date}: ${fmt(t.avg_price)}`}>
                <div className="w-full bg-accent/70 rounded-t" style={{ height: `${Math.max(6, (t.avg_price / maxTrend) * 100)}%` }} />
                <span className="text-[10px] text-gray-500">{t.date.slice(5)}</span>
              </div>
            ))}
          </div>
        )}
      </div>
      <div className="card p-4">
        <h3 className="font-bold">🏆 Бренды с наибольшей выгодой</h3>
        {a.top_brands.map((b) => (
          <div key={b.brand} className="flex justify-between text-sm py-1.5 border-b border-line">
            <span>{b.brand} <span className="text-gray-500">({b.count})</span></span>
            <span className="text-accent font-medium">−{b.avg_savings_pct}%</span>
          </div>
        ))}
        {a.top_brands.length === 0 && <p className="text-sm text-gray-400 mt-2">Недостаточно данных</p>}
      </div>
      <div className="card p-4 text-sm text-gray-400">
        Избранное: {a.favorites_count} · Уведомлений: {a.notifications_count} · Мониторингов: {a.watchlists_count}
        {a.demo_listings > 0 && <p className="text-warn mt-1">Демо-объявления: {a.demo_listings}. Они исключены из рыночной и статистической оценки.</p>}
      </div>
    </div>
  )
}

export function RecentHistoryPanel({ onOpen }: { onOpen: (id: number) => void }) {
  const [events, setEvents] = useState<any[]>([])
  const [error, setError] = useState('')
  useEffect(() => {
    const load = () => api.history().then(setEvents).catch((e) => setError(e.message))
    void load()
    const timer = window.setInterval(load, 60_000)
    return () => window.clearInterval(timer)
  }, [])
  return (
    <div className="card p-4 fade-in">
      <h3 className="font-bold">🕘 История изменений цены</h3>
      <p className="text-xs text-gray-500 mt-1">Локальная история импортированных объявлений и обновлений цены.</p>
      {error && <p className="text-sm text-danger mt-2">{error}</p>}
      <div className="mt-2 divide-y divide-line">
        {events.map((event) => (
          <button key={event.id} onClick={() => onOpen(event.listing_id)} className="w-full text-left py-2 flex justify-between gap-3 hover:bg-panel2 rounded px-2">
            <span className="min-w-0">
              <span className="block text-sm truncate">{event.title}</span>
              <span className="block text-xs text-gray-500">{event.note || 'Изменение'} · {event.created_at ? new Date(event.created_at).toLocaleString('ru-RU') : ''}</span>
            </span>
            <span className="font-semibold text-accent shrink-0">{fmt(event.price)}</span>
          </button>
        ))}
        {events.length === 0 && <p className="text-sm text-gray-400 py-3">История появится после добавления объявлений и обновления цен.</p>}
      </div>
    </div>
  )
}

export function SearchHistoryPanel({ onSearch }: { onSearch: (query: string) => void }) {
  const [searches, setSearches] = useState<any[]>([])
  useEffect(() => {
    const load = () => api.searchHistory().then(setSearches).catch(() => {})
    void load()
    const timer = window.setInterval(load, 60_000)
    return () => window.clearInterval(timer)
  }, [])
  return (
    <div className="card p-4 fade-in">
      <h3 className="font-bold">🔍 История поиска</h3>
      <div className="mt-2 divide-y divide-line">
        {searches.map((item) => (
          <button key={item.id} onClick={() => onSearch(item.query)} className="w-full text-left py-2 flex justify-between gap-3 hover:bg-panel2 rounded px-2">
            <span className="min-w-0">
              <span className="block text-sm truncate">{item.query}</span>
              <span className="block text-xs text-gray-500">{item.created_at ? new Date(item.created_at).toLocaleString('ru-RU') : ''}</span>
            </span>
            <span className="chip shrink-0">{item.results_count} найдено</span>
          </button>
        ))}
        {searches.length === 0 && <p className="text-sm text-gray-400 py-3">Запросы появятся после использования интеллектуального поиска.</p>}
      </div>
    </div>
  )
}

export function NotificationsPanel({ onOpen, onChanged }: { onOpen: (id: number) => void; onChanged: () => void }) {
  const [items, setItems] = useState<NotificationItem[]>([])
  const load = () => api.notifications().then((r) => setItems(r.items))
  useEffect(() => { void load() }, [])
  return (
    <div className="space-y-2 fade-in">
      <button className="btn-ghost" onClick={async () => { await api.readAllNotifications(); load(); onChanged() }}>Прочитать все</button>
      {items.map((n) => (
        <div key={n.id} className={`card p-3.5 cursor-pointer ${n.is_read ? 'opacity-60' : ''}`}
             onClick={async () => { await api.readNotification(n.id); if (n.listing_id) onOpen(n.listing_id); load(); onChanged() }}>
          <div className="flex justify-between gap-2">
            <span className="font-semibold text-sm">{n.title}</span>
            <span className="text-xs text-gray-500 shrink-0">{n.created_at ? new Date(n.created_at).toLocaleString('ru-RU') : ''}</span>
          </div>
          <p className="text-sm text-gray-400 mt-1">{n.body}</p>
        </div>
      ))}
      {items.length === 0 && <p className="text-gray-400 text-sm">Уведомлений пока нет. Они появятся при нахождении выгодных предложений и снижении цен.</p>}
    </div>
  )
}
