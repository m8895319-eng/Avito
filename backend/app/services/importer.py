# -*- coding: utf-8 -*-
"""
Импорт объявлений законными способами:
- вручную (форма)
- по ссылке: читаются только публичные Open Graph / meta-теги страницы
  (без обхода CAPTCHA/антибота; если площадка блокирует — возвращаем ошибку
  с подсказкой ввести данные вручную)
- из файла CSV/JSON (экспорт пользователя)
"""
import csv
import io
import json
import re
import math
import ipaddress
import socket
import os
from urllib.parse import urlparse, urljoin
from typing import List, Dict

import httpx

OG_PATTERNS = {
    "title": [r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']',
              r'<title>([^<]+)</title>'],
    "description": [r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
                    r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']'],
    "image": [r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']'],
}

def _extract(html: str, key: str) -> str:
    for p in OG_PATTERNS[key]:
        m = re.search(p, html, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return ""

def _parse_price(value):
    if value is None or value == "" or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        price = float(value)
        return price if math.isfinite(price) and price > 0 else None
    text = str(value).strip().replace("\u00a0", " ").replace("\u202f", " ")
    if not text or any(mark in text for mark in ("-", "−", "(")):
        return None
    token = re.sub(r"[^\d,.]", "", text)
    if not token or not re.search(r"\d", token):
        return None

    separators = {separator for separator in token if separator in ".,"}
    normalized = token
    if len(separators) == 2:
        # The final punctuation mark is treated as a decimal separator when it
        # has one or two digits after it; preceding marks group thousands.
        last_separator = max(token.rfind("."), token.rfind(","))
        fraction = token[last_separator + 1:]
        if len(fraction) in (1, 2):
            whole = re.sub(r"[.,]", "", token[:last_separator])
            normalized = f"{whole}.{fraction}"
        else:
            normalized = re.sub(r"[.,]", "", token)
    elif separators:
        separator = next(iter(separators))
        if token.count(separator) > 1:
            normalized = token.replace(separator, "")
        else:
            whole, fraction = token.split(separator, 1)
            if len(fraction) in (1, 2):
                normalized = f"{whole}.{fraction}"
            else:
                # A three-digit suffix is the conventional thousands grouping
                # used in many exported listing prices (12.500 -> 12,500 ₽).
                normalized = token.replace(separator, "")
    try:
        price = float(normalized)
        return price if math.isfinite(price) and price > 0 else None
    except ValueError:
        return None

def _extract_price(html: str):
    patterns = [
        r'<meta[^>]+(?:property|itemprop)=["\'](?:product:price:amount|price)["\'][^>]+content=["\']([\d., ]+)["\']',
        r'<meta[^>]+content=["\']([\d., ]+)["\'][^>]+(?:property|itemprop)=["\'](?:product:price:amount|price)["\']',
        r'["\']price["\']\s*:\s*["\']?([\d.]+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, re.IGNORECASE)
        if match:
            return _parse_price(match.group(1))
    return None

def _validate_public_url(url: str):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Некорректная ссылка: укажите полный публичный HTTP(S) URL.")
    if parsed.username or parsed.password:
        raise ValueError("Ссылки с логином и паролем не поддерживаются.")
    expected_port = 443 if parsed.scheme == "https" else 80
    if parsed.port is not None and parsed.port != expected_port:
        raise ValueError("Для импорта разрешены только стандартные публичные HTTP(S) порты.")
    host = parsed.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Разрешены только публичные ссылки. Локальные адреса не запрашиваются.")
    allowed_domains = {"avito.ru", "avito.st"}
    allowed_domains.update(domain.strip().lower().lstrip(".") for domain in os.environ.get("AVITO_ALLOWED_IMPORT_HOSTS", "").split(",") if domain.strip())
    if not any(host == domain or host.endswith("." + domain) for domain in allowed_domains):
        raise ValueError("Импорт по ссылке разрешён только с avito.ru / avito.st. Для других источников используйте CSV/JSON или настройте AVITO_ALLOWED_IMPORT_HOSTS.")
    try:
        addresses = {ipaddress.ip_address(host)}
    except ValueError:
        try:
            addresses = {ipaddress.ip_address(info[4][0]) for info in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))}
        except (OSError, ValueError):
            raise ValueError("Не удалось проверить публичность домена. Проверьте ссылку и попробуйте позже.")
    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("Разрешены только публичные адреса; локальные/private IP заблокированы.")

async def fetch_url_metadata(url: str) -> Dict:
    """Пытается получить публичные meta-теги. Не обходит защиту площадок."""
    headers = {"User-Agent": "Mozilla/5.0 (compatible; AVITO-AI-Deal-Finder/1.0; personal use)"}
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False, headers=headers, trust_env=False) as client:
            current_url = url
            html = ""
            completed = False
            for _ in range(4):
                _validate_public_url(current_url)
                async with client.stream("GET", current_url) as resp:
                    if resp.status_code in (301, 302, 303, 307, 308):
                        location = resp.headers.get("location")
                        if not location:
                            raise RuntimeError("Источник вернул перенаправление без адреса.")
                        # Проверяется каждый redirect target; private/localhost destinations are rejected.
                        current_url = urljoin(current_url, location)
                        continue
                    if resp.status_code in (401, 403, 429):
                        raise RuntimeError(
                            "Площадка ограничила автоматический доступ (код %s). "
                            "Введите название, цену и описание вручную — это законный способ импорта." % resp.status_code)
                    if resp.status_code >= 400:
                        raise RuntimeError(f"Страница недоступна (код {resp.status_code}). Введите данные вручную.")
                    content_type = (resp.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
                    if content_type and content_type not in ("text/html", "application/xhtml+xml"):
                        raise RuntimeError("По ссылке открыта не HTML-страница. Введите данные вручную.")
                    body = bytearray()
                    async for chunk in resp.aiter_bytes():
                        remaining = 200_000 - len(body)
                        if remaining <= 0:
                            break
                        body.extend(chunk[:remaining])
                        if len(chunk) > remaining:
                            break
                    encoding = resp.encoding or "utf-8"
                    html = body.decode(encoding, errors="replace")
                    completed = True
                    break
            if not completed:
                raise RuntimeError("Слишком много перенаправлений. Введите данные вручную.")
    except httpx.TimeoutException:
        raise RuntimeError("Превышено время ожидания ответа площадки. Попробуйте позже или введите данные вручную.")
    except httpx.HTTPError as e:
        raise RuntimeError(f"Не удалось получить страницу: {e}. Введите данные вручную.")
    title = _extract(html, "title")
    desc = _extract(html, "description")
    image = _extract(html, "image")
    price = _extract_price(html)  # цена берётся только из явных product:price / JSON-LD полей
    return {
        "title": title or "Объявление по ссылке",
        "description": desc,
        "photos": [image] if image else [],
        "price": price,
        "url": url,
        "note": "Метаданные получены из публичных meta-тегов страницы. Проверьте и при необходимости исправьте цену/описание.",
    }

def parse_csv_file(content: bytes) -> List[Dict]:
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    for row in reader:
        rows.append({
            "title": (row.get("title") or row.get("название") or row.get("Название") or "").strip(),
            "description": (row.get("description") or row.get("описание") or row.get("Описание") or "").strip(),
            "price": _parse_price(row.get("price") or row.get("цена") or row.get("Цена") or ""),
            "url": (row.get("url") or row.get("ссылка") or row.get("Ссылка") or "").strip(),
            "region": (row.get("region") or row.get("регион") or row.get("Регион") or "").strip(),
            "photos": [p.strip() for p in (row.get("photos") or row.get("фото") or "").split(";") if p.strip()],
        })
    return [r for r in rows if r["title"]]

def parse_json_file(content: bytes) -> List[Dict]:
    data = json.loads(content.decode("utf-8-sig", errors="replace"))
    if isinstance(data, dict):
        data = data.get("listings") or data.get("items") or [data]
    rows = []
    for item in data:
        if not isinstance(item, dict):
            continue
        photos = item.get("photos") or []
        if isinstance(photos, str):
            photos = [photos]
        if not isinstance(photos, list):
            photos = []
        photos = [photo.strip() for photo in photos if isinstance(photo, str) and photo.strip()]
        rows.append({
            "title": str(item.get("title") or "").strip(),
            "description": str(item.get("description") or ""),
            "price": _parse_price(str(item.get("price", ""))),
            "url": str(item.get("url") or ""),
            "region": str(item.get("region") or ""),
            "photos": photos,
        })
    return [r for r in rows if r["title"]]
