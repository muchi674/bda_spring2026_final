"""Refinement layer — turn raw prices + metric snapshots into derived SIGNALS.

This is the "crack the crude" stage of the pipeline. Each signal is something a
user CANNOT get by pasting raw numbers into an LLM or reading a free data portal,
because it requires either:
  - processing the price time series (momentum, volatility, range position), or
  - ranking across the whole tracked universe (valuation/yield/growth percentiles).

It is a BATCH job (complements the streaming sentiment aggregator): cross-sectional
percentiles need every stock present at once, so we recompute the whole universe
together. The output (stock_features) feeds BOTH the per-user analysis prompt and
the aggregate data product.

Run:  stocksense-build-features
"""
from __future__ import annotations

import logging
import math
import statistics

from . import db

log = logging.getLogger("features")


# ── small numeric helpers ─────────────────────────────────────────────────────

def _pct_change(series: list[float], lookback: int) -> float | None:
    if len(series) <= lookback:
        return None
    past = series[-1 - lookback]
    if not past:
        return None
    return (series[-1] / past - 1.0) * 100.0


def _annualized_vol(closes: list[float]) -> float | None:
    if len(closes) < 10:
        return None
    rets = [closes[i] / closes[i - 1] - 1.0 for i in range(1, len(closes)) if closes[i - 1]]
    if len(rets) < 5:
        return None
    return statistics.pstdev(rets) * math.sqrt(252) * 100.0


def _percentile_rank(value: float, universe: list[float]) -> float | None:
    """Fraction of the universe (0-100) at or below `value`."""
    vals = [v for v in universe if v is not None]
    if not vals:
        return None
    below = sum(1 for v in vals if v <= value)
    return below / len(vals) * 100.0


# ── per-stock signals from the price series ───────────────────────────────────

def _price_signals(bars: list[dict]) -> dict[str, float]:
    closes = [b["close"] for b in bars if b.get("close") is not None]
    out: dict[str, float] = {}
    if len(closes) < 5:
        return out
    out["ret_20d"] = _pct_change(closes, 20)
    out["ret_60d"] = _pct_change(closes, 60)
    out["realized_vol"] = _annualized_vol(closes)
    if len(closes) >= 20:
        ma20 = statistics.mean(closes[-20:])
        out["price_vs_ma20"] = (closes[-1] / ma20 - 1.0) * 100.0 if ma20 else None
    window = closes[-60:] if len(closes) >= 60 else closes
    hi = max(window)
    out["drawdown_60d"] = (closes[-1] / hi - 1.0) * 100.0 if hi else None
    return {k: v for k, v in out.items() if v is not None}


def _range_position(bars: list[dict], metrics: dict[str, float]) -> float | None:
    """Where today's close sits in the 52-week range, as a 0-100%."""
    closes = [b["close"] for b in bars if b.get("close") is not None]
    if not closes:
        return None
    last = closes[-1]
    hi = metrics.get("high_52w")
    lo = metrics.get("low_52w")
    if hi is None or lo is None:
        hi, lo = max(closes), min(closes)
    if hi is None or lo is None or hi <= lo:
        return None
    return max(0.0, min(100.0, (last - lo) / (hi - lo) * 100.0))


# ── interpretation strings (plain language) ───────────────────────────────────

def _interpret(key: str, value: float, pct: float | None = None) -> str:
    if key == "ret_20d":
        return f"{'up' if value >= 0 else 'down'} {abs(value):.1f}% over ~20 trading days"
    if key == "ret_60d":
        return f"{'up' if value >= 0 else 'down'} {abs(value):.1f}% over ~60 trading days"
    if key == "realized_vol":
        band = "low" if value < 25 else "moderate" if value < 45 else "high"
        return f"{band} annualized volatility ({value:.0f}%)"
    if key == "price_vs_ma20":
        return f"trading {abs(value):.1f}% {'above' if value >= 0 else 'below'} its 20-day average"
    if key == "drawdown_60d":
        return f"{abs(value):.1f}% below its 60-day high"
    if key == "range_position":
        zone = "bottom" if value < 33 else "middle" if value < 66 else "top"
        return f"in the {zone} of its 52-week range ({value:.0f}%)"
    if key.endswith("_percentile") and pct is not None:
        return ""  # filled in by caller with universe context
    return ""


# Display ordering / labels for the signal rows.
SIGNAL_META: dict[str, tuple[str, int]] = {
    "value_percentile": ("Valuation vs peers (P/E)", 1),
    "momentum_percentile": ("Momentum vs peers", 2),
    "income_percentile": ("Dividend yield vs peers", 3),
    "growth_percentile": ("Revenue growth vs peers", 4),
    "range_position": ("Position in 52-week range", 5),
    "ret_20d": ("20-day return", 6),
    "ret_60d": ("60-day return", 7),
    "price_vs_ma20": ("Price vs 20-day average", 8),
    "drawdown_60d": ("Drawdown from 60-day high", 9),
    "realized_vol": ("Volatility (annualized)", 10),
}


def build_all_features() -> int:
    """Recompute the full universe of signals and upsert into stock_features.

    Returns the number of (stock, signal) rows written.
    """
    prices = db.get_all_prices_map()
    metrics = db.get_all_metrics_map()
    stock_ids = sorted(set(prices) | set(metrics))
    if not stock_ids:
        log.warning("no data to build features from; run ingestion first")
        return 0

    # 1) per-stock price signals + range position
    base: dict[str, dict[str, float]] = {}
    for sid in stock_ids:
        bars = prices.get(sid, [])
        sig = _price_signals(bars)
        rp = _range_position(bars, metrics.get(sid, {}))
        if rp is not None:
            sig["range_position"] = rp
        base[sid] = sig

    # 2) cross-sectional universes
    per_universe = [m.get("per") for m in metrics.values() if m.get("per")]
    yield_universe = [m.get("div_yield") for m in metrics.values() if m.get("div_yield") is not None]
    growth_universe = [m.get("revenue_yoy") for m in metrics.values() if m.get("revenue_yoy") is not None]
    momo_universe = [s.get("ret_20d") for s in base.values() if s.get("ret_20d") is not None]

    written = 0
    with db.connect() as conn:
        for sid in stock_ids:
            m = metrics.get(sid, {})
            sig = dict(base.get(sid, {}))
            rows: list[dict] = []

            # cross-sectional percentiles
            if m.get("per"):
                # cheaper = better -> invert so a high score means "cheap vs peers"
                raw = _percentile_rank(m["per"], per_universe)
                if raw is not None:
                    cheap = 100.0 - raw
                    rows.append(_feature_row(sid, "value_percentile", cheap,
                        f"cheaper than {cheap:.0f}% of tracked peers on P/E (P/E {m['per']:.1f})", "%ile"))
            if m.get("div_yield") is not None:
                p = _percentile_rank(m["div_yield"], yield_universe)
                if p is not None:
                    rows.append(_feature_row(sid, "income_percentile", p,
                        f"higher dividend yield than {p:.0f}% of peers ({m['div_yield']:.1f}%)", "%ile"))
            if m.get("revenue_yoy") is not None:
                p = _percentile_rank(m["revenue_yoy"], growth_universe)
                if p is not None:
                    rows.append(_feature_row(sid, "growth_percentile", p,
                        f"faster revenue growth than {p:.0f}% of peers (YoY {m['revenue_yoy']:.1f}%)", "%ile"))
            if sig.get("ret_20d") is not None:
                p = _percentile_rank(sig["ret_20d"], momo_universe)
                if p is not None:
                    rows.append(_feature_row(sid, "momentum_percentile", p,
                        f"stronger 20-day momentum than {p:.0f}% of peers", "%ile"))

            # per-stock price signals
            for key in ("range_position", "ret_20d", "ret_60d", "price_vs_ma20", "drawdown_60d", "realized_vol"):
                if sig.get(key) is not None:
                    unit = "%"
                    rows.append(_feature_row(sid, key, sig[key], _interpret(key, sig[key]), unit))

            for row in rows:
                db.upsert_feature(conn, row)
                written += 1
    log.info("built %d feature rows across %d stocks", written, len(stock_ids))
    return written


def _feature_row(sid: str, key: str, value: float, interpretation: str, unit: str) -> dict:
    label, rank = SIGNAL_META.get(key, (key, 100))
    if unit == "%ile":
        display = f"{value:.0f} / 100"
    else:
        display = f"{value:+.1f}%" if key not in ("range_position", "realized_vol") else f"{value:.0f}%"
    return {
        "stock_id": sid,
        "feature_key": key,
        "feature_label": label,
        "value": round(value, 3),
        "display": display,
        "interpretation": interpretation,
        "rank": rank,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    db.ensure_schema()
    n = build_all_features()
    print(f"Built {n} feature rows.")


if __name__ == "__main__":
    main()
