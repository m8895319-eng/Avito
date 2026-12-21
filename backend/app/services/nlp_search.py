# -*- coding: utf-8 -*-
"""Поиск естественным языком: запрос -> фильтры."""
import re
from .analyzer import detect_brand, detect_category, extract_model, extract_storage, extract_specs, extract_condition
from .catalog import DEFAULT_BRANDS, DEFAULT_CATEGORIES

NUM_WORDS = {
    "тысяч": 1000, "тысячи": 1000, "тысячу": 1000, "тыс": 1000,
    "миллион": 1000000, "миллиона": 1000000,
}

def _parse_money(text: str):
    """Извлекает суммы вида '20 тысяч', '20000', '20 000 рублей', 'до 5000'."""
    t = text.lower()
    max_price = None
    # "до 20 тысяч" / "до 20000" / "до 20 000 руб"
    m = re.search(r"до\s+([\d\s]+)\s*(тысяч\w*|тыс\.?|миллион\w*|руб\w*|₽)?", t)
    if m:
        num = int(re.sub(r"\s", "", m.group(1)))
        mult = m.group(2) or ""
        if "тысяч" in mult or "тыс" in mult:
            num *= 1000
        elif "миллион" in mult:
            num *= 1000000
        max_price = float(num)
        return max_price
    # "20 тысяч рублей"
    m = re.search(r"([\d\s]+)\s*(тысяч\w*|тыс\.?)\s*(руб\w*|₽)?", t)
    if m:
        num = int(re.sub(r"\s", "", m.group(1))) * 1000
        return float(num)
    return None

def _parse_pct(text: str):
    """Извлекает процент экономии/скидки, но игнорирует проценты аккумулятора."""
    t = text.lower()
    pct = r"(?:%|процент\w*)"
    patterns = [
        rf"(?:минимум|не менее|от|эконом\w*|скидк\w*|дешевле[^.]*?на)\s*(?:на\s*)?(\d+)\s*{pct}",
        rf"(\d+)\s*{pct}\s*(?:эконом\w*|скидк\w*|ниже рынка)",
    ]
    for pattern in patterns:
        match = re.search(pattern, t)
        if match:
            return float(match.group(1))
    return None

def parse_natural_query(query: str, brands=None, categories=None) -> dict:
    q = (query or "").strip()
    low = q.lower()
    brand = detect_brand(q, "", brands)
    category, group = detect_category(q, "", categories)
    max_price = _parse_money(low)
    min_savings_pct = _parse_pct(low)

    parsed_condition = extract_condition(q, "")
    condition = "" if parsed_condition == "Не указано" else parsed_condition

    region = ""
    # Регион извлекаем только по явному маркеру «в моём регионе»;
    # конкретный регион добавляется в настройках личного профиля.
    if "моём регионе" in low or "моем регионе" in low:
        region = "__MY_REGION__"

    # Модель, память, размер и явные предпочтения извлекаются локальными правилами.
    model = extract_model(q, brand) if brand else ""
    storage = extract_storage(q, "")
    query_specs = extract_specs(q, "")
    no_repair = any(phrase in low for phrase in ["без ремонта", "без ремонтов", "не ремонтировался", "без вскрытия"])
    if any(phrase in low for phrase in ["хорошей батаре", "хорошая батаре", "хороший аккумулятор", "хорошей аккумулятор"]):
        query_specs["battery_min_pct"] = 85  # эвристический порог; отображается как требование поиска
    else:
        battery = query_specs.pop("battery_pct", None)
        if battery is not None:
            query_specs["battery_min_pct"] = battery
    wants_original = any(phrase in low for phrase in ["оригинальн", "оригинал"])

    filters = {
        "query": q,
        "brand": brand,
        "category": category if category != "Прочее" else "",
        "group": group,
        "model": model,
        "storage": storage,
        "size": query_specs.get("size", ""),
        "max_price": max_price,
        "min_savings_pct": min_savings_pct,
        "condition": condition,
        "no_repair": no_repair,
        "battery_min_pct": query_specs.get("battery_min_pct"),
        "wants_original": wants_original,
        "region": region,
        "original_query": q,
    }
    # человекочитаемое объяснение
    parts = []
    if filters["category"]:
        parts.append(f"категория: {filters['category']}")
    if brand:
        parts.append(f"бренд: {brand}")
    if model:
        parts.append(f"модель: {model}")
    if storage:
        parts.append(f"память: {storage}")
    if filters["size"]:
        parts.append(f"размер: {filters['size']}")
    if max_price:
        parts.append(f"цена до {max_price:,.0f} ₽")
    if min_savings_pct:
        parts.append(f"экономия от {min_savings_pct:.0f}%")
    if condition:
        parts.append(f"состояние: {condition}")
    if no_repair:
        parts.append("без упомянутого ремонта")
    if filters["battery_min_pct"]:
        parts.append(f"аккумулятор ≥{filters['battery_min_pct']}%")
    if region:
        parts.append("мой регион")
    explanation = "Распознано: " + (", ".join(parts) if parts else "общий поиск по запросу")
    if wants_original:
        explanation += ". Подлинность по объявлению не подтверждается — нужна проверка"
    filters["explanation"] = explanation
    return filters
