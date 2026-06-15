"""Stream consumer: TOPIC_METRICS_RAW -> Postgres.

Consumes price and metric messages produced by the ingestion service and
upserts them into stock_prices / stock_metrics. This is the "storage sink" stage
of the pipeline: ingestion and storage are decoupled by the message queue, so
either side can be scaled or restarted independently.

Run:  stocksense-metrics-consumer
"""
from __future__ import annotations

import logging
import time

from .. import db, features
from ..config import settings
from ..kafka_io import build_consumer, consume_loop

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("metrics-consumer")

# Debounced refinement: rebuild the cross-sectional feature layer at most once
# every REBUILD_DEBOUNCE_S, and only when new data has arrived. Per-message
# rebuilds would be wasteful since percentiles depend on the whole universe.
REBUILD_DEBOUNCE_S = 30.0


def make_handler():
    state = {"dirty": False, "last_build": time.time()}

    def maybe_rebuild_features() -> None:
        now = time.time()
        if state["dirty"] and (now - state["last_build"] >= REBUILD_DEBOUNCE_S):
            try:
                n = features.build_all_features()
                state["dirty"] = False
                state["last_build"] = now
                log.info("refined feature layer rebuilt (%d rows)", n)
            except Exception as exc:  # noqa: BLE001
                log.error("feature rebuild failed: %s", exc)

    # Open one connection and reuse it; commit per message for simplicity.
    def handle(key: str, value: dict) -> None:
        msg_type = value.get("type")
        try:
            with db.connect() as conn:
                if msg_type == "price":
                    db.upsert_price(
                        conn,
                        {
                            "stock_id": value["stock_id"],
                            "trade_date": value["trade_date"],
                            "open": value.get("open"),
                            "high": value.get("high"),
                            "low": value.get("low"),
                            "close": value.get("close"),
                            "volume": value.get("volume"),
                        },
                    )
                elif msg_type == "metric":
                    db.upsert_metric(
                        conn,
                        {
                            "stock_id": value["stock_id"],
                            "metric_key": value["metric_key"],
                            "metric_label": value.get("metric_label", value["metric_key"]),
                            "value": value.get("value"),
                            "unit": value.get("unit"),
                            "as_of": value.get("as_of"),
                            "rank": value.get("rank", 100),
                            "extra": value.get("extra", {}),
                        },
                    )
                else:
                    log.warning("unknown message type: %s", msg_type)
            state["dirty"] = True
        except Exception as exc:  # noqa: BLE001 — log and keep consuming
            log.error("failed to persist message for %s: %s", key, exc)
        maybe_rebuild_features()

    return handle


def main() -> None:
    db.ensure_schema()
    consumer = build_consumer(group_id="metrics-sink", topics=[settings.topic_metrics_raw])
    log.info("metrics consumer started; subscribed to %s", settings.topic_metrics_raw)
    consume_loop(consumer, make_handler())


if __name__ == "__main__":
    main()
