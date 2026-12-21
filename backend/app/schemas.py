from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator
from urllib.parse import urlparse
import ipaddress
import re

def _validate_external_url(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return ""
    if len(value) > 2000:
        raise ValueError("Ссылка слишком длинная.")
    if any(ord(char) <= 0x20 for char in value):
        raise ValueError("Ссылка не должна содержать пробелы или управляющие символы.")
    try:
        parsed = urlparse(value)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Некорректный HTTP(S) URL.") from exc
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Ссылка должна быть публичным HTTP(S) URL без логина/пароля.")
    if port is not None and port != (443 if parsed.scheme == "https" else 80):
        raise ValueError("Разрешены только стандартные HTTP(S) порты.")

    host = parsed.hostname.rstrip(".").lower()
    private_suffixes = (".localhost", ".local", ".internal", ".lan", ".home", ".test", ".invalid", ".example")
    if host == "localhost" or host.endswith(private_suffixes):
        raise ValueError("Локальные и тестовые адреса не поддерживаются.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        try:
            ascii_host = host.encode("idna").decode("ascii")
        except UnicodeError as exc:
            raise ValueError("Некорректное имя хоста.") from exc
        labels = ascii_host.split(".")
        valid_label = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
        if len(ascii_host) > 253 or len(labels) < 2 or any(not valid_label.fullmatch(label) for label in labels):
            raise ValueError("Ссылка должна указывать на публичное имя хоста.")
        # Browsers accept several non-standard numeric IPv4 forms (for example 127.1).
        numeric_address = re.fullmatch(r"(?:0x[0-9a-f]+|[0-9]+)(?:\.(?:0x[0-9a-f]+|[0-9]+))*", ascii_host)
        if numeric_address:
            raise ValueError("Нестандартные числовые адреса не поддерживаются.")
    else:
        if not address.is_global:
            raise ValueError("Локальные и private IP-адреса не поддерживаются.")
    return value


def _validate_photos(value: List[str]) -> List[str]:
    if value is None:
        return []
    if len(value) > 30:
        raise ValueError("Можно добавить не более 30 URL фотографий.")
    return [_validate_external_url(str(url)) for url in value]


class ListingCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    description: str = Field(default="", max_length=20000)
    price: float = Field(..., gt=0)
    url: str = ""
    region: str = Field(default="", max_length=200)
    seller_name: str = Field(default="", max_length=200)
    photos: List[str] = Field(default_factory=list)
    published_at: str = ""
    source: str = "manual"

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value):
        if not value.strip():
            raise ValueError("Название объявления не должно быть пустым.")
        return value.strip()

    @field_validator("url")
    @classmethod
    def valid_url(cls, value):
        return _validate_external_url(value)

    @field_validator("photos")
    @classmethod
    def valid_photos(cls, value):
        return _validate_photos(value)


class ListingUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    description: Optional[str] = Field(default=None, max_length=20000)
    price: Optional[float] = Field(default=None, gt=0)
    url: Optional[str] = None
    region: Optional[str] = Field(default=None, max_length=200)
    photos: Optional[List[str]] = None
    is_active: Optional[bool] = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value):
        if value is not None and not value.strip():
            raise ValueError("Название объявления не должно быть пустым.")
        return value.strip() if value else value

    @field_validator("url")
    @classmethod
    def valid_url(cls, value):
        return _validate_external_url(value) if value is not None else value

    @field_validator("photos")
    @classmethod
    def valid_photos(cls, value):
        return _validate_photos(value) if value is not None else value

class ImportURLRequest(BaseModel):
    url: str

class WatchlistCreate(BaseModel):
    name: str
    query: str = ""
    category: str = ""
    brand: str = ""
    model: str = ""
    storage: str = ""
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    min_savings_pct: float = 0
    min_battery_pct: Optional[int] = None
    no_repair: bool = False
    condition: str = ""
    region: str = ""
    min_rating: int = 0

class WatchlistUpdate(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None
    storage: Optional[str] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    min_savings_pct: Optional[float] = None
    min_battery_pct: Optional[int] = None
    no_repair: Optional[bool] = None

class CategoryCreate(BaseModel):
    name: str
    group: str = "other"
    keywords: str = ""

class BrandCreate(BaseModel):
    name: str
    aliases: str = ""

class SettingsUpdate(BaseModel):
    values: Dict[str, Any]

class NaturalSearchRequest(BaseModel):
    query: str

class PriceUpdateRequest(BaseModel):
    price: float = Field(..., gt=0)
    note: str = ""
