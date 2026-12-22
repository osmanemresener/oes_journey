"""Sentetik fiyat geçmişi (yalnızca gösterim için).

Gerçek geçmiş birikene kadar sinyallerin nasıl göründüğünü göstermek için,
bugünün gerçek fiyatında biten 90 günlük uydurma bir geçmiş üretir. Bu veri
hiçbir zaman `data/` altına yazılmaz; arayüzde "DEMO" olarak işaretlenir.
"""

from __future__ import annotations

import random
import zlib
from datetime import date, timedelta

from .store import PriceRow

DAYS = 90


def _round(value: float) -> float:
    return max(round(value * 20) / 20, 0.05)  # 5 kuruşa yuvarla


def _promo_cycle(rng: random.Random, regular: float, deal: float, in_deal_today: bool) -> list[float]:
    """Düzenli aralıklarla indirime giren ürün."""
    gap = rng.randint(17, 26)  # iki indirimin başlangıcı arasındaki gün
    length = rng.randint(4, 7)  # indirimin süresi
    # Son indirim kaç gün önce başladı?
    start_ago = rng.randint(0, 2) if in_deal_today else rng.randint(length + 3, gap - 2)
    last_deal_day = start_ago - length + 1  # son indirimin bittiği gün (kaç gün önce)
    prices = []
    for days_ago in range(DAYS - 1, -1, -1):
        since = days_ago - last_deal_day
        in_deal = since >= 0 and since % gap < length
        prices.append(deal if in_deal else regular)
    return prices


def _zam(rng: random.Random, price: float) -> list[float]:
    """Bir ya da iki kez zam görmüş ürün."""
    last_step = rng.randint(2, 25)
    first = price / (1 + rng.uniform(0.08, 0.25))
    earlier_step = last_step + rng.randint(25, 45)
    earliest = first / (1 + rng.uniform(0.05, 0.15))
    prices = []
    for days_ago in range(DAYS - 1, -1, -1):
        if days_ago < last_step:
            prices.append(price)
        elif days_ago < earlier_step:
            prices.append(first)
        else:
            prices.append(earliest)
    return prices


def _temporarily_high(rng: random.Random, price: float) -> list[float]:
    """Çoğunlukla daha ucuz olan, şu an geçici olarak pahalı ürün."""
    usual = price / (1 + rng.uniform(0.07, 0.2))
    high_days = rng.randint(2, 9)
    earlier_start = rng.randint(55, 75)
    prices = []
    for days_ago in range(DAYS - 1, -1, -1):
        high = days_ago < high_days or earlier_start <= days_ago < earlier_start + 8
        prices.append(price if high else usual)
    return prices


def _markdown(rng: random.Random, price: float, top: float) -> list[float]:
    """Kademe kademe ucuzlayan sezon ürünü."""
    last_step = rng.randint(1, 20)
    middle = (price + top) / 2
    middle_step = last_step + rng.randint(15, 30)
    prices = []
    for days_ago in range(DAYS - 1, -1, -1):
        if days_ago < last_step:
            prices.append(price)
        elif days_ago < middle_step:
            prices.append(middle)
        else:
            prices.append(top)
    return prices


def synthesize(key: str, row: PriceRow, vertical: str) -> list[float]:
    """Bugünün fiyatında biten 90 günlük fiyat dizisi (eskiden yeniye)."""
    rng = random.Random(zlib.crc32(key.encode()))
    price = row.price
    discounted = bool(row.list_price) and row.list_price >= price * 1.05
    roll = rng.random()
    if discounted:
        if vertical in ("tekstil", "teknoloji") and roll < 0.35:
            prices = _markdown(rng, price, row.list_price)
        elif roll < 0.85:
            prices = _promo_cycle(rng, row.list_price, price, in_deal_today=True)
        else:
            prices = [price] * DAYS
    elif roll < 0.30:
        prices = [price] * DAYS
    elif roll < 0.55:
        prices = _zam(rng, price)
    elif roll < 0.80:
        deal = price * (1 - rng.uniform(0.10, 0.25))
        prices = _promo_cycle(rng, price, deal, in_deal_today=False)
    else:
        prices = _temporarily_high(rng, price)
    # Gerçek fiyatlar (bugünkü ve liste fiyatı) olduğu gibi kalır; uydurulan
    # ara fiyatlar 5 kuruşa yuvarlanır.
    real = {price, row.list_price}
    prices = [p if p in real else _round(p) for p in prices]
    prices[-1] = price
    return prices


def demo_history(
    listings: dict[str, dict], today_rows: dict[str, PriceRow], as_of: str
) -> tuple[list[str], dict[str, dict[str, PriceRow]]]:
    """Gerçek geçmişle aynı biçimde sentetik geçmiş döndürür."""
    last = date.fromisoformat(as_of)
    days = [(last - timedelta(days=DAYS - 1 - i)).isoformat() for i in range(DAYS)]
    history: dict[str, dict[str, PriceRow]] = {}
    for key, row in today_rows.items():
        if key not in listings:
            continue
        prices = synthesize(key, row, listings[key]["vertical"])
        per_day = {
            day: PriceRow(price=price, list_price=None, in_stock=True, low30=None, promo="")
            for day, price in zip(days, prices)
        }
        per_day[as_of] = row
        history[key] = per_day
    return days, history
