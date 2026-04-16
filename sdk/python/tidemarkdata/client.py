"""
Tidemark Data Python SDK — Client
"""

import time
import json
from typing import Any, Optional

import requests

BASE_URL = "https://api.tidemarkdata.com"   # override with base_url= for self-hosted


class TidemarkError(Exception):
    """Base exception for all Tidemark SDK errors."""
    def __init__(self, message: str, status_code: int = 0):
        super().__init__(message)
        self.status_code = status_code


class AuthError(TidemarkError):
    """Raised on 401 / 403 responses."""


class RateLimitError(TidemarkError):
    """Raised on 429 daily limit exceeded."""


class Client:
    """
    Tidemark Data API client.

    Parameters
    ----------
    api_key : str
        Your Tidemark API key (starts with ``td_``).
    base_url : str, optional
        Override the default API base URL (useful for self-hosted instances).
    timeout : int
        Request timeout in seconds. Default 30.

    Examples
    --------
    >>> import tidemarkdata as td
    >>> client = td.Client(api_key="td_your_key")
    >>> df = client.insider_transactions(min_signal_score=2.0, format="df")
    >>> df.head()
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = BASE_URL,
        timeout: int = 30,
    ):
        if not api_key or not api_key.startswith("td_"):
            raise ValueError("api_key must start with 'td_'. Get yours at tidemarkdata.com/trial")
        self._key      = api_key
        self._base     = base_url.rstrip("/")
        self._timeout  = timeout
        self._session  = requests.Session()
        self._session.headers.update({
            "X-API-Key":    api_key,
            "User-Agent":   "tidemarkdata-python/1.0.0",
            "Accept":       "application/json",
        })

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get(self, path: str, params: dict | None = None) -> dict:
        url = f"{self._base}/api/v1{path}"
        p   = params or {}
        resp = self._session.get(url, params=p, timeout=self._timeout)
        return self._handle(resp)

    def _post(self, path: str, body: dict) -> dict:
        url  = f"{self._base}/api/v1{path}"
        resp = self._session.post(url, json=body, timeout=self._timeout)
        return self._handle(resp)

    @staticmethod
    def _handle(resp: requests.Response) -> dict:
        if resp.status_code == 401:
            raise AuthError("Invalid or expired API key.", resp.status_code)
        if resp.status_code == 403:
            raise AuthError("Access denied.", resp.status_code)
        if resp.status_code == 429:
            raise RateLimitError("Daily call limit reached. Resets at midnight UTC.", resp.status_code)
        if not resp.ok:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            raise TidemarkError(f"API error {resp.status_code}: {detail}", resp.status_code)
        return resp.json()

    @staticmethod
    def _to_df(records: list[dict]):
        """Convert a list of dicts to a pandas DataFrame if pandas is available."""
        try:
            import pandas as pd
            return pd.DataFrame(records)
        except ImportError:
            raise ImportError(
                "pandas is required for format='df'. "
                "Install it with: pip install pandas"
            )

    def _resolve(self, data: dict, fmt: str) -> Any:
        records = data.get("results", data)
        if fmt == "df":
            return self._to_df(records if isinstance(records, list) else [records])
        if fmt == "records":
            return records
        return data  # full response with metadata

    # ------------------------------------------------------------------
    # Core datasets
    # ------------------------------------------------------------------

    def insider_transactions(
        self,
        ticker:           Optional[str]   = None,
        date_from:        Optional[str]   = None,
        date_to:          Optional[str]   = None,
        transaction_type: Optional[str]   = None,
        min_signal_score: Optional[float] = None,
        min_value:        Optional[float] = None,
        clusters_only:    bool            = False,
        limit:            int             = 100,
        offset:           int             = 0,
        format:           str             = "df",
    ):
        """
        SEC Form 4 insider transactions, scored by conviction.

        Parameters
        ----------
        ticker : str, optional
            Filter by ticker symbol, e.g. ``"NVDA"``.
        min_signal_score : float, optional
            Only return records with score >= this value (0–5+).
        clusters_only : bool
            Only return records that are part of a multi-insider buying cluster.
        format : str
            ``"df"`` → pandas DataFrame (default), ``"records"`` → list of dicts,
            ``"raw"`` → full JSON with metadata.

        Returns
        -------
        DataFrame | list[dict] | dict
        """
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if ticker:           params["ticker"]           = ticker.upper()
        if date_from:        params["date_from"]        = date_from
        if date_to:          params["date_to"]          = date_to
        if transaction_type: params["transaction_type"] = transaction_type
        if min_signal_score is not None: params["min_signal_score"] = min_signal_score
        if min_value is not None:        params["min_value"]        = min_value
        if clusters_only:    params["clusters_only"]    = "true"

        data = self._get("/insider-transactions", params)
        return self._resolve(data, format)

    def congressional_trades(
        self,
        ticker:    Optional[str]  = None,
        member:    Optional[str]  = None,
        chamber:   Optional[str]  = None,
        party:     Optional[str]  = None,
        date_from: Optional[str]  = None,
        date_to:   Optional[str]  = None,
        committee_relevant: Optional[bool] = None,
        limit:     int  = 100,
        format:    str  = "df",
    ):
        """Congressional stock trading disclosures (Senate + House)."""
        params: dict[str, Any] = {"limit": limit}
        if ticker:   params["ticker"]  = ticker.upper()
        if member:   params["member"]  = member
        if chamber:  params["chamber"] = chamber
        if party:    params["party"]   = party.upper() if party else None
        if date_from: params["date_from"] = date_from
        if date_to:   params["date_to"]   = date_to
        if committee_relevant is not None:
            params["committee_relevant"] = "true" if committee_relevant else "false"
        data = self._get("/congressional-trades", params)
        return self._resolve(data, format)

    def institutional_holdings(
        self,
        ticker:            Optional[str]   = None,
        filer:             Optional[str]   = None,
        period:            Optional[str]   = None,
        new_positions_only: bool           = False,
        exits_only:        bool            = False,
        min_value:         Optional[float] = None,
        limit:             int             = 100,
        format:            str             = "df",
    ):
        """13F institutional holdings — positions, entries, exits, and sizing changes."""
        params: dict[str, Any] = {"limit": limit}
        if ticker:  params["ticker"] = ticker.upper()
        if filer:   params["filer"]  = filer
        if period:  params["period"] = period
        if new_positions_only: params["new_positions_only"] = "true"
        if exits_only:         params["exits_only"]         = "true"
        if min_value is not None: params["min_value"]       = min_value
        data = self._get("/institutional-holdings", params)
        return self._resolve(data, format)

    def clusters(self, days: int = 14, min_insiders: int = 2, format: str = "records"):
        """Active multi-insider buying clusters — highest-conviction signal."""
        data = self._get("/clusters", {"days": days, "min_insiders": min_insiders})
        return self._resolve(data, format)

    # ------------------------------------------------------------------
    # Alternative datasets
    # ------------------------------------------------------------------

    def gov_contracts(
        self,
        ticker:    Optional[str]   = None,
        company:   Optional[str]   = None,
        date_from: Optional[str]   = None,
        date_to:   Optional[str]   = None,
        min_value: Optional[float] = None,
        keywords:  Optional[str]   = None,
        limit:     int             = 100,
        format:    str             = "df",
    ):
        """Federal contract awards from USASpending.gov, mapped to tickers."""
        params: dict[str, Any] = {"limit": limit}
        if ticker:    params["ticker"]    = ticker.upper()
        if company:   params["company"]   = company
        if date_from: params["date_from"] = date_from
        if date_to:   params["date_to"]   = date_to
        if min_value is not None: params["min_value"] = min_value
        if keywords:  params["keywords"]  = keywords
        data = self._get("/gov-contracts", params)
        return self._resolve(data, format)

    def fda_pipeline(
        self,
        ticker:    Optional[str] = None,
        company:   Optional[str] = None,
        date_from: Optional[str] = None,
        date_to:   Optional[str] = None,
        limit:     int           = 100,
        format:    str           = "df",
    ):
        """FDA drug & device application actions from openFDA."""
        params: dict[str, Any] = {"limit": limit}
        if ticker:    params["ticker"]    = ticker.upper()
        if company:   params["company"]   = company
        if date_from: params["date_from"] = date_from
        if date_to:   params["date_to"]   = date_to
        data = self._get("/fda-pipeline", params)
        return self._resolve(data, format)

    def tsa_traffic(
        self,
        date_from: Optional[str] = None,
        date_to:   Optional[str] = None,
        format:    str           = "df",
    ):
        """Daily TSA checkpoint volumes with year-over-year comparison."""
        params: dict[str, Any] = {}
        if date_from: params["date_from"] = date_from
        if date_to:   params["date_to"]   = date_to
        data = self._get("/tsa-traffic", params)
        return self._resolve(data, format)

    def sentiment(
        self,
        ticker:    Optional[str] = None,
        date_from: Optional[str] = None,
        date_to:   Optional[str] = None,
        format:    str           = "df",
    ):
        """Reddit social sentiment (r/WSB, r/investing, r/stocks) by ticker."""
        params: dict[str, Any] = {}
        if ticker:    params["ticker"]    = ticker.upper()
        if date_from: params["date_from"] = date_from
        if date_to:   params["date_to"]   = date_to
        data = self._get("/sentiment", params)
        return self._resolve(data, format)

    def job_postings(
        self,
        sector:    Optional[str] = None,
        date_from: Optional[str] = None,
        date_to:   Optional[str] = None,
        format:    str           = "df",
    ):
        """BLS JOLTS — job openings, hires, quits, layoffs by sector."""
        params: dict[str, Any] = {}
        if sector:    params["sector"]    = sector
        if date_from: params["date_from"] = date_from
        if date_to:   params["date_to"]   = date_to
        data = self._get("/job-postings", params)
        return self._resolve(data, format)

    def patent_activity(
        self,
        ticker:    Optional[str] = None,
        company:   Optional[str] = None,
        date_from: Optional[str] = None,
        date_to:   Optional[str] = None,
        keywords:  Optional[str] = None,
        limit:     int           = 100,
        format:    str           = "df",
    ):
        """USPTO patent grants by company/ticker — R&D pipeline signal."""
        params: dict[str, Any] = {"limit": limit}
        if ticker:    params["ticker"]    = ticker.upper()
        if company:   params["company"]   = company
        if date_from: params["date_from"] = date_from
        if date_to:   params["date_to"]   = date_to
        if keywords:  params["keywords"]  = keywords
        data = self._get("/patent-activity", params)
        return self._resolve(data, format)

    # ------------------------------------------------------------------
    # Analytics
    # ------------------------------------------------------------------

    def backtest(
        self,
        min_score:    float = 2.0,
        lookback_days: int  = 365,
        refresh:      bool  = False,
        format:       str   = "raw",
    ):
        """
        Backtest results for insider purchase signals vs SPY.
        Returns avg return, win rate, and alpha grouped by score bucket × holding period.
        """
        params: dict[str, Any] = {
            "min_score":     min_score,
            "lookback_days": lookback_days,
            "refresh":       "true" if refresh else "false",
        }
        return self._get("/backtest", params)

    def cross_signals(self, ticker: str, format: str = "raw") -> dict:
        """All signal types for a single ticker — insider, congress, institutional, etc."""
        return self._get("/cross-signals", {"ticker": ticker.upper()})

    def sector_heatmap(self, days: int = 30, min_score: float = 1.0, format: str = "df"):
        """Sector-level insider buying activity intensity."""
        data = self._get("/sector-heatmap", {"days": days, "min_score": min_score})
        return self._resolve(data, format)

    # ------------------------------------------------------------------
    # Canadian markets
    # ------------------------------------------------------------------

    def ca_insider_transactions(
        self,
        ticker:           Optional[str] = None,
        transaction_type: Optional[str] = None,
        limit:            int           = 100,
        format:           str           = "df",
    ):
        """Canadian insider filings from SEDAR+ (TSX-listed companies)."""
        params: dict[str, Any] = {"limit": limit}
        if ticker:           params["ticker"]           = ticker
        if transaction_type: params["transaction_type"] = transaction_type
        data = self._get("/ca-insider-transactions", params)
        return self._resolve(data, format)

    def ca_economic(
        self,
        category:  Optional[str] = None,
        series_id: Optional[str] = None,
        limit:     int           = 200,
        format:    str           = "df",
    ):
        """Statistics Canada + Bank of Canada macro indicators (CPI, rates, FX, GDP)."""
        params: dict[str, Any] = {"limit": limit}
        if category:  params["category"]  = category
        if series_id: params["series_id"] = series_id
        data = self._get("/ca-economic", params)
        return self._resolve(data, format)

    # ------------------------------------------------------------------
    # Watchlist & Alerts
    # ------------------------------------------------------------------

    def get_watchlist(self) -> list[dict]:
        """Return tickers in your watchlist."""
        return self._get("/watchlist").get("watchlist", [])

    def add_to_watchlist(self, ticker: str, note: str = "") -> dict:
        """Add a ticker to your watchlist."""
        return self._post("/watchlist", {"ticker": ticker.upper(), "note": note})

    # ------------------------------------------------------------------
    # AI Data Lab
    # ------------------------------------------------------------------

    def query(
        self,
        prompt: str,
        poll_interval: float = 2.0,
        max_wait: float = 60.0,
        format: str = "df",
    ):
        """
        Natural language data compilation via Claude AI.

        Submits the query, polls until complete, and returns results.

        Parameters
        ----------
        prompt : str
            Plain-English description of the data you need.
            e.g. ``"Defense contracts over $500M in the last 30 days"``
        poll_interval : float
            Seconds between status polls. Default 2.0.
        max_wait : float
            Maximum seconds to wait for completion. Default 60.
        format : str
            ``"df"`` → combined pandas DataFrame, ``"raw"`` → full result dict.

        Returns
        -------
        DataFrame | dict
        """
        resp       = self._post("/data-request", {"query": prompt})
        request_id = resp["request_id"]
        waited     = 0.0

        while waited < max_wait:
            time.sleep(poll_interval)
            waited += poll_interval
            status = self._get(f"/data-requests/{request_id}")
            if status["status"] == "complete":
                if format == "raw":
                    return status
                # Combine all dataset result lists into one DataFrame
                all_records: list[dict] = []
                for dataset, rows in (status.get("results") or {}).items():
                    if isinstance(rows, list):
                        for r in rows:
                            all_records.append({"_dataset": dataset, **r})
                return self._to_df(all_records)
            if status["status"] == "error":
                raise TidemarkError(f"Data request failed: {status.get('error_msg', 'unknown error')}")

        raise TidemarkError(f"Request {request_id} timed out after {max_wait}s. Try polling manually.")
