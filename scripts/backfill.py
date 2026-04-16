#!/usr/bin/env python3
"""
Tidemark Data — Historical backfill script.

Runs the EDGAR Form 4 and 13F collectors over a longer date range
to build historical depth.  Run this once after initial deployment
to seed the database with real SEC data.

Usage:
    python scripts/backfill.py --days 180
    python scripts/backfill.py --days 365 --dataset insider
    python scripts/backfill.py --days 90 --dataset 13f
"""

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import DB_PATH
from backend.database.connection import init_db
from backend.collectors.edgar_insider import EdgarInsiderCollector
from backend.collectors.edgar_13f import Edgar13FCollector
from backend.processors.cluster_detector import detect_and_store_clusters
from backend.processors.holdings_diff import compute_holdings_diff

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


def backfill_insider(days: int) -> None:
    logger.info("Starting insider backfill: %d days", days)
    collector = EdgarInsiderCollector(db_path=DB_PATH, lookback_days=days)
    n = collector.run()
    logger.info("Insider backfill complete: %d new records", n)

    logger.info("Running cluster detection...")
    clusters = detect_and_store_clusters(db_path=DB_PATH)
    logger.info("Detected %d clusters", len(clusters))


def backfill_13f(days: int) -> None:
    logger.info("Starting 13F backfill: %d days", days)
    collector = Edgar13FCollector(db_path=DB_PATH, lookback_days=days)
    n = collector.run()
    logger.info("13F backfill complete: %d new records", n)

    logger.info("Computing Q-o-Q deltas...")
    updated = compute_holdings_diff(db_path=DB_PATH)
    logger.info("Updated %d holding rows with deltas", updated)


def main():
    parser = argparse.ArgumentParser(description="Tidemark Data historical backfill")
    parser.add_argument(
        "--days", type=int, default=180,
        help="Number of days to look back (default: 180)"
    )
    parser.add_argument(
        "--dataset", choices=["insider", "13f", "all"], default="all",
        help="Which dataset to backfill (default: all)"
    )
    args = parser.parse_args()

    init_db(DB_PATH)

    if args.dataset in ("insider", "all"):
        backfill_insider(args.days)

    if args.dataset in ("13f", "all"):
        backfill_13f(max(args.days, 60))  # 13Fs need at least 60 days for quarterly coverage


if __name__ == "__main__":
    main()
