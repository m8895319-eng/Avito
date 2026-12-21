import { Listing } from '../types'
import { fmt, riskLabel, confLabel } from '../api'

function ratingColor(r: number) {
  if (r >= 90) return 'bg-accent text-black'
  if (r >= 75) return 'bg-accent/80 text-black'
  if (r >= 60) return 'bg-yellow-400 text-black'
  if (r >= 40) return 'bg-warn text-black'
  return 'bg-danger text-white'
}

function riskColor(level: string) {
  if (level === 'high') return 'text-danger border-danger/50'
  if (level === 'medium') return 'text-warn border-warn/50'
  return 'text-accent border-accent/50'
}

export default function DealCard({
  item, onOpen, onFavorite, isFav,
}: {
  item: Listing
  onOpen: (l: Listing) => void
  onFavorite: (l: Listing) => void
  isFav: boolean
}) {
  const photo = item.photos?.[0]
  const publishedDate = item.published_at ? new Date(item.published_at) : null
  const publishedLabel = publishedDate && !Number.isNaN(publishedDate.getTime()) ? publishedDate.toLocaleString('ru-RU') : ''
  return (
    <article className="card overflow-hidden cursor-pointer" onClick={() => onOpen(item)}>
      <div className="relative h-44 bg-panel2">
        {photo ? (
          <img src={photo} alt={item.title} className="w-full h-full object-cover" loading="lazy"
               onError={(e) => { (e.target as HTMLImageElement).style.display = 'none' }} />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-5xl">📦</div>
        )}
        <div className={`absolute top-2 left-2 px-2.5 py-1 rounded-full text-xs font-bold ${ratingColor(item.rating)}`}>
          AI {item.rating}/100
        </div>
        {item.is_demo && (
          <div className="absolute top-2 right-2 px-2 py-0.5 rounded-full text-[11px] bg-black/70 text-warn border border-warn/50">ДЕМО</div>
        )}
        {item.savings_pct !== null && item.savings_pct !== undefined && item.savings_pct > 0 && (
          <div className="absolute bottom-2 left-2 px-2.5 py-1 rounded-full text-xs font-bold bg-black/70 text-accent border border-accent/50">
            −{item.savings_pct.toFixed(0)}% к рынку
          </div>
        )}
      </div>
      <div className="p-3.5 space-y-2">
        <h3 className="font-semibold text-[15px] leading-snug line-clamp-2 min-h-[42px]">{item.title}</h3>
        <div className="flex items-baseline gap-2 flex-wrap">
          <span className="text-xl font-extrabold text-accent">{fmt(item.price)}</span>
          {item.market_price && (
            <span className="text-sm text-gray-400 line-through">{fmt(item.market_price)}</span>
          )}
        </div>
        {item.savings !== null && item.savings !== undefined && item.savings > 0 && (
          <div className="text-sm text-accent font-medium">Экономия ≈ {fmt(item.savings)}</div>
        )}
        <div className="flex flex-wrap gap-1.5">
          <span className={`chip border ${riskColor(item.risk_level)}`}>Риск: {riskLabel[item.risk_level] || item.risk_level}</span>
          <span className="chip">Уверенность: {confLabel[item.confidence] || item.confidence}</span>
          {item.condition && <span className="chip">{item.condition}</span>}
          {item.region && <span className="chip">📍 {item.region}</span>}
          {publishedLabel && <span className="chip">🕒 {publishedLabel}</span>}
          {item.category && <span className="chip">{item.category}</span>}
        </div>
        {item.ai_comment && (
          <p className="text-[13px] text-gray-400 leading-snug line-clamp-3">🤖 {item.ai_comment}</p>
        )}
        <div className="flex gap-2 pt-1" onClick={(e) => e.stopPropagation()}>
          {item.url && (
            <a href={item.url} target="_blank" rel="noreferrer" className="btn-green flex-1 text-center text-[13px]">Открыть объявление ↗</a>
          )}
          <button onClick={() => onFavorite(item)} className="btn-ghost text-[13px]">
            {isFav ? '★ В избранном' : '☆ В избранное'}
          </button>
        </div>
      </div>
    </article>
  )
}
