"""Migros Sanal Market: kategori listeleme servisi (JSON).

Fiyatlar kuruş cinsinden gelir. `shownPrice` bugünkü fiyat, `regularPrice`
indirim öncesi fiyattır. Money kart kampanyaları etiket olarak gelir; fiyata
yansıtılmaz.
"""

from __future__ import annotations

from ..catalog import CategorySpec
from ..http import PoliteSession
from ..models import Offer

BASE = "https://www.migros.com.tr"

# Kampanya olmayan, fiyatı tekrar eden ya da reklam amaçlı rozetler.
_SKIP_BADGES = {"PRICE_PROMOTED", "MIGROSKOP"}


def page_url(category_id: str, page: int) -> str:
    return f"{BASE}/rest/products/search?category-id={category_id}&sayfa={page}"


def parse_page(payload: dict, spec: CategorySpec) -> tuple[list[Offer], int]:
    """Bir sayfanın ürünlerini ve toplam sayfa sayısını döndürür."""
    data = payload.get("data") or {}
    offers = []
    for item in data.get("storeProductInfos") or []:
        offer = _parse_item(item, spec)
        if offer is not None:
            offers.append(offer)
    return offers, int(data.get("pageCount") or 0)


def _parse_item(item: dict, spec: CategorySpec) -> Offer | None:
    sku = item.get("sku")
    shown = item.get("shownPrice")
    if not sku or not shown or not item.get("prettyName"):
        return None
    regular = item.get("regularPrice") or shown
    image = None
    images = item.get("images") or []
    if images:
        urls = images[0].get("urls") or {}
        image = urls.get("PRODUCT_DETAIL") or urls.get("PRODUCT_LIST")
    promos = [
        badge.get("value", "").strip()
        for badge in item.get("badges") or []
        if badge.get("name") not in _SKIP_BADGES
    ]
    promos += [tag.get("tag", "").strip() for tag in item.get("crmDiscountTags") or []]
    return Offer(
        source="migros",
        source_id=str(sku),
        name=str(item.get("name", "")).strip(),
        brand=str((item.get("brand") or {}).get("name", "")).strip(),
        vertical=spec.vertical,
        category=spec.category,
        url=f"{BASE}/{item['prettyName']}",
        image=image,
        price=shown / 100,
        list_price=max(regular, shown) / 100,
        in_stock=item.get("status") == "IN_SALE",
        promo=" · ".join(p for p in promos if p),
    )


def fetch_category(session: PoliteSession, spec: CategorySpec) -> list[Offer]:
    offers: list[Offer] = []
    for page in range(1, spec.pages + 1):
        page_offers, page_count = parse_page(
            session.get_json(page_url(spec.ref, page)), spec
        )
        offers.extend(page_offers)
        if page >= page_count:
            break
    return offers
