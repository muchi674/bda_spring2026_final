"""FinMind API client — fetches Taiwan-stock data and normalizes it to the
internal metric/price shape the rest of the pipeline expects.

FinMind (https://finmindtrade.com) is a free, Taiwan-specific financial data
API (TWSE/TPEX). The free tier works without a token at a lower rate limit; a
free token raises the limit.

Datasets used:
    TaiwanStockPrice                     -> daily OHLCV
    TaiwanStockPER                       -> PER / PBR / dividend yield
    TaiwanStockShareholding              -> foreign ownership %
    TaiwanStockMonthRevenue              -> revenue YoY

Network failures degrade gracefully: the producer can always fall back to the
committed offline sample dataset (see ingestion.producer --sample).
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any

import requests

from ..config import settings

log = logging.getLogger(__name__)
BASE = "https://api.finmindtrade.com/api/v4/data"


class FinMindError(RuntimeError):
    pass


def _get(dataset: str, stock_id: str, start_date: str, extra: dict | None = None) -> list[dict]:
    params = {"dataset": dataset, "data_id": stock_id, "start_date": start_date}
    if extra:
        params.update(extra)
    if settings.finmind_token:
        params["token"] = settings.finmind_token
    resp = requests.get(BASE, params=params, timeout=20)
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("status") != 200:
        raise FinMindError(f"{dataset}: {payload.get('msg', 'unknown error')}")
    return payload.get("data", [])


def fetch_prices(stock_id: str, days: int = 120) -> list[dict[str, Any]]:
    start = (date.today() - timedelta(days=days)).isoformat()
    rows = _get("TaiwanStockPrice", stock_id, start)
    out = []
    for r in rows:
        out.append(
            {
                "trade_date": r["date"],
                "open": r.get("open"),
                "high": r.get("max"),
                "low": r.get("min"),
                "close": r.get("close"),
                "volume": r.get("Trading_Volume"),
            }
        )
    return out


def fetch_metrics(stock_id: str) -> dict[str, Any]:
    """Best-effort fetch of the headline valuation metrics. Missing datasets are
    skipped rather than failing the whole ticker."""
    metrics: dict[str, Any] = {}
    recent = (date.today() - timedelta(days=30)).isoformat()

    try:
        per_rows = _get("TaiwanStockPER", stock_id, recent)
        if per_rows:
            latest = per_rows[-1]
            metrics["per"] = latest.get("PER")
            metrics["pbr"] = latest.get("PBR")
            metrics["div_yield"] = latest.get("dividend_yield")
    except (requests.RequestException, FinMindError) as exc:
        log.warning("PER fetch failed for %s: %s", stock_id, exc)

    try:
        prices = fetch_prices(stock_id, days=10)
        if prices:
            metrics["close"] = prices[-1]["close"]
    except (requests.RequestException, FinMindError) as exc:
        log.warning("close fetch failed for %s: %s", stock_id, exc)

    try:
        rev_rows = _get(
            "TaiwanStockMonthRevenue",
            stock_id,
            (date.today() - timedelta(days=400)).isoformat(),
        )
        if len(rev_rows) >= 13:
            latest, year_ago = rev_rows[-1], rev_rows[-13]
            if year_ago.get("revenue"):
                yoy = (latest["revenue"] - year_ago["revenue"]) / year_ago["revenue"] * 100
                metrics["revenue_yoy"] = round(yoy, 1)
    except (requests.RequestException, FinMindError, KeyError, ZeroDivisionError) as exc:
        log.warning("revenue fetch failed for %s: %s", stock_id, exc)

    return metrics
