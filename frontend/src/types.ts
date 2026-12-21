export interface Listing {
  id: number
  title: string
  description: string
  price: number
  url: string
  region: string
  seller_name: string
  photos: string[]
  published_at: string
  source: string
  is_active: boolean
  is_demo: boolean
  category: string
  brand: string
  model: string
  storage: string
  condition: string
  specs: Record<string, unknown>
  market_price: number | null
  market_min: number | null
  market_max: number | null
  comparables_count: number
  savings: number | null
  savings_pct: number | null
  confidence: string
  rating: number
  risk_level: string
  risk_reasons: string[]
  ai_comment: string
  ai_opinion: Record<string, any>
  photo_analysis: Record<string, any>
  text_analysis: Record<string, any>
  created_at: string | null
  is_favorite?: boolean
  price_history?: Array<{ price: number; market_price: number | null; created_at: string | null; note: string }>
  comparisons?: Array<{ title: string; price: number; similarity: number }>
}

export interface Watchlist {
  id: number
  name: string
  query: string
  category: string
  brand: string
  model: string
  storage: string
  min_price: number | null
  max_price: number | null
  min_savings_pct: number
  min_battery_pct: number | null
  no_repair: boolean
  condition: string
  region: string
  min_rating: number
  is_active: boolean
  last_check_at: string | null
  last_matches: number
}

export interface NotificationItem {
  id: number
  type: string
  title: string
  body: string
  listing_id: number | null
  is_read: boolean
  created_at: string | null
}

export interface Analytics {
  total_listings: number
  demo_listings: number
  good_deals: number
  avg_savings: number
  by_category: Record<string, number>
  by_risk: Record<string, number>
  price_trend: Array<{ date: string; avg_price: number }>
  top_brands: Array<{ brand: string; avg_savings_pct: number; count: number }>
  favorites_count: number
  notifications_count: number
  watchlists_count: number
}
