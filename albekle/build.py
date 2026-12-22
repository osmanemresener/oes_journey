"""Kayıtlı fiyatlardan arayüzün okuduğu JSON dosyasını üretir."""

from __future__ import annotations

import json
import zlib
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from . import demo
from .matching import fold, group_listings
from .models import VERTICALS
from .signals import AL, BEKLE, NORMAL, PROFILES, SIGNAL_LABELS, STOK_YOK, YENI, compute_signal
from .sources import SOURCES
from .store import PriceRow, Store
from .units import unit_price

MAX_DAYS = 90
SIGNAL_ORDER = {AL: 0, BEKLE: 1, NORMAL: 2, YENI: 3, STOK_YOK: 4}

_NO_BRAND = {"", "diger", "markasiz"}  # kaynakların "marka yok" için kullandığı değerler

History = dict[str, dict[str, PriceRow]]  # listeleme anahtarı -> gün -> fiyat satırı


def load_history(store: Store) -> tuple[list[str], History]:
    days = store.days()[-MAX_DAYS:]
    history: History = {}
    for day in days:
        for key, row in store.load_day(day).items():
            history.setdefault(key, {})[day] = row
    return days, history


def _safe_url(url: str | None) -> str | None:
    """Yalnızca https bağlantılarını geçirir."""
    if not url:
        return None
    parts = urlsplit(url)
    return url if parts.scheme == "https" and parts.netloc else None


def _list_price(row: PriceRow) -> float | None:
    """Liste fiyatı, ancak bugünkü fiyattan en az %1 yüksekse indirim sayılır."""
    if row.list_price and row.list_price >= row.price * 1.01:
        return row.list_price
    return None


def _product_id(members: list[str]) -> str:
    if len(members) == 1:
        return members[0]
    return f"g:{zlib.crc32('|'.join(sorted(members)).encode()):08x}"


def build_dataset(
    listings: dict[str, dict], days: list[str], history: History, *, is_demo: bool
) -> dict:
    as_of = days[-1]
    today_keys = {key for key, per_day in history.items() if as_of in per_day and key in listings}
    groups = group_listings({key: listings[key] for key in today_keys})
    products = []
    for members in groups:
        product = _build_product(members, listings, days, history, as_of)
        if product is not None:
            products.append(product)
    products.sort(
        key=lambda p: (SIGNAL_ORDER[p["signal"]], -(p["discount"] or 0), p["name"])
    )
    counts: dict[str, int] = {}
    for product in products:
        counts[product["signal"]] = counts.get(product["signal"], 0) + 1
    return {
        "meta": {
            "as_of": as_of,
            "demo": is_demo,
            "days": len(days),
            "dates": days,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "sources": {name: info["label"] for name, info in SOURCES.items()},
            "verticals": VERTICALS,
            "signals": SIGNAL_LABELS,
            "signal_counts": counts,
            "profiles": {
                name: {"window": profile.window, "min_days": profile.min_days}
                for name, profile in PROFILES.items()
            },
        },
        "products": products,
    }


def _build_product(
    members: list[str], listings: dict[str, dict], days: list[str], history: History, as_of: str
) -> dict | None:
    # Her gün için üyeler arasındaki en iyi (stokta olan en ucuz) fiyat.
    series: list[tuple[str, float]] = []
    aligned: list[float | None] = []
    for day in days:
        rows = [history[m][day] for m in members if day in history[m]]
        in_stock = [row.price for row in rows if row.in_stock]
        if day == as_of and not in_stock:
            in_stock = [row.price for row in rows]  # bugün stok yoksa son fiyatı göster
        if in_stock:
            best = min(in_stock)
            series.append((day, best))
            aligned.append(best)
        else:
            aligned.append(None)
    if not series or series[-1][0] != as_of:
        return None

    today_rows = {m: history[m][as_of] for m in members}
    any_stock = any(row.in_stock for row in today_rows.values())
    candidates = [m for m in members if today_rows[m].in_stock] or members
    best_key = min(candidates, key=lambda m: today_rows[m].price)
    best_row = today_rows[best_key]
    meta = listings[best_key]
    vertical = meta["vertical"]

    signal = compute_signal(
        series,
        today=as_of,
        in_stock=any_stock,
        profile=PROFILES[vertical],
        low30=best_row.low30 if len(members) == 1 else None,
    )

    price = best_row.price
    list_price = _list_price(best_row)
    per_unit = unit_price(price, meta["name"]) if vertical == "market" else None
    offers = [
        {
            "source": listings[m]["source"],
            "price": today_rows[m].price,
            "list_price": _list_price(today_rows[m]),
            "in_stock": today_rows[m].in_stock,
            "promo": today_rows[m].promo,
            "url": _safe_url(listings[m]["url"]),
        }
        for m in sorted(members, key=lambda m: today_rows[m].price)
    ]
    return {
        "id": _product_id(members),
        "name": meta["name"],
        "brand": "" if fold(meta["brand"]) in _NO_BRAND else meta["brand"],
        "vertical": vertical,
        "category": meta["category"],
        "image": _safe_url(meta.get("image")),
        "price": price,
        "list_price": list_price,
        "discount": round(1 - price / list_price, 4) if list_price else None,
        "unit_price": per_unit[0] if per_unit else None,
        "unit": per_unit[1] if per_unit else None,
        "best": meta["source"],
        "signal": signal.code,
        "reasons": signal.reasons,
        "stats": signal.stats,
        "offers": offers,
        "hist": aligned,
    }


def write_site_data(store: Store, out_dir: Path | str) -> dict[str, dict]:
    """`data.json` (gerçek) ve `demo.json` (sentetik geçmiş) dosyalarını yazar."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    listings = store.load_listings()
    days, history = load_history(store)
    if not days:
        raise SystemExit("Henüz fiyat verisi yok. Önce: python -m albekle fetch")
    real = build_dataset(listings, days, history, is_demo=False)
    demo_days, demo_hist = demo.demo_history(listings, store.load_day(days[-1]), days[-1])
    fake = build_dataset(listings, demo_days, demo_hist, is_demo=True)
    for name, dataset in (("data.json", real), ("demo.json", fake)):
        with open(out / name, "w", encoding="utf-8") as f:
            json.dump(dataset, f, ensure_ascii=False, separators=(",", ":"))
    return {"data": real, "demo": fake}
