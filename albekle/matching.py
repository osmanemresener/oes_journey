"""Aynı ürünü farklı kaynaklarda eşleştirme.

Kaynaklar barkod vermiyor, o yüzden ada bakıyoruz. Yanlış eşleşme yanlış
tavsiye demek olduğundan temkinliyiz: ad, miktar ayrı tutularak
sadeleştirilir ve iki ürün ancak kelime kümeleri birebir aynıysa eşleşir.
"""

from __future__ import annotations

import re

from .units import parse_quantity

_FOLD = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_SIZE = re.compile(
    r"(\d+\s*[x×*]\s*)?\d+(?:[.,]\d+)?\s*(kg|kilo|gr|g|lt|l|ml|cl)\b", re.IGNORECASE
)
_NON_WORD = re.compile(r"[^a-z0-9]+")


def fold(text: str) -> str:
    """Küçük harfe çevirir, Türkçe karakterleri sadeleştirir."""
    return text.replace("İ", "i").replace("I", "ı").lower().translate(_FOLD)


def match_key(name: str) -> str | None:
    """Eşleştirme anahtarı; miktarı okunamayan ürünler eşleştirilmez."""
    quantity = parse_quantity(name)
    if quantity is None:
        return None
    amount, unit = quantity
    words = _NON_WORD.sub(" ", fold(_SIZE.sub(" ", name))).split()
    if len(words) < 2:
        return None
    return " ".join(sorted(set(words))) + f" | {amount:g} {unit}"


def group_listings(listings: dict[str, dict]) -> list[list[str]]:
    """Listeleme anahtarlarını ürün gruplarına ayırır.

    Bir grupta her kaynaktan en fazla bir ürün olur. Aynı kaynakta aynı
    anahtara düşen birden çok ürün varsa belirsizlik var demektir; o
    anahtar hiç eşleştirilmez.
    """
    by_key: dict[str, list[str]] = {}
    groups: list[list[str]] = []
    for listing_key in sorted(listings):
        meta = listings[listing_key]
        key = match_key(meta["name"]) if meta["vertical"] == "market" else None
        if key is None:
            groups.append([listing_key])
        else:
            by_key.setdefault(key, []).append(listing_key)
    for members in by_key.values():
        sources = [listings[m]["source"] for m in members]
        if len(members) > 1 and len(set(sources)) == len(sources):
            groups.append(members)
        else:
            groups.extend([m] for m in members)
    return groups
