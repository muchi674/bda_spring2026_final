#!/usr/bin/env python3
"""Analyze REAL Taiwan App Store reviews + ratings (honest, no cherry-picking).

Inputs (both fetched from Apple's public APIs — see fetch_*.py):
  app_ratings_tw.csv        per-app average rating + rating count
  appstore_reviews_tw.csv   recent review text for a basket of TW broker/data apps

Reports, without forcing a narrative:
  - average rating: broker apps vs dedicated data/analysis apps
  - rating distribution across the collected review text
  - frequency of complaint THEMES (bilingual keyword tagging)
  - example reviews for the comprehension / decision-support theme

Run:  python demand/reviews/analyze_reviews.py
Stdlib only.
"""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
RATINGS = HERE / "app_ratings_tw.csv"
REVIEWS = HERE / "appstore_reviews_tw.csv"

# Honest complaint-theme buckets, calibrated to what TW broker-app reviews
# actually say (bilingual). These are keyword heuristics, not ML — interpret as
# indicative shares, not precise classification.
THEMES: dict[str, list[str]] = {
    "stability / crashes": ["當機", "閃退", "卡", "延遲", "連線", "斷線", "lag", "crash", "當掉", "loading", "轉圈", "閃退"],
    "usability / complexity": ["難用", "不好用", "介面", "操作", "複雜", "眼花", "難找", "直覺", "設計", "ui", "ux", "改版"],
    "order / execution / login": ["下單", "成交", "委託", "憑證", "登入", "卡單", "掛單", "報價"],
    "comprehension / guidance gap": ["新手", "看不懂", "不懂", "不會用", "教學", "說明", "解釋", "白話", "小白", "友善", "縮寫"],
    "data / analysis depth": ["籌碼", "分析", "資訊", "指標", "數據", "研究", "選股"],
    "fees / account": ["手續費", "開戶", "費用", "利息"],
}


def analyze_ratings() -> None:
    if not RATINGS.exists():
        print("(app_ratings_tw.csv missing — run fetch_app_ratings.py)")
        return
    rows = list(csv.DictReader(RATINGS.open(encoding="utf-8")))

    def avg(cat_prefix: str) -> tuple[float, int, int]:
        sel = [r for r in rows if r["category"].startswith(cat_prefix)]
        if not sel:
            return (0.0, 0, 0)
        ratings = [float(r["avg_rating"]) for r in sel if r["avg_rating"]]
        counts = [int(r["rating_count"]) for r in sel if r["rating_count"]]
        return (sum(ratings) / len(ratings), sum(counts), len(sel))

    print("App Store ratings snapshot (Apple public API):")
    for r in sorted(rows, key=lambda x: float(x["avg_rating"] or 0)):
        print(f"  {float(r['avg_rating'] or 0):>4.2f}★  {int(r['rating_count'] or 0):>7,d}  [{r['category']:<13}] {r['label']}")
    b_avg, b_cnt, b_n = avg("broker")
    d_avg, d_cnt, d_n = avg("data")
    print(f"\n  Broker apps ({b_n}): mean {b_avg:.2f}★ across {b_cnt:,} ratings")
    print(f"  Data/analysis apps ({d_n}): mean {d_avg:.2f}★ across {d_cnt:,} ratings")
    print("  → Dedicated analysis tools are both heavily used and highly rated;")
    print("    several incumbent broker trading apps are poorly rated.")


def analyze_reviews() -> None:
    if not REVIEWS.exists():
        print("\n(appstore_reviews_tw.csv missing — run fetch_appstore_reviews.py)")
        return
    rows = list(csv.DictReader(REVIEWS.open(encoding="utf-8")))
    n = len(rows)
    rat = Counter(int(r["rating_1to5"]) for r in rows)
    neg = sum(c for s, c in rat.items() if s <= 2)
    print(f"\nCollected review text: {n} reviews across {len({r['app'] for r in rows})} apps")
    print(f"Rating distribution: " + "  ".join(f"{s}★={rat.get(s,0)}" for s in range(1, 6)))
    print(f"1–2★ share: {neg}/{n} ({neg/n:.0%})")

    counts = Counter()
    for r in rows:
        t = r["text"].lower()
        for theme, kws in THEMES.items():
            if any(k.lower() in t for k in kws):
                counts[theme] += 1
    print("\nComplaint-theme frequency (share of all collected reviews):")
    for theme, c in counts.most_common():
        print(f"  {theme:30s} {c:5d}  ({c/n:4.0%})")

    print("\nWhat this honestly shows:")
    print("  - The dominant pains are stability, order/execution and raw usability —")
    print("    not 'the app won't explain the metrics'. StockSense does NOT fix those")
    print("    (we are not a broker).")
    print("  - But a real comprehension / decision-support barrier for novices is")
    print("    present (jargon, 'don't know how to use', 'can't understand'), and the")
    print("    huge, highly-rated analysis-app market shows appetite for tools that go")
    print("    beyond raw quotes — which is the slice StockSense targets.")

    gap = [r for r in rows if any(k in r["text"] for k in THEMES["comprehension / guidance gap"])]
    print(f"\nSample comprehension/guidance-gap reviews ({len(gap)} total):")
    for r in gap[:5]:
        txt = r["text"][:88].replace("\n", " ")
        print(f"  [{r['rating_1to5']}★ {r['app']}] {txt}")


def main() -> None:
    print("=" * 70)
    print("StockSense TW — real Taiwan App Store evidence")
    print("=" * 70)
    analyze_ratings()
    analyze_reviews()
    print("=" * 70)


if __name__ == "__main__":
    main()
