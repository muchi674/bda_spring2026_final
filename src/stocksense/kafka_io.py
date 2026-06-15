"""Thin helpers around confluent-kafka for JSON messages.

The message queue (Redpanda, a Kafka-compatible broker) decouples ingestion
from storage and lets the sentiment pipeline fan out independently. Keys are
the stock_id so all messages for one ticker land on the same partition and
preserve per-ticker ordering.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Callable, Iterator

from confluent_kafka import Consumer, KafkaError, Producer

from .config import settings

log = logging.getLogger(__name__)


def build_producer() -> Producer:
    return Producer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "linger.ms": 50,
            "enable.idempotence": True,
            "acks": "all",
        }
    )


def produce_json(producer: Producer, topic: str, key: str, value: dict[str, Any]) -> None:
    producer.produce(
        topic,
        key=key.encode("utf-8"),
        value=json.dumps(value, default=str).encode("utf-8"),
    )
    producer.poll(0)


def build_consumer(group_id: str, topics: list[str]) -> Consumer:
    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": group_id,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": True,
        }
    )
    consumer.subscribe(topics)
    return consumer


def consume_loop(
    consumer: Consumer,
    handler: Callable[[str, dict[str, Any]], None],
    *,
    poll_timeout: float = 1.0,
) -> None:
    """Block forever, dispatching each JSON message to `handler(key, value)`."""
    try:
        while True:
            msg = consumer.poll(poll_timeout)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                log.error("consumer error: %s", msg.error())
                continue
            try:
                key = msg.key().decode("utf-8") if msg.key() else ""
                value = json.loads(msg.value().decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                log.warning("skipping malformed message: %s", exc)
                continue
            handler(key, value)
    except KeyboardInterrupt:
        log.info("consumer interrupted, shutting down")
    finally:
        consumer.close()


def iter_messages(consumer: Consumer, poll_timeout: float = 1.0) -> Iterator[tuple[str, dict[str, Any]]]:
    """Generator variant of consume_loop for tests/manual draining."""
    while True:
        msg = consumer.poll(poll_timeout)
        if msg is None:
            return
        if msg.error():
            continue
        key = msg.key().decode("utf-8") if msg.key() else ""
        value = json.loads(msg.value().decode("utf-8"))
        yield key, value
