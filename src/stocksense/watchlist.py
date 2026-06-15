"""Display metadata for the tracked Taiwan-stock watchlist.

The set of tracked tickers is configurable via the WATCHLIST env var (see
config.py). This module just maps each ID to a human-readable name/sector so the
UI and prompts can show something friendlier than a 4-digit code.
"""
from __future__ import annotations

# id -> (Chinese name, English name, sector)
STOCK_META: dict[str, tuple[str, str, str]] = {
    "2330": ("台積電", "TSMC", "Semiconductors"),
    "2317": ("鴻海", "Hon Hai (Foxconn)", "Electronics Manufacturing"),
    "2454": ("聯發科", "MediaTek", "Semiconductors"),
    "2603": ("長榮", "Evergreen Marine", "Shipping"),
    "2882": ("國泰金", "Cathay Financial", "Financials"),
    "3008": ("大立光", "Largan Precision", "Optical Components"),
    "2412": ("中華電", "Chunghwa Telecom", "Telecom"),
    "1303": ("南亞", "Nan Ya Plastics", "Plastics / Materials"),
    "2881": ("富邦金", "Fubon Financial", "Financials"),
    "3037": ("欣興", "Unimicron", "PCB / Substrates"),
    "2308": ("台達電", "Delta Electronics", "Power / Electronics"),
    "2891": ("中信金", "CTBC Financial", "Financials"),
    "2002": ("中鋼", "China Steel", "Materials"),
    "1216": ("統一", "Uni-President", "Consumer Staples"),
    "2207": ("和泰車", "Hotai Motor", "Automotive"),
}


def display_name(stock_id: str) -> str:
    meta = STOCK_META.get(stock_id)
    if not meta:
        return stock_id
    zh, en, _ = meta
    return f"{stock_id} {zh} ({en})"


def sector(stock_id: str) -> str:
    meta = STOCK_META.get(stock_id)
    return meta[2] if meta else "Unknown"
