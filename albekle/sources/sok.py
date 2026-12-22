"""Şok Market: kategori sayfasına gömülü ürün verisi.

Sayfa Next.js ile üretilir; ürün listesi `self.__next_f.push([1,"..."])`
parçalarının içinde JSON olarak durur. Parçaları birleştirip
`initialSearchResult` nesnesini okuyoruz.
"""

from __future__ import annotations

import json
import re

from ..catalog import CategorySpec
from ..http import PoliteSession
from ..models import Offer

BASE = "https://www.sokmarket.com.tr"
IMAGE_PREFIX = "cdn-cgi/image/width=216,height=216,fit=pad,quality=80,format=webp"

_CHUNK = re.compile(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)')
_MARKER = '"initialSearchResult":'


def page_url(path: str, page: int) -> str:
    return f"{BASE}/{path}" if page == 1 else f"{BASE}/{path}?page={page}"


def extract_search_result(html: str) -> dict:
    payload = "".join(json.loads(f'"{chunk}"') for chunk in _CHUNK.findall(html))
    start = payload.find(_MARKER)
    if start < 0:
        raise ValueError("Şok sayfasında ürün verisi bulunamadı")
    result, _ = json.JSONDecoder().raw_decode(payload, start + len(_MARKER))
    return result


def parse_page(html: str, spec: CategorySpec) -> tuple[list[Offer], int]:
    """Bir sayfanın ürünlerini ve toplam sayfa sayısını döndürür."""
    result = extract_search_result(html)
    offers = []
    for item in result.get("results") or []:
        offer = _parse_item(item, spec)
        if offer is not None:
            offers.append(offer)
    return offers, int((result.get("page") or {}).get("totalPages") or 0)


def _promo_text(item: dict) -> str:
    """İlk kampanyanın metni (aynı kampanya iki alanda tekrar edebiliyor)."""
    for promotion in (item.get("promotions") or []) + (item.get("badgePromotions") or []):
        if isinstance(promotion, dict):
            text = promotion.get("text") or promotion.get("title") or promotion.get("name")
            if isinstance(text, str) and text.strip():
                return text.strip()
    return ""


def _parse_item(item: dict, spec: CategorySpec) -> Offer | None:
    product = item.get("product") or {}
    prices = item.get("prices") or {}
    price = (prices.get("discounted") or {}).get("value")
    if not product.get("id") or not product.get("path") or not price:
        return None
    original = (prices.get("original") or {}).get("value") or price
    image = None
    images = product.get("images") or []
    if images and images[0].get("host") and images[0].get("path"):
        image = f"{images[0]['host']}/{IMAGE_PREFIX}/{images[0]['path']}"
    return Offer(
        source="sok",
        source_id=str(product["id"]),
        name=str(product.get("name", "")).strip(),
        brand=str((product.get("brand") or {}).get("name", "")).strip(),
        vertical=spec.vertical,
        category=spec.category,
        url=f"{BASE}/{product['path']}",
        image=image,
        price=float(price),
        list_price=float(max(original, price)),
        in_stock=bool(item.get("hasStock", True)),
        promo=_promo_text(item),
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
