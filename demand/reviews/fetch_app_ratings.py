#!/usr/bin/env python3
"""Snapshot real App Store ratings for major Taiwan broker / investing apps.

Uses Apple's public iTunes Lookup API (no auth, ToS-safe):
    https://itunes.apple.com/lookup?id=<id>&country=tw

The average rating and rating COUNT are public, citable evidence of how the
market receives these apps. Run:  python demand/reviews/fetch_app_ratings.py
Output: demand/reviews/app_ratings_tw.csv
"""
from __future__ import annotations

import csv
from pathlib import Path

import requests

OUT = Path(__file__).resolve().parent / "app_ratings_tw.csv"

# (App Store id, our label, category) — the basket we analyze.
APPS = [
    ("1551600164", "永豐金證券大戶投", "broker"),
    ("363720354", "富邦e點通", "broker"),
    ("688133470", "富邦Online", "broker"),
    ("1228503534", "國泰證券", "broker"),
    ("1523430307", "玉山E-Trader", "broker"),
    ("1469014227", "群益行動贏家", "broker"),
    ("1473914290", "凱基隨身e策略", "broker"),
    ("981360113", "股市籌碼K線 (CMoney)", "data/analysis"),
    ("352743563", "三竹股市", "data/analysis"),
    ("1436949175", "股市爆料同學會 (CMoney)", "community"),
    ("1542310263", "富果 Fugle", "data/broker"),
]


def main() -> None:
    rows = []
    for app_id, label, category in APPS:
        try:
            r = requests.get(
                "https://itunes.apple.com/lookup",
                params={"id": app_id, "country": "tw"},
                timeout=20,
            )
            results = r.json().get("results", [])
            if not results:
                print(f"  ! {label}: not found")
                continue
            a = results[0]
            rows.append(
                {
                    "app_id": app_id,
                    "label": label,
                    "category": category,
                    "track_name": a.get("trackName"),
                    "avg_rating": a.get("averageUserRating"),
                    "rating_count": a.get("userRatingCount"),
                    "price": a.get("formattedPrice"),
                }
            )
            print(f"  ok {label}: {a.get('averageUserRating')}★ ({a.get('userRatingCount')} ratings)")
        except Exception as exc:  # noqa: BLE001
            print(f"  ! {label}: {exc}")
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["app_id", "label", "category", "track_name", "avg_rating", "rating_count", "price"],
        )
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {OUT} ({len(rows)} apps)")


if __name__ == "__main__":
    main()
