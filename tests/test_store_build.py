"""Kaydet -> oku -> site verisi üret zinciri."""

import json

from albekle.build import build_dataset, load_history, write_site_data
from albekle.demo import DAYS, demo_history, synthesize
from albekle.models import Offer
from albekle.signals import AL, BEKLE, NORMAL
from albekle.store import PriceRow, Store


def offer(source, source_id, name, price, **kwargs):
    defaults = dict(
        brand="Marka",
        vertical="market",
        category="Süt & Kahvaltılık",
        url=f"https://example.com/{source_id}",
        image=None,
        list_price=price,
    )
    defaults.update(kwargs)
    return Offer(source=source, source_id=source_id, name=name, price=price, **defaults)


def test_store_roundtrip_and_same_day_rerun(tmp_path):
    store = Store(tmp_path)
    store.save_offers("2026-12-21", "migros", [offer("migros", "1", "Süt 1 L", 60.0)])
    store.save_offers("2026-12-21", "sok", [offer("sok", "9", "Süt 1 L", 58.5, promo="2 Al 1 Öde")])
    # Aynı gün aynı kaynak yeniden çekilirse satırları yenilenir, diğer kaynak kalır.
    store.save_offers("2026-12-21", "migros", [offer("migros", "1", "Süt 1 L", 61.0, in_stock=False)])
    assert store.days() == ["2026-12-21"]
    rows = store.load_day("2026-12-21")
    assert rows["migros:1"].price == 61.0 and rows["migros:1"].in_stock is False
    assert rows["sok:9"].promo == "2 Al 1 Öde"
    listings = store.load_listings()
    assert listings["sok:9"]["name"] == "Süt 1 L" and listings["sok:9"]["source"] == "sok"


def test_listings_survive_when_product_disappears(tmp_path):
    store = Store(tmp_path)
    store.save_offers("2026-12-20", "migros", [offer("migros", "1", "A 1 L", 10.0)])
    store.save_offers("2026-12-21", "migros", [offer("migros", "2", "B 1 L", 20.0)])
    assert set(store.load_listings()) == {"migros:1", "migros:2"}


def test_build_merges_same_product_across_sources(tmp_path):
    store = Store(tmp_path)
    for day_index in range(10):
        day = f"2026-12-{12 + day_index:02d}"
        migros_price = 100.0 if day_index < 9 else 80.0
        store.save_offers(day, "migros", [offer("migros", "1", "Sütaş Yoğurt 500 G", migros_price, list_price=100.0)])
        store.save_offers(day, "sok", [offer("sok", "9", "Sütaş Yoğurt 500 g", 95.0)])
    days, history = load_history(store)
    dataset = build_dataset(store.load_listings(), days, history, is_demo=False)
    assert len(dataset["products"]) == 1
    product = dataset["products"][0]
    # Her gün en ucuz kaynak: 9 gün Şok (95), bugün Migros (80).
    assert product["hist"] == [95.0] * 9 + [80.0]
    assert product["price"] == 80.0 and product["best"] == "migros"
    assert product["signal"] == AL
    assert [o["source"] for o in product["offers"]] == ["migros", "sok"]
    assert product["unit_price"] == 160.0 and product["unit"] == "kg"
    assert product["discount"] == 0.2
    assert dataset["meta"]["as_of"] == "2026-12-21"


def test_build_drops_unsafe_links(tmp_path):
    store = Store(tmp_path)
    store.save_offers(
        "2026-12-21",
        "migros",
        [offer("migros", "1", "Süt 1 L", 60.0, url="javascript:alert(1)", image="http://x/y.jpg")],
    )
    days, history = load_history(store)
    product = build_dataset(store.load_listings(), days, history, is_demo=False)["products"][0]
    assert product["offers"][0]["url"] is None and product["image"] is None


def test_demo_history_ends_at_todays_real_price():
    row = PriceRow(price=139.95, list_price=159.95, in_stock=True, low30=None, promo="")
    prices = synthesize("migros:1", row, "market")
    assert len(prices) == DAYS and prices[-1] == 139.95
    assert prices == synthesize("migros:1", row, "market")  # aynı ürün hep aynı geçmiş
    assert all(p > 0 for p in prices)


def test_demo_produces_every_signal(tmp_path):
    store = Store(tmp_path)
    offers = [
        offer("migros", str(i), f"Ürün {i} 1 L", 100.0 + i, list_price=(125.0 + i if i % 3 == 0 else 100.0 + i))
        for i in range(120)
    ]
    store.save_offers("2026-12-22", "migros", offers)
    datasets = write_site_data(store, tmp_path / "site")
    assert datasets["data"]["meta"]["demo"] is False
    assert datasets["demo"]["meta"]["demo"] is True and datasets["demo"]["meta"]["days"] == DAYS
    codes = {p["signal"] for p in datasets["demo"]["products"]}
    assert {AL, BEKLE, NORMAL} <= codes
    written = json.loads((tmp_path / "site" / "demo.json").read_text(encoding="utf-8"))
    assert len(written["products"]) == 120
    # Sentetik geçmiş diske, gerçek verinin yanına yazılmaz.
    assert store.days() == ["2026-12-22"]


def test_tiny_price_difference_is_not_a_discount(tmp_path):
    store = Store(tmp_path)
    store.save_offers(
        "2026-12-21",
        "lcw",
        [offer("lcw", "1", "Gömlek", 899.09, list_price=899.99, brand="DİĞER", vertical="tekstil")],
    )
    days, history = load_history(store)
    product = build_dataset(store.load_listings(), days, history, is_demo=False)["products"][0]
    assert product["list_price"] is None and product["discount"] is None
    assert product["offers"][0]["list_price"] is None
    assert product["brand"] == ""  # "marka yok" değeri gösterilmez
