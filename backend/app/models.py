from sqlalchemy import Column, Integer, String, Float, Text, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .database import Base

class TimestampMixin:
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class User(Base, TimestampMixin):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), default="Личный профиль")
    region = Column(String(100), default="")

class Category(Base, TimestampMixin):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    group = Column(String(50), default="other")  # tech / clothing / other
    keywords = Column(Text, default="")

class Brand(Base, TimestampMixin):
    __tablename__ = "brands"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    aliases = Column(Text, default="")

class Listing(Base, TimestampMixin):
    __tablename__ = "listings"
    id = Column(Integer, primary_key=True)
    external_id = Column(String(200), default="")
    source = Column(String(50), default="manual")  # manual, url, file, demo, api
    url = Column(String(1000), default="")
    title = Column(String(500), nullable=False)
    description = Column(Text, default="")
    price = Column(Float, nullable=False, default=0)
    region = Column(String(200), default="")
    seller_name = Column(String(200), default="")
    photos = Column(JSON, default=list)
    published_at = Column(String(100), default="")
    is_active = Column(Boolean, default=True)
    is_demo = Column(Boolean, default=False)
    # normalized product
    category = Column(String(100), default="")
    brand = Column(String(100), default="")
    model = Column(String(200), default="")
    storage = Column(String(50), default="")
    condition = Column(String(50), default="")
    specs = Column(JSON, default=dict)
    # analysis snapshot
    market_price = Column(Float, nullable=True)
    market_min = Column(Float, nullable=True)
    market_max = Column(Float, nullable=True)
    market_median = Column(Float, nullable=True)
    comparables_count = Column(Integer, default=0)
    savings = Column(Float, nullable=True)
    savings_pct = Column(Float, nullable=True)
    confidence = Column(String(20), default="low")  # low/medium/high
    rating = Column(Integer, default=0)
    risk_level = Column(String(20), default="low")  # low/medium/high
    risk_reasons = Column(JSON, default=list)
    ai_comment = Column(Text, default="")
    ai_opinion = Column(JSON, default=dict)
    photo_analysis = Column(JSON, default=dict)
    text_analysis = Column(JSON, default=dict)
    last_checked_at = Column(DateTime, nullable=True)

    price_history = relationship("PriceHistory", back_populates="listing", cascade="all, delete-orphan")
    comparisons = relationship("Comparison", back_populates="listing", cascade="all, delete-orphan")
    analysis = relationship("AIAnalysis", back_populates="listing", cascade="all, delete-orphan")

class PriceHistory(Base, TimestampMixin):
    __tablename__ = "price_history"
    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id", ondelete="CASCADE"), nullable=False)
    price = Column(Float, nullable=False)
    market_price = Column(Float, nullable=True)
    note = Column(String(200), default="")
    listing = relationship("Listing", back_populates="price_history")

class Comparison(Base, TimestampMixin):
    __tablename__ = "comparisons"
    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id", ondelete="CASCADE"), nullable=False)
    comparable_id = Column(Integer, nullable=True)
    title = Column(String(500), default="")
    price = Column(Float, default=0)
    similarity = Column(Float, default=0)
    listing = relationship("Listing", back_populates="comparisons")

class AIAnalysis(Base, TimestampMixin):
    __tablename__ = "ai_analysis"
    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id", ondelete="CASCADE"), nullable=False)
    rating = Column(Integer, default=0)
    risk_level = Column(String(20), default="low")
    summary = Column(Text, default="")
    details = Column(JSON, default=dict)
    listing = relationship("Listing", back_populates="analysis")

class Watchlist(Base, TimestampMixin):
    __tablename__ = "watchlists"
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    query = Column(String(500), default="")
    category = Column(String(100), default="")
    brand = Column(String(100), default="")
    model = Column(String(200), default="")
    storage = Column(String(50), default="")
    min_price = Column(Float, nullable=True)
    max_price = Column(Float, nullable=True)
    min_savings_pct = Column(Float, default=0)
    min_battery_pct = Column(Integer, nullable=True)
    no_repair = Column(Boolean, default=False)
    condition = Column(String(100), default="")
    region = Column(String(200), default="")
    min_rating = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    last_check_at = Column(DateTime, nullable=True)
    last_matches = Column(Integer, default=0)

class Favorite(Base, TimestampMixin):
    __tablename__ = "favorites"
    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id", ondelete="CASCADE"), nullable=False, unique=True)

class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    type = Column(String(50), default="info")
    title = Column(String(500), nullable=False)
    body = Column(Text, default="")
    listing_id = Column(Integer, nullable=True)
    is_read = Column(Boolean, default=False)

class SearchHistory(Base, TimestampMixin):
    __tablename__ = "search_history"
    id = Column(Integer, primary_key=True)
    query = Column(String(1000), default="")
    filters = Column(JSON, default=dict)
    results_count = Column(Integer, default=0)

class SavedFilter(Base, TimestampMixin):
    __tablename__ = "saved_filters"
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    filters = Column(JSON, default=dict)

class Setting(Base, TimestampMixin):
    __tablename__ = "settings"
    id = Column(Integer, primary_key=True)
    key = Column(String(100), unique=True, nullable=False)
    value = Column(Text, default="")

class PushSubscription(Base, TimestampMixin):
    __tablename__ = "push_subscriptions"
    id = Column(Integer, primary_key=True)
    endpoint = Column(String(2000), unique=True, nullable=False)
    subscription = Column(JSON, nullable=False)
