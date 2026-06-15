#!/usr/bin/env python3
"""Competitor pricing benchmark from VERIFIED, cited prices.

Reads competitors.csv (each priced row carries a source_url + access_date that
was checked against the vendor's own page during the demand research). Reports
the willingness-to-pay band and StockSense's positioning. Rows without a
verified price are listed as context but excluded from the price band.

Run:  python demand/competitors/pricing_benchmark.py
Stdlib only.
"""
from __future__ import annotations

import csv
from pathlib import Path

CSV = Path(__file__).resolve().parent / "competitors.csv"


def main() -> None:
    rows = list(csv.DictReader(CSV.open(encoding="utf-8")))
    verified = [r for r in rows if r["verified"].strip().lower() == "yes"]
    priced = [r for r in verified if r["monthly_twd_low"] and float(r["monthly_twd_low"]) > 0]
    unverified = [r for r in rows if r["verified"].strip().lower() != "yes"]

    print("=" * 70)
    print("StockSense TW — competitor pricing benchmark (verified, cited)")
    print("=" * 70)
    print("Verified pricing (checked against each vendor's own page, 2026-06-15):")
    for r in priced:
        print(f"  • {r['name']}")
        print(f"      {r['pricing_note']}")
        print(f"      source: {r['source_url']}")

    tw_lows = [float(r["monthly_twd_low"]) for r in priced if "tradingview" not in r["name"].lower()]
    tw_highs = [float(r["monthly_twd_high"]) for r in priced if "tradingview" not in r["name"].lower()]
    if tw_lows:
        print(f"\nTW-native 'serious tool' monthly band: ~NT${int(min(tw_lows))}–{int(max(tw_highs))}/mo")
        print("  (CMoney chips analytics ≈ NT$390/mo annual; XQ modules NT$429–1,000/mo).")

    print("\nListed for context (price NOT verified — not used in the band):")
    for r in unverified:
        note = r["pricing_note"] or "no verified price"
        print(f"  • {r['name']} — {note}")

    print("\nQualitative competitive assessment (our judgment, not vendor data):")
    interp = sum(1 for r in rows if r["gives_interpretation"].strip().lower() in {"yes", "partial"})
    pers = sum(1 for r in rows if r["personalized"].strip().lower() in {"yes", "partial"})
    both = sum(
        1 for r in rows
        if r["gives_interpretation"].strip().lower() in {"yes", "partial"}
        and r["personalized"].strip().lower() in {"yes", "partial"}
    )
    print(f"  Of {len(rows)} surveyed products: {interp} offer some interpretation,")
    print(f"  {pers} offer any personalization to the individual, and {both} offer both.")

    print("\nPositioning takeaway:")
    print("  Incumbents charge ~NT$390–1,000/mo and compete on MORE DATA (chips,")
    print("  screeners, terminals); interpretation is generic and none personalize to")
    print("  the user's goal/risk/belief. StockSense's NT$99–199/mo (or near-zero with")
    print("  BYO-key) sits below the serious-tool band while adding the missing")
    print("  interpretation + personalization layer.")
    print("=" * 70)


if __name__ == "__main__":
    main()
