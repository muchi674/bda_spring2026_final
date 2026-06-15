"""FastAPI delivery layer for StockSense TW.

Endpoints:
  GET  /health                       liveness
  GET  /stocks                       tracked tickers (with display names)
  GET  /stocks/{id}/metrics          top-N metrics for a ticker
  GET  /stocks/{id}/prices           recent OHLCV bars
  GET  /stocks/{id}/sentiment        rolling crowd sentiment (premium product)
  GET  /sentiment                    sentiment across all tracked tickers
  POST /analyze                      run the personalized Claude analysis

The /analyze endpoint is the core paid action: it reads the stored metrics,
calls the agent with the user's own API key, returns the analysis, and emits an
anonymized interaction event to Kafka so the sentiment pipeline can aggregate it.
"""
from __future__ import annotations

import logging
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .. import db
from ..config import settings
from ..kafka_io import build_producer, produce_json
from ..watchlist import STOCK_META, display_name, sector
from . import agent

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("api")

app = FastAPI(title="StockSense TW API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Lazily-built Kafka producer shared across requests. Producing is fire-and-forget
# (poll(0)); if the broker is down the analysis still returns, we just lose the
# aggregation for that event.
_producer = None


def get_producer():
    global _producer
    if _producer is None:
        try:
            _producer = build_producer()
        except Exception as exc:  # noqa: BLE001
            log.warning("could not build Kafka producer: %s", exc)
            _producer = None
    return _producer


# ── Schemas ─────────────────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    stock_id: str
    objective: str = Field(..., description="long_term_growth | income | short_term_trade | capital_preservation | learning")
    risk_tolerance: str = Field(..., description="low | medium | high")
    belief_direction: str = Field(..., description="bullish | neutral | bearish")
    belief_text: str = Field("", description="Free-text rationale for the user's belief (optional)")
    anthropic_api_key: str = Field(..., description="The user's own Anthropic API key (never stored)")
    model: str | None = Field(None, description="Claude model id; defaults to server default")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _price_summary(stock_id: str) -> str | None:
    prices = db.get_recent_prices(stock_id, limit=60)
    if not prices:
        return None
    closes = [p["close"] for p in prices if p["close"] is not None]
    if len(closes) < 2:
        return None
    last = closes[-1]
    first = closes[0]
    chg = (last - first) / first * 100 if first else 0.0
    window = len(closes)
    hi, lo = max(closes), min(closes)
    return (
        f"Over the last {window} trading days: close moved {chg:+.1f}% "
        f"(from {first:.1f} to {last:.1f}); range {lo:.1f}–{hi:.1f} TWD."
    )


# ── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    info = {"status": "ok"}
    try:
        info["tracked_stocks"] = len(db.list_tracked_stocks())
        info["db"] = "ok"
    except Exception as exc:  # noqa: BLE001
        info["db"] = f"error: {exc}"
    return info


@app.get("/stocks")
def list_stocks():
    tracked = set(db.list_tracked_stocks())
    out = []
    # Show every configured watchlist ticker; flag which have data loaded.
    for sid in settings.watchlist:
        out.append(
            {
                "stock_id": sid,
                "display_name": display_name(sid),
                "sector": sector(sid),
                "has_data": sid in tracked,
            }
        )
    # Include any tracked stocks not in the configured watchlist too.
    for sid in tracked:
        if sid not in settings.watchlist:
            out.append(
                {"stock_id": sid, "display_name": display_name(sid), "sector": sector(sid), "has_data": True}
            )
    return {"stocks": out}


@app.get("/stocks/{stock_id}/metrics")
def stock_metrics(stock_id: str, limit: int = 10):
    metrics = db.get_top_metrics(stock_id, limit=limit)
    if not metrics:
        raise HTTPException(404, f"No metrics found for {stock_id}. Has ingestion run?")
    return {"stock_id": stock_id, "display_name": display_name(stock_id), "metrics": metrics}


@app.get("/stocks/{stock_id}/features")
def stock_features(stock_id: str, limit: int = 20):
    feats = db.get_features(stock_id, limit=limit)
    return {"stock_id": stock_id, "display_name": display_name(stock_id), "features": feats}


@app.get("/stocks/{stock_id}/prices")
def stock_prices(stock_id: str, limit: int = 60):
    return {"stock_id": stock_id, "prices": db.get_recent_prices(stock_id, limit=limit)}


@app.get("/stocks/{stock_id}/sentiment")
def stock_sentiment(stock_id: str):
    agg = db.get_sentiment(stock_id)
    if not agg:
        return {"stock_id": stock_id, "display_name": display_name(stock_id), "sentiment": None}
    return {"stock_id": stock_id, "display_name": display_name(stock_id), "sentiment": agg}


@app.get("/sentiment")
def all_sentiment():
    out = []
    for sid in db.list_tracked_stocks():
        agg = db.get_sentiment(sid)
        if agg:
            agg["display_name"] = display_name(sid)
            out.append(agg)
    out.sort(key=lambda a: (a.get("avg_sentiment") if a.get("avg_sentiment") is not None else 0), reverse=True)
    return {"sentiment": out}


# The aggregated sentiment dataset IS the saleable data product. These two
# endpoints expose it as a clean B2B feed (JSON) and a downloadable CSV.
_FEED_COLUMNS = [
    "stock_id", "display_name", "window_interactions", "avg_sentiment",
    "sentiment_momentum", "bullish_share", "bearish_share", "neutral_share",
    "user_vs_model_gap", "contrarian", "top_objective", "top_risk",
    "avg_confidence", "updated_at",
]


def _feed_rows() -> list[dict]:
    rows = []
    for sid in db.list_tracked_stocks():
        agg = db.get_sentiment(sid)
        if not agg:
            continue
        agg["display_name"] = display_name(sid)
        rows.append(agg)
    rows.sort(key=lambda a: (a.get("avg_sentiment") if a.get("avg_sentiment") is not None else 0), reverse=True)
    return rows


@app.get("/sentiment/feed")
def sentiment_feed():
    """Structured B2B data feed: the full per-ticker sentiment/behavioral dataset."""
    rows = _feed_rows()
    return {"generated_rows": len(rows), "columns": _FEED_COLUMNS, "data": rows}


@app.get("/sentiment/feed.csv")
def sentiment_feed_csv():
    import csv
    import io

    from fastapi.responses import StreamingResponse

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=_FEED_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in _feed_rows():
        writer.writerow({k: row.get(k) for k in _FEED_COLUMNS})
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=stocksense_sentiment_feed.csv"},
    )


@app.post("/analyze")
def analyze(req: AnalyzeRequest):
    metrics = db.get_top_metrics(req.stock_id, limit=10)
    if not metrics:
        raise HTTPException(404, f"No metrics for {req.stock_id}. Run ingestion first.")
    features = db.get_features(req.stock_id, limit=20)

    try:
        result = agent.analyze(
            api_key=req.anthropic_api_key,
            model=req.model,
            stock_id=req.stock_id,
            metrics=metrics,
            objective=req.objective,
            risk_tolerance=req.risk_tolerance,
            belief_direction=req.belief_direction,
            belief_text=req.belief_text,
            price_summary=_price_summary(req.stock_id),
            features=features,
        )
    except agent.AgentError as exc:
        raise HTTPException(400, str(exc))

    # Emit an anonymized interaction event for the sentiment pipeline.
    event_id = uuid.uuid4().hex
    event = {
        "event_id": event_id,
        "stock_id": req.stock_id,
        "objective": req.objective,
        "risk_tolerance": req.risk_tolerance,
        "user_belief": req.belief_direction,
        "model": result.get("model"),
        "sentiment_label": result.get("sentiment_label"),
        "sentiment_score": result.get("sentiment_score"),
        "confidence": result.get("confidence"),
    }
    producer = get_producer()
    if producer is not None:
        try:
            produce_json(producer, settings.topic_interactions, key=req.stock_id, value=event)
        except Exception as exc:  # noqa: BLE001
            log.warning("failed to emit interaction event: %s", exc)

    result["event_id"] = event_id
    result["stock_id"] = req.stock_id
    result["display_name"] = display_name(req.stock_id)
    result["metrics_used"] = metrics
    result["features_used"] = features
    return result


@app.on_event("shutdown")
def _shutdown():
    if _producer is not None:
        _producer.flush(5)


def run() -> None:
    """Console-script entrypoint: `stocksense-api`."""
    import uvicorn

    uvicorn.run(
        "stocksense.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
    )


if __name__ == "__main__":
    run()
