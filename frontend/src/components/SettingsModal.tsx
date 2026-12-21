import { useEffect, useState } from 'react'
import { api } from '../api'

function decodeVapidKey(key: string): Uint8Array {
  const padding = '='.repeat((4 - key.length % 4) % 4)
  const base64 = (key + padding).replace(/-/g, '+').replace(/_/g, '/')
  const raw = atob(base64)
  return Uint8Array.from(Array.from(raw).map((char) => char.charCodeAt(0)))
}

export default function SettingsModal({ onClose, onChanged }: { onClose: () => void; onChanged: () => void }) {
  const [s, setS] = useState<any>(null)
  const [cats, setCats] = useState<any[]>([])
  const [brands, setBrands] = useState<any[]>([])
  const [newCat, setNewCat] = useState({ name: '', group: 'other', keywords: '' })
  const [newBrand, setNewBrand] = useState({ name: '', aliases: '' })
  const [msg, setMsg] = useState('')
  const [pushOn, setPushOn] = useState(false)

  const load = () => {
    api.settings().then(setS)
    api.categories().then(setCats)
    api.brands().then(setBrands)
  }
  useEffect(load, [])

  if (!s) return (
    <div className="modal-overlay" onClick={onClose}><div className="modal-box text-gray-400">Загрузка…</div></div>
  )

  const save = async (values: any) => {
    await api.updateSettings(values)
    setS(await api.settings())
    setMsg('Сохранено ✓')
    onChanged()
  }
  const testTelegram = async () => {
    const r = await api.testTelegram()
    setMsg(r.ok ? 'Тестовое сообщение отправлено ✓' : 'Не удалось отправить — проверьте токен и chat_id')
  }
  const enablePush = async () => {
    try {
      if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) {
        setMsg('Push-уведомления не поддерживаются этим браузером. Используйте уведомления в приложении или Telegram.')
        return
      }
      const config = await api.pushPublicKey()
      if (!config.enabled || !config.public_key) {
        setMsg('Push недоступен: VAPID-ключи не созданы на сервере.')
        return
      }
      const permission = await Notification.requestPermission()
      if (permission !== 'granted') {
        setMsg('Разрешение на уведомления не выдано.')
        return
      }
      const registration = await navigator.serviceWorker.register('/sw.js')
      const ready = await navigator.serviceWorker.ready
      const existing = await ready.pushManager.getSubscription()
      const subscription = existing || await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: decodeVapidKey(config.public_key) as BufferSource,
      })
      await api.subscribePush(subscription.toJSON())
      setPushOn(true)
      setMsg('Push-уведомления подключены ✓')
    } catch (e: any) {
      setMsg(`Не удалось подключить push: ${e.message || 'ошибка браузера'}`)
    }
  }
  const disablePush = async () => {
    try {
      const registration = await navigator.serviceWorker.getRegistration()
      const subscription = await registration?.pushManager.getSubscription()
      if (subscription) {
        await api.unsubscribePush(subscription.endpoint)
        await subscription.unsubscribe()
      }
      setPushOn(false)
      setMsg('Push-уведомления отключены')
    } catch (e: any) {
      setMsg(`Не удалось отключить push: ${e.message || 'ошибка'}`)
    }
  }
  const addCat = async () => {
    if (!newCat.name) return
    await api.createCategory(newCat)
    setNewCat({ name: '', group: 'other', keywords: '' }); load(); onChanged()
  }
  const addBrand = async () => {
    if (!newBrand.name) return
    await api.createBrand(newBrand)
    setNewBrand({ name: '', aliases: '' }); load(); onChanged()
  }
  const seed = async () => {
    const r = await api.seedDemo()
    setMsg(`Демо-данные добавлены: ${r.seeded}. Они помечены ДЕМО и удаляются одной кнопкой.`)
    onChanged()
  }
  const delDemo = async () => {
    const r = await api.deleteDemo()
    setMsg(`Удалено демо-объявлений: ${r.deleted}`)
    onChanged()
  }
  const wipe = async () => {
    if (!confirm('Удалить ВСЕ локальные данные?')) return
    await api.wipeData()
    setMsg('Все данные удалены')
    onChanged()
  }
  const reanalyzeAll = async () => {
    setMsg('Переанализ всех объявлений…')
    const r = await api.reanalyzeAll()
    setMsg(`Переанализировано: ${r.reanalyzed}`)
    onChanged()
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="flex justify-between items-center">
          <h2 className="text-lg font-bold">⚙️ Настройки</h2>
          <button className="btn-ghost" onClick={onClose}>✕</button>
        </div>
        {msg && <p className="text-accent text-sm mt-2">{msg}</p>}

        <h3 className="font-semibold mt-5">Уведомления</h3>
        <label className="flex items-center gap-2 text-sm mt-2">
          <input type="checkbox" checked={s.notifications_enabled === '1'} onChange={(e) => save({ notifications_enabled: e.target.checked ? '1' : '0' })} />
          Уведомления включены
        </label>
        <label className="flex items-center gap-2 text-sm mt-2">
          <input type="checkbox" checked={s.telegram_enabled === '1'} onChange={(e) => save({ telegram_enabled: e.target.checked ? '1' : '0' })} />
          Telegram-бот (дополнительно)
        </label>
        <div className="flex flex-wrap gap-2 mt-2">
          <button className="btn-ghost" onClick={enablePush}>🔔 Подключить push для PWA</button>
          <button className="btn-ghost" onClick={disablePush}>Отключить push на этом устройстве</button>
          {pushOn && <span className="chip text-accent border-accent/50">Push включён</span>}
        </div>
        <p className="text-xs text-gray-500 mt-1">Push работает в установленной PWA на Android и требует разрешения браузера. Ключ VAPID создаётся локально при запуске backend.</p>
        <div className="grid sm:grid-cols-2 gap-2 mt-2">
          <input className="input" placeholder="Telegram Bot Token" type="password" id="tg-token" />
          <input className="input" placeholder="Chat ID" defaultValue={s.telegram_chat_id}
                 onBlur={(e) => save({ telegram_chat_id: e.target.value })} />
        </div>
        <div className="flex gap-2 mt-2">
          <button className="btn-ghost" onClick={() => {
            const el = document.getElementById('tg-token') as HTMLInputElement
            if (el?.value) save({ telegram_bot_token: el.value })
          }}>Сохранить токен</button>
          <button className="btn-ghost" onClick={testTelegram}>Отправить тест</button>
          <button className="btn-ghost text-danger" onClick={() => save({ telegram_bot_token: '__CLEAR__', telegram_chat_id: '' })}>Удалить токен</button>
        </div>
        <p className="text-xs text-gray-500 mt-1">Токен бота: @BotFather → /newbot. Chat ID: @userinfobot. Ключи хранятся только локально.</p>

        <h3 className="font-semibold mt-5">AI (необязательно)</h3>
        <p className="text-xs text-gray-400">Без ключа работает локальный AI-движок (правила + статистика). Ключ добавляет LLM-переформулировку мнения.</p>
        <div className="grid sm:grid-cols-2 gap-2 mt-2">
          <input className="input" placeholder="OpenAI-совместимый Base URL" defaultValue={s.ai_base_url}
                 onBlur={(e) => save({ ai_base_url: e.target.value })} />
          <input className="input" placeholder="Модель" defaultValue={s.ai_model}
                 onBlur={(e) => save({ ai_model: e.target.value })} />
          <input className="input" placeholder="API-ключ" type="password" id="ai-key" />
          <button className="btn-ghost" onClick={() => {
            const el = document.getElementById('ai-key') as HTMLInputElement
            if (el?.value) save({ ai_api_key: el.value })
          }}>Сохранить ключ</button>
          <button className="btn-ghost text-danger" onClick={() => save({ ai_api_key: '__CLEAR__' })}>Удалить AI-ключ</button>
        </div>
        <label className="flex items-center gap-2 text-sm mt-2">
          <input type="checkbox" checked={s.vision_enabled === '1'} onChange={(e) => save({ vision_enabled: e.target.checked ? '1' : '0' })} />
          Мультимодальный анализ фотографий
        </label>
        <p className="text-xs text-gray-500 mt-1">При включении облачная AI-модель получает введённые URL фотографий и название товара. Не загружайте закрытые или личные изображения. Анализ фото предварительный и не подтверждает подлинность.</p>
        <p className="text-xs text-gray-500 mt-1">При использовании облачной модели в неё отправляется текст мнения ИИ без данных продавца.</p>

        <h3 className="font-semibold mt-5">Мониторинг</h3>
        <div className="flex items-center gap-2 mt-2">
          <input className="input w-32" type="number" min={5} defaultValue={s.monitor_interval_min}
                 onBlur={(e) => save({ monitor_interval_min: e.target.value })} />
          <span className="text-sm text-gray-400">минут между проверками (мин. 5)</span>
        </div>
        <input className="input mt-2" placeholder="Мой регион" defaultValue={s.my_region}
               onBlur={(e) => save({ my_region: e.target.value })} />

        <h3 className="font-semibold mt-5">Категории ({cats.length})</h3>
        <div className="flex flex-wrap gap-1.5 mt-2">
          {cats.map((c) => (
            <span key={c.id} className="chip">{c.name}
              <button className="text-danger ml-1" onClick={async () => { await api.deleteCategory(c.id); load(); onChanged() }}>✕</button>
            </span>
          ))}
        </div>
        <div className="grid sm:grid-cols-3 gap-2 mt-2">
          <input className="input" placeholder="Новая категория" value={newCat.name} onChange={(e) => setNewCat({ ...newCat, name: e.target.value })} />
          <select className="input" value={newCat.group} onChange={(e) => setNewCat({ ...newCat, group: e.target.value })}>
            <option value="tech">Техника</option><option value="clothing">Одежда</option><option value="other">Прочее</option>
          </select>
          <input className="input" placeholder="Ключевые слова (через ,)" value={newCat.keywords} onChange={(e) => setNewCat({ ...newCat, keywords: e.target.value })} />
        </div>
        <button className="btn-ghost mt-2" onClick={addCat}>+ Добавить категорию</button>

        <h3 className="font-semibold mt-5">Бренды ({brands.length})</h3>
        <div className="flex flex-wrap gap-1.5 mt-2 max-h-32 overflow-y-auto">
          {brands.map((b) => (
            <span key={b.id} className="chip">{b.name}
              <button className="text-danger ml-1" onClick={async () => { await api.deleteBrand(b.id); load(); onChanged() }}>✕</button>
            </span>
          ))}
        </div>
        <div className="grid sm:grid-cols-2 gap-2 mt-2">
          <input className="input" placeholder="Новый бренд" value={newBrand.name} onChange={(e) => setNewBrand({ ...newBrand, name: e.target.value })} />
          <input className="input" placeholder="Алиасы (через ,)" value={newBrand.aliases} onChange={(e) => setNewBrand({ ...newBrand, aliases: e.target.value })} />
        </div>
        <button className="btn-ghost mt-2" onClick={addBrand}>+ Добавить бренд</button>

        <h3 className="font-semibold mt-5">Данные</h3>
        <div className="flex flex-wrap gap-2 mt-2">
          <button className="btn-green" onClick={seed}>Загрузить демо-данные</button>
          <button className="btn-ghost" onClick={delDemo}>Удалить демо-данные</button>
          <button className="btn-ghost" onClick={reanalyzeAll}>Переанализировать всё</button>
          <button className="btn-ghost text-danger" onClick={wipe}>Удалить все данные</button>
        </div>
        <p className="text-xs text-gray-500 mt-3">
          Приложение работает локально, данные не покидают устройство (кроме опциональных Telegram/LLM при их подключении).
          Пароли Avito не запрашиваются и не хранятся.
        </p>
      </div>
    </div>
  )
}
