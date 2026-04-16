"""
Tidemark Data — Backtest Engine

Fetches real historical prices via yfinance, calculates returns at 30/60/90-day
holding periods for insider purchase signals, compares to SPY benchmark, and
stores per-trade results in backtest_results.

Usage:
    from backend.processors.backtest import run_backtest, get_backtest_summary
    results = run_backtest(min_score=2.0, lookback_days=365)
"""

import logging
from datetime import datetime, timedelta, date
from typing import Optional

import pandas as pd
import yfinance as yf

from backend.database.connection import get_connection, rows_to_dicts
from backend.config import DB_PATH

logger = logging.getLogger(__name__)

HOLDING_PERIODS = [30, 60, 90]
SPY_TICKER = "SPY"

# Score buckets for grouping results
SCORE_BUCKETS = [
    ("0-1",  0.0,  1.0),
    ("1-2",  1.0,  2.0),
    ("2-3",  2.0,  3.0),
    ("3+",   3.0, 99.0),
]


def _bucket_for_score(score: float) -> str:
    for label, lo, hi in SCORE_BUCKETS:
        if lo <= score < hi:
            return label
    return "3+"


def _fetch_price_series(tickers: list[str], start: date, end: date) -> dict[str, pd.Series]:
    """
    Download daily adjusted close prices for a list of tickers.
    Returns {ticker: pd.Series(date -> price)}.
    Silently skips tickers with no data (delistings, bad symbols, etc.).
    """
    if not tickers:
        return {}

    unique = list(set(tickers + [SPY_TICKER]))
    start_str = start.strftime("%Y-%m-%d")
    end_str   = end.strftime("%Y-%m-%d")

    try:
        raw = yf.download(
            unique,
            start=start_str,
            end=end_str,
            auto_adjust=True,
            progress=False,
            threads=True,
        )
    except Exception as exc:
        logger.warning("yfinance download failed: %s", exc)
        return {}

    if raw.empty:
        return {}

    # yfinance returns multi-level columns when >1 ticker
    if isinstance(raw.columns, pd.MultiIndex):
        close = raw["Close"]
    else:
        close = raw[["Close"]].rename(columns={"Close": unique[0]})

    result: dict[str, pd.Series] = {}
    for t in unique:
        if t in close.columns:
            s = close[t].dropna()
            if not s.empty:
                result[t] = s
    return result


def _get_price_on_or_after(series: pd.Series, target: date) -> Optional[float]:
    """Return the first available price on or after target date."""
    ts = pd.Timestamp(target)
    future = series[series.index >= ts]
    if future.empty:
        return None
    return float(future.iloc[0])


def run_backtest(
    min_score: float = 0.0,
    lookback_days: int = 365,
    db_path: str = DB_PATH,
) -> list[dict]:
    """
    Run backtest for insider purchase signals above min_score.

    Steps:
    1. Pull insider purchases with signal_score >= min_score from DB
    2. Download price history for all tickers + SPY
    3. For each trade × holding period, compute return vs SPY
    4. Upsert results into backtest_results table
    5. Return list of result dicts
    """
    run_date = date.today()
    cutoff   = run_date - timedelta(days=lookback_days)

    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT ticker, trade_date, signal_score, cluster_id
            FROM insider_transactions
            WHERE transaction_type = 'P'
              AND signal_score >= ?
              AND trade_date >= ?
              AND ticker IS NOT NULL
              AND ticker != ''
            ORDER BY trade_date DESC
            """,
            (min_score, cutoff.isoformat()),
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        logger.info("No insider purchases found for backtest (min_score=%.1f, lookback=%d days).",
                    min_score, lookback_days)
        return []

    trades = rows_to_dicts(rows)
    logger.info("Backtesting %d trades (min_score=%.1f).", len(trades), min_score)

    # Date range needed: earliest trade_date to today + 95 days buffer
    all_dates = [date.fromisoformat(t["trade_date"]) for t in trades]
    price_start = min(all_dates) - timedelta(days=5)
    price_end   = run_date + timedelta(days=100)

    tickers = list({t["ticker"] for t in trades})
    price_map = _fetch_price_series(tickers, price_start, price_end)

    if SPY_TICKER not in price_map:
        logger.warning("SPY data unavailable — backtest cannot compute alpha.")
        return []

    spy_series = price_map[SPY_TICKER]
    results: list[dict] = []

    for trade in trades:
        ticker     = trade["ticker"]
        trade_date = date.fromisoformat(trade["trade_date"])
        score      = float(trade["signal_score"] or 0.0)
        bucket     = _bucket_for_score(score)

        if ticker not in price_map:
            continue

        stock_series = price_map[ticker]
        entry_price  = _get_price_on_or_after(stock_series, trade_date)
        if entry_price is None:
            continue

        spy_entry = _get_price_on_or_after(spy_series, trade_date)
        if spy_entry is None:
            continue

        for days in HOLDING_PERIODS:
            exit_date  = trade_date + timedelta(days=days)
            exit_price = _get_price_on_or_after(stock_series, exit_date)
            spy_exit   = _get_price_on_or_after(spy_series, exit_date)

            # Only record completed periods (exit price available)
            if exit_price is None or spy_exit is None:
                continue

            stock_return = (exit_price - entry_price) / entry_price * 100
            spy_return   = (spy_exit   - spy_entry)   / spy_entry   * 100
            alpha        = stock_return - spy_return

            results.append({
                "run_date":       run_date.isoformat(),
                "min_score":      min_score,
                "score_bucket":   bucket,
                "ticker":         ticker,
                "trade_date":     trade["trade_date"],
                "holding_days":   days,
                "entry_price":    round(entry_price, 4),
                "exit_price":     round(exit_price, 4),
                "return_pct":     round(stock_return, 4),
                "spy_return_pct": round(spy_return, 4),
                "alpha_pct":      round(alpha, 4),
            })

    logger.info("Computed %d backtest data points.", len(results))
    _store_results(results, db_path)
    return results


def _store_results(results: list[dict], db_path: str) -> None:
    """Insert backtest results, clearing stale rows for this run first."""
    if not results:
        return
    run_date  = results[0]["run_date"]
    min_score = results[0]["min_score"]

    conn = get_connection(db_path)
    try:
        conn.execute(
            "DELETE FROM backtest_results WHERE run_date = ? AND min_score = ?",
            (run_date, min_score),
        )
        conn.executemany(
            """
            INSERT INTO backtest_results
              (run_date, min_score, score_bucket, ticker, trade_date,
               holding_days, entry_price, exit_price,
               return_pct, spy_return_pct, alpha_pct)
            VALUES
              (:run_date, :min_score, :score_bucket, :ticker, :trade_date,
               :holding_days, :entry_price, :exit_price,
               :return_pct, :spy_return_pct, :alpha_pct)
            """,
            results,
        )
        conn.commit()
        logger.info("Stored %d backtest rows.", len(results))
    finally:
        conn.close()


def get_backtest_summary(
    min_score: float = 2.0,
    db_path: str = DB_PATH,
) -> dict:
    """
    Return aggregated backtest statistics grouped by score_bucket × holding_days.

    Response shape:
    {
      "generated_at": "...",
      "min_score": 2.0,
      "total_trades": 124,
      "buckets": [
        {
          "score_bucket": "3+",
          "holding_days": 30,
          "trade_count": 34,
          "avg_return_pct": 8.2,
          "avg_spy_return_pct": 1.1,
          "avg_alpha_pct": 7.1,
          "win_rate_pct": 72.5,
          "best_trade": {"ticker": "NVDA", "return_pct": 42.3},
          "worst_trade": {"ticker": "XYZ", "return_pct": -18.1},
        },
        ...
      ]
    }
    """
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT score_bucket, holding_days, ticker,
                   return_pct, spy_return_pct, alpha_pct
            FROM backtest_results
            WHERE min_score <= ?
            """,
            (min_score,),
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        # No cached results — run backtest on the fly (may be slow)
        logger.info("No cached backtest results — running live backtest.")
        run_backtest(min_score=min_score, lookback_days=365, db_path=db_path)
        return get_backtest_summary(min_score=min_score, db_path=db_path)

    df = pd.DataFrame(rows_to_dicts(rows))

    bucket_order = ["3+", "2-3", "1-2", "0-1"]
    buckets_out = []

    for bucket in bucket_order:
        for days in HOLDING_PERIODS:
            sub = df[(df["score_bucket"] == bucket) & (df["holding_days"] == days)]
            if sub.empty:
                continue

            wins = (sub["return_pct"] > 0).sum()
            best_idx  = sub["return_pct"].idxmax()
            worst_idx = sub["return_pct"].idxmin()

            buckets_out.append({
                "score_bucket":      bucket,
                "holding_days":      days,
                "trade_count":       int(len(sub)),
                "avg_return_pct":    round(float(sub["return_pct"].mean()), 2),
                "avg_spy_return_pct": round(float(sub["spy_return_pct"].mean()), 2),
                "avg_alpha_pct":     round(float(sub["alpha_pct"].mean()), 2),
                "win_rate_pct":      round(float(wins / len(sub) * 100), 1),
                "best_trade":  {
                    "ticker":     sub.loc[best_idx,  "ticker"],
                    "return_pct": round(float(sub.loc[best_idx,  "return_pct"]), 2),
                },
                "worst_trade": {
                    "ticker":     sub.loc[worst_idx, "ticker"],
                    "return_pct": round(float(sub.loc[worst_idx, "return_pct"]), 2),
                },
            })

    return {
        "generated_at":  datetime.utcnow().isoformat() + "Z",
        "min_score":      min_score,
        "total_trades":   int(len(df["ticker"].unique()) if not df.empty else 0),
        "buckets":        buckets_out,
    }


def get_ticker_backtest(ticker: str, db_path: str = DB_PATH) -> list[dict]:
    """Return all backtest rows for a specific ticker."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT * FROM backtest_results
            WHERE ticker = ?
            ORDER BY trade_date DESC, holding_days
            """,
            (ticker.upper(),),
        ).fetchall()
    finally:
        conn.close()
    return rows_to_dicts(rows)
