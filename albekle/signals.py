"""Al / Bekle / Normal sinyali.

Türkiye'ye göre kurulmuştur: yüksek enflasyonda "tüm zamanların en düşük
fiyatı" geri gelmez, o yüzden kısa bir pencereye bakıyoruz ve kalıcı zammı
geçici pahalılıktan ayırıyoruz.

Kurallar (sırayla):

1. STOK YOK  : ürün bugün satışta değil.
2. YENİ      : pencerede yeterli gün yok. Mağaza "son 30 günün en düşük
               fiyatını" bildiriyorsa (LC Waikiki) ve bugünkü fiyat onun
               üstündeyse erken BEKLE verilir; erken AL verilmez.
3. AL        : fiyat pencerenin en düşüğüne yakın VE olağan fiyatın altında.
4. ZAM       : fiyat, son 90 günde hiç görülmemiş bir seviyeye çıkmış.
               Beklemek işe yaramaz; sinyal NORMAL olur, not düşülür.
5. BEKLE     : fiyat olağan seviyenin üstünde, ya da ürün düzenli aralıklarla
               indirime giriyor ve şu an indirimde değil.
6. NORMAL    : hiçbiri.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from statistics import median

AL, BEKLE, NORMAL, YENI, STOK_YOK = "al", "bekle", "normal", "yeni", "stok_yok"

SIGNAL_LABELS = {
    AL: "Al",
    BEKLE: "Bekle",
    NORMAL: "Normal",
    YENI: "Veri toplanıyor",
    STOK_YOK: "Stokta yok",
}


@dataclass(frozen=True)
class Profile:
    """Bir dikeyin sinyal ayarları."""

    window: int  # "olağan fiyat" kaç günlük geçmişten hesaplanır
    min_days: int = 7  # sinyal için pencerede gereken en az gün
    lookback: int = 90  # zam ve indirim döngüsü için bakılan süre
    near_low: float = 0.03  # en düşüğe yakınlık payı
    below_typical: float = 0.05  # AL için olağan fiyatın altında olma payı
    above_typical: float = 0.05  # BEKLE için olağan fiyatın üstünde olma payı
    dip_depth: float = 0.08  # indirim sayılması için gereken düşüş
    dip_reference_days: int = 14  # indirim, son kaç günün en yükseğine göre ölçülür
    max_dip_gap: int = 30  # indirimler arası ortalama süre en fazla kaç gün olursa beklenir


# Market ürünlerinde fiyat hızlı değişir, pencere kısa. Teknoloji ve tekstilde
# kampanya dönemleri daha seyrek olduğundan pencere uzun.
PROFILES = {
    "market": Profile(window=30),
    "teknoloji": Profile(window=60, max_dip_gap=45),
    "tekstil": Profile(window=60, max_dip_gap=45),
    "ev": Profile(window=45, max_dip_gap=45),
}


@dataclass
class Signal:
    code: str
    reasons: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    @property
    def label(self) -> str:
        return SIGNAL_LABELS[self.code]


def tl(value: float) -> str:
    """1799.9 -> '₺1.799,90'"""
    whole, cents = f"{value:,.2f}".split(".")
    return f"₺{whole.replace(',', '.')},{cents}"


def pct(ratio: float) -> str:
    return f"%{abs(ratio) * 100:.0f}"


def _days_between(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def find_dips(history: list[tuple[str, float]], profile: Profile) -> list[dict]:
    """Geçmişteki indirim dönemlerini bulur.

    Bir gün, kendinden önceki `dip_reference_days` günün en yüksek fiyatının
    en az `dip_depth` altındaysa indirim günüdür. Art arda gelen indirim
    günleri tek dönem sayılır.
    """
    dips: list[dict] = []
    current: dict | None = None
    for index, (day, price) in enumerate(history):
        earlier = [
            p
            for d, p in history[:index]
            if _days_between(d, day) <= profile.dip_reference_days
        ]
        reference = max(earlier) if earlier else None
        is_dip = reference is not None and price <= reference * (1 - profile.dip_depth)
        if is_dip:
            depth = 1 - price / reference
            if current is None:
                current = {"start": day, "end": day, "depth": depth}
                dips.append(current)
            else:
                current["end"] = day
                current["depth"] = max(current["depth"], depth)
        else:
            current = None
    return dips


def compute_signal(
    history: list[tuple[str, float]],
    *,
    today: str,
    in_stock: bool = True,
    profile: Profile,
    low30: float | None = None,
) -> Signal:
    """`history`: (gün, fiyat) çiftleri, eskiden yeniye; son eleman bugündür."""
    if not history or history[-1][0] != today:
        raise ValueError("geçmişin son günü bugün olmalı")
    current = history[-1][1]
    if not in_stock:
        return Signal(STOK_YOK, ["Ürün bugün satışta görünmüyor."], {"n": len(history)})

    recent = [(d, p) for d, p in history if _days_between(d, today) < profile.lookback]
    window = [p for d, p in recent if _days_between(d, today) < profile.window]
    first_day, first_price = recent[0]
    stats: dict = {
        "n": len(window),
        "low": min(window),
        "high": max(window),
        "typical": round(median(window), 2),
        "window": profile.window,
    }
    if len(recent) >= profile.min_days and first_price > 0:
        stats["change"] = round(current / first_price - 1, 4)
        stats["change_days"] = _days_between(first_day, today)

    # 2. Yeterli geçmiş yok.
    if len(window) < profile.min_days:
        return _early_signal(current, len(window), profile, low30, stats)

    low = min(window + ([low30] if low30 else []))
    typical = median(window)
    stats["low"] = low

    # 3. AL: pencerenin en düşüğüne yakın ve olağan fiyatın altında.
    if current <= low * (1 + profile.near_low) and current <= typical * (
        1 - profile.below_typical
    ):
        return Signal(
            AL,
            [
                f"Son {profile.window} günün en düşük fiyatına yakın ({tl(low)}).",
                f"Olağan fiyatın ({tl(typical)}) {pct(1 - current / typical)} altında.",
            ],
            stats,
        )

    # 4. ZAM: bugünkü seviye son 90 günde daha önce hiç görülmemiş.
    run_start = len(recent) - 1
    while run_start > 0 and abs(recent[run_start - 1][1] - current) <= current * 0.02:
        run_start -= 1
    before_run = [p for _, p in recent[:run_start]]
    if before_run and current > max(before_run) * 1.02:
        run_days = _days_between(recent[run_start][0], today) + 1
        rise = current / before_run[-1] - 1
        stats["zam"] = round(rise, 4)
        if run_days >= 3:
            reason = (
                f"Fiyat {run_days} gündür {tl(current)}; öncesine göre {pct(rise)} zamlı. "
                "Eski fiyatın dönmesi beklenmez."
            )
        else:
            reason = (
                f"Fiyat yeni arttı ({pct(rise)}). Kalıcı zam mı, geçici mi henüz belli değil."
            )
        return Signal(NORMAL, [reason], stats)

    # 5a. BEKLE: olağan seviyenin üstünde.
    if current >= typical * (1 + profile.above_typical):
        return Signal(
            BEKLE,
            [
                f"Olağan fiyatın ({tl(typical)}) {pct(current / typical - 1)} üstünde.",
                f"Son {profile.window} günde çoğunlukla daha ucuzdu.",
            ],
            stats,
        )

    # 5b. BEKLE: düzenli indirime giren ürün, şu an indirimde değil.
    dips = find_dips(recent, profile)
    finished = [dip for dip in dips if dip["end"] != today]
    if len(finished) >= 2 and len(finished) == len(dips):
        gaps = [
            _days_between(a["start"], b["start"]) for a, b in zip(finished, finished[1:])
        ]
        average_gap = sum(gaps) / len(gaps)
        depth = median(dip["depth"] for dip in finished)
        stats["dips"] = len(finished)
        if average_gap <= profile.max_dip_gap:
            since = _days_between(finished[-1]["end"], today)
            return Signal(
                BEKLE,
                [
                    f"Son {profile.lookback} günde {len(finished)} kez indirime girdi "
                    f"(ortalama {pct(depth)}).",
                    f"İndirimler ortalama {average_gap:.0f} günde bir geliyor; "
                    f"sonuncusu {since} gün önce bitti.",
                ],
                stats,
            )

    # 6. NORMAL
    return Signal(
        NORMAL,
        [f"Fiyat olağan aralıkta ({tl(stats['low'])} – {tl(stats['high'])})."],
        stats,
    )


def _early_signal(
    current: float,
    days: int,
    profile: Profile,
    low30: float | None,
    stats: dict,
) -> Signal:
    """Kendi geçmişimiz yetersizken mağazanın bildirdiği 30 günlük en düşük
    fiyata dayanan sinyal: yalnızca BEKLE ya da NORMAL."""
    waiting = f"Kendi kaydımız {days} günlük; tam sinyal için {profile.min_days} gün gerekiyor."
    if not low30:
        return Signal(YENI, [waiting], stats)
    stats["low"] = min(stats["low"], low30)
    if current >= low30 * (1 + profile.above_typical):
        return Signal(
            BEKLE,
            [
                f"Mağazaya göre son 30 günde {tl(low30)} oldu; "
                f"şu an {pct(current / low30 - 1)} daha pahalı.",
                waiting,
            ],
            stats,
        )
    # Fiyat 30 günün en düşüğünde, ama ne kadar süredir bu fiyatta olduğunu
    # bilmiyoruz: ay boyunca aynı kalmış olabilir. Bu yüzden erken AL verilmez.
    return Signal(
        NORMAL,
        ["Fiyat, mağazanın bildirdiği son 30 günün en düşüğüyle aynı seviyede.", waiting],
        stats,
    )
