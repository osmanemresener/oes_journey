"""Kaynak okuyucular: kaydedilmiş gerçek örneklerden doğru alanları çıkarıyor mu?"""

import json
from pathlib import Path

from albekle.catalog import CATALOG, CategorySpec
from albekle.models import VERTICALS
from albekle.sources import SOURCES, lcw, migros, sok

FIXTURES = Path(__file__).parent / "fixtures"


def spec(source: str) -> CategorySpec:
    return CategorySpec(source, "x", "market", "Test", 1)


def test_migros_page():
    payload = json.loads((FIXTURES / "migros_page.json").read_text(encoding="utf-8"))
    offers, page_count = migros.parse_page(payload, spec("migros"))
    assert page_count == 48
    assert len(offers) == 3
    discounted, money, multibuy = offers
    # Kuruş -> TL, indirimli ürünün iki fiyatı da okunuyor.
    assert discounted.price < discounted.list_price
    assert discounted.price == 139.95 and discounted.list_price == 159.95
    assert discounted.in_stock
    assert discounted.url.startswith("https://www.migros.com.tr/")
    assert discounted.image.startswith("https://")
    assert discounted.key == f"migros:{discounted.source_id}"
    # Kampanyalar etikete yazılıyor, fiyat tekrarı ve reklam rozetleri yazılmıyor.
    assert "Money" in money.promo
    assert "2 Al 1 Öde" in multibuy.promo
    assert "TL" not in discounted.promo and "MİGROSKOP" not in discounted.promo


def test_sok_page():
    html = (FIXTURES / "sok_page.html").read_text(encoding="utf-8")
    offers, page_count = sok.parse_page(html, spec("sok"))
    assert page_count == 8
    assert len(offers) == 2
    first = offers[0]
    assert first.name == "Mis Pastörize Doğal İçme Sütü 1 L"
    assert first.price == 65.0 and first.list_price == 65.0
    assert first.source_id == "6044"
    assert first.url == "https://www.sokmarket.com.tr/mis-pastorize-dogal-icme-sutu-1-l-p-6044"
    assert first.image.startswith("https://images.ceptesok.com/")
    assert first.in_stock


def test_lcw_page():
    html = (FIXTURES / "lcw_page.html").read_text(encoding="utf-8")
    offers, page_count = lcw.parse_page(html, spec("lcw"))
    assert page_count == 14
    assert len(offers) == 3
    regular, cart_deal, at_low = offers
    assert regular.price == 1799.99 and regular.low30 == 1619.99
    assert regular.url.startswith("https://www.lcw.com/")
    assert "Sepette İndirim" in cart_deal.promo
    assert at_low.price == at_low.low30 and at_low.list_price > at_low.price


def test_lcw_price_text():
    assert lcw.parse_tr_price("1.799,99 TL") == 1799.99
    assert lcw.parse_tr_price("799,99 TL") == 799.99
    assert lcw.parse_tr_price(None) is None
    assert lcw.parse_tr_price("yok") is None


def test_catalog_is_consistent():
    assert CATALOG
    for entry in CATALOG:
        assert entry.source in SOURCES
        assert entry.vertical in VERTICALS
        assert entry.pages >= 1
    # Her dikeyde en az bir kategori var.
    assert {entry.vertical for entry in CATALOG} == set(VERTICALS)
