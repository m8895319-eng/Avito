import pytest
from pydantic import ValidationError

from backend.app.schemas import ListingCreate
from backend.app.services.analyzer import analyze_listing, market_estimate, normalize
from backend.app.services.nlp_search import parse_natural_query
from backend.app.services.importer import _parse_price, _validate_public_url, parse_csv_file, parse_json_file
import backend.app.services.importer as importer_module


def test_normalize_exact_iphone_model_storage_and_battery():
    result = normalize("Apple iPhone 14 Pro 256 GB", "Отличное состояние, аккумулятор 91%, без ремонтов")
    assert result["brand"] == "Apple"
    assert result["model"] == "iPhone 14 Pro"
    assert result["storage"] == "256 GB"
    assert result["condition"] == "Отличное"
    assert result["specs"]["battery_pct"] == 91
    assert result["specs"]["no_repair"] is True
    assert "repair_mentioned" not in result["specs"]


def test_condition_handles_like_new_and_new_used_conflict():
    assert normalize("iPhone 13 Pro", "Б/у, как новый") ["condition"] == "Отличное"
    assert normalize("iPhone 13 Pro", "Новый, б/у") ["condition"] == "Противоречие: новый / б/у"
    assert normalize("iPhone 13 Pro", "Не новый, рабочий") ["condition"] == "Б/у"


def test_market_estimate_never_mixes_iphone_storage_variants():
    target = {
        "id": 1, "price": 25000, "brand": "Apple", "model": "iPhone 14 Pro",
        "storage": "256 GB", "category": "Смартфоны", "group": "tech",
        "condition": "Отличное", "region": "Москва", "specs": {},
    }
    data = [
        target,
        {"id": 2, "price": 34000, "brand": "Apple", "model": "iPhone 14 Pro", "storage": "256 GB",
         "category": "Смартфоны", "group": "tech", "condition": "Отличное", "region": "Москва", "specs": {}},
        {"id": 3, "price": 36000, "brand": "Apple", "model": "iPhone 14 Pro", "storage": "256 GB",
         "category": "Смартфоны", "group": "tech", "condition": "Отличное", "region": "Москва", "specs": {}},
        {"id": 4, "price": 18000, "brand": "Apple", "model": "iPhone 14 Pro", "storage": "128 GB",
         "category": "Смартфоны", "group": "tech", "condition": "Отличное", "region": "Москва", "specs": {}},
        {"id": 5, "price": 40000, "brand": "Apple", "model": "iPhone 14", "storage": "256 GB",
         "category": "Смартфоны", "group": "tech", "condition": "Отличное", "region": "Москва", "specs": {}},
    ]
    result = market_estimate(target, data)
    assert result["market_price"] == 35000
    assert result["market_min"] == 34000
    assert result["market_max"] == 36000
    assert result["comparables_count"] == 2
    assert {x["id"] for x in result["comparables"]} == {2, 3}


def test_clothing_market_matches_size():
    target = {
        "id": 1, "price": 5000, "brand": "Nike", "model": "Air Max 270", "storage": "",
        "category": "Кроссовки", "group": "clothing", "condition": "Хорошее",
        "region": "Москва", "specs": {"size": "42"},
    }
    data = [
        target,
        {"id": 2, "price": 7000, "brand": "Nike", "model": "Air Max 270", "storage": "", "category": "Кроссовки",
         "group": "clothing", "condition": "Хорошее", "region": "Москва", "specs": {"size": "42"}},
        {"id": 3, "price": 9000, "brand": "Nike", "model": "Air Max 270", "storage": "", "category": "Кроссовки",
         "group": "clothing", "condition": "Хорошее", "region": "Москва", "specs": {"size": "42"}},
        {"id": 4, "price": 1000, "brand": "Nike", "model": "Air Max 270", "storage": "", "category": "Кроссовки",
         "group": "clothing", "condition": "Хорошее", "region": "Москва", "specs": {"size": "43"}},
    ]
    result = market_estimate(target, data)
    assert result["market_price"] == 8000
    assert {x["id"] for x in result["comparables"]} == {2, 3}


def test_missing_exact_comparables_does_not_use_category_average():
    target = {"id": 1, "price": 10000, "brand": "Apple", "model": "iPhone 14 Pro", "storage": "256 GB",
              "category": "Смартфоны", "group": "tech", "condition": "Хорошее", "specs": {}}
    different = {"id": 2, "price": 100, "brand": "Samsung", "model": "Galaxy S22", "storage": "256 GB",
                 "category": "Смартфоны", "group": "tech", "condition": "Хорошее", "specs": {}}
    result = market_estimate(target, [target, different])
    assert result["market_price"] is None
    assert result["confidence"] == "low"
    assert result["comparables_count"] == 0


def test_unknown_model_is_not_valued_by_brand_or_category_average():
    target = {"id": 1, "price": 10000, "brand": "Apple", "model": "", "storage": "",
              "category": "Смартфоны", "group": "tech", "condition": "Хорошее", "specs": {}}
    other = {"id": 2, "price": 50000, "brand": "Apple", "model": "iPhone 14 Pro", "storage": "256 GB",
             "category": "Смартфоны", "group": "tech", "condition": "Хорошее", "specs": {}}
    result = market_estimate(target, [target, other])
    assert result["market_price"] is None
    assert result["confidence"] == "low"


def test_demo_listings_never_influence_real_listing_market_estimate():
    target = {"id": 1, "price": 25000, "brand": "Apple", "model": "iPhone 13 Pro", "storage": "256 GB",
              "category": "Смартфоны", "group": "tech", "condition": "Хорошее", "specs": {}, "is_demo": False}
    fake = {"id": 2, "price": 500, "brand": "Apple", "model": "iPhone 13 Pro", "storage": "256 GB",
            "category": "Смартфоны", "group": "tech", "condition": "Хорошее", "specs": {}, "is_demo": True}
    result = market_estimate(target, [target, fake])
    assert result["market_price"] is None


def test_high_risk_listing_is_capped_below_top_rank():
    target = {"id": 1, "title": "iPhone 14 Pro 256 GB", "description": "Предоплата, только сегодня",
              "price": 1000, "brand": "Apple", "model": "iPhone 14 Pro", "storage": "256 GB",
              "category": "Смартфоны", "group": "tech", "condition": "Хорошее", "photos": ["https://img.example/a"], "specs": {}}
    comps = [target]
    for i, price in enumerate([30000, 32000, 34000, 36000, 38000], start=2):
        comps.append({"id": i, "title": "iPhone 14 Pro 256 GB", "description": "Состояние хорошее, коробка",
                      "price": price, "brand": "Apple", "model": "iPhone 14 Pro", "storage": "256 GB",
                      "category": "Смартфоны", "group": "tech", "condition": "Хорошее", "photos": ["a", "b", "c"], "specs": {}})
    result = analyze_listing(target, comps)
    assert result["risk_level"] == "high"
    assert result["rating"] <= 39
    assert result["savings"] > 0
    assert any("предоплат" in x.lower() for x in result["risk_reasons"])


def test_missing_market_value_caps_deal_rating():
    listing = {"id": 1, "title": "iPhone 15", "description": "Хорошее состояние, батарея 90%, коробка в комплекте",
               "price": 40000, "brand": "Apple", "model": "iPhone 15", "storage": "128 GB",
               "category": "Смартфоны", "condition": "Хорошее", "photos": ["https://img.example/a"], "specs": {}}
    result = analyze_listing(listing, [listing])
    assert result["market_price"] is None
    assert result["rating"] <= 59


def test_natural_query_extracts_exact_filters_and_authenticity_caveat():
    result = parse_natural_query("Найди оригинальные Nike Air Max 270 размер 42 в хорошем состоянии до 5000 рублей")
    assert result["brand"] == "Nike"
    assert result["category"] == "Кроссовки"
    assert result["model"].lower() == "air max 270"
    assert result["size"] == "42"
    assert result["max_price"] == 5000
    assert result["condition"] == "Хорошее"
    assert result["wants_original"] is True
    assert "не подтверждается" in result["explanation"]


def test_gpu_natural_query_parses_percent_words_without_confusing_battery():
    result = parse_natural_query("Игровые видеокарты до 20 тысяч рублей дешевле рынка минимум на 25 процентов")
    assert result["category"] == "Видеокарты"
    assert result["max_price"] == 20000
    assert result["min_savings_pct"] == 25
    phone = parse_natural_query("iPhone 13 Pro 256 GB с аккумулятором 90%")
    assert phone["battery_min_pct"] == 90
    assert phone["min_savings_pct"] is None


def test_natural_query_extracts_repair_battery_and_region():
    result = parse_natural_query("Найди iPhone 13 Pro 256 GB в моём регионе без ремонта и с хорошей батареей")
    assert result["model"] == "iPhone 13 Pro"
    assert result["storage"] == "256 GB"
    assert result["no_repair"] is True
    assert result["battery_min_pct"] == 85
    assert result["region"] == "__MY_REGION__"


@pytest.mark.parametrize(("value", "expected"), [
    (12000, 12000),
    ("12 500 ₽", 12500),
    ("12.500", 12500),
    ("12,500", 12500),
    ("12,50", 12.5),
    ("1 234,56 ₽", 1234.56),
    ("1.234,56", 1234.56),
    ("1,234.56", 1234.56),
    (float("inf"), None),
    (True, None),
    ("-500", None),
    ("not a price", None),
])
def test_import_price_parsing(value, expected):
    result = _parse_price(value)
    if expected is None:
        assert result is None
    else:
        assert result == pytest.approx(expected)


def test_listing_url_schema_rejects_local_and_unsafe_targets():
    with pytest.raises(ValidationError):
        ListingCreate(title="Phone", price=100, url="http://127.0.0.1/private")
    with pytest.raises(ValidationError):
        ListingCreate(title="Phone", price=100, url="http://127.1/")
    with pytest.raises(ValidationError):
        ListingCreate(title="Phone", price=100, photos=["http://metadata.internal/latest"])
    with pytest.raises(ValidationError):
        ListingCreate(title="Phone", price=100, url="https://user:password@example.org/item")
    with pytest.raises(ValidationError):
        ListingCreate(title="Phone", price=100, url="https://example.org:8443/item")
    listing = ListingCreate(title="Phone", price=100, url="https://www.avito.ru/item",
                            photos=["https://cdn.example.org/photo.jpg"])
    assert listing.url == "https://www.avito.ru/item"
    assert listing.photos == ["https://cdn.example.org/photo.jpg"]


def test_url_import_blocks_local_and_non_avito_hosts(monkeypatch):
    with pytest.raises(ValueError):
        _validate_public_url("http://127.0.0.1:8000/private")
    with pytest.raises(ValueError):
        _validate_public_url("http://localhost/admin")
    with pytest.raises(ValueError):
        _validate_public_url("file:///etc/passwd")
    with pytest.raises(ValueError):
        _validate_public_url("https://example.org/item")
    monkeypatch.setattr(importer_module.socket, "getaddrinfo", lambda host, port: [(None, None, None, None, ("93.184.216.34", port))])
    _validate_public_url("https://www.avito.ru/moskva/telefony/iphone")


def test_csv_and_json_import():
    csv_items = parse_csv_file(b"title,description,price,url,region\niPhone 13,Good,12000,https://www.avito.ru/item,Moscow\n")
    assert len(csv_items) == 1
    assert csv_items[0]["price"] == 12000
    json_items = parse_json_file(b'{"listings":[{"title":"RTX 4070","price":45000,"photos":["https://example.org/a.jpg"]}]}')
    assert json_items[0]["title"] == "RTX 4070"
    assert json_items[0]["photos"] == ["https://example.org/a.jpg"]
