import { useState } from 'react'
import { api } from '../api'

export default function ImportModal({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const [tab, setTab] = useState<'manual' | 'url' | 'file'>('manual')
  const [form, setForm] = useState({ title: '', description: '', price: '', url: '', region: '', photos: '' })
  const [url, setUrl] = useState('')
  const [meta, setMeta] = useState<any>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submitManual = async () => {
    setError(''); setBusy(true)
    try {
      const created = await api.createListing({
        title: form.title, description: form.description,
        price: parseFloat(form.price.replace(/\s/g, '')) || 0,
        url: form.url, region: form.region,
        photos: form.photos.split('\n').map((s) => s.trim()).filter(Boolean),
        source: 'manual',
      })
      if (created.duplicate) alert('Объявление с этой ссылкой уже есть в локальной базе — открыта существующая запись.')
      onDone(); onClose()
    } catch (e: any) { setError(e.message) } finally { setBusy(false) }
  }

  const fetchUrl = async () => {
    setError(''); setBusy(true)
    try {
      const m = await api.importUrl(url)
      setMeta(m)
      setForm({ title: m.title || '', description: m.description || '', price: m.price ? String(m.price) : '',
                url: m.url || url, region: '', photos: (m.photos || []).join('\n') })
      setTab('manual')
    } catch (e: any) { setError(e.message) } finally { setBusy(false) }
  }

  const uploadFile = async (file: File) => {
    setError(''); setBusy(true)
    try {
      const r = await api.importFile(file)
      alert(`Импортировано: ${r.imported}. Дубликаты пропущены: ${r.skipped_duplicates || 0}. Некорректные строки: ${r.skipped_invalid || 0}.`)
      onDone(); onClose()
    } catch (e: any) { setError(e.message) } finally { setBusy(false) }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="flex justify-between items-center">
          <h2 className="text-lg font-bold">➕ Добавить объявление</h2>
          <button className="btn-ghost" onClick={onClose}>✕</button>
        </div>
        <p className="text-sm text-gray-400 mt-1">
          Законный импорт без обхода защиты площадок: вручную, по публичным meta-тегам ссылки или из файла CSV/JSON.
        </p>
        <div className="flex gap-2 mt-3">
          {(['manual', 'url', 'file'] as const).map((t) => (
            <button key={t} onClick={() => setTab(t)} className={`tab-btn ${tab === t ? 'active' : ''}`}>
              {t === 'manual' ? 'Вручную' : t === 'url' ? 'По ссылке' : 'Из файла'}
            </button>
          ))}
        </div>

        {tab === 'url' && (
          <div className="mt-3 space-y-2">
            <input className="input" placeholder="https://www.avito.ru/…" value={url} onChange={(e) => setUrl(e.target.value)} />
            <button className="btn-green w-full" disabled={busy} onClick={fetchUrl}>{busy ? 'Загрузка…' : 'Получить данные со страницы'}</button>
            {meta?.note && <p className="text-xs text-gray-400">{meta.note}</p>}
          </div>
        )}

        {tab === 'file' && (
          <div className="mt-3 space-y-2">
            <input type="file" accept=".csv,.json" className="input"
                   onChange={(e) => e.target.files?.[0] && uploadFile(e.target.files[0])} />
            <p className="text-xs text-gray-400">CSV: колонки title, description, price, url, region, photos (через ;). JSON: массив объектов с теми же полями.</p>
          </div>
        )}

        {tab === 'manual' && (
          <div className="mt-3 space-y-2">
            <input className="input" placeholder="Название *" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
            <input className="input" placeholder="Цена, ₽ *" value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} />
            <input className="input" placeholder="Ссылка на оригинал" value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} />
            <input className="input" placeholder="Регион" value={form.region} onChange={(e) => setForm({ ...form, region: e.target.value })} />
            <textarea className="input" rows={4} placeholder="Описание" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            <textarea className="input" rows={2} placeholder="URL фотографий (по одному на строку)" value={form.photos} onChange={(e) => setForm({ ...form, photos: e.target.value })} />
            <button className="btn-green w-full" disabled={busy || !form.title || !form.price} onClick={submitManual}>
              {busy ? 'Анализ…' : 'Добавить и проанализировать'}
            </button>
          </div>
        )}
        {error && <p className="text-danger text-sm mt-2">{error}</p>}
      </div>
    </div>
  )
}
