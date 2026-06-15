"""Stream consumer: TOPIC_INTERACTIONS -> Postgres (interactions + rolling sentiment).

Every time the agent answers a user, the API emits an anonymized interaction
event to the message queue. This consumer:
  1. persists the interaction (idempotent on event_id), and
  2. recomputes the rolling per-ticker sentiment aggregate.

That aggregate is the premium "real-time market sentiment" data product — value
created from the *aggregate* of individual interactions that no single user
could see. Decoupling it behind the queue means the user-facing /analyze call
returns immediately and never blocks on aggregation.

Run:  stocksense-sentiment-consumer
"""
from __future__ import annotations

import logging

from .. import db
from ..config import settings
from ..kafka_io import build_consumer, consume_loop

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("sentiment-consumer")


def make_handler():
    def handle(key: str, value: dict) -> None:
        stock_id = value.get("stock_id")
        if not stock_id:
            return
        try:
            with db.connect() as conn:
                is_new = db.insert_interaction(
                    conn,
                    {
                        "event_id": value.get("event_id"),
                        "stock_id": stock_id,
                        "objective": value.get("objective"),
                        "risk_tolerance": value.get("risk_tolerance"),
                        "user_belief": value.get("user_belief"),
                        "model": value.get("model"),
                        "sentiment_label": value.get("sentiment_label"),
                        "sentiment_score": value.get("sentiment_score"),
                        "confidence": value.get("confidence"),
                    },
                )
                if is_new:
                    agg = db.recompute_sentiment(conn, stock_id)
                    if agg:
                        log.info(
                            "%s: n=%d avg=%.2f bull=%.0f%% gap=%s",
                            stock_id,
                            agg["window_interactions"],
                            agg["avg_sentiment"] or 0.0,
                            (agg["bullish_share"] or 0.0) * 100,
                            f"{agg['user_vs_model_gap']:.2f}" if agg["user_vs_model_gap"] is not None else "n/a",
                        )
                else:
                    log.debug("duplicate interaction %s ignored", value.get("event_id"))
        except Exception as exc:  # noqa: BLE001
            log.error("failed to process interaction for %s: %s", key, exc)

    return handle


def main() -> None:
    db.ensure_schema()
    consumer = build_consumer(group_id="sentiment-aggregator", topics=[settings.topic_interactions])
    log.info("sentiment consumer started; subscribed to %s", settings.topic_interactions)
    consume_loop(consumer, make_handler())


if __name__ == "__main__":
    main()
