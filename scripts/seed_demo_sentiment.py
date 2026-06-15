#!/usr/bin/env python3
"""Seed synthetic interactions so the premium 'Market mood' tab has data to show
without anyone spending LLM tokens.

Writes interactions straight into Postgres (bypassing Kafka) and recomputes the
rolling sentiment aggregate per stock — exactly what the sentiment consumer does,
just batch-loaded. Requires the project installed and Postgres reachable.

Run:  python scripts/seed_demo_sentiment.py --per-stock 25
"""
from __future__ import annotations

import argparse
import json
import random
import uuid
from pathlib import Path

from stocksense import db
from stocksense.config import DATA_DIR

BELIEFS = ["bullish", "neutral", "bearish"]
OBJECTIVES = ["long_term_growth", "income", "short_term_trade", "capital_preservation", "learning"]
RISKS = ["low", "medium", "high"]
LABEL_SCORE = {"bullish": 0.6, "neutral": 0.0, "bearish": -0.6}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-stock", type=int, default=25)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    rng = random.Random(args.seed)

    db.ensure_schema()
    dataset = json.loads((DATA_DIR / "sample_dataset.json").read_text(encoding="utf-8"))
    stock_ids = list(dataset["stocks"].keys())

    # Give each stock its own mild bias so the dashboard looks varied.
    bias = {sid: rng.uniform(-0.4, 0.5) for sid in stock_ids}

    total = 0
    with db.connect() as conn:
        for sid in stock_ids:
            for _ in range(args.per_stock):
                # Model sentiment centered on the stock's bias.
                score = max(-1.0, min(1.0, rng.gauss(bias[sid], 0.35)))
                label = "bullish" if score > 0.2 else "bearish" if score < -0.2 else "neutral"
                # Users are a bit more bullish than the model on average (herd).
                user = rng.choices(BELIEFS, weights=[5, 3, 2])[0]
                db.insert_interaction(
                    conn,
                    {
                        "event_id": uuid.uuid4().hex,
                        "stock_id": sid,
                        "objective": rng.choice(OBJECTIVES),
                        "risk_tolerance": rng.choice(RISKS),
                        "user_belief": user,
                        "model": "seed",
                        "sentiment_label": label,
                        "sentiment_score": round(score, 3),
                        "confidence": round(rng.uniform(0.5, 0.95), 2),
                    },
                )
                total += 1
            db.recompute_sentiment(conn, sid)
    print(f"Seeded {total} interactions across {len(stock_ids)} stocks and recomputed sentiment.")


if __name__ == "__main__":
    main()
