"""Kaynaklardan gelen verinin ortak biçimi."""

from __future__ import annotations

from dataclasses import dataclass

# Ürün dikeyleri (arayüzdeki sekmeler).
VERTICALS = {
    "market": "Market",
    "teknoloji": "Teknoloji",
    "tekstil": "Tekstil",
    "ev": "Ev & Yaşam",
}


@dataclass
class Offer:
    """Bir kaynağın bir ürün için belirli bir gündeki teklifi."""

    source: str  # "migros", "sok", "lcw"
    source_id: str  # kaynağın kendi ürün kimliği
    name: str
    brand: str
    vertical: str  # VERTICALS anahtarlarından biri
    category: str  # bizim kategori adımız
    url: str
    image: str | None
    price: float  # bugün ödenecek fiyat (TL)
    list_price: float | None  # üstü çizili / liste fiyatı (TL)
    in_stock: bool = True
    promo: str = ""  # kampanya etiketi ("2 Al 1 Öde", "%25 Money Hediye!" ...)
    low30: float | None = None  # mağazanın bildirdiği son 30 günün en düşük fiyatı

    @property
    def key(self) -> str:
        return f"{self.source}:{self.source_id}"
