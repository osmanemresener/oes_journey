"""Verinin diskteki hali.

- `data/listings/<kaynak>.jsonl`: ürünlerin değişmeyen bilgileri (ad, marka,
  bağlantı ...). Anahtara göre sıralı, satır başına bir ürün.
- `data/prices/<YYYY-AA-GG>.csv`: o günün fiyatları. Satır başına bir teklif.

Düz metin dosyaları git ile iyi geçinir: her gün küçük bir dosya eklenir.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

from .models import Offer

PRICE_FIELDS = ["key", "price", "list_price", "in_stock", "low30", "promo"]
LISTING_FIELDS = ["source_id", "name", "brand", "vertical", "category", "url", "image"]


@dataclass
class PriceRow:
    price: float
    list_price: float | None
    in_stock: bool
    low30: float | None
    promo: str


def _num(value: float | None) -> str:
    return "" if value is None else f"{value:.2f}"


def _float(text: str) -> float | None:
    return float(text) if text else None


class Store:
    def __init__(self, root: Path | str = "data"):
        self.root = Path(root)
        self.listings_dir = self.root / "listings"
        self.prices_dir = self.root / "prices"

    # --- yazma ---------------------------------------------------------

    def save_offers(self, day: str, source: str, offers: list[Offer]) -> None:
        """Bir kaynağın bir güne ait tekliflerini kaydeder (aynı gün tekrar
        çalıştırılırsa o kaynağın satırlarını yeniler)."""
        self._merge_listings(source, offers)
        rows = {
            key: row
            for key, row in self._read_price_rows(day).items()
            if not key.startswith(f"{source}:")
        }
        for offer in offers:
            rows[offer.key] = {
                "key": offer.key,
                "price": _num(offer.price),
                "list_price": _num(offer.list_price),
                "in_stock": "1" if offer.in_stock else "0",
                "low30": _num(offer.low30),
                "promo": offer.promo,
            }
        self.prices_dir.mkdir(parents=True, exist_ok=True)
        with open(self.prices_dir / f"{day}.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=PRICE_FIELDS, lineterminator="\n")
            writer.writeheader()
            for key in sorted(rows):
                writer.writerow(rows[key])

    def _merge_listings(self, source: str, offers: list[Offer]) -> None:
        listings = {
            key: meta for key, meta in self.load_listings().items() if meta["source"] == source
        }
        for offer in offers:
            listings[offer.key] = {
                "source": source,
                **{field: getattr(offer, field) for field in LISTING_FIELDS},
            }
        self.listings_dir.mkdir(parents=True, exist_ok=True)
        with open(self.listings_dir / f"{source}.jsonl", "w", encoding="utf-8") as f:
            for key in sorted(listings):
                meta = listings[key]
                row = {field: meta[field] for field in LISTING_FIELDS}
                f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    # --- okuma ---------------------------------------------------------

    def load_listings(self) -> dict[str, dict]:
        listings: dict[str, dict] = {}
        if not self.listings_dir.is_dir():
            return listings
        for path in sorted(self.listings_dir.glob("*.jsonl")):
            source = path.stem
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        row = json.loads(line)
                        listings[f"{source}:{row['source_id']}"] = {"source": source, **row}
        return listings

    def days(self) -> list[str]:
        if not self.prices_dir.is_dir():
            return []
        return sorted(path.stem for path in self.prices_dir.glob("*.csv"))

    def _read_price_rows(self, day: str) -> dict[str, dict]:
        path = self.prices_dir / f"{day}.csv"
        if not path.exists():
            return {}
        with open(path, newline="", encoding="utf-8") as f:
            return {row["key"]: row for row in csv.DictReader(f)}

    def load_day(self, day: str) -> dict[str, PriceRow]:
        return {
            key: PriceRow(
                price=float(row["price"]),
                list_price=_float(row["list_price"]),
                in_stock=row["in_stock"] == "1",
                low30=_float(row["low30"]),
                promo=row.get("promo", ""),
            )
            for key, row in self._read_price_rows(day).items()
        }
