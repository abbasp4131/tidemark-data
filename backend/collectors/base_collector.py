"""
Tidemark Data — Abstract base collector.

All dataset collectors inherit from BaseCollector, which provides:
  - Throttled HTTP session (respects SEC 10 req/s limit)
  - Structured logging
  - Retry logic with exponential back-off
  - Abstract interface: collect() → list[dict], store(records), run()
"""

import abc
import logging
import time
from datetime import datetime, timezone

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from backend.config import (
    SEC_USER_AGENT,
    SEC_REQUEST_DELAY,
    SEC_MAX_RETRIES,
    SEC_RETRY_BACKOFF,
)
from backend.database.connection import get_connection, DB_PATH

logger = logging.getLogger(__name__)


class BaseCollector(abc.ABC):
    """Abstract base class for all Tidemark data collectors."""

    #: Override in subclasses with e.g. "edgar_insider"
    name: str = "base"

    def __init__(self, db_path: str = DB_PATH, lookback_days: int = 5):
        self.db_path = db_path
        self.lookback_days = lookback_days
        self._last_request_at: float = 0.0
        self._session = self._build_session()

    # ------------------------------------------------------------------
    # HTTP helpers
    # ------------------------------------------------------------------

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update({
            "User-Agent": SEC_USER_AGENT,
            "Accept-Encoding": "gzip, deflate",
            "Accept": "application/json, application/xml, text/html, */*",
        })
        retry = Retry(
            total=SEC_MAX_RETRIES,
            backoff_factor=SEC_RETRY_BACKOFF,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _throttled_get(self, url: str, **kwargs) -> requests.Response:
        """GET with rate limiting (10 req/s hard cap from SEC)."""
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < SEC_REQUEST_DELAY:
            time.sleep(SEC_REQUEST_DELAY - elapsed)

        logger.debug("GET %s", url)
        resp = self._session.get(url, timeout=30, **kwargs)
        self._last_request_at = time.monotonic()
        resp.raise_for_status()
        return resp

    # ------------------------------------------------------------------
    # Abstract interface
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def collect(self) -> list[dict]:
        """
        Fetch raw data from the source, parse it, and return a list of
        record dicts ready for storage.  Must be idempotent.
        """

    @abc.abstractmethod
    def store(self, records: list[dict]) -> int:
        """
        Upsert records into the database.  Returns the number of new rows
        inserted (duplicates silently skipped).
        """

    # ------------------------------------------------------------------
    # Orchestration
    # ------------------------------------------------------------------

    def run(self) -> int:
        """
        Full collect → store pipeline.
        Returns the number of new records stored.
        """
        started = datetime.now(timezone.utc)
        logger.info("[%s] Collection run started at %s", self.name, started.isoformat())

        try:
            records = self.collect()
            logger.info("[%s] Collected %d raw records", self.name, len(records))
        except Exception:
            logger.exception("[%s] collect() failed", self.name)
            return 0

        if not records:
            logger.info("[%s] No new records to store", self.name)
            return 0

        try:
            inserted = self.store(records)
            logger.info("[%s] Stored %d new records", self.name, inserted)
        except Exception:
            logger.exception("[%s] store() failed", self.name)
            return 0

        elapsed = (datetime.now(timezone.utc) - started).total_seconds()
        logger.info("[%s] Run complete in %.1fs — %d new rows", self.name, elapsed, inserted)
        return inserted

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    @staticmethod
    def utcnow_iso() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    @staticmethod
    def safe_float(value) -> float | None:
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def safe_int(value) -> int | None:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
