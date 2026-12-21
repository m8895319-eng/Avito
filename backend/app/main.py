# -*- coding: utf-8 -*-
"""
AVITO AI DEAL FINDER — backend (FastAPI + SQLite).
Запуск: uvicorn app.main:app --host 0.0.0.0 --port 8000
"""
import asyncio
import json
import logging
import os
import secrets
from datetime import datetime, timedelta
from typing import Optional

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from sqlalchemy.orm import Session
from sqlalchemy import func

from .database import Base, engine, get_db, SessionLocal, DATA_DIR, migrate_sqlite_schema
from . import models
from .models import (Listing, PriceHistory, Comparison, AIAnalysis, Watchlist,
                     Favorite, Notification, SearchHistory, SavedFilter, Setting, Category, Brand,
                     User, PushSubscription)
from .schemas import (ListingCreate, ListingUpdate, ImportURLRequest, WatchlistCreate,
                      WatchlistUpdate, CategoryCreate, BrandCreate, SettingsUpdate,
                      NaturalSearchRequest, PriceUpdateRequest)
from .services import analyzer, importer
from .services.analyzer import normalize, analyze_listing
from .services.catalog import DEFAULT_CATEGORIES, DEFAULT_BRANDS
from .services.nlp_search import parse_natural_query
from .services.ai_client import (enhance_opinion, analyze_images, send_telegram,
                                 send_web_push, ensure_vapid_keys)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("avito-ai")

Base.metadata.create_all(bind=engine)
migrate_sqlite_schema()

app = FastAPI(title="AVITO AI DEAL FINDER", version="1.0.0")

DEFAULT_CORS_ORIGINS = [
    "http://localhost", "http://127.0.0.1", "http://localhost:5173", "http://127.0.0.1:5173",
    "https://localhost", "capacitor://localhost", "ionic://localhost",
]


def configured_cors_origins():
    extra = [origin.strip().rstrip("/") for origin in os.environ.get("AVITO_CORS_ORIGINS", "").split(",") if origin.strip()]
    return list(dict.fromkeys(DEFAULT_CORS_ORIGINS + extra))


@app.middleware("http")
async def protect_api_with_optional_token(request, call_next):
    token = os.environ.get("AVITO_API_TOKEN", "").strip()
    protected_api = request.url.path.startswith("/api/") and request.url.path != "/api/health"
    if token and protected_api and request.method != "OPTIONS":
        supplied = request.headers.get("Authorization", "")
        if not secrets.compare_digest(supplied, f"Bearer {token}"):
            return JSONResponse(status_code=401, content={"detail": "Неверный или отсутствующий ключ доступа к backend."})
    return await call_next(request)


# Add CORS after the auth middleware so CORS remains outermost and browser clients
# can read auth errors and complete preflight requests.
app.add_middleware(
    CORSMiddleware,
    allow_origins=configured_cors_origins(),
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

# ---------- helpers ----------

def get_settings_dict(db: Session) -> dict:
    rows = db.query(Setting).all()
    return {r.key: r.value for r in rows}

def set_setting(db: Session, key: str, value: str):
    row = db.query(Setting).filter(Setting.key == key).first()
    if row:
        row.value = str(value)
    else:
        db.add(Setting(key=key, value=str(value)))

def load_catalog(db: Session):
    cats = db.query(Category).all()
    if not cats:
        for group, name, kw in DEFAULT_CATEGORIES:
            db.add(Category(name=name, group=group, keywords=kw))
        db.commit()
        cats = db.query(Category).all()
    brands = db.query(Brand).all()
    if not brands:
        for name, aliases in DEFAULT_BRANDS:
            db.add(Brand(name=name, aliases=aliases))
        db.commit()
        brands = db.query(Brand).all()
    cat_tuples = [(c.group, c.name, c.keywords or "") for c in cats]
    brand_tuples = [(b.name, b.aliases or "") for b in brands]
    return cat_tuples, brand_tuples

def listing_to_dict(l: Listing) -> dict:
    return {
        "id": l.id, "title": l.title, "description": l.description or "",
        "price": l.price, "url": l.url or "", "region": l.region or "",
        "seller_name": l.seller_name or "", "photos": l.photos or [],
        "published_at": l.published_at or "", "source": l.source,
        "is_active": bool(l.is_active), "is_demo": bool(l.is_demo),
        "category": l.category or "", "brand": l.brand or "", "model": l.model or "",
        "storage": l.storage or "", "condition": l.condition or "", "specs": l.specs or {},
        "market_price": l.market_price, "market_min": l.market_min, "market_max": l.market_max,
        "market_median": l.market_median, "comparables_count": l.comparables_count or 0,
        "savings": l.savings, "savings_pct": l.savings_pct,
        "confidence": l.confidence or "low", "rating": l.rating or 0,
        "risk_level": l.risk_level or "low", "risk_reasons": l.risk_reasons or [],
        "ai_comment": l.ai_comment or "", "ai_opinion": l.ai_opinion or {},
        "photo_analysis": l.photo_analysis or {}, "text_analysis": l.text_analysis or {},
        "created_at": l.created_at.isoformat() if l.created_at else None,
        "updated_at": l.updated_at.isoformat() if l.updated_at else None,
        "last_checked_at": l.last_checked_at.isoformat() if l.last_checked_at else None,
    }

def all_listing_dicts(db: Session):
    return [listing_to_dict(l) for l in db.query(Listing).all()]

async def analyze_and_save(db: Session, listing: Listing, settings: dict = None):
    cat_tuples, brand_tuples = load_catalog(db)
    n = normalize(listing.title, listing.description or "", brand_tuples, cat_tuples)
    listing.category, listing.brand, listing.model = n["category"], n["brand"], n["model"]
    listing.storage, listing.condition, listing.specs = n["storage"], n["condition"], n["specs"]
    all_dicts = all_listing_dicts(db)
    category_groups = {name: group for group, name, _keywords in cat_tuples}
    # Добавляем группу категории для корректного сравнения размера в одежде.
    for d in all_dicts:
        d["group"] = category_groups.get(d.get("category", ""), "other")
        if d["id"] == listing.id:
            d.update({"brand": n["brand"], "model": n["model"], "storage": n["storage"],
                      "category": n["category"], "condition": n["condition"], "specs": n["specs"],
                      "group": n["group"]})
    result = analyze_listing(listing_to_dict(listing) | {"brand": n["brand"], "model": n["model"],
        "storage": n["storage"], "category": n["category"], "condition": n["condition"],
        "specs": n["specs"], "group": n["group"]}, all_dicts)
    listing.market_price = result["market_price"]
    listing.market_min = result["market_min"]
    listing.market_max = result["market_max"]
    listing.market_median = result["market_median"]
    listing.comparables_count = result["comparables_count"]
    listing.savings = result["savings"]
    listing.savings_pct = result["savings_pct"]
    listing.confidence = result["confidence"]
    listing.rating = result["rating"]
    listing.risk_level = result["risk_level"]
    listing.risk_reasons = result["risk_reasons"]
    listing.photo_analysis = result["photo_analysis"]
    listing.text_analysis = result["text_analysis"]
    listing.ai_comment = result["ai_comment"]
    opinion = result["ai_opinion"]
    if settings:
        opinion = await enhance_opinion(opinion, settings)
        if settings.get("vision_enabled") == "1":
            vision = await analyze_images(listing.photos or [], listing.title, listing.category or "", settings)
            result["photo_analysis"].update(vision)
            listing.photo_analysis = result["photo_analysis"]
    listing.ai_opinion = opinion
    listing.last_checked_at = datetime.utcnow()
    # сравнения
    db.query(Comparison).filter(Comparison.listing_id == listing.id).delete()
    for c in result["comparables"]:
        db.add(Comparison(listing_id=listing.id, comparable_id=c.get("id"),
                          title=c.get("title", ""), price=c.get("price", 0),
                          similarity=1.0 if c.get("model") == listing.model else 0.5))
    db.add(AIAnalysis(listing_id=listing.id, rating=result["rating"],
                      risk_level=result["risk_level"], summary=result["ai_comment"],
                      details={"rating_parts": result["rating_parts"], "market_level": result["market_level"]}))
    db.commit()
    db.refresh(listing)
    return listing

async def reanalyze_many(db: Session, seeds: list, settings: dict = None):
    """Recalculate new/changed records and local peers; peers never trigger cloud calls."""
    seed_ids = {item.id for item in seeds if item.id is not None}
    for item in seeds:
        await analyze_and_save(db, item, settings)
    peer_ids = set()
    for item in seeds:
        if not item.category:
            continue
        query = db.query(Listing).filter(Listing.category == item.category)
        if item.brand:
            query = query.filter(Listing.brand == item.brand)
        elif item.model:
            query = query.filter(Listing.model == item.model)
        else:
            continue
        peer_ids.update(peer.id for peer in query.all() if peer.id not in seed_ids)
    for peer_id in peer_ids:
        peer = db.query(Listing).filter(Listing.id == peer_id).first()
        if peer:
            # Рынок/рейтинг локальные; не повторяем внешние LLM/CV вызовы на старых записях.
            await analyze_and_save(db, peer, {})
    return seeds

async def reanalyze_related(db: Session, listing: Listing, settings: dict = None):
    """Recalculate this listing and local peers so medians/rankings stay current."""
    await reanalyze_many(db, [listing], settings)
    return listing

async def reanalyze_peers(db: Session, category: str, brand: str, model: str = ""):
    if not category or (not brand and not model):
        return
    query = db.query(Listing).filter(Listing.category == category)
    query = query.filter(Listing.brand == brand) if brand else query.filter(Listing.model == model)
    for peer in query.all():
        await analyze_and_save(db, peer, {})

def matches_watchlist(l: Listing, w: Watchlist) -> bool:
    if w.query and w.query.lower() not in (l.title or "").lower() and w.query.lower() not in (l.description or "").lower():
        return False
    if w.category and l.category != w.category:
        return False
    if w.brand and l.brand != w.brand:
        return False
    if w.model and w.model.lower() not in (l.model or "").lower() and w.model.lower() not in (l.title or "").lower():
        return False
    if w.storage and (l.storage or "").lower() != w.storage.lower():
        return False
    if w.min_price and l.price < w.min_price:
        return False
    if w.max_price and l.price > w.max_price:
        return False
    if w.min_savings_pct and (l.savings_pct is None or l.savings_pct < w.min_savings_pct):
        return False
    if w.condition and l.condition != w.condition:
        return False
    specs = l.specs or {}
    if w.no_repair and specs.get("no_repair") is not True:
        return False
    if w.min_battery_pct and (specs.get("battery_pct", 0) or 0) < w.min_battery_pct:
        return False
    if w.region and w.region != "__MY_REGION__" and l.region and w.region.lower() not in (l.region or "").lower():
        return False
    if w.min_rating and (l.rating or 0) < w.min_rating:
        return False
    return True

async def notify(db: Session, ntype: str, title: str, body: str, listing_id: Optional[int] = None):
    settings = get_settings_dict(db)
    if settings.get("notifications_enabled", "1") != "1":
        return
    duplicate = db.query(Notification).filter(
        Notification.type == ntype,
        Notification.title == title,
        Notification.body == body,
        Notification.listing_id == listing_id,
    ).first()
    if duplicate:
        return
    db.add(Notification(type=ntype, title=title, body=body, listing_id=listing_id))
    db.commit()
    if settings.get("telegram_enabled") == "1" and settings.get("telegram_bot_token") and settings.get("telegram_chat_id"):
        await send_telegram(settings["telegram_bot_token"], settings["telegram_chat_id"], f"{title}\n{body}")
    if os.environ.get("AVITO_VAPID_PUBLIC_KEY"):
        payload = json.dumps({"title": title, "body": body, "url": f"/?listing={listing_id}" if listing_id else "/"}, ensure_ascii=False)
        for subscription in db.query(PushSubscription).all():
            await send_web_push(subscription.subscription, payload, settings)

async def run_monitoring(db: Session):
    """Сверяет импортированный каталог с watchlist'ами и отслеживает историю цен.

    Автоматический обход Avito здесь намеренно не выполняется: при отсутствии
    официального API мониторятся только объявления, импортированные пользователем.
    """
    active_listings = db.query(Listing).filter(Listing.is_active == True, Listing.is_demo == False).all()
    watchlists = db.query(Watchlist).filter(Watchlist.is_active == True).all()
    for w in watchlists:
        matches = [l for l in active_listings if matches_watchlist(l, w)]
        w.last_matches = len(matches)
        w.last_check_at = datetime.utcnow()
        for l in matches:
            if (l.rating or 0) >= 75:
                await notify(db, "deal", f"Выгодное предложение: {l.title[:60]}",
                             f"Цена {l.price:,.0f} ₽, экономия {l.savings_pct or 0:.0f}%, рейтинг {l.rating}/100", l.id)
    for l in active_listings:
        hist = db.query(PriceHistory).filter(PriceHistory.listing_id == l.id).order_by(PriceHistory.id.desc()).limit(2).all()
        if len(hist) == 2 and hist[0].price < hist[1].price:
            await notify(db, "price_drop", f"Цена снизилась: {l.title[:60]}",
                         f"Было {hist[1].price:,.0f} ₽, стало {hist[0].price:,.0f} ₽", l.id)
    db.commit()

def cleanup_stale_data(db: Session, now: Optional[datetime] = None):
    """Ограниченное локальное хранение журналов; объявления не удаляются автоматически."""
    now = now or datetime.utcnow()
    cutoffs = {
        Notification: now - timedelta(days=90),
        SearchHistory: now - timedelta(days=180),
        PriceHistory: now - timedelta(days=365),
        AIAnalysis: now - timedelta(days=365),
    }
    deleted = {}
    for model, cutoff in cutoffs.items():
        deleted[model.__tablename__] = db.query(model).filter(model.created_at < cutoff).delete(synchronize_session=False)
    db.commit()
    return deleted

# ---------- API ----------

@app.get("/api/health")
def health():
    return {"status": "ok", "app": "AVITO AI DEAL FINDER", "version": "1.0.0"}

@app.get("/api/listings")
def list_listings(
    db: Session = Depends(get_db),
    category: str = "", brand: str = "", group: str = "",
    min_price: Optional[float] = None, max_price: Optional[float] = None,
    min_savings_pct: Optional[float] = None, min_rating: Optional[int] = None,
    risk_level: str = "", region: str = "", condition: str = "",
    query: str = "", favorites_only: bool = False, active_only: bool = True,
    sort: str = "rating", limit: int = Query(100, le=500), offset: int = 0,
):
    q = db.query(Listing)
    if active_only:
        q = q.filter(Listing.is_active == True)
    if category:
        q = q.filter(Listing.category == category)
    if brand:
        q = q.filter(Listing.brand == brand)
    if group == "tech":
        q = q.filter(Listing.category.in_([c.name for c in db.query(Category).filter(Category.group == "tech").all()]))
    elif group == "clothing":
        q = q.filter(Listing.category.in_([c.name for c in db.query(Category).filter(Category.group == "clothing").all()]))
    if min_price is not None:
        q = q.filter(Listing.price >= min_price)
    if max_price is not None:
        q = q.filter(Listing.price <= max_price)
    if min_savings_pct is not None:
        q = q.filter(Listing.savings_pct >= min_savings_pct)
    if min_rating is not None:
        q = q.filter(Listing.rating >= min_rating)
    if risk_level:
        q = q.filter(Listing.risk_level == risk_level)
    if region:
        q = q.filter(Listing.region.ilike(f"%{region}%"))
    if condition:
        q = q.filter(Listing.condition == condition)
    if query:
        q = q.filter(Listing.title.ilike(f"%{query}%") | Listing.description.ilike(f"%{query}%"))
    if favorites_only:
        fav_ids = [f.listing_id for f in db.query(Favorite).all()]
        q = q.filter(Listing.id.in_(fav_ids)) if fav_ids else q.filter(Listing.id == -1)
    sort_map = {"rating": Listing.rating.desc(), "savings": Listing.savings.desc(),
                "savings_pct": Listing.savings_pct.desc(), "price_asc": Listing.price.asc(),
                "price_desc": Listing.price.desc(), "new": Listing.created_at.desc()}
    q = q.order_by(sort_map.get(sort, Listing.rating.desc()))
    total = q.count()
    items = [listing_to_dict(l) for l in q.offset(offset).limit(limit).all()]
    return {"items": items, "total": total, "limit": limit, "offset": offset}

@app.post("/api/listings", status_code=201)
async def create_listing(payload: ListingCreate, db: Session = Depends(get_db)):
    if payload.url:
        existing = db.query(Listing).filter(Listing.url == payload.url, Listing.is_demo == False).first()
        if existing:
            return listing_to_dict(existing) | {"duplicate": True}
    listing = Listing(title=payload.title, description=payload.description, price=payload.price,
                      url=payload.url, region=payload.region, seller_name=payload.seller_name,
                      photos=payload.photos, published_at=payload.published_at, source=payload.source)
    db.add(listing)
    db.commit()
    db.refresh(listing)
    db.add(PriceHistory(listing_id=listing.id, price=payload.price, note="Начальная цена"))
    db.commit()
    settings = get_settings_dict(db)
    await reanalyze_related(db, listing, settings)
    if (listing.rating or 0) >= 90:
        await notify(db, "hot", f"Очень выгодное предложение: {listing.title[:60]}",
                     f"Рейтинг {listing.rating}/100, экономия {listing.savings_pct or 0:.0f}%", listing.id)
    return listing_to_dict(listing)

@app.post("/api/listings/import-url")
async def import_url(payload: ImportURLRequest, db: Session = Depends(get_db)):
    try:
        meta = await importer.fetch_url_metadata(payload.url)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    return meta

@app.post("/api/listings/import-file")
async def import_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Файл импорта больше 5 МБ.")
    try:
        if file.filename and file.filename.lower().endswith(".json"):
            rows = importer.parse_json_file(content)
        else:
            rows = importer.parse_csv_file(content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Не удалось прочитать файл: {e}")
    if not rows:
        raise HTTPException(status_code=400, detail="В файле не найдено объявлений с названием. Проверьте формат (нужны поля title, price).")
    settings = get_settings_dict(db)
    cat_tuples, brand_tuples = load_catalog(db)
    created_ids = []
    seen_urls = set()
    skipped_invalid = 0
    skipped_duplicates = 0
    for r in rows:
        try:
            clean = ListingCreate(
                title=r.get("title", ""), description=r.get("description", ""),
                price=r.get("price"), url=r.get("url", ""), region=r.get("region", ""),
                photos=r.get("photos", []), source="file",
            )
        except ValidationError:
            skipped_invalid += 1
            continue
        if clean.url:
            if clean.url in seen_urls or db.query(Listing.id).filter(Listing.url == clean.url, Listing.is_demo == False).first():
                skipped_duplicates += 1
                continue
            seen_urls.add(clean.url)
        normalized = normalize(clean.title, clean.description, brand_tuples, cat_tuples)
        listing = Listing(title=clean.title, description=clean.description, price=clean.price,
                          url=clean.url, region=clean.region, photos=clean.photos, source="file",
                          category=normalized["category"], brand=normalized["brand"], model=normalized["model"],
                          storage=normalized["storage"], condition=normalized["condition"], specs=normalized["specs"])
        db.add(listing)
        db.flush()
        db.add(PriceHistory(listing_id=listing.id, price=clean.price, note="Импорт из файла"))
        created_ids.append(listing.id)
    db.commit()
    # Один анализ новых записей после всего batch-импорта; обновляем их локальных peer'ов.
    created_records = [db.query(Listing).filter(Listing.id == lid).first() for lid in created_ids]
    await reanalyze_many(db, created_records, settings)
    created = [listing_to_dict(db.query(Listing).filter(Listing.id == lid).first()) for lid in created_ids]
    return {"imported": len(created), "skipped_invalid": skipped_invalid,
            "skipped_duplicates": skipped_duplicates, "items": created}

@app.get("/api/listings/{listing_id}")
def get_listing(listing_id: int, db: Session = Depends(get_db)):
    l = db.query(Listing).filter(Listing.id == listing_id).first()
    if not l:
        raise HTTPException(404, "Объявление не найдено")
    d = listing_to_dict(l)
    d["price_history"] = [{"price": h.price, "market_price": h.market_price,
                           "created_at": h.created_at.isoformat() if h.created_at else None,
                           "note": h.note} for h in db.query(PriceHistory).filter(PriceHistory.listing_id == listing_id).order_by(PriceHistory.id).all()]
    d["comparisons"] = [{"title": c.title, "price": c.price, "similarity": c.similarity}
                        for c in db.query(Comparison).filter(Comparison.listing_id == listing_id).all()]
    d["is_favorite"] = db.query(Favorite).filter(Favorite.listing_id == listing_id).first() is not None
    return d

@app.patch("/api/listings/{listing_id}")
async def update_listing(listing_id: int, payload: ListingUpdate, db: Session = Depends(get_db)):
    l = db.query(Listing).filter(Listing.id == listing_id).first()
    if not l:
        raise HTTPException(404, "Объявление не найдено")
    data = payload.model_dump(exclude_unset=True)
    old_price = l.price
    for k, v in data.items():
        if v is not None:
            setattr(l, k, v)
    if l.price != old_price:
        db.add(PriceHistory(listing_id=l.id, price=l.price, market_price=l.market_price, note="Обновление через API"))
    db.commit()
    settings = get_settings_dict(db)
    await reanalyze_related(db, l, settings)
    if l.price < old_price:
        await notify(db, "price_drop", f"Цена снизилась: {l.title[:60]}",
                     f"Было {old_price:,.0f} ₽, стало {l.price:,.0f} ₽", l.id)
    return listing_to_dict(l)

@app.delete("/api/listings/{listing_id}")
async def delete_listing(listing_id: int, db: Session = Depends(get_db)):
    l = db.query(Listing).filter(Listing.id == listing_id).first()
    if not l:
        raise HTTPException(404, "Объявление не найдено")
    category, brand, model = l.category, l.brand, l.model
    db.delete(l)
    db.commit()
    await reanalyze_peers(db, category, brand, model)
    return {"deleted": listing_id}

@app.post("/api/listings/{listing_id}/reanalyze")
async def reanalyze(listing_id: int, db: Session = Depends(get_db)):
    l = db.query(Listing).filter(Listing.id == listing_id).first()
    if not l:
        raise HTTPException(404, "Объявление не найдено")
    settings = get_settings_dict(db)
    await reanalyze_related(db, l, settings)
    return listing_to_dict(l)

@app.post("/api/listings/{listing_id}/price")
async def update_price(listing_id: int, payload: PriceUpdateRequest, db: Session = Depends(get_db)):
    l = db.query(Listing).filter(Listing.id == listing_id).first()
    if not l:
        raise HTTPException(404, "Объявление не найдено")
    old = l.price
    l.price = payload.price
    history = PriceHistory(listing_id=listing_id, price=payload.price, market_price=l.market_price, note=payload.note or "Обновление цены")
    db.add(history)
    db.commit()
    settings = get_settings_dict(db)
    await reanalyze_related(db, l, settings)
    history.market_price = l.market_price
    db.commit()
    if payload.price < old:
        await notify(db, "price_drop", f"Цена снизилась: {l.title[:60]}",
                     f"Было {old:,.0f} ₽, стало {payload.price:,.0f} ₽", l.id)
    return listing_to_dict(l)

@app.post("/api/listings/{listing_id}/favorite")
def toggle_favorite(listing_id: int, db: Session = Depends(get_db)):
    l = db.query(Listing).filter(Listing.id == listing_id).first()
    if not l:
        raise HTTPException(404, "Объявление не найдено")
    fav = db.query(Favorite).filter(Favorite.listing_id == listing_id).first()
    if fav:
        db.delete(fav)
        db.commit()
        return {"is_favorite": False}
    db.add(Favorite(listing_id=listing_id))
    db.commit()
    return {"is_favorite": True}

@app.get("/api/favorites")
def favorites(db: Session = Depends(get_db)):
    ids = [f.listing_id for f in db.query(Favorite).all()]
    items = [listing_to_dict(l) for l in db.query(Listing).filter(Listing.id.in_(ids)).all()] if ids else []
    return {"items": items, "total": len(items)}

# ---------- watchlists / monitoring ----------

@app.get("/api/watchlists")
def list_watchlists(db: Session = Depends(get_db)):
    return [{"id": w.id, "name": w.name, "query": w.query, "category": w.category, "brand": w.brand,
             "model": w.model, "storage": w.storage, "min_price": w.min_price,
             "max_price": w.max_price, "min_savings_pct": w.min_savings_pct,
             "min_battery_pct": w.min_battery_pct, "no_repair": bool(w.no_repair),
             "condition": w.condition, "region": w.region, "min_rating": w.min_rating,
             "is_active": bool(w.is_active), "last_check_at": w.last_check_at.isoformat() if w.last_check_at else None,
             "last_matches": w.last_matches} for w in db.query(Watchlist).all()]

@app.post("/api/watchlists", status_code=201)
def create_watchlist(payload: WatchlistCreate, db: Session = Depends(get_db)):
    w = Watchlist(**payload.model_dump())
    db.add(w)
    db.commit()
    db.refresh(w)
    return {"id": w.id, "name": w.name}

@app.patch("/api/watchlists/{wid}")
def update_watchlist(wid: int, payload: WatchlistUpdate, db: Session = Depends(get_db)):
    w = db.query(Watchlist).filter(Watchlist.id == wid).first()
    if not w:
        raise HTTPException(404, "Watchlist не найден")
    for k, v in payload.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(w, k, v)
    db.commit()
    return {"id": w.id}

@app.delete("/api/watchlists/{wid}")
def delete_watchlist(wid: int, db: Session = Depends(get_db)):
    w = db.query(Watchlist).filter(Watchlist.id == wid).first()
    if not w:
        raise HTTPException(404, "Watchlist не найден")
    db.delete(w)
    db.commit()
    return {"deleted": wid}

@app.post("/api/watchlists/{wid}/check")
async def check_watchlist(wid: int, db: Session = Depends(get_db)):
    w = db.query(Watchlist).filter(Watchlist.id == wid).first()
    if not w:
        raise HTTPException(404, "Watchlist не найден")
    matches = [l for l in db.query(Listing).filter(Listing.is_active == True, Listing.is_demo == False).all() if matches_watchlist(l, w)]
    w.last_matches = len(matches)
    w.last_check_at = datetime.utcnow()
    db.commit()
    return {"matches": len(matches), "items": [listing_to_dict(l) for l in matches]}

@app.post("/api/monitor/run")
async def monitor_run(db: Session = Depends(get_db)):
    await run_monitoring(db)
    return {"status": "ok", "checked_at": datetime.utcnow().isoformat()}

@app.post("/api/maintenance/cleanup")
def maintenance_cleanup(db: Session = Depends(get_db)):
    return {"deleted": cleanup_stale_data(db),
            "retention_days": {"notifications": 90, "search_history": 180, "price_history": 365, "ai_analysis": 365},
            "note": "Объявления не удаляются автоматически: без источника их доступность нельзя проверить."}

# ---------- notifications ----------

@app.get("/api/notifications")
def list_notifications(db: Session = Depends(get_db), unread_only: bool = False):
    q = db.query(Notification).order_by(Notification.id.desc())
    if unread_only:
        q = q.filter(Notification.is_read == False)
    items = [{"id": n.id, "type": n.type, "title": n.title, "body": n.body,
              "listing_id": n.listing_id, "is_read": bool(n.is_read),
              "created_at": n.created_at.isoformat() if n.created_at else None} for n in q.limit(100).all()]
    return {"items": items, "unread": db.query(Notification).filter(Notification.is_read == False).count()}

@app.post("/api/notifications/{nid}/read")
def read_notification(nid: int, db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == nid).first()
    if n:
        n.is_read = True
        db.commit()
    return {"ok": True}

@app.post("/api/notifications/read-all")
def read_all(db: Session = Depends(get_db)):
    db.query(Notification).update({"is_read": True})
    db.commit()
    return {"ok": True}

@app.get("/api/push/public-key")
def push_public_key(db: Session = Depends(get_db)):
    return {
        "enabled": bool(os.environ.get("AVITO_VAPID_PUBLIC_KEY")),
        "public_key": os.environ.get("AVITO_VAPID_PUBLIC_KEY", ""),
        "subscriptions": db.query(PushSubscription).count(),
    }

@app.post("/api/push/subscribe")
def push_subscribe(payload: dict, db: Session = Depends(get_db)):
    if not os.environ.get("AVITO_VAPID_PUBLIC_KEY"):
        raise HTTPException(503, "Web Push не настроен на сервере")
    endpoint = str(payload.get("endpoint", ""))
    if not endpoint.startswith("https://") or len(endpoint) > 2000 or not payload.get("keys"):
        raise HTTPException(400, "Некорректная подписка Web Push")
    row = db.query(PushSubscription).filter(PushSubscription.endpoint == endpoint).first()
    if row:
        row.subscription = payload
    else:
        db.add(PushSubscription(endpoint=endpoint, subscription=payload))
    db.commit()
    return {"ok": True}

@app.post("/api/push/unsubscribe")
def push_unsubscribe(payload: dict, db: Session = Depends(get_db)):
    endpoint = str(payload.get("endpoint", ""))
    row = db.query(PushSubscription).filter(PushSubscription.endpoint == endpoint).first()
    if row:
        db.delete(row)
        db.commit()
    return {"ok": True}

# ---------- natural search ----------

@app.post("/api/search/natural")
def natural_search(payload: NaturalSearchRequest, db: Session = Depends(get_db)):
    cat_tuples, brand_tuples = load_catalog(db)
    filters = parse_natural_query(payload.query, brand_tuples, cat_tuples)
    search_record = SearchHistory(query=payload.query, filters=filters)
    db.add(search_record)
    db.commit()
    # применяем фильтры
    q = db.query(Listing).filter(Listing.is_active == True)
    if filters["category"]:
        q = q.filter(Listing.category == filters["category"])
    if filters["brand"]:
        q = q.filter(Listing.brand == filters["brand"])
    if filters.get("model"):
        model_pattern = f"%{filters['model']}%"
        q = q.filter(Listing.model.ilike(model_pattern) | Listing.title.ilike(model_pattern))
    if filters.get("storage"):
        q = q.filter(Listing.storage == filters["storage"])
    if filters.get("region") == "__MY_REGION__":
        my_region = get_settings_dict(db).get("my_region", "").strip()
        filters["region_value"] = my_region
        if my_region:
            q = q.filter(Listing.region.ilike(f"%{my_region}%"))
        else:
            filters["region_note"] = "Укажите свой регион в настройках, чтобы применить региональный фильтр."
    if filters["max_price"]:
        q = q.filter(Listing.price <= filters["max_price"])
    if filters["min_savings_pct"]:
        q = q.filter(Listing.savings_pct >= filters["min_savings_pct"])
    if filters["condition"]:
        q = q.filter(Listing.condition == filters["condition"])
    records = [listing_to_dict(l) for l in q.order_by(Listing.rating.desc()).limit(1000).all()]
    if filters.get("size"):
        records = [l for l in records if str((l.get("specs") or {}).get("size", "")).lower() == str(filters["size"]).lower()]
    if filters.get("no_repair"):
        records = [l for l in records if (l.get("specs") or {}).get("no_repair") is True]
    if filters.get("battery_min_pct"):
        records = [l for l in records if (l.get("specs") or {}).get("battery_pct", 0) >= filters["battery_min_pct"]]
    items = records[:50]
    search_record.results_count = len(items)
    db.commit()
    return {"filters": filters, "items": items, "total": len(items)}

@app.get("/api/search/history")
def search_history(db: Session = Depends(get_db)):
    return [{"id": s.id, "query": s.query, "filters": s.filters, "results_count": s.results_count,
             "created_at": s.created_at.isoformat() if s.created_at else None}
            for s in db.query(SearchHistory).order_by(SearchHistory.id.desc()).limit(30).all()]

@app.get("/api/saved-filters")
def list_saved_filters(db: Session = Depends(get_db)):
    return [{"id": f.id, "name": f.name, "filters": f.filters or {},
             "created_at": f.created_at.isoformat() if f.created_at else None}
            for f in db.query(SavedFilter).order_by(SavedFilter.id.desc()).all()]

@app.post("/api/saved-filters", status_code=201)
def create_saved_filter(payload: dict, db: Session = Depends(get_db)):
    name = str(payload.get("name", "")).strip()
    filters = payload.get("filters", {})
    if not name or not isinstance(filters, dict):
        raise HTTPException(400, "Укажите название и объект filters")
    saved = SavedFilter(name=name[:200], filters=filters)
    db.add(saved)
    db.commit()
    db.refresh(saved)
    return {"id": saved.id, "name": saved.name, "filters": saved.filters}

@app.delete("/api/saved-filters/{filter_id}")
def delete_saved_filter(filter_id: int, db: Session = Depends(get_db)):
    saved = db.query(SavedFilter).filter(SavedFilter.id == filter_id).first()
    if not saved:
        raise HTTPException(404, "Сохранённый фильтр не найден")
    db.delete(saved)
    db.commit()
    return {"deleted": filter_id}

# ---------- catalog ----------

@app.get("/api/categories")
def list_categories(db: Session = Depends(get_db)):
    load_catalog(db)
    return [{"id": c.id, "name": c.name, "group": c.group, "keywords": c.keywords} for c in db.query(Category).all()]

@app.post("/api/categories", status_code=201)
def create_category(payload: CategoryCreate, db: Session = Depends(get_db)):
    if db.query(Category).filter(Category.name == payload.name).first():
        raise HTTPException(400, "Категория уже существует")
    c = Category(**payload.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "name": c.name}

@app.delete("/api/categories/{cid}")
def delete_category(cid: int, db: Session = Depends(get_db)):
    c = db.query(Category).filter(Category.id == cid).first()
    if not c:
        raise HTTPException(404, "Категория не найдена")
    db.delete(c)
    db.commit()
    return {"deleted": cid}

@app.get("/api/brands")
def list_brands(db: Session = Depends(get_db)):
    load_catalog(db)
    return [{"id": b.id, "name": b.name, "aliases": b.aliases} for b in db.query(Brand).all()]

@app.post("/api/brands", status_code=201)
def create_brand(payload: BrandCreate, db: Session = Depends(get_db)):
    if db.query(Brand).filter(Brand.name == payload.name).first():
        raise HTTPException(400, "Бренд уже существует")
    b = Brand(**payload.model_dump())
    db.add(b)
    db.commit()
    db.refresh(b)
    return {"id": b.id, "name": b.name}

@app.delete("/api/brands/{bid}")
def delete_brand(bid: int, db: Session = Depends(get_db)):
    b = db.query(Brand).filter(Brand.id == bid).first()
    if not b:
        raise HTTPException(404, "Бренд не найден")
    db.delete(b)
    db.commit()
    return {"deleted": bid}

# ---------- analytics ----------

@app.get("/api/history")
def price_history_feed(db: Session = Depends(get_db), limit: int = Query(100, le=500)):
    rows = (db.query(PriceHistory, Listing)
            .join(Listing, Listing.id == PriceHistory.listing_id)
            .order_by(PriceHistory.id.desc()).limit(limit).all())
    return [{
        "id": h.id,
        "listing_id": l.id,
        "title": l.title,
        "url": l.url,
        "price": h.price,
        "market_price": h.market_price,
        "note": h.note,
        "created_at": h.created_at.isoformat() if h.created_at else None,
    } for h, l in rows]

@app.get("/api/analytics")
def analytics(db: Session = Depends(get_db)):
    all_listings = db.query(Listing).all()
    demo_count = sum(1 for l in all_listings if l.is_demo)
    listings = [l for l in all_listings if not l.is_demo]
    total = len(listings)
    good = [l for l in listings if (l.rating or 0) >= 60]
    savings_vals = [l.savings for l in listings if l.savings]
    avg_savings = sum(savings_vals) / len(savings_vals) if savings_vals else 0
    by_category = {}
    for l in listings:
        by_category[l.category or "Прочее"] = by_category.get(l.category or "Прочее", 0) + 1
    by_risk = {"low": 0, "medium": 0, "high": 0}
    for l in listings:
        by_risk[l.risk_level or "low"] = by_risk.get(l.risk_level or "low", 0) + 1
    # история цен: средние цены по дням
    hist = (db.query(PriceHistory).join(Listing, Listing.id == PriceHistory.listing_id)
            .filter(Listing.is_demo == False).order_by(PriceHistory.created_at).all())
    by_day = {}
    for h in hist:
        day = h.created_at.strftime("%Y-%m-%d") if h.created_at else "?"
        by_day.setdefault(day, []).append(h.price)
    price_trend = [{"date": d, "avg_price": round(sum(v) / len(v))} for d, v in sorted(by_day.items())]
    # топ брендов по выгоде
    by_brand = {}
    for l in listings:
        if l.savings_pct:
            by_brand.setdefault(l.brand or "—", []).append(l.savings_pct)
    top_brands = sorted([{"brand": b, "avg_savings_pct": round(sum(v) / len(v), 1), "count": len(v)}
                         for b, v in by_brand.items()], key=lambda x: -x["avg_savings_pct"])[:8]
    return {
        "total_listings": total,
        "demo_listings": demo_count,
        "good_deals": len(good),
        "avg_savings": round(avg_savings),
        "by_category": by_category,
        "by_risk": by_risk,
        "price_trend": price_trend,
        "top_brands": top_brands,
        "favorites_count": db.query(Favorite).count(),
        "notifications_count": db.query(Notification).count(),
        "watchlists_count": db.query(Watchlist).count(),
    }

# ---------- settings ----------

ALLOWED_SETTINGS = {
    "notifications_enabled", "telegram_enabled", "telegram_chat_id", "telegram_bot_token",
    "ai_api_key", "ai_base_url", "ai_model", "vision_enabled", "monitor_interval_min", "my_region",
}

@app.get("/api/settings")
def get_settings(db: Session = Depends(get_db)):
    s = get_settings_dict(db)
    return {
        "notifications_enabled": s.get("notifications_enabled", "1"),
        "telegram_enabled": s.get("telegram_enabled", "0"),
        "telegram_chat_id": s.get("telegram_chat_id", ""),
        "telegram_bot_token_set": bool(s.get("telegram_bot_token")),
        "ai_api_key_set": bool(s.get("ai_api_key")),
        "vision_enabled": s.get("vision_enabled", "0"),
        "ai_base_url": s.get("ai_base_url", "https://api.openai.com/v1"),
        "ai_model": s.get("ai_model", "gpt-4o-mini"),
        "monitor_interval_min": s.get("monitor_interval_min", "15"),
        "my_region": s.get("my_region", ""),
    }

@app.post("/api/settings")
def update_settings(payload: SettingsUpdate, db: Session = Depends(get_db)):
    unknown = set(payload.values) - ALLOWED_SETTINGS
    if unknown:
        raise HTTPException(400, f"Неизвестные настройки: {', '.join(sorted(unknown))}")
    for k, v in payload.values.items():
        if k in ("telegram_bot_token", "ai_api_key") and v == "__CLEAR__":
            db.query(Setting).filter(Setting.key == k).delete(synchronize_session=False)
            continue
        if k in ("telegram_bot_token", "ai_api_key") and (v == "" or v is None):
            continue  # empty secret field means leave current key unchanged
        if k in ("notifications_enabled", "telegram_enabled", "vision_enabled"):
            normalized = str(v).strip().lower()
            if normalized in ("1", "true", "yes", "on"):
                v = "1"
            elif normalized in ("0", "false", "no", "off"):
                v = "0"
            else:
                raise HTTPException(400, f"Настройка {k} должна быть включена или выключена.")
        elif k == "monitor_interval_min":
            try:
                interval = int(v)
            except (TypeError, ValueError):
                raise HTTPException(400, "Интервал мониторинга должен быть числом минут.")
            if interval < 5 or interval > 1440:
                raise HTTPException(400, "Интервал мониторинга должен быть от 5 минут до 24 часов.")
            v = str(interval)
        elif k == "ai_base_url":
            base_url = str(v).strip().rstrip("/")
            parsed = urlparse(base_url)
            if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
                raise HTTPException(400, "AI Base URL должен быть HTTP(S) адресом без логина и пароля.")
            v = base_url
        elif k in ("telegram_bot_token", "ai_api_key"):
            v = str(v).strip()
            if len(v) > 4096:
                raise HTTPException(400, "Ключ API слишком длинный.")
        elif k in ("telegram_chat_id", "ai_model", "my_region"):
            v = str(v).strip()
            if len(v) > 300:
                raise HTTPException(400, f"Значение {k} слишком длинное.")
        set_setting(db, k, v)
    db.commit()
    return get_settings(db)

@app.post("/api/settings/test-telegram")
async def test_telegram(db: Session = Depends(get_db)):
    s = get_settings_dict(db)
    ok = await send_telegram(s.get("telegram_bot_token", ""), s.get("telegram_chat_id", ""),
                             "✅ AVITO AI DEAL FINDER: уведомления Telegram подключены.")
    return {"ok": ok}

# ---------- demo / data ----------

@app.post("/api/seed-demo")
async def seed_demo(db: Session = Depends(get_db)):
    existing = db.query(Listing).filter(Listing.is_demo == True).count()
    if existing:
        return {"seeded": 0, "existing": existing, "note": "Демо-данные уже загружены."}
    from .seed import seed_demo as _seed
    n = _seed(db)
    for l in db.query(Listing).filter(Listing.is_demo == True).all():
        # Demo data stays local; don't send its sample images/text to optional providers.
        await analyze_and_save(db, l, {})
    return {"seeded": n, "note": "Демо-данные помечены is_demo и удаляются кнопкой «Удалить демо-данные»."}

@app.delete("/api/demo")
async def delete_demo(db: Session = Depends(get_db)):
    n = db.query(Listing).filter(Listing.is_demo == True).count()
    db.query(Listing).filter(Listing.is_demo == True).delete(synchronize_session=False)
    db.commit()
    # Пересчитать рынок без демонстрационных аналогов.
    for listing in db.query(Listing).all():
        await analyze_and_save(db, listing, {})
    return {"deleted": n}

@app.delete("/api/data")
def wipe_data(db: Session = Depends(get_db)):
    for model in [Comparison, AIAnalysis, PriceHistory, Favorite, Notification, SearchHistory,
                  SavedFilter, PushSubscription, Listing, Watchlist, Setting, Category, Brand, User]:
        db.query(model).delete(synchronize_session=False)
    db.commit()
    return {"ok": True, "note": "Все локальные данные и настройки удалены."}

@app.post("/api/listings/reanalyze-all")
async def reanalyze_all(db: Session = Depends(get_db)):
    settings = get_settings_dict(db)
    listings = db.query(Listing).all()
    for l in listings:
        await analyze_and_save(db, l, settings)
    return {"reanalyzed": len(listings)}

# ---------- мониторинг-фон ----------

async def _monitor_loop():
    last_cleanup = datetime.utcnow() - timedelta(days=1)
    while True:
        try:
            db = SessionLocal()
            try:
                s = get_settings_dict(db)
                interval = max(5, int(s.get("monitor_interval_min", "15") or 15))
                await run_monitoring(db)
                now = datetime.utcnow()
                if now - last_cleanup >= timedelta(days=1):
                    log.info("stale local history cleanup: %s", cleanup_stale_data(db, now))
                    last_cleanup = now
            finally:
                db.close()
        except Exception as e:
            log.warning("monitor error: %s", e)
            interval = 15
        await asyncio.sleep(interval * 60)

@app.on_event("startup")
async def startup():
    if not os.environ.get("AVITO_API_TOKEN", "").strip():
        log.warning("AVITO_API_TOKEN is empty; API authentication is disabled — keep this backend local/private")
    push_config = ensure_vapid_keys(DATA_DIR)
    if push_config.get("enabled"):
        log.info("Web Push VAPID key is ready")
    else:
        log.info("Web Push disabled: pywebpush/VAPID key unavailable")
    db = SessionLocal()
    try:
        load_catalog(db)
    finally:
        db.close()
    asyncio.create_task(_monitor_loop())

# ---------- статика фронтенда ----------

FRONTEND_DIST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "frontend", "dist")
FRONTEND_DIST = os.path.normpath(FRONTEND_DIST)
if os.path.isdir(FRONTEND_DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIST, "assets")), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        candidate = os.path.join(FRONTEND_DIST, full_path)
        if os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(FRONTEND_DIST, "index.html"))
