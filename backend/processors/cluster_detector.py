"""
Tidemark Data — Multi-insider buying cluster detector.

A cluster is defined as 2 or more DISTINCT insiders making Purchase
transactions at the same company (same ticker) within a rolling
CLUSTER_WINDOW_DAYS day window.

When a cluster is detected:
  1. A shared cluster_id is assigned to all qualifying rows (UUID4 string).
  2. The signal_score of each row is boosted by CLUSTER_BOOST.

This is run as a post-processing step after each collection run or
on-demand via the /api/v1/clusters endpoint.

Academic basis:
  Jeng, Metrick & Zeckhauser (2003); Seyhun (1998); Cohen, Malloy & Pomorski
  (2012) — all document that multi-insider buying at the same firm within
  a short window is a substantially stronger predictor of forward returns
  than individual insider purchases.
"""

import logging
import uuid
from collections import defaultdict
from datetime import date, timedelta

from backend.config import CLUSTER_WINDOW_DAYS, CLUSTER_MIN_INSIDERS, DB_PATH
from backend.database.connection import get_connection
from backend.processors.signal_scorer import apply_cluster_boost

logger = logging.getLogger(__name__)


def detect_and_store_clusters(
    db_path: str = DB_PATH,
    window_days: int = CLUSTER_WINDOW_DAYS,
    min_insiders: int = CLUSTER_MIN_INSIDERS,
) -> list[dict]:
    """
    Scan insider_transactions for new clusters and update the database.

    Returns a list of cluster summary dicts:
      {cluster_id, ticker, company_name, insiders: [...], start_date, end_date, trade_count}
    """
    conn = get_connection(db_path)
    try:
        # Fetch all Purchase transactions, most recent first
        rows = conn.execute(
            """
            SELECT id, ticker, company_name, insider_name, trade_date,
                   signal_score, cluster_id
            FROM insider_transactions
            WHERE transaction_type = 'Purchase'
            ORDER BY ticker, trade_date
            """
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return []

    # Group by ticker
    by_ticker: dict[str, list] = defaultdict(list)
    for r in rows:
        by_ticker[r["ticker"]].append(dict(r))

    clusters: list[dict] = []

    conn = get_connection(db_path)
    try:
        for ticker, txns in by_ticker.items():
            txns_sorted = sorted(txns, key=lambda x: x["trade_date"])
            n = len(txns_sorted)

            for i in range(n):
                anchor_date = date.fromisoformat(txns_sorted[i]["trade_date"])
                window_end = anchor_date + timedelta(days=window_days)

                # Collect all distinct insiders in window starting at i
                window_txns = [
                    t for t in txns_sorted[i:]
                    if date.fromisoformat(t["trade_date"]) <= window_end
                ]
                distinct_insiders = set(t["insider_name"] for t in window_txns)

                if len(distinct_insiders) < min_insiders:
                    continue

                # Check if a cluster_id already exists for these rows
                existing_ids = {
                    t["cluster_id"]
                    for t in window_txns
                    if t["cluster_id"]
                }
                cluster_id = existing_ids.pop() if existing_ids else str(uuid.uuid4())

                # Update database rows that don't yet have a cluster_id
                for t in window_txns:
                    if t["cluster_id"] != cluster_id:
                        new_score = (
                            apply_cluster_boost(t["signal_score"])
                            if not t["cluster_id"]   # only boost once
                            else t["signal_score"]
                        )
                        conn.execute(
                            """
                            UPDATE insider_transactions
                            SET cluster_id = ?, signal_score = ?
                            WHERE id = ?
                            """,
                            (cluster_id, new_score, t["id"]),
                        )

                cluster_dates = [
                    date.fromisoformat(t["trade_date"]) for t in window_txns
                ]
                clusters.append({
                    "cluster_id":   cluster_id,
                    "ticker":       ticker,
                    "company_name": window_txns[0].get("company_name"),
                    "insiders":     sorted(distinct_insiders),
                    "start_date":   min(cluster_dates).isoformat(),
                    "end_date":     max(cluster_dates).isoformat(),
                    "trade_count":  len(window_txns),
                })
                # Advance past this cluster to avoid double-counting
                break  # one cluster per ticker anchor

        conn.commit()
    finally:
        conn.close()

    # Deduplicate by cluster_id
    seen: set[str] = set()
    unique_clusters = []
    for c in clusters:
        if c["cluster_id"] not in seen:
            seen.add(c["cluster_id"])
            unique_clusters.append(c)

    logger.info("Detected %d clusters across %d tickers", len(unique_clusters), len(by_ticker))
    return unique_clusters


def get_active_clusters(
    db_path: str = DB_PATH,
    window_days: int = CLUSTER_WINDOW_DAYS,
    min_insiders: int = CLUSTER_MIN_INSIDERS,
) -> list[dict]:
    """
    Query the DB for tickers with active clusters within `window_days`.
    Used by the /api/v1/clusters endpoint (read-only, no writes).
    """
    from datetime import datetime, timezone
    cutoff = (
        date.today() - timedelta(days=window_days)
    ).isoformat()

    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT
                cluster_id,
                ticker,
                MAX(company_name) AS company_name,
                COUNT(DISTINCT insider_name) AS insider_count,
                COUNT(*) AS trade_count,
                MIN(trade_date) AS start_date,
                MAX(trade_date) AS end_date,
                GROUP_CONCAT(DISTINCT insider_name) AS insiders,
                MAX(signal_score) AS max_signal_score,
                MAX(sector) AS sector
            FROM insider_transactions
            WHERE transaction_type = 'Purchase'
              AND cluster_id IS NOT NULL
              AND trade_date >= ?
            GROUP BY cluster_id, ticker
            HAVING COUNT(DISTINCT insider_name) >= ?
            ORDER BY MAX(trade_date) DESC
            """,
            (cutoff, min_insiders),
        ).fetchall()
    finally:
        conn.close()

    return [
        {
            **dict(r),
            "insiders": r["insiders"].split(",") if r["insiders"] else [],
        }
        for r in rows
    ]
