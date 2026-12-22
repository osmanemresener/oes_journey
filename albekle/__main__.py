"""Komut satırı: python -m albekle <fetch|build|serve>"""

from __future__ import annotations

import argparse
import functools
import http.server
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .build import write_site_data
from .catalog import CATALOG
from .http import FetchError, PoliteSession
from .models import Offer
from .signals import SIGNAL_LABELS
from .sources import SOURCES
from .store import Store


def today_in_turkey() -> str:
    return datetime.now(ZoneInfo("Europe/Istanbul")).date().isoformat()


def cmd_fetch(args: argparse.Namespace) -> int:
    wanted = args.source.split(",") if args.source else list(SOURCES)
    unknown = [name for name in wanted if name not in SOURCES]
    if unknown:
        print(f"Bilinmeyen kaynak: {', '.join(unknown)}", file=sys.stderr)
        return 2
    store = Store(args.data)
    session = PoliteSession(delay=args.delay)
    saved_sources = 0
    for name in wanted:
        module = SOURCES[name]["module"]
        offers: dict[str, Offer] = {}
        failed = 0
        specs = [spec for spec in CATALOG if spec.source == name]
        for spec in specs:
            try:
                found = module.fetch_category(session, spec)
            except (FetchError, ValueError) as error:
                failed += 1
                print(f"  ! {name} / {spec.category}: {error}", file=sys.stderr)
                continue
            for offer in found:
                offers.setdefault(offer.key, offer)
            print(f"  {name} / {spec.category}: {len(found)} ürün")
        if offers:
            store.save_offers(args.date, name, list(offers.values()))
            saved_sources += 1
        print(
            f"{SOURCES[name]['label']}: {len(offers)} ürün kaydedildi, "
            f"{failed}/{len(specs)} kategori okunamadı"
        )
    print(f"Toplam {session.requests_made} istek atıldı. Gün: {args.date}")
    return 0 if saved_sources else 1


def cmd_build(args: argparse.Namespace) -> int:
    datasets = write_site_data(Store(args.data), args.out)
    for name, dataset in datasets.items():
        meta = dataset["meta"]
        counts = ", ".join(
            f"{SIGNAL_LABELS[code]}: {count}"
            for code, count in sorted(meta["signal_counts"].items())
        )
        print(
            f"{name}.json: {len(dataset['products'])} ürün, {meta['days']} gün "
            f"({meta['dates'][0]} → {meta['as_of']}). {counts}"
        )
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=args.out)
    with http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"http://127.0.0.1:{args.port} adresinde yayında (durdurmak için Ctrl+C)")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="albekle", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    fetch = sub.add_parser("fetch", help="bugünün fiyatlarını kaynaklardan çek")
    fetch.add_argument("--source", help="virgülle ayrılmış kaynaklar (varsayılan: hepsi)")
    fetch.add_argument("--data", default="data", help="veri klasörü")
    fetch.add_argument("--date", default=today_in_turkey(), help="kayıt günü (YYYY-AA-GG)")
    fetch.add_argument("--delay", type=float, default=1.5, help="istekler arası saniye")
    fetch.set_defaults(func=cmd_fetch)

    build = sub.add_parser("build", help="arayüzün okuduğu JSON dosyalarını üret")
    build.add_argument("--data", default="data", help="veri klasörü")
    build.add_argument("--out", default="site", help="site klasörü")
    build.set_defaults(func=cmd_build)

    serve = sub.add_parser("serve", help="siteyi yerelde yayınla")
    serve.add_argument("--out", default=str(Path("site")), help="site klasörü")
    serve.add_argument("--port", type=int, default=8000)
    serve.set_defaults(func=cmd_serve)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
