#!/usr/bin/env python3
"""Snapshot REAL FinMind data into the committed offline dataset.

This replaces the synthetic placeholder with a genuine point-in-time snapshot of
TWSE data for the watchlist, so the offline/default demo shows accurate prices
and metrics — and still runs with no network or token (the snapshot is bundled).

Refresh with:  python scripts/snapshot_finmind.py
Then `stocksense-ingest --sample` serves this real snapshot. For always-fresh
data use `stocksense-ingest --live`.

Output: src/stocksense/data/sample_dataset.json
"""
from __future__ import annotations

import datetime
import json

from stocksense.config import DATA_DIR, settings
from stocksense.ingestion import finmind


def main() -> None:
    today = datetime.date.today().isoformat()
    out: dict = {
        "_note": f"Real FinMind (TWSE/TPEX) snapshot taken {today}; bundled for offline, "
        f"reproducible demo. Refresh with scripts/snapshot_finmind.py or use --live.",
        "_snapshot_date": today,
        "stocks": {},
    }
    for sid in settings.watchlist:
        try:
            prices_full = finmind.fetch_prices(sid, days=400)
            metrics = finmind.fetch_metrics(sid)
        except Exception as exc:  # noqa: BLE001
            print(f"  ! {sid}: fetch failed ({exc}); skipping")
            continue
        if not prices_full:
            print(f"  ! {sid}: no prices; skipping")
            continue
        closes = [b["close"] for b in prices_full if b.get("close") is not None]
        if closes:
            metrics["high_52w"] = round(max(closes), 2)
            metrics["low_52w"] = round(min(closes), 2)
        prices_out = prices_full[-90:]  # keep the file lean
        out["stocks"][sid] = {"prices": prices_out, "metrics": metrics}
        print(f"  ok {sid}: {len(prices_out)} bars, close={metrics.get('close')}, "
              f"PER={metrics.get('per')}, yield={metrics.get('div_yield')}")

    path = DATA_DIR / "sample_dataset.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {path} ({len(out['stocks'])} stocks)")


if __name__ == "__main__":
    main()
