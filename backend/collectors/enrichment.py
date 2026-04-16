"""
Tidemark Data — Ticker enrichment helper.

Maps tickers to sector and market-cap from the static config table.
A future version could call a market data API (yfinance, Polygon.io, etc.)
for live data; for now we use the curated TICKER_META dict in config.py.
"""

from backend.config import TICKER_META


def get_sector(ticker: str) -> str | None:
    return TICKER_META.get(ticker.upper(), {}).get("sector")


def get_market_cap(ticker: str) -> float | None:
    return TICKER_META.get(ticker.upper(), {}).get("market_cap")


def enrich_ticker(ticker: str) -> dict:
    """Return {'sector': ..., 'market_cap': ...} for a ticker."""
    meta = TICKER_META.get(ticker.upper(), {})
    return {
        "sector":     meta.get("sector"),
        "market_cap": meta.get("market_cap"),
    }
