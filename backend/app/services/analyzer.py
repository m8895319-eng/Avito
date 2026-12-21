# -*- coding: utf-8 -*-
"""
AI-движок AVITO AI DEAL FINDER.

Локальный детерминированный анализ (без внешнего API):
- нормализация: бренд, модель, память, состояние, категория, характеристики
- рыночная оценка: медиана сопоставимых объявлений (модель+память > бренд+категория > категория)
- экономия, уверенность, рейтинг 0..100, риск, анализ текста и фото, мнение ИИ
Если подключён внешний LLM (OpenAI-совместимый API) — он используется для
переформулировки мнения ИИ; вся числовая логика остаётся локальной и проверяемой.
"""
import re
import statistics
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from .catalog import DEFAULT_BRANDS, DEFAULT_CATEGORIES

# ---------- нормализация ----------

def _norm(s: str) -> str:
    return (s or "").lower().strip()

def detect_brand(title: str, description: str, brands=None) -> str:
    text = _norm(title + " " + description)
    brand_list = brands or DEFAULT_BRANDS
    # сначала длинные алиасы (чтобы "new balance" не терялся)
    candidates = []
    for name, aliases in brand_list:
        for a in aliases.split(","):
            a = a.strip()
            if a and a in text:
                candidates.append((len(a), name))
    if candidates:
        candidates.sort(reverse=True)
        return candidates[0][1]
    # iPhone -> Apple
    if "iphone" in text or "айфон" in text:
        return "Apple"
    return ""

def detect_category(title: str, description: str, categories=None) -> Tuple[str, str]:
    text = _norm(title + " " + description)
    cat_list = categories or DEFAULT_CATEGORIES
    best, best_len, best_group = "Прочее", 0, "other"
    for group, name, keywords in cat_list:
        if not keywords:
            continue
        for kw in keywords.split(","):
            kw = kw.strip()
            if kw and kw in text and len(kw) > best_len:
                best, best_len, best_group = name, len(kw), group
    return best, best_group

def extract_model(title: str, brand: str) -> str:
    t = title
    patterns = [
        r"(iPhone\s*\d+\s*(?:Pro\s*Max|Pro|Plus|Mini)?)",
        r"(Galaxy\s*[A-Z]?\d+\s*(?:Ultra|Plus|FE)?)",
        r"(Pixel\s*\d+\s*(?:Pro|XL|a)?)",
        r"(RTX\s*\d+\s*(?:Ti|SUPER)?)",
        r"(GTX\s*\d+\s*(?:Ti|SUPER)?)",
        r"(RX\s*\d+\s*(?:XT|XTX)?)",
        r"(Ryzen\s*[3579]\s*\d{4}[A-Z0-9]*)",
        r"(Core\s*Ultra\s*[3579]\s*\d{3}[A-Z]*)",
        r"(Core\s*i[3579]\s*-?\s*\d{4,5}[A-Z]*)",
        r"(MacBook\s*(?:Air|Pro)?\s*M?\d*)",
        r"(iPad\s*(?:Air|Pro|mini)?\s*\d*)",
        r"(Air\s*Max\s*\d+)",
        r"(Air\s*Jordan\s*\d+(?:\s*(?:Low|High|Mid))?)",
        r"(Dunk\s*(?:Low|High|Mid)?)",
        r"(Nuptse\s*(?:1996|700)?)",
        r"(PS\s*5\s*(?:Slim|Pro|Digital)?|PlayStation\s*5\s*(?:Slim|Pro|Digital)?|PS\s*4\s*(?:Pro|Slim)?|PlayStation\s*4\s*(?:Pro|Slim)?)",
        r"(Nintendo\s*Switch\s*(?:OLED|Lite)?)",
        r"(Xbox\s*(?:Series\s*[SX]|One\s*[SX])?)",
        r"(Redmi\s*(?:Note\s*)?\d+[A-Z]*(?:\s*(?:Pro\s*Plus|Pro\+|Pro|Ultra|S))?)",
        r"(Poco\s*[A-Z]?\d+[A-Z]*)",
        r"(Xiaomi\s*\d+\s*(?:Ultra|Pro|T)?)",
        r"(Mi\s*\d+)",
        r"(OnePlus\s*\d+\s*(?:Pro|R|T)?)",
        r"(DDR[45]\s*\d{3,5})",
        r"(B(?:450|550|650|660|760|850)(?:M|I)?)",
        r"(Z(?:590|690|790|890)(?:M|I)?)",
        r"(X(?:570|670|870)(?:M|I)?)",
        r"(990\s*PRO|980\s*PRO|970\s*EVO(?:\s*PLUS)?|SN850X?|SN770|P3\s*PLUS)",
        r"(\d+\s*GB\s*(?:DDR[45]|RAM))",
    ]
    for p in patterns:
        m = re.search(p, t, re.IGNORECASE)
        if m:
            return re.sub(r"\s+", " ", m.group(1)).strip()
    # Если узнаваемой модели нет, оставляем поле пустым, чтобы не сравнивать
    # разные товары только по первым словам объявления.
    return ""

def extract_storage(title: str, description: str) -> str:
    text = title + " " + description
    m = re.search(r"(\d+)\s*(ГБ|GB|ТБ|TB|TB)", text, re.IGNORECASE)
    if m:
        unit = "GB" if m.group(2).lower() in ("gb", "гб") else "TB"
        return f"{m.group(1)} {unit}"
    m = re.search(r"(\d+)\s*(GB|TB)", text, re.IGNORECASE)
    if m:
        return f"{m.group(1)} {m.group(2).upper()}"
    return ""

def extract_condition(title: str, description: str) -> str:
    text = _norm(title + " " + description)
    if any(w in text for w in ["нерабоч", "сломан", "на запчасти", "битый", "треснул", "не включается"]):
        return "На запчасти / неисправное"
    used = any(w in text for w in ["б/у", "б\\у", "бушн", "пользован", "бывш"])
    if "как новый" in text or "как новое" in text:
        return "Отличное"
    excellent_state = re.search(r"(?:идеальн\w*|отличн\w*)\s+состояни\w*|состояни\w*\s+(?:идеальн\w*|отличн\w*)|в отличном состоянии", text)
    if excellent_state:
        return "Отличное"
    explicit_new = any(w in text for w in ["новый", "новое", "новая", "запечатан", "не вскрывался"])
    negated_new = any(w in text for w in ["не новый", "не новое", "не новая"])
    if explicit_new and not negated_new and used:
        return "Противоречие: новый / б/у"
    if explicit_new and not negated_new:
        return "Новое"
    good_state = re.search(r"(?:хорош\w*|нормальн\w*)\s+состояни\w*|состояни\w*\s+(?:хорош\w*|нормальн\w*)", text)
    if good_state:
        return "Хорошее"
    if used or negated_new:
        return "Б/у"
    return "Не указано"

def extract_specs(title: str, description: str) -> Dict:
    text = title + " " + description
    specs = {}
    low = _norm(text)
    # аккумулятор / батарея
    m = re.search(r"(?:аккумулятор\w*|батаре\w*|battery)[^\d]*(\d{2,3})\s*%", low)
    if m:
        specs["battery_pct"] = int(m.group(1))
    if "face id" in low:
        specs["face_id"] = True
    if "отпечат" in low:
        specs["fingerprint"] = True
    no_repair = any(w in low for w in ["без ремонта", "без ремонтов", "не ремонтировался", "не ремонтировалась", "не вскрывался"])
    if no_repair:
        specs["no_repair"] = True
    # Не считать отрицания ремонтом: «без ремонта» и «не ремонтировался».
    repair_claims = ["был ремонт", "были ремонты", "после ремонта", "ремонт был",
                     "заменён экран", "заменен экран", "заменена батарея", "заменена аккумулятор",
                     "менялся экран", "менялась батарея"]
    repair_mentioned = (
        any(w in low for w in repair_claims)
        or bool(re.search(r"(?<!не )ремонтиров\w*", low))
        or bool(re.search(r"(?<!не )вскрывал\w*", low))
    )
    if no_repair and repair_mentioned:
        # Keep both flags only when affirmative repair evidence is explicit.
        specs["repair_mentioned"] = True
    elif repair_mentioned:
        specs["repair_mentioned"] = True
    if "в комплекте" in low or "комплект" in low:
        specs["kit"] = True
    if "коробк" in low:
        specs["box"] = True
    if "гаранти" in low:
        specs["warranty"] = True
    # размер одежды
    m = re.search(r"\b(XXS|XS|S|M|L|XL|XXL|XXXL|42|44|46|48|50|52)\b", text)
    if m and any(w in low for w in ["размер", "size", "одежд", "куртк", "худи", "футболк", "джинс", "кроссовк"]):
        specs["size"] = m.group(1)
    # год
    m = re.search(r"\b(20\d{2})\b", text)
    if m:
        specs["year"] = int(m.group(1))
    # доставка
    if "доставк" in low or "авито доставк" in low:
        specs["delivery"] = True
    return specs

def normalize(title: str, description: str, brands=None, categories=None) -> Dict:
    brand = detect_brand(title, description, brands)
    category, group = detect_category(title, description, categories)
    model = extract_model(title + " " + (description or ""), brand)
    storage = extract_storage(title, description)
    condition = extract_condition(title, description)
    specs = extract_specs(title, description)
    return {
        "brand": brand, "model": model, "storage": storage,
        "condition": condition, "category": category, "group": group,
        "specs": specs,
    }

# ---------- рыночная оценка ----------

def _median(vals: List[float]) -> Optional[float]:
    vals = [v for v in vals if v and v > 0]
    if not vals:
        return None
    return float(statistics.median(vals))

def market_estimate(listing: Dict, all_listings: List[Dict]) -> Dict:
    """Оценивает только сопоставимые модели.

    Память/накопитель для техники и размер для одежды — строгие ключи:
    iPhone 14 Pro 128 GB не используется как аналог 256 GB. Неизвестные модели
    не сравниваются со всей категорией — в таком случае оценка остаётся пустой.
    """
    target_is_demo = bool(listing.get("is_demo"))
    others = [x for x in all_listings
              if x.get("id") != listing.get("id")
              and x.get("is_active", True) is not False
              and bool(x.get("is_demo")) == target_is_demo
              and (x.get("price") or 0) > 0]
    target_brand = _norm(listing.get("brand", ""))
    target_model = _norm(listing.get("model", ""))
    target_category = _norm(listing.get("category", ""))
    target_group = listing.get("group", "")
    target_storage = _norm(listing.get("storage", ""))
    target_specs = listing.get("specs") or {}
    target_size = _norm(str(target_specs.get("size", "")))
    target_condition = _norm(listing.get("condition", ""))
    target_region = _norm(listing.get("region", ""))

    def core_match(item):
        if target_category and _norm(item.get("category", "")) != target_category:
            return False
        if target_brand and _norm(item.get("brand", "")) != target_brand:
            return False
        item_model = _norm(item.get("model", ""))
        if not target_model or item_model != target_model:
            # Без модели мы не подменяем оценку средней ценой бренда/категории.
            return False

        item_specs = item.get("specs") or {}
        if target_group == "clothing":
            item_size = _norm(str(item_specs.get("size", "")))
            if target_size and item_size != target_size:
                return False
            # Для одежды без размера нельзя надёжно оценить соответствие.
            if not target_size and item_size:
                return False
        elif target_storage:
            if _norm(item.get("storage", "")) != target_storage:
                return False
        elif _norm(item.get("storage", "")):
            # Не смешиваем варианты с памятью и без указанной памяти.
            return False
        return True

    pool = [x for x in others if core_match(x)]
    if not pool:
        return {
            "market_price": None, "market_median": None,
            "market_min": None, "market_max": None,
            "comparables": [], "comparables_count": 0,
            "level": "insufficient", "confidence": "low",
            "note": "Нет сопоставимых объявлений с той же моделью и ключевыми характеристиками.",
        }

    # При наличии достаточных аналогов предпочитаем совпадения по комплекту,
    # истории ремонта и близкому состоянию батареи. Иначе не выдумываем поправку,
    # а понижаем уверенность.
    attribute_uncertain = False
    matched_attributes = []
    for key in ("no_repair", "box", "kit", "repair_mentioned"):
        if target_specs.get(key) is True:
            matches = [x for x in pool if (x.get("specs") or {}).get(key) is True]
            if len(matches) >= 2:
                pool = matches
                matched_attributes.append(key)
            else:
                attribute_uncertain = True
    battery = target_specs.get("battery_pct")
    if battery is not None:
        battery_matches = [x for x in pool
                           if (x.get("specs") or {}).get("battery_pct") is not None
                           and abs((x.get("specs") or {}).get("battery_pct") - battery) <= 5]
        if len(battery_matches) >= 2:
            pool = battery_matches
            matched_attributes.append("battery_pct±5")
        else:
            attribute_uncertain = True

    # Состояние и регион учитываются как приоритеты, но при малом объёме данных
    # не подменяют аналог другой модели/памяти/размера.
    same_condition = [x for x in pool if target_condition and _norm(x.get("condition", "")) == target_condition]
    condition_matched = len(same_condition) >= 2
    if condition_matched:
        pool = same_condition
        level = "exact_model_specs_condition"
    else:
        level = "exact_model_specs"

    same_region = [x for x in pool if target_region and _norm(x.get("region", "")) == target_region]
    region_matched = len(same_region) >= 2
    if region_matched:
        pool = same_region
        level += "_region"

    prices = [float(x["price"]) for x in pool if x.get("price") and x["price"] > 0]
    med = _median(prices)
    n = len(prices)
    confidence = "high" if n >= 5 else ("medium" if n >= 3 else "low")
    if attribute_uncertain or (target_condition and not condition_matched):
        confidence = "low"
    if target_region and not region_matched and confidence == "high":
        confidence = "medium"
    return {
        "market_price": med,
        "market_median": med,
        "market_min": float(min(prices)) if prices else None,
        "market_max": float(max(prices)) if prices else None,
        "comparables": pool,
        "comparables_count": n,
        "level": level,
        "confidence": confidence,
        "note": "Сравнение по точной модели, памяти/размеру; регион и состояние учтены при наличии данных.",
    }

# ---------- риск ----------

SUSPICIOUS_PHRASES = [
    ("предоплата", "Просьба о предоплате"),
    ("сначала оплати", "Требование предоплаты"),
    ("переведи деньги", "Требование перевода денег"),
    ("только whatsapp", "Контакт только вне площадки"),
    ("только телеграм", "Контакт только вне площадки"),
    ("только telegram", "Контакт только вне площадки"),
    ("срочная продажа", "Искусственная срочность"),
    ("только сегодня", "Искусственная срочность"),
    ("скидка 90", "Неправдоподобная скидка"),
    ("оригинал 100%", "Заявление об оригинальности без доказательств"),
    ("копия", "Упоминание копии/реплики"),
    ("реплика", "Упоминание реплики"),
    ("аналог", "Возможный аналог/реплика"),
]

def assess_risk(listing: Dict, market: Dict, all_listings: List[Dict]) -> Tuple[str, List[str]]:
    reasons: List[str] = []
    score = 0
    price = listing.get("price") or 0
    mp = market.get("market_price")
    desc = (listing.get("description") or "").strip()
    title = listing.get("title") or ""
    photos = listing.get("photos") or []
    text = _norm(title + " " + desc)

    if mp and price > 0:
        discount = (mp - price) / mp
        if discount > 0.5:
            score += 3
            reasons.append(f"Цена на {discount*100:.0f}% ниже рыночной — проверьте, не скрыт ли дефект или подделка")
        elif discount > 0.35:
            score += 2
            reasons.append(f"Цена заметно ниже рыночной ({discount*100:.0f}%) — уточните причину")
        elif discount > 0.25:
            score += 1
            reasons.append("Цена существенно ниже рынка — возможны скрытые дефекты")
    if len(desc) < 30:
        score += 1
        reasons.append("Очень короткое описание — мало информации о товаре")
    if len(desc) < 10:
        score += 1
        reasons.append("Описание практически отсутствует")
    if len(photos) == 0:
        score += 2
        reasons.append("Нет фотографий — невозможно оценить состояние")
    elif len(photos) == 1:
        score += 1
        reasons.append("Только одна фотографительные фото")
    for phrase, label in SUSPICIOUS_PHRASES:
        if phrase in text:
            score += 2 if phrase in ("предоплата", "сначала оплати", "переведи деньги", "копия", "реплика") else 1
            reasons.append(label)
    cond = listing.get("condition") or ""
    if "Противоречие" in cond:
        score += 1
        reasons.append("Противоречие в состоянии (новый / б/у)")
    # дубли
    dup = [x for x in all_listings if x.get("id") != listing.get("id")
           and _norm(x.get("title", "")) == _norm(title) and x.get("price") == price and title]
    if dup:
        score += 1
        reasons.append("Найдено дублирующееся объявление с тем же названием и ценой")
    # противоречие характеристик
    specs = listing.get("specs") or {}
    if specs.get("no_repair") and specs.get("repair_mentioned"):
        score += 1
        reasons.append("Противоречие: заявлено «без ремонта», но упоминается ремонт/замена")

    if score >= 5:
        return "high", reasons or ["Обнаружены существенные подозрительные признаки"]
    if score >= 2:
        return "medium", reasons or ["Есть признаки, требующие дополнительной проверки"]
    return "low", reasons or ["Явных подозрительных признаков не обнаружено"]

# ---------- рейтинг ----------

def compute_rating(listing: Dict, market: Dict, risk_level: str) -> Tuple[int, Dict]:
    price = listing.get("price") or 0
    mp = market.get("market_price")
    parts = {}
    # 1. Скидка к рынку (28)
    if mp and price > 0:
        discount = (mp - price) / mp
        parts["discount"] = 0 if discount <= 0 else (28 if discount >= 0.4 else round(28 * discount / 0.4))
    else:
        parts["discount"] = 0
    # 2. Надёжность рыночной оценки (12)
    parts["confidence"] = {"high": 12, "medium": 8, "low": 3}.get(market.get("confidence", "low"), 3)
    # 3. Состояние (8)
    condition = listing.get("condition") or ""
    parts["condition"] = {"Новое": 8, "Отличное": 8, "Хорошее": 6, "Б/у": 4}.get(condition, 2)
    # 4. Полнота описания (8)
    description_len = len((listing.get("description") or "").strip())
    parts["description"] = 8 if description_len >= 200 else (6 if description_len >= 100 else (3 if description_len >= 40 else 1))
    # 5. Количество фотографий (8); качество изображения в локальном режиме не распознаётся.
    photo_count = len(listing.get("photos") or [])
    parts["photos"] = 8 if photo_count >= 4 else (6 if photo_count >= 2 else (3 if photo_count == 1 else 0))
    # 6. Подтверждённые характеристики (6)
    specs = listing.get("specs") or {}
    parts["specs"] = min(6, len(specs))
    # 7. Риск (14), инверсия: высокий риск не вознаграждается низкой ценой.
    parts["risk"] = {"low": 14, "medium": 7, "high": 0}.get(risk_level, 7)
    # 8. Возможные дополнительные расходы (6)
    extra_costs = 6
    if specs.get("repair_mentioned") or "На запчасти" in condition:
        extra_costs -= 4
    if specs.get("delivery"):
        extra_costs -= 1
    if condition in ("", "Не указано"):
        extra_costs -= 1
    parts["extra_costs"] = max(0, extra_costs)
    # 9. Актуальность: только по опубликованной дате; неизвестная дата не получает полный балл.
    published = listing.get("published_at") or ""
    freshness = 2
    if published:
        try:
            parsed = datetime.fromisoformat(published.replace("Z", "+00:00"))
            now = datetime.now(timezone.utc) if parsed.tzinfo else datetime.now()
            age_hours = max(0, (now - parsed).total_seconds() / 3600)
            freshness = 5 if age_hours <= 24 else (4 if age_hours <= 72 else (3 if age_hours <= 24 * 7 else (1 if age_hours <= 24 * 30 else 0)))
        except (ValueError, TypeError):
            freshness = 2
    parts["freshness"] = freshness
    # 10. Ликвидность — осторожная категорийная эвристика, не гарантия перепродажи.
    category = listing.get("category") or ""
    brand = listing.get("brand") or ""
    liquid_categories = {"Смартфоны", "Видеокарты", "Игровые консоли", "Ноутбуки", "Кроссовки", "Наушники"}
    liquid_brands = {"Apple", "Samsung", "Nike", "Adidas", "Sony", "NVIDIA", "AMD", "New Balance"}
    parts["liquidity"] = 5 if category in liquid_categories else (4 if brand in liquid_brands else 2)

    total = sum(parts.values())
    # Без достоверной рыночной медианы объявление нельзя называть сделкой.
    if not mp:
        total = min(total, 59)
    # Слишком дешёвое рискованное объявление не попадает в топ.
    if risk_level == "high":
        total = min(total, 39)
    elif risk_level == "medium" and parts["discount"] >= 25:
        total = min(total, 84)
    return int(round(total)), parts

def rating_label(r: int) -> str:
    if r >= 90: return "Очень интересное предложение"
    if r >= 75: return "Выгодное предложение"
    if r >= 60: return "Стоит рассмотреть"
    if r >= 40: return "Обычная цена"
    return "Невыгодное или сомнительное"

# ---------- анализ фото и текста ----------

def analyze_photos(listing: Dict) -> Dict:
    photos = listing.get("photos") or []
    group = listing.get("group") or ""
    checks = []
    if group == "tech":
        checks = ["Экран и корпус крупным планом", "Серийный номер / IMEI", "Аккумулятор и Face ID (для смартфонов)",
                  "Комплектация и коробка", "Следы ремонта и вскрытия"]
    elif group == "clothing":
        checks = ["Бирки и состав ткани", "Логотипы крупным планом", "Швы и фурнитура",
                  "Потёртости, пятна и повреждения", "Размер на бирке"]
    else:
        checks = ["Общее состояние со всех сторон", "Дефекты крупным планом", "Комплектация"]
    if not photos:
        visual_status = "Фото отсутствуют; состояние и соответствие описанию не оценивались."
    elif len(photos) == 1:
        visual_status = "Одного фото недостаточно; локальный режим не распознаёт стоковые изображения или дефекты."
    else:
        visual_status = "Локальный режим не проверяет содержимое/стоковость изображений; выводы только по числу фото."
    return {
        "count": len(photos),
        "has_photos": len(photos) > 0,
        "quality_hint": "достаточно" if len(photos) >= 4 else ("мало" if len(photos) <= 1 else "средне"),
        "suspicious_signs": visual_status,
        "request_from_seller": checks,
        "note": "Без подключённого vision API это не компьютерное зрение. Подлинность товара нельзя установить только по фотографии.",
    }

def analyze_text(listing: Dict) -> Dict:
    desc = (listing.get("description") or "").strip()
    title = listing.get("title") or ""
    words = len(desc.split())
    return {
        "description_length": len(desc),
        "words": words,
        "completeness": "полное" if len(desc) >= 200 else ("среднее" if len(desc) >= 80 else "краткое"),
        "has_condition": (listing.get("condition") or "") not in ("", "Не указано"),
        "has_specs": len(listing.get("specs") or {}) > 0,
        "title_length": len(title),
    }

# ---------- мнение ИИ ----------

def build_opinion(listing: Dict, market: Dict, rating: int, risk_level: str, risk_reasons: List[str]) -> Dict:
    price = listing.get("price") or 0
    mp = market.get("market_price")
    savings = (mp - price) if mp else None
    pct = ((mp - price) / mp * 100) if mp and price else None
    brand = listing.get("brand") or "товар"
    model = listing.get("model") or listing.get("title", "")[:40]
    conf = market.get("confidence", "low")
    conf_ru = {"high": "высокая", "medium": "средняя", "low": "низкая (оценка предварительная)"}.get(conf, "низкая")

    why = []
    if pct is not None and pct > 0:
        why.append(f"Цена на {pct:.0f}% ниже оценочной рыночной стоимости сопоставимых предложений.")
    elif pct is not None and pct <= 0:
        why.append("Цена не ниже рыночной — выгодной сделки не ожидается.")
    else:
        why.append("Рыночную стоимость оценить не удалось: мало сопоставимых объявлений в базе.")
    if listing.get("condition") in ("Новое", "Отличное"):
        why.append(f"Состояние заявлено как «{listing['condition']}».")
    if len(listing.get("photos") or []) >= 4:
        why.append("Достаточно фотографий для предварительной оценки состояния.")

    risks = risk_reasons if risk_reasons else ["Явных рисков не выявлено, но стандартная проверка перед покупкой обязательна."]
    verdict = rating_label(rating)
    if risk_level == "high":
        verdict = "Не рекомендуется без тщательной проверки: обнаружены существенные подозрительные признаки."
    elif rating >= 75:
        verdict = "Предложение выглядит выгодным — стоит связаться с продавцом и проверить товар."
    elif rating >= 60:
        verdict = "Предложение можно рассмотреть, но проверьте детали у продавца."
    elif rating >= 40:
        verdict = "Обычное предложение без явной выгоды."
    else:
        verdict = "Предложение не выглядит выгодным или слишком рискованным."

    questions = []
    group = listing.get("group") or ""
    if group == "tech":
        questions = ["Пришлите фото экрана, корпуса и серийного номера", "Работают ли Face ID / отпечаток?",
                     "Были ли ремонты и замены деталей?", "Состояние аккумулятора (процент)?",
                     "Есть ли коробка и комплект?", "Возможна ли проверка при встрече / безопасная сделка?"]
    elif group == "clothing":
        questions = ["Пришлите фото бирок, логотипов и швов крупным планом", "Есть ли пятна, потёртости, повреждения?",
                     "Подтвердите размер по бирке", "Откуда приобретён товар, есть ли чек?"]
    else:
        questions = ["Пришлите дополнительные фото со всех сторон", "Есть ли дефекты, не видные на фото?",
                     "Возможна ли проверка при встрече?"]

    if mp:
        comment = (f"{brand} {model}: цена {price:,.0f} ₽ при оценочной рыночной {mp:,.0f} ₽. "
                   f"Уверенность оценки: {conf_ru}. Рейтинг {rating}/100 ({verdict})")
    else:
        comment = (f"{brand} {model}: цена {price:,.0f} ₽. Рыночная оценка предварительная — "
                   f"мало данных. Рейтинг {rating}/100 ({verdict})")

    return {
        "why_good": why,
        "price_realistic": "да, в пределах рынка" if (pct is not None and -10 <= pct <= 40) else ("подозрительно низкая" if (pct is not None and pct > 40) else "нельзя оценить"),
        "what_could_be_wrong": risks,
        "verdict": verdict,
        "questions_to_seller": questions,
        "comment": comment,
        "disclaimer": "Экономия является оценочной и не гарантируется. Учитывайте расходы на доставку, возможный ремонт и проверку товара.",
    }

def analyze_listing(listing: Dict, all_listings: List[Dict]) -> Dict:
    market = market_estimate(listing, all_listings)
    risk_level, risk_reasons = assess_risk(listing, market, all_listings)
    rating, rating_parts = compute_rating(listing, market, risk_level)
    price = listing.get("price") or 0
    mp = market.get("market_price")
    savings = (mp - price) if mp else None
    savings_pct = ((mp - price) / mp * 100) if mp and price else None
    opinion = build_opinion(listing, market, rating, risk_level, risk_reasons)
    return {
        "market_price": mp,
        "market_min": market.get("market_min"),
        "market_max": market.get("market_max"),
        "market_median": market.get("market_median"),
        "comparables_count": market.get("comparables_count", 0),
        "comparables": market.get("comparables", [])[:10],
        "market_level": market.get("level"),
        "savings": savings,
        "savings_pct": savings_pct,
        "confidence": market.get("confidence", "low"),
        "rating": rating,
        "rating_parts": rating_parts,
        "rating_label": rating_label(rating),
        "risk_level": risk_level,
        "risk_reasons": risk_reasons,
        "photo_analysis": analyze_photos(listing),
        "text_analysis": analyze_text(listing),
        "ai_comment": opinion["comment"],
        "ai_opinion": opinion,
    }
