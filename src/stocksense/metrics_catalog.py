"""Catalog mapping internal metric keys to display label, unit, and importance
rank. `rank` drives the "top N most important metrics" ordering shown to users
(lower = more important). Keeping this in one place lets ingestion, the API, and
the prompt all agree on naming.
"""
from __future__ import annotations

# metric_key -> (label, unit, rank)
METRIC_CATALOG: dict[str, tuple[str, str, int]] = {
    "close": ("Last close", "TWD", 1),
    "per": ("P/E ratio", "x", 2),
    "div_yield": ("Dividend yield", "%", 3),
    "pbr": ("P/B ratio", "x", 4),
    "revenue_yoy": ("Revenue YoY", "%", 5),
    "foreign_holding": ("Foreign ownership", "%", 6),
    "eps_ttm": ("EPS (TTM)", "TWD", 7),
    "market_cap": ("Market cap", "B TWD", 8),
    "beta": ("Beta (1y)", "", 9),
    "high_52w": ("52-week high", "TWD", 10),
    "low_52w": ("52-week low", "TWD", 11),
}


def describe(metric_key: str) -> tuple[str, str, int]:
    return METRIC_CATALOG.get(metric_key, (metric_key, "", 100))
