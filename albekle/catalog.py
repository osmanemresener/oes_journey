"""Hangi kaynaktan hangi kategorilerin izleneceği.

Her satır: kaynak, kaynağın kendi kategori referansı, bizim dikey ve kategori
adımız, kaç sayfa okunacağı. Sayfa sayısını küçük tutuyoruz: prototip günde
toplam ~90 istek atar.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CategorySpec:
    source: str
    ref: str
    vertical: str
    category: str
    pages: int


def _migros(category_id: int, vertical: str, category: str, pages: int) -> CategorySpec:
    return CategorySpec("migros", str(category_id), vertical, category, pages)


def _sok(path: str, vertical: str, category: str, pages: int) -> CategorySpec:
    return CategorySpec("sok", path, vertical, category, pages)


def _lcw(path: str, category: str, pages: int = 1) -> CategorySpec:
    return CategorySpec("lcw", path, "tekstil", category, pages)


CATALOG: list[CategorySpec] = [
    # Migros Sanal Market (sayfa başına 30 ürün). Referans: kategori numarası.
    _migros(4, "market", "Süt & Kahvaltılık", 4),
    _migros(5, "market", "Temel Gıda", 4),
    _migros(6, "market", "İçecek", 3),
    _migros(70651, "market", "Atıştırmalık", 3),
    _migros(7, "market", "Deterjan & Temizlik", 3),
    _migros(8, "market", "Kişisel Bakım", 3),
    _migros(141, "market", "Kağıt Ürünleri", 2),
    _migros(9, "market", "Bebek", 2),
    _migros(1317, "teknoloji", "Telefon & Aksesuar", 2),
    _migros(1315, "teknoloji", "Bilgisayar & Aksesuar", 2),
    _migros(1316, "teknoloji", "Görüntü & Ses", 2),
    _migros(1314, "teknoloji", "Elektrikli Ev Aletleri", 2),
    _migros(1313, "teknoloji", "Beyaz Eşya", 2),
    _migros(1291, "tekstil", "Ev Tekstili", 2),
    _migros(1288, "tekstil", "Giyim", 2),
    _migros(159, "ev", "Mutfak Eşyaları", 2),
    # Şok Market (sayfa başına 20 ürün). Referans: kategori sayfasının yolu.
    _sok("sut-ve-sut-urunleri-c-460", "market", "Süt & Kahvaltılık", 4),
    _sok("kahvaltilik-c-890", "market", "Süt & Kahvaltılık", 3),
    _sok("yemeklik-malzemeler-c-1770", "market", "Temel Gıda", 5),
    _sok("icecek-c-20505", "market", "İçecek", 4),
    _sok("atistirmaliklar-c-20376", "market", "Atıştırmalık", 4),
    _sok("temizlik-c-20647", "market", "Deterjan & Temizlik", 4),
    _sok("kisisel-bakim-ve-kozmetik-c-20395", "market", "Kişisel Bakım", 4),
    _sok("kagit-urunler-c-20875", "market", "Kağıt Ürünleri", 2),
    _sok("anne-bebek-ve-cocuk-c-20634", "market", "Bebek", 2),
    _sok("elektronik-c-22769", "teknoloji", "Elektronik", 3),
    _sok("giyim-ve-ayakkabi-ve-aksesuar-c-20886", "tekstil", "Giyim", 3),
    _sok("ev-ve-yasam-c-20898", "ev", "Ev & Yaşam", 3),
    # LC Waikiki (sayfa başına 104 ürün). Referans: kategori sayfasının yolu.
    _lcw("elbise-t-149", "Kadın Elbise"),
    _lcw("kadin-kazak-t-202", "Kadın Kazak"),
    _lcw("kadin-jean-t-196", "Kadın Jean"),
    _lcw("kadin-dis-giyim-t-9867", "Kadın Dış Giyim"),
    _lcw("erkek-sweatshirt-t-300", "Erkek Sweatshirt"),
    _lcw("erkek-jean-t-194", "Erkek Jean"),
    _lcw("erkek-gomlek-t-158", "Erkek Gömlek"),
    _lcw("erkek-dis-giyim-t-1005", "Erkek Dış Giyim"),
    _lcw("havlu-t-217", "Havlu"),
]
