"""
Tidemark Data — Congressional trading disclosure collector.

The Senate eFD and House disclosure systems are session-based and not
amenable to simple HTTP scraping without JS rendering.

For the initial MVP we generate realistic seed data (scripts/seed_data.py).
This module provides the base structure and a stub collect() so the
architecture is complete and real scraping can be dropped in later.

Real implementation options:
  - Playwright/Selenium for JS-heavy Senate eFD portal
  - Senate bulk data via efdsearch.senate.gov/search/results/ (POST endpoint)
  - Quiver Quant's public congressional data mirror (free CSV)
  - House XML: https://disclosures-clerk.house.gov/public_disc/financial-pdfs/
"""

import logging
from datetime import date, timedelta

from backend.collectors.base_collector import BaseCollector
from backend.config import DB_PATH
from backend.database.connection import get_connection
from backend.processors.committee_mapper import get_committee_relevance

logger = logging.getLogger(__name__)


class CongressionalCollector(BaseCollector):
    name = "congressional"

    def __init__(self, db_path: str = DB_PATH, lookback_days: int = 60):
        super().__init__(db_path=db_path, lookback_days=lookback_days)

    def collect(self) -> list[dict]:
        """
        Stub — real implementation would scrape Senate eFD / House clerk.
        Returns empty list; seed_data.py populates the table for the MVP.
        """
        logger.info(
            "Congressional collector: production scraping not yet wired. "
            "Use scripts/seed_data.py to populate sample data."
        )
        return []

    def store(self, records: list[dict]) -> int:
        if not records:
            return 0
        conn = get_connection(self.db_path)
        inserted = 0
        try:
            for rec in records:
                try:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO congressional_trades (
                            disclosure_id, disclosure_date, trade_date,
                            member_name, chamber, party, state, district,
                            committees, ticker, asset_description,
                            transaction_type, amount_range_low, amount_range_high,
                            sector, committee_relevance, source_url, collected_at
                        ) VALUES (
                            :disclosure_id, :disclosure_date, :trade_date,
                            :member_name, :chamber, :party, :state, :district,
                            :committees, :ticker, :asset_description,
                            :transaction_type, :amount_range_low, :amount_range_high,
                            :sector, :committee_relevance, :source_url, :collected_at
                        )
                        """,
                        rec,
                    )
                    if conn.execute("SELECT changes()").fetchone()[0]:
                        inserted += 1
                except Exception as exc:
                    logger.debug("Row insert failed: %s", exc)
            conn.commit()
        finally:
            conn.close()
        return inserted
