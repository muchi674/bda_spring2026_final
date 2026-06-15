"""Ingestion producer: pull Taiwan-stock data and publish it to Kafka.

Two sources:
  --sample  (default)  Load the committed offline dataset (a real FinMind
                       snapshot). No network or token needed.
  --live               Fetch from the FinMind API for the configured watchlist.

Messages go to TOPIC_METRICS_RAW, keyed by stock_id. Each carries a "type":
  - "price"   one daily OHLCV bar
  - "metric"  one (metric_key, value) snapshot with display metadata

Run:
  stocksense-ingest --sample            # one-shot, offline
  stocksense-ingest --live --loop 3600  # refresh from FinMind hourly
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import date

from ..config import DATA_DIR, settings
from ..kafka_io import build_producer, produce_json
from ..metrics_catalog import describe

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("ingest")


def _metric_messages(stock_id: str, metrics: dict, as_of: str) -> list[dict]:
    msgs = []
    for key, value in metrics.items():
        if value is None:
            continue
        label, unit, rank = describe(key)
        msgs.append(
            {
                "type": "metric",
                "stock_id": stock_id,
                "metric_key": key,
                "metric_label": label,
                "value": value,
                "unit": unit,
                "rank": rank,
                "as_of": as_of,
                "extra": {"source": "sample" if as_of == "sample" else "finmind"},
            }
        )
    return msgs


def _publish(producer, stock_id: str, prices: list[dict], metrics: dict, source: str) -> int:
    count = 0
    as_of = prices[-1]["trade_date"] if prices else date.today().isoformat()
    for bar in prices:
        produce_json(
            producer,
            settings.topic_metrics_raw,
            key=stock_id,
            value={"type": "price", "stock_id": stock_id, **bar},
        )
        count += 1
    for msg in _metric_messages(stock_id, metrics, as_of):
        msg["extra"]["source"] = source
        produce_json(producer, settings.topic_metrics_raw, key=stock_id, value=msg)
        count += 1
    return count


def run_sample(producer) -> int:
    dataset = json.loads((DATA_DIR / "sample_dataset.json").read_text(encoding="utf-8"))
    total = 0
    for stock_id, payload in dataset["stocks"].items():
        n = _publish(producer, stock_id, payload["prices"], payload["metrics"], source="sample")
        total += n
        log.info("published %d messages for %s (sample)", n, stock_id)
    return total


def run_live(producer) -> int:
    from . import finmind

    total = 0
    for stock_id in settings.watchlist:
        try:
            prices = finmind.fetch_prices(stock_id)
            metrics = finmind.fetch_metrics(stock_id)
        except Exception as exc:  # noqa: BLE001 — keep ingesting other tickers
            log.error("FinMind fetch failed for %s: %s", stock_id, exc)
            continue
        n = _publish(producer, stock_id, prices, metrics, source="finmind")
        total += n
        log.info("published %d messages for %s (live)", n, stock_id)
        time.sleep(1.0)  # be polite to the free API
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="StockSense TW ingestion producer")
    src = parser.add_mutually_exclusive_group()
    src.add_argument("--sample", action="store_true", help="use offline sample data (default)")
    src.add_argument("--live", action="store_true", help="fetch live data from FinMind")
    parser.add_argument(
        "--loop",
        type=int,
        default=0,
        metavar="SECONDS",
        help="repeat every N seconds (0 = run once and exit)",
    )
    args = parser.parse_args()
    use_live = args.live  # default is sample

    producer = build_producer()
    try:
        while True:
            total = run_live(producer) if use_live else run_sample(producer)
            producer.flush(10)
            log.info("flushed %d total messages", total)
            if args.loop <= 0:
                break
            time.sleep(args.loop)
    finally:
        producer.flush(10)


if __name__ == "__main__":
    main()
