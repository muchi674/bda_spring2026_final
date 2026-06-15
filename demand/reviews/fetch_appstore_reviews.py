#!/usr/bin/env python3
"""Fetch REAL App Store reviews for Taiwan broker / investing apps.

Uses Apple's public customer-reviews RSS feed (no auth, no HTML scraping — within
Apple's terms):
    https://itunes.apple.com/tw/rss/customerreviews/page={n}/id={app_id}/sortBy=mostRecent/json

By default it reproduces the committed basket (`appstore_reviews_tw.csv`) used by
analyze_reviews.py. You can also point it at a single app id.

Examples:
    python demand/reviews/fetch_appstore_reviews.py                 # refresh the TW basket
    python demand/reviews/fetch_appstore_reviews.py --app-id 1551600164 --out one.csv

Requires: requests (a project dependency).
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

# (App Store id, label) — the basket analyzed in the report. Mostly broker
# trading apps (where usability/comprehension complaints live) plus 富果.
BASKET = [
    ("1551600164", "永豐金大戶投"),
    ("363720354", "富邦e點通"),
    ("688133470", "富邦Online"),
    ("1228503534", "國泰證券"),
    ("1523430307", "玉山E-Trader"),
    ("1469014227", "群益行動贏家"),
    ("1473914290", "凱基隨身e策略"),
    ("1542310263", "富果Fugle"),
]


def fetch_one(app_id: str, label: str, country: str, pages: int) -> list[dict]:
    import requests

    rows = []
    for page in range(1, pages + 1):
        url = (
            f"https://itunes.apple.com/{country}/rss/customerreviews/"
            f"page={page}/id={app_id}/sortBy=mostRecent/json"
        )
        try:
            resp = requests.get(url, timeout=20)
            resp.raise_for_status()
            entries = resp.json().get("feed", {}).get("entry", [])
        except Exception as exc:  # noqa: BLE001
            print(f"  ! {label} page {page}: {exc}", file=sys.stderr)
            break
        if not entries:
            break
        for e in entries:
            if "im:rating" not in e:  # first entry is app metadata
                continue
            rows.append(
                {
                    "id": e.get("id", {}).get("label", ""),
                    "app": label,
                    "source": f"AppStore_{country.upper()}",
                    "rating_1to5": e["im:rating"]["label"],
                    "text": e.get("content", {}).get("label", "").replace("\n", " ").strip(),
                }
            )
        time.sleep(0.3)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Fetch real App Store reviews (public RSS).")
    ap.add_argument("--app-id", help="single app id (default: the committed TW basket)")
    ap.add_argument("--label", default="app")
    ap.add_argument("--country", default="tw")
    ap.add_argument("--pages", type=int, default=8)
    ap.add_argument("--out", type=Path, default=HERE / "appstore_reviews_tw.csv")
    args = ap.parse_args()

    rows: list[dict] = []
    if args.app_id:
        rows = fetch_one(args.app_id, args.label, args.country, args.pages)
        print(f"{args.label}: {len(rows)} reviews")
    else:
        for app_id, label in BASKET:
            got = fetch_one(app_id, label, args.country, args.pages)
            rows.extend(got)
            print(f"{label}: {len(got)} reviews")

    if not rows:
        print("No reviews fetched.", file=sys.stderr)
        sys.exit(1)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "app", "source", "rating_1to5", "text"])
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} reviews to {args.out}")


if __name__ == "__main__":
    main()
