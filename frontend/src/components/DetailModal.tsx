import { useEffect, useState } from 'react'
import { Listing } from '../types'
import { api, fmt, riskLabel, confLabel } from '../api'

export default function DetailModal({ id, onClose, onChanged }: { id: number; onClose: () => void; onChanged: () => void }) {
  const [item, setItem] = useState<Listing | null>(null)
  const [error, setError] = useState('')
  const [photoIdx, setPhotoIdx] = useState(0)
  const [newPrice, setNewPrice] = useState('')
  const [msg, setMsg] = useState('')

  const load = () => {
    api.listing(id).then(setItem).catch((e) => setError(e.message))
  }
  useEffect(load, [id])

  if (error) return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <p className="text-danger">{error}</p>
        <button className="btn-ghost mt-3" onClick={onClose}>Закрыть</button>
      </div>
    </div>
  )
  if (!item) return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box text-center text-gray-400">Загрузка анализа…</div>
    </div>
  )

  const opinion = item.ai_opinion || {}
  const hist = item.price_history || []

  const doReanalyze = async () => {
    setMsg('Переанализ…')
    await api.reanalyze(id)
    load(); onChanged(); setMsg('Готово')
  }
  const doPrice = async () => {
    const p = parseFloat(newPrice.replace(/\s/g, ''))
    if (!p || p <= 0) return
    await api.updatePrice(id, p, 'Ручное обновление')
    load(); onChanged(); setNewPrice('')
  }
  const doDelete = async () => {
    if (!confirm('Удалить объявление?')) return
    await api.deleteListing(id)
    onChanged(); onClose()
  }
  const markUnavailable = async () => {
    if (!confirm('Пометить объявление как недоступное? Оно исчезнет из актуальной ленты, история останется.')) return
    await api.updateListing(id, { is_active: false })
    onChanged(); onClose()
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="flex justify-between items-start gap-3">
          <h2 className="text-lg font-bold leading-snug">{item.title}</h2>
          <button className="btn-ghost shrink-0" onClick={onClose}>✕</button>
        </div>

        {/* Фото */}
        {item.photos?.length > 0 && (
          <div className="mt-3">
            <img src={item.photos[photoIdx]} alt="" className="w-full h-64 object-cover rounded-xl bg-panel2"
                 onError={(e) => { (e.target as HTMLImageElement).style.display = 'none' }} />
            <div className="flex gap-2 mt-2 overflow-x-auto scrollbar-hide">
              {item.photos.map((p, i) => (
                <img key={i} src={p} alt="" onClick={() => setPhotoIdx(i)}
                     className={`w-16 h-16 object-cover rounded-lg cursor-pointer border-2 ${i === photoIdx ? 'border-accent' : 'border-transparent'}`} />
              ))}
            </div>
          </div>
        )}

        {/* Цены */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mt-4">
          <div className="card p-3"><div className="text-xs text-gray-400">Цена</div><div className="font-bold text-accent">{fmt(item.price)}</div></div>
          <div className="card p-3"><div className="text-xs text-gray-400">Рынок (оценка)</div><div className="font-bold">{fmt(item.market_price)}</div></div>
          <div className="card p-3"><div className="text-xs text-gray-400">Экономия</div><div className="font-bold text-accent">{fmt(item.savings)}</div></div>
          <div className="card p-3"><div className="text-xs text-gray-400">AI-рейтинг</div><div className="font-bold">{item.rating}/100</div></div>
        </div>
        <div className="flex flex-wrap gap-1.5 mt-3">
          <span className="chip">Риск: {riskLabel[item.risk_level] || item.risk_level}</span>
          <span className="chip">Уверенность: {confLabel[item.confidence] || item.confidence}</span>
          <span className="chip">Аналогов: {item.comparables_count}</span>
          {item.brand && <span className="chip">Бренд: {item.brand}</span>}
          {item.model && <span className="chip">Модель: {item.model}</span>}
          {item.storage && <span className="chip">{item.storage}</span>}
          {item.condition && <span className="chip">Состояние: {item.condition}</span>}
          {item.region && <span className="chip">📍 {item.region}</span>}
          {item.market_min && <span className="chip">Мин. у аналогов: {fmt(item.market_min)}</span>}
          {item.market_max && <span className="chip">Макс. у аналогов: {fmt(item.market_max)}</span>}
        </div>

        {/* Описание */}
        {item.description && (
          <div className="mt-4">
            <h3 className="font-semibold mb-1">Описание</h3>
            <p className="text-sm text-gray-300 whitespace-pre-wrap">{item.description}</p>
          </div>
        )}

        {/* Мнение ИИ */}
        <div className="mt-4 card p-4 border-accent/30">
          <h3 className="font-bold text-accent">🤖 Мнение ИИ</h3>
          <p className="text-sm mt-2"><b>Вердикт:</b> {opinion.verdict || item.ai_comment}</p>
          {(opinion.why_good || []).map((w: string, i: number) => <p key={i} className="text-sm text-gray-300 mt-1">• {w}</p>)}
          <p className="text-sm mt-2"><b>Реалистичность цены:</b> {opinion.price_realistic || '—'}</p>
          <p className="text-sm mt-1"><b>Что может быть не так:</b></p>
          {(opinion.what_could_be_wrong || item.risk_reasons || []).map((w: string, i: number) => <p key={i} className="text-sm text-warn mt-0.5">• {w}</p>)}
          <p className="text-sm mt-2"><b>Вопросы продавцу:</b></p>
          {(opinion.questions_to_seller || []).map((w: string, i: number) => <p key={i} className="text-sm text-gray-300 mt-0.5">• {w}</p>)}
          {opinion.llm_comment && <p className="text-sm mt-2 text-gray-200"><b>LLM:</b> {opinion.llm_comment}</p>}
          <p className="text-xs text-gray-500 mt-2">{opinion.disclaimer || 'Экономия оценочная, не гарантируется.'}</p>
        </div>

        {/* Риски */}
        <div className="mt-4">
          <h3 className="font-semibold">⚠️ Проверка рисков</h3>
          {(item.risk_reasons || []).map((r: string, i: number) => <p key={i} className="text-sm text-gray-300 mt-1">• {r}</p>)}
        </div>

        {/* Фото-анализ */}
        {item.photo_analysis && (
          <div className="mt-4">
            <h3 className="font-semibold">📷 Анализ фотографий</h3>
            <p className="text-sm text-gray-300 mt-1">Фотографий: {item.photo_analysis.count} ({item.photo_analysis.quality_hint})</p>
            <p className="text-sm text-gray-300">{item.photo_analysis.suspicious_signs}</p>
            <p className="text-sm text-gray-400 mt-1">{item.photo_analysis.note}</p>
            {item.photo_analysis.vision_summary && (
              <div className="mt-2 rounded-lg bg-panel2 p-3">
                <p className="text-xs text-accent font-semibold">Мультимодальный анализ: {item.photo_analysis.vision_status === 'analyzed' ? 'выполнен предварительно' : 'недоступен'}</p>
                <p className="text-sm text-gray-300 mt-1">{item.photo_analysis.vision_summary}</p>
                {item.photo_analysis.vision_disclaimer && <p className="text-xs text-gray-500 mt-1">{item.photo_analysis.vision_disclaimer}</p>}
              </div>
            )}
            <p className="text-sm mt-1">Запросить у продавца:</p>
            {(item.photo_analysis.request_from_seller || []).map((r: string, i: number) => <p key={i} className="text-sm text-gray-300">• {r}</p>)}
          </div>
        )}

        {/* Сравнение */}
        {(item.comparisons || []).length > 0 && (
          <div className="mt-4">
            <h3 className="font-semibold">📊 Сравнение с аналогами</h3>
            {(item.comparisons || []).map((c, i) => (
              <div key={i} className="flex justify-between text-sm py-1 border-b border-line">
                <span className="text-gray-300 truncate mr-2">{c.title}</span>
                <span className="font-medium shrink-0">{fmt(c.price)}</span>
              </div>
            ))}
          </div>
        )}

        {/* История цен */}
        {hist.length > 0 && (
          <div className="mt-4">
            <h3 className="font-semibold">📈 История цены</h3>
            <div className="flex items-end gap-1 h-24 mt-2">
              {hist.map((h, i) => {
                const max = Math.max(...hist.map((x) => x.price))
                const hgt = max > 0 ? Math.max(8, (h.price / max) * 100) : 8
                return (
                  <div key={i} className="flex-1 flex flex-col items-center gap-1" title={`${fmt(h.price)} — ${h.note}`}>
                    <div className="w-full bg-accent/70 rounded-t" style={{ height: `${hgt}%` }} />
                    <span className="text-[10px] text-gray-500">{fmt(h.price)}</span>
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* Действия */}
        <div className="flex flex-wrap gap-2 mt-5">
          {item.url && <a href={item.url} target="_blank" rel="noreferrer" className="btn-green">Открыть оригинал ↗</a>}
          <button className="btn-ghost" onClick={doReanalyze}>🔄 Переанализ</button>
          <button className="btn-ghost" onClick={markUnavailable}>Объявление недоступно</button>
          <button className="btn-ghost" onClick={doDelete}>🗑 Удалить</button>
        </div>
        <div className="flex gap-2 mt-3">
          <input className="input flex-1" placeholder="Новая цена, ₽" value={newPrice} onChange={(e) => setNewPrice(e.target.value)} />
          <button className="btn-ghost" onClick={doPrice}>Обновить цену</button>
        </div>
        {msg && <p className="text-sm text-accent mt-2">{msg}</p>}
      </div>
    </div>
  )
}
