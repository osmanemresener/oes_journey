"""Sinyal kuralları: her kuralın beklenen durumda tetiklendiğini doğrular."""

from datetime import date, timedelta

import pytest

from albekle.signals import AL, BEKLE, NORMAL, STOK_YOK, YENI, Profile, compute_signal, find_dips, tl

TODAY = "2026-12-22"
PROFILE = Profile(window=30)


def series(prices: list[float]) -> list[tuple[str, float]]:
    """Bugünde biten, günde bir fiyatlı geçmiş."""
    last = date.fromisoformat(TODAY)
    n = len(prices)
    return [((last - timedelta(days=n - 1 - i)).isoformat(), p) for i, p in enumerate(prices)]


def signal(prices, **kwargs):
    kwargs.setdefault("profile", PROFILE)
    return compute_signal(series(prices), today=TODAY, **kwargs)


def test_tl_format():
    assert tl(1799.9) == "₺1.799,90"
    assert tl(65) == "₺65,00"


def test_out_of_stock():
    assert signal([100] * 40, in_stock=False).code == STOK_YOK


def test_not_enough_history():
    result = signal([100, 100, 100])
    assert result.code == YENI
    assert "3 günlük" in result.reasons[0]


def test_buy_when_at_window_low_and_below_typical():
    result = signal([100] * 40 + [80])
    assert result.code == AL
    assert result.stats["typical"] == 100


def test_long_running_low_price_is_just_normal():
    # 25 gündür aynı düşük fiyat: artık "olağan fiyat" bu.
    assert signal([100] * 20 + [80] * 25).code == NORMAL


def test_wait_when_above_typical_and_level_seen_before():
    # Fiyat daha önce de 115 olmuş, çoğunlukla 100; şu an yine 115.
    result = signal([115] * 5 + [100] * 40 + [115] * 3)
    assert result.code == BEKLE
    assert "üstünde" in result.reasons[0]


def test_price_hike_is_not_wait():
    # Daha önce hiç görülmemiş seviye: zam. Beklemek işe yaramaz.
    result = signal([100] * 40 + [120] * 5)
    assert result.code == NORMAL
    assert result.stats["zam"] == pytest.approx(0.2)
    assert "zamlı" in result.reasons[0]


def test_fresh_hike_is_flagged_as_uncertain():
    result = signal([100] * 40 + [120])
    assert result.code == NORMAL
    assert "yeni arttı" in result.reasons[0]


def test_wait_for_recurring_promo():
    # 100 TL'lik ürün her 20 günde bir 5 gün 80 TL oluyor; son indirim 8 gün önce bitti.
    cycle = [100] * 15 + [80] * 5
    result = signal(cycle * 4 + [100] * 8)
    assert result.code == BEKLE
    assert "indirime girdi" in result.reasons[0]
    assert result.stats["dips"] >= 2


def test_buy_during_recurring_promo():
    cycle = [100] * 15 + [80] * 5
    assert signal(cycle * 4 + [100] * 15 + [80] * 2).code == AL


def test_stable_price_is_normal():
    result = signal([100] * 60)
    assert result.code == NORMAL
    assert "olağan aralıkta" in result.reasons[0]


def test_single_old_promo_does_not_trigger_wait():
    assert signal([100] * 30 + [80] * 5 + [100] * 40).code == NORMAL


def test_find_dips_counts_episodes():
    cycle = [100] * 15 + [80] * 5
    dips = find_dips(series(cycle * 3 + [100] * 5), PROFILE)
    assert len(dips) == 3
    assert dips[0]["depth"] == pytest.approx(0.2)


def test_hike_does_not_create_fake_dips():
    # Zamdan önceki ucuz günler "indirim" sayılmamalı.
    assert find_dips(series([100] * 40 + [130] * 20), PROFILE) == []


def test_gaps_in_history_are_tolerated():
    history = [(d, p) for i, (d, p) in enumerate(series([100] * 40 + [80])) if i % 3 != 1 or i == 40]
    assert compute_signal(history, today=TODAY, profile=PROFILE).code == AL


def test_last_day_must_be_today():
    with pytest.raises(ValueError):
        compute_signal(series([100] * 10)[:-1], today=TODAY, profile=PROFILE)


# --- erken sinyal: mağazanın bildirdiği 30 günlük en düşük fiyat ---


def test_no_early_buy_from_reported_low_alone():
    # 30 günün en düşüğünde ve indirimli, ama ay boyunca bu fiyatta kalmış olabilir.
    result = signal([899.99], low30=899.99)
    assert result.code == NORMAL
    assert "en düşüğüyle aynı" in result.reasons[0]


def test_early_wait_from_reported_low():
    result = signal([1799.99], low30=1619.99)
    assert result.code == BEKLE
    assert "%11 daha pahalı" in result.reasons[0]


def test_reported_low_tightens_the_window_low():
    # Kendi 10 günlük kaydımızda en düşük 100, ama mağaza 30 günde 80 gördüğünü söylüyor.
    assert signal([110] * 9 + [100], low30=80.0).code != AL
