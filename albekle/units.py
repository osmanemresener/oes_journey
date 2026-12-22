"""Ürün adından miktarı okuyup birim fiyat hesaplar.

"Sütaş Süzme Yoğurt 750 G"        -> 0.75 kg
"Activia Shot 4 x 80 Ml"          -> 0.32 L
"Kafessiz Yumurta 10'lu 53-62 G"  -> 10 adet
"""

from __future__ import annotations

import re

_NUMBER = r"(\d+(?:[.,]\d+)?)"
_MASS_VOLUME = r"(kg|kilo|gr|g|lt|l|ml|cl)"
_MULTI = re.compile(rf"(\d+)\s*[x×*]\s*{_NUMBER}\s*{_MASS_VOLUME}\b", re.IGNORECASE)
_SINGLE = re.compile(rf"{_NUMBER}\s*{_MASS_VOLUME}\b", re.IGNORECASE)
_RANGE = re.compile(rf"\d+\s*-\s*\d+\s*{_MASS_VOLUME}\b", re.IGNORECASE)
_COUNT = re.compile(
    r"(\d+)\s*(?:['’]?\s*(?:l[iıuü]|l[iıuü]k)\b|adet\b|yaprak\b|rulo\b|tablet\b|kaps[uü]l\b|yıkama\b)",
    re.IGNORECASE,
)

# birim -> (temel birim, çarpan)
_FACTORS = {
    "kg": ("kg", 1.0),
    "kilo": ("kg", 1.0),
    "g": ("kg", 0.001),
    "gr": ("kg", 0.001),
    "l": ("L", 1.0),
    "lt": ("L", 1.0),
    "ml": ("L", 0.001),
    "cl": ("L", 0.01),
}


def _to_float(text: str) -> float:
    return float(text.replace(",", "."))


def _lower(text: str) -> str:
    # Türkçe büyük İ/I küçük harfe doğru çevrilsin.
    return text.replace("İ", "i").replace("I", "ı").lower()


def parse_quantity(name: str) -> tuple[float, str] | None:
    """Ürün adındaki toplam miktarı (miktar, birim) olarak döndürür.

    Birim "kg", "L" ya da "adet" olur. Okunamazsa None.
    """
    text = _lower(name)
    count = _COUNT.search(text)
    # "53-62 G" gibi aralıklar tek ürünün boyunu anlatır, paketin ağırlığını değil.
    without_ranges = _RANGE.sub(" ", text)

    multi = _MULTI.search(without_ranges)
    if multi:
        base, factor = _FACTORS[multi.group(3)]
        return round(int(multi.group(1)) * _to_float(multi.group(2)) * factor, 6), base

    single = _SINGLE.search(without_ranges)
    if single:
        base, factor = _FACTORS[single.group(2)]
        amount = _to_float(single.group(1)) * factor
        if amount > 0:
            return round(amount, 6), base

    if count and int(count.group(1)) > 0:
        return float(count.group(1)), "adet"
    return None


def unit_price(price: float, name: str) -> tuple[float, str] | None:
    """(birim fiyat, birim) döndürür; örn. (186.6, "kg")."""
    quantity = parse_quantity(name)
    if quantity is None or quantity[0] <= 0:
        return None
    amount, unit = quantity
    return round(price / amount, 2), unit
