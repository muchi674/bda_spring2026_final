"""Postgres helpers: connection, schema bootstrap, upserts and read queries.

Uses psycopg2 directly (no ORM) so the SQL stays explicit and easy to follow for
a course reviewer. Connections are short-lived and opened per call; for the
modest throughput of this demo that is more than enough and keeps the code
simple. A real deployment would pool connections.
"""
from __future__ import annotations

import json
from contextlib import contextmanager
from typing import Any, Iterable

import psycopg2
import psycopg2.extras

from .config import DATA_DIR, settings


@contextmanager
def connect():
    conn = psycopg2.connect(settings.pg_dsn)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def ensure_schema() -> None:
    """Apply schema.sql idempotently. Safe to call on every service startup."""
    schema_sql = (DATA_DIR / "schema.sql").read_text(encoding="utf-8")
    with connect() as conn, conn.cursor() as cur:
        cur.execute(schema_sql)


# ── Writers (used by the stream consumers) ──────────────────────────────────

def upsert_price(conn, row: dict[str, Any]) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO stock_prices (stock_id, trade_date, open, high, low, close, volume)
            VALUES (%(stock_id)s, %(trade_date)s, %(open)s, %(high)s, %(low)s, %(close)s, %(volume)s)
            ON CONFLICT (stock_id, trade_date) DO UPDATE SET
                open = EXCLUDED.open, high = EXCLUDED.high, low = EXCLUDED.low,
                close = EXCLUDED.close, volume = EXCLUDED.volume, ingested_at = now()
            """,
            row,
        )


def upsert_metric(conn, row: dict[str, Any]) -> None:
    payload = dict(row)
    payload.setdefault("extra", {})
    payload["extra"] = json.dumps(payload["extra"])
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO stock_metrics
                (stock_id, metric_key, metric_label, value, unit, as_of, rank, extra)
            VALUES
                (%(stock_id)s, %(metric_key)s, %(metric_label)s, %(value)s, %(unit)s,
                 %(as_of)s, %(rank)s, %(extra)s::jsonb)
            ON CONFLICT (stock_id, metric_key) DO UPDATE SET
                metric_label = EXCLUDED.metric_label, value = EXCLUDED.value,
                unit = EXCLUDED.unit, as_of = EXCLUDED.as_of, rank = EXCLUDED.rank,
                extra = EXCLUDED.extra, updated_at = now()
            """,
            payload,
        )


def upsert_feature(conn, row: dict[str, Any]) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO stock_features
                (stock_id, feature_key, feature_label, value, display, interpretation, rank)
            VALUES
                (%(stock_id)s, %(feature_key)s, %(feature_label)s, %(value)s,
                 %(display)s, %(interpretation)s, %(rank)s)
            ON CONFLICT (stock_id, feature_key) DO UPDATE SET
                feature_label = EXCLUDED.feature_label, value = EXCLUDED.value,
                display = EXCLUDED.display, interpretation = EXCLUDED.interpretation,
                rank = EXCLUDED.rank, updated_at = now()
            """,
            row,
        )


def get_all_prices_map() -> dict[str, list[dict[str, Any]]]:
    """All price bars grouped by stock_id, chronological. Used by the feature builder."""
    out: dict[str, list[dict[str, Any]]] = {}
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT stock_id, trade_date, open, high, low, close, volume
            FROM stock_prices ORDER BY stock_id, trade_date ASC
            """
        )
        for r in _dictify(cur):
            out.setdefault(r["stock_id"], []).append(r)
    return out


def get_all_metrics_map() -> dict[str, dict[str, float]]:
    """Latest metric values keyed by stock_id -> {metric_key: value}."""
    out: dict[str, dict[str, float]] = {}
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT stock_id, metric_key, value FROM stock_metrics")
        for sid, key, val in cur.fetchall():
            out.setdefault(sid, {})[key] = val
    return out


def insert_interaction(conn, row: dict[str, Any]) -> bool:
    """Insert an interaction. Returns False if the event_id was already seen."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO interactions
                (event_id, stock_id, objective, risk_tolerance, user_belief,
                 model, sentiment_label, sentiment_score, confidence)
            VALUES
                (%(event_id)s, %(stock_id)s, %(objective)s, %(risk_tolerance)s, %(user_belief)s,
                 %(model)s, %(sentiment_label)s, %(sentiment_score)s, %(confidence)s)
            ON CONFLICT (event_id) DO NOTHING
            RETURNING id
            """,
            row,
        )
        return cur.fetchone() is not None


def recompute_sentiment(conn, stock_id: str, window: int = 200) -> dict[str, Any] | None:
    """Recompute the rolling sentiment aggregate for one ticker and upsert it.

    Aggregates the most recent `window` interactions for the stock. This is the
    "stream processing" step: each new interaction triggers a windowed
    recomputation that materializes the premium sentiment data product.
    """
    belief_to_score = {"bullish": 1.0, "neutral": 0.0, "bearish": -1.0}
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            """
            SELECT sentiment_label, sentiment_score, confidence, user_belief,
                   objective, risk_tolerance
            FROM interactions
            WHERE stock_id = %s
            ORDER BY created_at DESC
            LIMIT %s
            """,
            (stock_id, window),
        )
        rows = cur.fetchall()  # newest first

    if not rows:
        return None

    n = len(rows)
    scores = [r["sentiment_score"] for r in rows if r["sentiment_score"] is not None]
    confs = [r["confidence"] for r in rows if r["confidence"] is not None]
    labels = [r["sentiment_label"] for r in rows if r["sentiment_label"]]
    beliefs = [belief_to_score[r["user_belief"]] for r in rows if r["user_belief"] in belief_to_score]

    def share(label: str) -> float:
        return labels.count(label) / len(labels) if labels else 0.0

    def _mix(field: str) -> dict[str, int]:
        c: dict[str, int] = {}
        for r in rows:
            v = r.get(field)
            if v:
                c[v] = c.get(v, 0) + 1
        return c

    avg_sentiment = sum(scores) / len(scores) if scores else None
    avg_belief = sum(beliefs) / len(beliefs) if beliefs else None
    gap = (avg_belief - avg_sentiment) if (avg_belief is not None and avg_sentiment is not None) else None

    # Sentiment momentum: newest half vs older half of the window (rows are newest-first).
    half = max(1, n // 2)
    recent_scores = [r["sentiment_score"] for r in rows[:half] if r["sentiment_score"] is not None]
    prior_scores = [r["sentiment_score"] for r in rows[half:] if r["sentiment_score"] is not None]
    sentiment_recent = sum(recent_scores) / len(recent_scores) if recent_scores else None
    sentiment_prior = sum(prior_scores) / len(prior_scores) if prior_scores else None
    momentum = (
        sentiment_recent - sentiment_prior
        if (sentiment_recent is not None and sentiment_prior is not None)
        else None
    )

    # Contrarian flag: crowd materially diverges from the model's read of the same numbers.
    contrarian = None
    if gap is not None:
        if gap >= 0.5:
            contrarian = "crowd_over_bullish"   # users far more bullish than the data warrants
        elif gap <= -0.5:
            contrarian = "crowd_over_bearish"

    obj_mix = _mix("objective")
    risk_mix = _mix("risk_tolerance")
    top_objective = max(obj_mix, key=obj_mix.get) if obj_mix else None
    top_risk = max(risk_mix, key=risk_mix.get) if risk_mix else None

    agg = {
        "stock_id": stock_id,
        "window_interactions": n,
        "avg_sentiment": avg_sentiment,
        "bullish_share": share("bullish"),
        "bearish_share": share("bearish"),
        "neutral_share": share("neutral"),
        "user_vs_model_gap": gap,
        "avg_confidence": (sum(confs) / len(confs)) if confs else None,
        "sentiment_recent": sentiment_recent,
        "sentiment_prior": sentiment_prior,
        "sentiment_momentum": momentum,
        "contrarian": contrarian,
        "top_objective": top_objective,
        "top_risk": top_risk,
        "objective_mix": json.dumps(obj_mix),
        "risk_mix": json.dumps(risk_mix),
    }
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO stock_sentiment
                (stock_id, window_interactions, avg_sentiment, bullish_share,
                 bearish_share, neutral_share, user_vs_model_gap, avg_confidence,
                 sentiment_recent, sentiment_prior, sentiment_momentum, contrarian,
                 top_objective, top_risk, objective_mix, risk_mix)
            VALUES
                (%(stock_id)s, %(window_interactions)s, %(avg_sentiment)s, %(bullish_share)s,
                 %(bearish_share)s, %(neutral_share)s, %(user_vs_model_gap)s, %(avg_confidence)s,
                 %(sentiment_recent)s, %(sentiment_prior)s, %(sentiment_momentum)s, %(contrarian)s,
                 %(top_objective)s, %(top_risk)s, %(objective_mix)s::jsonb, %(risk_mix)s::jsonb)
            ON CONFLICT (stock_id) DO UPDATE SET
                window_interactions = EXCLUDED.window_interactions,
                avg_sentiment = EXCLUDED.avg_sentiment,
                bullish_share = EXCLUDED.bullish_share,
                bearish_share = EXCLUDED.bearish_share,
                neutral_share = EXCLUDED.neutral_share,
                user_vs_model_gap = EXCLUDED.user_vs_model_gap,
                avg_confidence = EXCLUDED.avg_confidence,
                sentiment_recent = EXCLUDED.sentiment_recent,
                sentiment_prior = EXCLUDED.sentiment_prior,
                sentiment_momentum = EXCLUDED.sentiment_momentum,
                contrarian = EXCLUDED.contrarian,
                top_objective = EXCLUDED.top_objective,
                top_risk = EXCLUDED.top_risk,
                objective_mix = EXCLUDED.objective_mix,
                risk_mix = EXCLUDED.risk_mix,
                updated_at = now()
            """,
            agg,
        )
    return agg


# ── Readers (used by the API) ───────────────────────────────────────────────

def _dictify(cur) -> list[dict[str, Any]]:
    cols = [c.name for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def get_top_metrics(stock_id: str, limit: int = 10) -> list[dict[str, Any]]:
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT metric_key, metric_label, value, unit, as_of, rank, extra
            FROM stock_metrics
            WHERE stock_id = %s
            ORDER BY rank ASC, metric_key ASC
            LIMIT %s
            """,
            (stock_id, limit),
        )
        return _dictify(cur)


def get_features(stock_id: str, limit: int = 20) -> list[dict[str, Any]]:
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT feature_key, feature_label, value, display, interpretation, rank
            FROM stock_features WHERE stock_id = %s
            ORDER BY rank ASC, feature_key ASC LIMIT %s
            """,
            (stock_id, limit),
        )
        return _dictify(cur)


def get_recent_prices(stock_id: str, limit: int = 60) -> list[dict[str, Any]]:
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT trade_date, open, high, low, close, volume
            FROM stock_prices
            WHERE stock_id = %s
            ORDER BY trade_date DESC
            LIMIT %s
            """,
            (stock_id, limit),
        )
        rows = _dictify(cur)
    rows.reverse()  # chronological for charting
    return rows


def get_sentiment(stock_id: str) -> dict[str, Any] | None:
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT stock_id, window_interactions, avg_sentiment, bullish_share,
                   bearish_share, neutral_share, user_vs_model_gap, avg_confidence,
                   sentiment_recent, sentiment_prior, sentiment_momentum, contrarian,
                   top_objective, top_risk, objective_mix, risk_mix, updated_at
            FROM stock_sentiment WHERE stock_id = %s
            """,
            (stock_id,),
        )
        rows = _dictify(cur)
    return rows[0] if rows else None


def list_tracked_stocks() -> list[str]:
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT DISTINCT stock_id FROM stock_metrics ORDER BY stock_id")
        return [r[0] for r in cur.fetchall()]
