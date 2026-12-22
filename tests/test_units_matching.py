import pytest

from albekle.matching import fold, group_listings, match_key
from albekle.units import parse_quantity, unit_price


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Sütaş Süzme Yoğurt 750 G", (0.75, "kg")),
        ("İçim Rahat Laktozsuz Yoğurt 750G", (0.75, "kg")),
        ("Mis Pastörize Doğal İçme Sütü 1 L", (1.0, "L")),
        ("Coca-Cola 2,5 L", (2.5, "L")),
        ("Activia Shot X2 Probiyotik 4 x 80 Ml", (0.32, "L")),
        ("Pınar Süt 6x200 ml", (1.2, "L")),
        ("Tire Süt Kaymaklı Yoğurt 1500 G", (1.5, "kg")),
        ("M Life Kafessiz M Boy Tavuk Yumurtası 10'lu 53-62 G", (10.0, "adet")),
        ("Selpak Tuvalet Kağıdı 32'li", (32.0, "adet")),
        ("Fairy Bulaşık Tableti 60 Adet", (60.0, "adet")),
        ("Patates Dökme Kg", None),
        ("Erkek Sweatshirt", None),
    ],
)
def test_parse_quantity(name, expected):
    assert parse_quantity(name) == expected


def test_unit_price():
    assert unit_price(139.95, "Sütaş Süzme Yoğurt 750 G") == (186.6, "kg")
    assert unit_price(50, "Bilinmeyen Ürün") is None


def test_fold_turkish_letters():
    assert fold("IŞIK İÇİN Çağ") == "isik icin cag"


def test_match_key_ignores_case_spacing_and_word_order():
    a = match_key("Sütaş Kaymaksız Yoğurt 200 g")
    b = match_key("SÜTAŞ Yoğurt Kaymaksız 200G")
    assert a is not None and a == b


def test_match_key_keeps_different_products_apart():
    assert match_key("Sütaş Kaymaksız Yoğurt 200 g") != match_key("Sütaş Kaymaklı Yoğurt 200 g")
    assert match_key("Sütaş Kaymaksız Yoğurt 200 g") != match_key("Sütaş Kaymaksız Yoğurt 500 g")
    assert match_key("Ülker Gofret 36 g") != match_key("Ülker Gofret Fındıklı 36 g")
    assert match_key("Erkek Sweatshirt") is None


def _listing(source, name, vertical="market"):
    return {"source": source, "name": name, "vertical": vertical}


def test_group_listings():
    listings = {
        "migros:1": _listing("migros", "Sütaş Kaymaksız Yoğurt 200 G"),
        "sok:9": _listing("sok", "Sütaş Kaymaksız Yoğurt 200 g"),
        "migros:2": _listing("migros", "Pınar Süt 1 L"),
        # Aynı kaynakta aynı ad iki kez: belirsiz, eşleştirilmez.
        "migros:3": _listing("migros", "Eti Burçak 131 G"),
        "migros:4": _listing("migros", "Eti Burçak 131 g"),
        "sok:5": _listing("sok", "Eti Burçak 131 g"),
        # Market dışı ürünler ada göre eşleştirilmez.
        "migros:6": _listing("migros", "Kablo 1 L", "teknoloji"),
        "sok:7": _listing("sok", "Kablo 1 L", "teknoloji"),
    }
    groups = sorted(sorted(group) for group in group_listings(listings))
    assert ["migros:1", "sok:9"] in groups
    assert len(groups) == 7
    assert sum(len(group) for group in groups) == len(listings)
