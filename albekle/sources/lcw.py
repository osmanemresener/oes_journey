"""LC Waikiki: kategori sayfasına gömülü `catalogModel` verisi.

Her renk seçeneği ayrı bir üründür (`OptionId`). Site, yasal zorunluluk gereği
"son 30 günün en düşük fiyatını" da verir; bunu ilk günden sinyal üretmek için
kullanıyoruz.
"""

from __future__ import annotations

import json

from ..catalog import CategorySpec
from ..http import PoliteSession
from ..models import Offer

BASE = "https://www.lcw.com"
_MARKER = "var catalogModel ="


def page_url(path: str, page: int) -> str:
    return f"{BASE}/{path}" if page == 1 else f"{BASE}/{path}?sayfa={page}"


def parse_tr_price(text: str | None) -> float | None:
    """'1.799,99 TL' -> 1799.99"""
    if not text:
        return None
    cleaned = text.replace("TL", "").replace("₺", "").strip()
    cleaned = cleaned.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def extract_catalog(html: str) -> dict:
    start = html.find(_MARKER)
    if start < 0:
        raise ValueError("LC Waikiki sayfasında ürün verisi bulunamadı")
    model, _ = json.JSONDecoder().raw_decode(html, html.index("{", start))
    return model.get("CatalogList") or {}


def parse_page(html: str, spec: CategorySpec) -> tuple[list[Offer], int]:
    """Bir sayfanın ürünlerini ve toplam sayfa sayısını döndürür."""
    catalog = extract_catalog(html)
    offers = []
    for item in catalog.get("Items") or []:
        offer = _parse_item(item, spec)
        if offer is not None:
            offers.append(offer)
    return offers, int(catalog.get("PageCount") or 0)


def _parse_item(item: dict, spec: CategorySpec) -> Offer | None:
    price = item.get("PriceValue")
    if not item.get("OptionId") or not item.get("ModelUrl") or not price:
        return None
    old_price = parse_tr_price(item.get("OldPrice")) or price
    images = item.get("OptionImageUrlList") or []
    promos = []
    for badge in item.get("CampaignBadges") or []:
        description = (badge.get("Description") or "").strip()
        cart_price = badge.get("DiscountedPriceWithCurrency") or ""
        if description:
            promos.append(f"{description}: {cart_price}" if cart_price else description)
    low30 = item.get("LowestPriceInLastMonth")
    return Offer(
        source="lcw",
        source_id=str(item["OptionId"]),
        name=str(item.get("ProductDescription", "")).strip(),
        brand=str(item.get("Brand", "")).strip().title(),
        vertical=spec.vertical,
        category=spec.category,
        url=f"{BASE}{item['ModelUrl']}",
        image=images[0] if images else None,
        price=float(price),
        list_price=float(max(old_price, price)),
        in_stock=(item.get("AvailableStock") or 0) > 0,
        promo=" · ".join(promos),
        low30=float(low30) if low30 else None,
    )


def fetch_category(session: PoliteSession, spec: CategorySpec) -> list[Offer]:
    offers: list[Offer] = []
    for page in range(1, spec.pages + 1):
        page_offers, page_count = parse_page(
            session.get_text(page_url(spec.ref, page)), spec
        )
        offers.extend(page_offers)
        if page >= page_count:
            break
    return offers
