"""
Tidemark Data — FastAPI application.

Core endpoints:
  POST /api/v1/trial                    — generate a 30-day free-trial API key
  GET  /api/v1/insider-transactions     — Form 4 insider trades
  GET  /api/v1/congressional-trades     — Congressional stock trading disclosures
  GET  /api/v1/institutional-holdings   — 13F institutional positions
  GET  /api/v1/clusters                 — Active multi-insider buying clusters
  GET  /health                          — Dataset record counts + status

Alternative data endpoints:
  GET  /api/v1/gov-contracts            — US government contract awards
  GET  /api/v1/fda-pipeline             — FDA drug/device approvals
  GET  /api/v1/tsa-traffic              — Daily TSA checkpoint volumes
  GET  /api/v1/sentiment                — Reddit social sentiment by ticker
  GET  /api/v1/job-postings             — BLS JOLTS labor flow data
  GET  /api/v1/patent-activity          — USPTO patent filings

Analytics:
  GET  /api/v1/backtest                 — Signal backtest vs SPY (real prices)
  GET  /api/v1/cross-signals            — All signals for a single ticker
  GET  /api/v1/sector-heatmap           — Sector-level insider buying activity

Watchlists & Alerts:
  GET/POST/DELETE /api/v1/watchlist     — Per-key ticker watchlist
  GET/POST/DELETE /api/v1/alerts        — Signal alert thresholds (webhook/email)

Canadian Markets:
  GET  /api/v1/ca-insider-transactions  — SEDAR+/SEDI insider filings (TSX)
  GET  /api/v1/ca-economic              — Statistics Canada + Bank of Canada data

AI Data Lab:
  POST /api/v1/data-request             — Submit natural language data query
  GET  /api/v1/data-requests/{id}       — Poll request status + results

Authentication:
  All data endpoints require ?api_key=<key> or X-API-Key header.
  Middleware enforces daily rate limits and tier access.

Response format: JSON by default; append &format=csv for CSV download.
"""

import csv
import io
import json
import logging
import secrets
import string
from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr

from backend.config import (
    API_PREFIX,
    CORS_ORIGINS,
    TIER_CONFIG,
    MAX_ROWS_PER_REQUEST,
    DB_PATH,
    CLUSTER_WINDOW_DAYS,
    CLUSTER_MIN_INSIDERS,
)
from backend.database.connection import get_connection, init_db, rows_to_dicts
from backend.processors.cluster_detector import get_active_clusters
from backend.ai_pipeline.request_parser import parse_data_request
from backend.ai_pipeline.task_executor import (
    create_request,
    execute_request_async,
    get_request_status,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Tidemark Data API",
    description="Structured alternative data from US government filings, Canadian markets, and proprietary signal analytics.",
    version="3.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    init_db(DB_PATH)
    logger.info("Tidemark Data API started. DB: %s", DB_PATH)


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def _generate_api_key(length: int = 40) -> str:
    alphabet = string.ascii_letters + string.digits
    return "td_" + "".join(secrets.choice(alphabet) for _ in range(length))


def _get_key_record(api_key: str) -> dict | None:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM api_keys WHERE api_key = ? AND is_active = 1",
            (api_key,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def _reset_daily_limit_if_needed(key_id: int, key_record: dict) -> dict:
    today = date.today().isoformat()
    if key_record.get("last_reset_date") != today:
        conn = get_connection()
        try:
            conn.execute(
                "UPDATE api_keys SET calls_today = 0, last_reset_date = ? WHERE id = ?",
                (today, key_id),
            )
            conn.commit()
        finally:
            conn.close()
        key_record["calls_today"] = 0
        key_record["last_reset_date"] = today
    return key_record


def _check_trial_expiry(key_record: dict) -> bool:
    if key_record.get("tier") != "trial":
        return True
    exp = key_record.get("trial_expires_at")
    if not exp:
        return True
    return date.today() <= date.fromisoformat(exp)


def _increment_call_count(key_id: int) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE api_keys SET calls_today = calls_today + 1 WHERE id = ?",
            (key_id,),
        )
        conn.commit()
    finally:
        conn.close()


def _log_request(
    key_id: int, endpoint: str, params: dict, response_rows: int
) -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO api_requests (api_key_id, endpoint, params, response_rows)
            VALUES (?, ?, ?, ?)
            """,
            (key_id, endpoint, json.dumps(params), response_rows),
        )
        conn.commit()
    finally:
        conn.close()


def authenticate(request: Request) -> dict:
    """
    Validate API key from query param or header.
    Returns the key_record dict on success.
    Raises HTTPException on failure.
    """
    api_key = (
        request.query_params.get("api_key")
        or request.headers.get("X-API-Key")
    )
    if not api_key:
        raise HTTPException(
            status_code=401,
            detail="API key required. Pass ?api_key=<key> or X-API-Key header.",
        )

    record = _get_key_record(api_key)
    if not record:
        raise HTTPException(status_code=401, detail="Invalid or inactive API key.")

    record = _reset_daily_limit_if_needed(record["id"], record)

    if not _check_trial_expiry(record):
        raise HTTPException(
            status_code=402,
            detail="Trial period expired. Upgrade to a paid plan at tidemarkdata.com/pricing.",
        )

    daily_limit = record.get("daily_limit", 0)
    if daily_limit > 0 and record.get("calls_today", 0) >= daily_limit:
        raise HTTPException(
            status_code=429,
            detail=f"Daily limit of {daily_limit} calls reached. Resets at midnight UTC.",
        )

    _increment_call_count(record["id"])
    return record


# ---------------------------------------------------------------------------
# CSV streaming helper
# ---------------------------------------------------------------------------

def _records_to_csv(records: list[dict], filename: str) -> StreamingResponse:
    if not records:
        buf = io.StringIO("No data found.\n")
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(records[0].keys()))
    writer.writeheader()
    writer.writerows(records)
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _build_response(
    records: list[dict],
    total: int,
    limit: int,
    offset: int,
    dataset: str,
    fmt: str,
    filename: str,
) -> Any:
    if fmt == "csv":
        return _records_to_csv(records, filename)
    return {
        "dataset":       dataset,
        "total_results": total,
        "limit":         limit,
        "offset":        offset,
        "results":       records,
    }


# ---------------------------------------------------------------------------
# Routes — Trial signup
# ---------------------------------------------------------------------------


class TrialRequest(BaseModel):
    client_name: str
    client_email: str
    firm: str = ""


@app.post(f"{API_PREFIX}/trial", summary="Generate 30-day free trial API key")
def create_trial_key(body: TrialRequest):
    """
    Register a new trial account.  Returns an API key valid for 30 days
    with 100 calls/day access to all three datasets.
    """
    api_key = _generate_api_key()
    trial_expires = (date.today() + timedelta(days=30)).isoformat()
    tier_cfg = TIER_CONFIG["trial"]

    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO api_keys
                (api_key, client_name, client_email, tier, datasets,
                 daily_limit, trial_expires_at, last_reset_date)
            VALUES (?, ?, ?, 'trial', ?, ?, ?, ?)
            """,
            (
                api_key,
                f"{body.client_name} — {body.firm}" if body.firm else body.client_name,
                body.client_email,
                json.dumps(tier_cfg["datasets"]),
                tier_cfg["daily_limit"],
                trial_expires,
                date.today().isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "api_key":       api_key,
        "tier":          "trial",
        "expires_at":    trial_expires,
        "daily_limit":   tier_cfg["daily_limit"],
        "datasets":      tier_cfg["datasets"],
        "documentation": "https://tidemarkdata.com/docs",
        "message":       (
            "Your free trial is active. Include ?api_key=<key> on all requests. "
            "Full documentation at /docs. "
            "Contact sales@tidemarkdata.com to upgrade."
        ),
    }


# ---------------------------------------------------------------------------
# Routes — Insider Transactions
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/insider-transactions", summary="SEC Form 4 insider transactions")
def get_insider_transactions(
    request: Request,
    ticker:           str | None = Query(None, description="Filter by ticker symbol (e.g. AAPL)"),
    date_from:        str | None = Query(None, description="Trade date from (YYYY-MM-DD)"),
    date_to:          str | None = Query(None, description="Trade date to (YYYY-MM-DD)"),
    transaction_type: str | None = Query(None, description="Purchase, Sale, Grant, etc."),
    min_signal_score: float | None = Query(None, description="Minimum signal score"),
    min_value:        float | None = Query(None, description="Minimum total_value (USD)"),
    clusters_only:    bool  = Query(False, description="Only return records in a cluster"),
    limit:            int   = Query(100, ge=1, le=MAX_ROWS_PER_REQUEST),
    offset:           int   = Query(0, ge=0),
    format:           str   = Query("json", description="json or csv"),
):
    key_record = authenticate(request)

    filters = []
    params: list[Any] = []

    if ticker:
        filters.append("ticker = ?")
        params.append(ticker.upper())
    if date_from:
        filters.append("trade_date >= ?")
        params.append(date_from)
    if date_to:
        filters.append("trade_date <= ?")
        params.append(date_to)
    if transaction_type:
        filters.append("transaction_type = ?")
        params.append(transaction_type)
    if min_signal_score is not None:
        filters.append("signal_score >= ?")
        params.append(min_signal_score)
    if min_value is not None:
        filters.append("total_value >= ?")
        params.append(min_value)
    if clusters_only:
        filters.append("cluster_id IS NOT NULL")

    where = ("WHERE " + " AND ".join(filters)) if filters else ""
    count_sql = f"SELECT COUNT(*) FROM insider_transactions {where}"
    data_sql = (
        f"SELECT filing_date, trade_date, ticker, company_name, company_cik, "
        f"insider_name, insider_title, is_officer, is_director, is_ten_pct_owner, "
        f"transaction_type, shares, price_per_share, total_value, shares_owned_after, "
        f"signal_score, cluster_id, sector, market_cap, source_url, collected_at "
        f"FROM insider_transactions {where} "
        f"ORDER BY trade_date DESC, signal_score DESC "
        f"LIMIT ? OFFSET ?"
    )

    conn = get_connection()
    try:
        total = conn.execute(count_sql, params).fetchone()[0]
        rows = conn.execute(data_sql, params + [limit, offset]).fetchall()
    finally:
        conn.close()

    records = rows_to_dicts(rows)
    _log_request(
        key_record["id"],
        "/insider-transactions",
        dict(request.query_params),
        len(records),
    )

    return _build_response(
        records, total, limit, offset,
        "insider_transactions", format,
        f"insider_transactions_{date.today()}.csv",
    )


# ---------------------------------------------------------------------------
# Routes — Congressional Trades
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/congressional-trades", summary="Congressional stock trading disclosures")
def get_congressional_trades(
    request: Request,
    ticker:              str | None = Query(None),
    member:              str | None = Query(None, description="Member name (partial match)"),
    chamber:             str | None = Query(None, description="Senate or House"),
    party:               str | None = Query(None, description="D, R, or I"),
    date_from:           str | None = Query(None),
    date_to:             str | None = Query(None),
    committee_relevant:  bool | None = Query(None, description="Filter committee-relevant trades"),
    limit:               int  = Query(100, ge=1, le=MAX_ROWS_PER_REQUEST),
    offset:              int  = Query(0, ge=0),
    format:              str  = Query("json"),
):
    key_record = authenticate(request)

    filters = []
    params: list[Any] = []

    if ticker:
        filters.append("ticker = ?")
        params.append(ticker.upper())
    if member:
        filters.append("member_name LIKE ?")
        params.append(f"%{member}%")
    if chamber:
        filters.append("chamber = ?")
        params.append(chamber)
    if party:
        filters.append("party = ?")
        params.append(party.upper())
    if date_from:
        filters.append("disclosure_date >= ?")
        params.append(date_from)
    if date_to:
        filters.append("disclosure_date <= ?")
        params.append(date_to)
    if committee_relevant is not None:
        filters.append("committee_relevance = ?")
        params.append(int(committee_relevant))

    where = ("WHERE " + " AND ".join(filters)) if filters else ""
    count_sql = f"SELECT COUNT(*) FROM congressional_trades {where}"
    data_sql = (
        f"SELECT disclosure_date, trade_date, member_name, chamber, party, state, "
        f"committees, ticker, asset_description, transaction_type, "
        f"amount_range_low, amount_range_high, sector, committee_relevance, "
        f"source_url, collected_at "
        f"FROM congressional_trades {where} "
        f"ORDER BY disclosure_date DESC "
        f"LIMIT ? OFFSET ?"
    )

    conn = get_connection()
    try:
        total = conn.execute(count_sql, params).fetchone()[0]
        rows = conn.execute(data_sql, params + [limit, offset]).fetchall()
    finally:
        conn.close()

    records = rows_to_dicts(rows)
    _log_request(
        key_record["id"],
        "/congressional-trades",
        dict(request.query_params),
        len(records),
    )

    return _build_response(
        records, total, limit, offset,
        "congressional_trades", format,
        f"congressional_trades_{date.today()}.csv",
    )


# ---------------------------------------------------------------------------
# Routes — Institutional Holdings
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/institutional-holdings", summary="13F institutional holdings")
def get_institutional_holdings(
    request: Request,
    ticker:            str | None = Query(None),
    filer:             str | None = Query(None, description="Fund name (partial match)"),
    period:            str | None = Query(None, description="Period date YYYY-MM-DD"),
    new_positions_only: bool = Query(False),
    exits_only:        bool = Query(False),
    min_value:         float | None = Query(None, description="Minimum value_thousands"),
    limit:             int  = Query(100, ge=1, le=MAX_ROWS_PER_REQUEST),
    offset:            int  = Query(0, ge=0),
    format:            str  = Query("json"),
):
    key_record = authenticate(request)

    filters = []
    params: list[Any] = []

    if ticker:
        filters.append("ticker = ?")
        params.append(ticker.upper())
    if filer:
        filters.append("filer_name LIKE ?")
        params.append(f"%{filer}%")
    if period:
        filters.append("period_date = ?")
        params.append(period)
    if new_positions_only:
        filters.append("is_new_position = 1")
    if exits_only:
        filters.append("is_exit = 1")
    if min_value is not None:
        filters.append("value_thousands >= ?")
        params.append(min_value)

    where = ("WHERE " + " AND ".join(filters)) if filters else ""
    count_sql = f"SELECT COUNT(*) FROM institutional_holdings {where}"
    data_sql = (
        f"SELECT filing_date, period_date, filer_name, filer_cik, ticker, "
        f"company_name, cusip, shares_held, value_thousands, share_change, "
        f"pct_change, pct_of_portfolio, is_new_position, is_exit, "
        f"source_url, collected_at "
        f"FROM institutional_holdings {where} "
        f"ORDER BY period_date DESC, value_thousands DESC "
        f"LIMIT ? OFFSET ?"
    )

    conn = get_connection()
    try:
        total = conn.execute(count_sql, params).fetchone()[0]
        rows = conn.execute(data_sql, params + [limit, offset]).fetchall()
    finally:
        conn.close()

    records = rows_to_dicts(rows)
    _log_request(
        key_record["id"],
        "/institutional-holdings",
        dict(request.query_params),
        len(records),
    )

    return _build_response(
        records, total, limit, offset,
        "institutional_holdings", format,
        f"institutional_holdings_{date.today()}.csv",
    )


# ---------------------------------------------------------------------------
# Routes — Insider Buying Clusters
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/clusters", summary="Active multi-insider buying clusters")
def get_clusters(
    request: Request,
    days:         int = Query(CLUSTER_WINDOW_DAYS, ge=1, le=90, description="Lookback window (days)"),
    min_insiders: int = Query(CLUSTER_MIN_INSIDERS, ge=2, le=10),
):
    key_record = authenticate(request)

    clusters = get_active_clusters(
        db_path=DB_PATH,
        window_days=days,
        min_insiders=min_insiders,
    )

    _log_request(
        key_record["id"],
        "/clusters",
        dict(request.query_params),
        len(clusters),
    )

    return {
        "dataset":        "insider_clusters",
        "lookback_days":  days,
        "min_insiders":   min_insiders,
        "total_results":  len(clusters),
        "results":        clusters,
    }


# ---------------------------------------------------------------------------
# Routes — Government Contracts
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/gov-contracts", summary="US government contract awards (USASpending.gov)")
def get_gov_contracts(
    request:  Request,
    ticker:   str | None = Query(None, description="Recipient company ticker (e.g. LMT)"),
    company:  str | None = Query(None, description="Recipient company name (partial match)"),
    date_from: str | None = Query(None, description="Award date from (YYYY-MM-DD)"),
    date_to:   str | None = Query(None, description="Award date to (YYYY-MM-DD)"),
    min_value: float | None = Query(None, description="Minimum contract value (USD)"),
    keywords:  str | None = Query(None, description="Comma-separated keyword search"),
    limit:     int = Query(100, ge=1, le=MAX_ROWS_PER_REQUEST),
    format:    str = Query("json"),
):
    """
    Live government contract awards from USASpending.gov.
    Useful for defense, government IT, and healthcare contract flow.
    """
    key_record = authenticate(request)

    from backend.collectors.gov_contracts import collect_gov_contracts

    filters = {
        "ticker":    ticker,
        "company":   company,
        "date_from": date_from,
        "date_to":   date_to,
        "min_value": min_value,
        "keywords":  [k.strip() for k in keywords.split(",")] if keywords else [],
    }

    records = collect_gov_contracts(filters)[:limit]

    _log_request(key_record["id"], "/gov-contracts", dict(request.query_params), len(records))

    if format == "csv":
        return _records_to_csv(records, f"gov_contracts_{date.today()}.csv")

    return {
        "dataset":       "gov_contracts",
        "total_results": len(records),
        "source":        "USASpending.gov",
        "results":       records,
    }


# ---------------------------------------------------------------------------
# Routes — FDA Pipeline
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/fda-pipeline", summary="FDA drug & device pipeline (openFDA)")
def get_fda_pipeline(
    request:  Request,
    ticker:   str | None = Query(None),
    company:  str | None = Query(None, description="Sponsor name (partial match)"),
    date_from: str | None = Query(None, description="Approval/submission date from"),
    date_to:   str | None = Query(None, description="Approval/submission date to"),
    limit:     int = Query(100, ge=1, le=MAX_ROWS_PER_REQUEST),
    format:    str = Query("json"),
):
    """
    FDA drug application actions from openFDA.
    NDA/BLA approvals, tentative approvals, and recent submissions.
    """
    key_record = authenticate(request)

    from backend.collectors.fda_pipeline import collect_fda_pipeline

    filters = {
        "ticker":    ticker,
        "company":   company,
        "date_from": date_from,
        "date_to":   date_to,
    }

    records = collect_fda_pipeline(filters)[:limit]

    _log_request(key_record["id"], "/fda-pipeline", dict(request.query_params), len(records))

    if format == "csv":
        return _records_to_csv(records, f"fda_pipeline_{date.today()}.csv")

    return {
        "dataset":       "fda_pipeline",
        "total_results": len(records),
        "source":        "openFDA",
        "results":       records,
    }


# ---------------------------------------------------------------------------
# Routes — TSA Traffic
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/tsa-traffic", summary="TSA daily checkpoint passenger volumes")
def get_tsa_traffic(
    request:   Request,
    date_from: str | None = Query(None),
    date_to:   str | None = Query(None),
    format:    str = Query("json"),
):
    """
    TSA airport checkpoint daily traveler counts with year-over-year comparison.
    Leading indicator for airlines, hotels, and consumer travel spend.
    """
    key_record = authenticate(request)

    from backend.collectors.tsa_traffic import collect_tsa_traffic

    filters = {"date_from": date_from, "date_to": date_to}
    records = collect_tsa_traffic(filters)

    _log_request(key_record["id"], "/tsa-traffic", dict(request.query_params), len(records))

    if format == "csv":
        return _records_to_csv(records, f"tsa_traffic_{date.today()}.csv")

    return {
        "dataset":       "tsa_traffic",
        "total_results": len(records),
        "source":        "TSA.gov",
        "sector_signal": "Airlines, Hotels, Consumer Discretionary Travel",
        "results":       records,
    }


# ---------------------------------------------------------------------------
# Routes — Social Sentiment
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/sentiment", summary="Reddit social sentiment by ticker")
def get_sentiment(
    request:  Request,
    ticker:   str | None = Query(None, description="Ticker symbol (e.g. NVDA)"),
    date_from: str | None = Query(None),
    date_to:   str | None = Query(None),
    format:    str = Query("json"),
):
    """
    Daily sentiment aggregates from r/WallStreetBets, r/investing, r/stocks.
    Mention count, sentiment score (-1 to +1), top post by engagement.
    """
    key_record = authenticate(request)

    from backend.collectors.sentiment import collect_sentiment

    filters = {"ticker": ticker, "date_from": date_from, "date_to": date_to}
    records = collect_sentiment(filters)

    _log_request(key_record["id"], "/sentiment", dict(request.query_params), len(records))

    if format == "csv":
        return _records_to_csv(records, f"sentiment_{date.today()}.csv")

    return {
        "dataset":       "sentiment",
        "total_results": len(records),
        "source":        "Reddit (r/WallStreetBets, r/investing, r/stocks)",
        "results":       records,
    }


# ---------------------------------------------------------------------------
# Routes — Job Postings
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/job-postings", summary="BLS JOLTS labor flow data by sector")
def get_job_postings(
    request:  Request,
    sector:   str | None = Query(None, description="Sector filter (e.g. healthcare, tech)"),
    date_from: str | None = Query(None),
    date_to:   str | None = Query(None),
    format:    str = Query("json"),
):
    """
    Monthly BLS JOLTS data: job openings, hires, quits, layoffs by sector.
    Quits rate is a leading indicator of wage pressure and consumer confidence.
    """
    key_record = authenticate(request)

    from backend.collectors.job_postings import collect_job_postings

    filters = {"sector": sector, "date_from": date_from, "date_to": date_to}
    records = collect_job_postings(filters)

    _log_request(key_record["id"], "/job-postings", dict(request.query_params), len(records))

    if format == "csv":
        return _records_to_csv(records, f"job_postings_{date.today()}.csv")

    return {
        "dataset":       "job_postings",
        "total_results": len(records),
        "source":        "BLS JOLTS",
        "results":       records,
    }


# ---------------------------------------------------------------------------
# Routes — Patent Activity
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/patent-activity", summary="USPTO patent filings by company")
def get_patent_activity(
    request:  Request,
    ticker:   str | None = Query(None),
    company:  str | None = Query(None, description="Assignee company name"),
    date_from: str | None = Query(None),
    date_to:   str | None = Query(None),
    keywords:  str | None = Query(None, description="Patent title keywords"),
    limit:     int = Query(100, ge=1, le=MAX_ROWS_PER_REQUEST),
    format:    str = Query("json"),
):
    """
    Recent USPTO patent grants by company/ticker.
    R&D pipeline signal, competitive moat tracker, IP estate analysis.
    """
    key_record = authenticate(request)

    from backend.collectors.patent_activity import collect_patent_activity

    filters = {
        "ticker":    ticker,
        "company":   company,
        "date_from": date_from,
        "date_to":   date_to,
        "keywords":  [k.strip() for k in keywords.split(",")] if keywords else [],
    }

    records = collect_patent_activity(filters)[:limit]

    _log_request(key_record["id"], "/patent-activity", dict(request.query_params), len(records))

    if format == "csv":
        return _records_to_csv(records, f"patent_activity_{date.today()}.csv")

    return {
        "dataset":       "patent_activity",
        "total_results": len(records),
        "source":        "USPTO PatentsView",
        "results":       records,
    }


# ---------------------------------------------------------------------------
# Routes — AI Data Lab
# ---------------------------------------------------------------------------


class DataLabRequest(BaseModel):
    query: str


@app.post(f"{API_PREFIX}/data-request", summary="AI Data Lab — natural language data query")
def submit_data_request(body: DataLabRequest, request: Request):
    """
    Submit a plain-English data request. Claude parses your query into a collection
    plan and executes it across relevant datasets in the background.

    Returns immediately with a request_id. Poll GET /data-requests/{id} for results.

    Example queries:
    - "Show me defense company contracts over $10M in the last 30 days"
    - "FDA approvals for oncology drugs this quarter"
    - "Insider buying clusters in healthcare stocks"
    - "TSA traffic vs prior year for the last 2 weeks"
    """
    key_record = authenticate(request)

    if not body.query or len(body.query.strip()) < 5:
        raise HTTPException(status_code=400, detail="Query too short. Describe what data you need.")

    if len(body.query) > 1000:
        raise HTTPException(status_code=400, detail="Query too long. Keep it under 1000 characters.")

    # Parse the natural language query with Claude
    plan = parse_data_request(body.query.strip())

    # Create request record and kick off background execution
    request_id = create_request(body.query.strip(), key_record["id"], plan)
    execute_request_async(request_id)

    _log_request(key_record["id"], "/data-request", {"query": body.query[:100]}, 0)

    return {
        "request_id":   request_id,
        "status":       "processing",
        "parsed_plan":  plan,
        "poll_url":     f"/api/v1/data-requests/{request_id}",
        "message": (
            "Your data request is being compiled. "
            f"Poll GET /api/v1/data-requests/{request_id} for results. "
            "Most requests complete in 5–30 seconds."
        ),
    }


@app.get(f"{API_PREFIX}/data-requests/{{request_id}}", summary="Poll AI Data Lab request status")
def get_data_request(request_id: str, request: Request):
    """
    Check the status and retrieve results for an AI Data Lab request.

    Status values: pending → processing → complete | error
    Results are grouped by dataset when status = complete.
    """
    key_record = authenticate(request)

    result = get_request_status(request_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Request {request_id} not found.")

    # Security: only the key that created it can read it
    if result.get("api_key_id") != key_record["id"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    return result


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


@app.get("/health", summary="API health and dataset record counts")
def health():
    conn = get_connection()
    try:
        insider_count = conn.execute(
            "SELECT COUNT(*) FROM insider_transactions"
        ).fetchone()[0]
        congress_count = conn.execute(
            "SELECT COUNT(*) FROM congressional_trades"
        ).fetchone()[0]
        holdings_count = conn.execute(
            "SELECT COUNT(*) FROM institutional_holdings"
        ).fetchone()[0]
        cluster_count = conn.execute(
            "SELECT COUNT(DISTINCT cluster_id) FROM insider_transactions WHERE cluster_id IS NOT NULL"
        ).fetchone()[0]
        latest_insider = conn.execute(
            "SELECT MAX(filing_date) FROM insider_transactions"
        ).fetchone()[0]
        pending_requests = conn.execute(
            "SELECT COUNT(*) FROM data_requests WHERE status IN ('pending','processing')"
        ).fetchone()[0]
    finally:
        conn.close()

    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "2.0.0",
        "core_datasets": {
            "insider_transactions": {
                "records": insider_count,
                "latest_filing_date": latest_insider,
                "update_frequency": "daily",
            },
            "congressional_trades": {
                "records": congress_count,
                "update_frequency": "as_filed",
            },
            "institutional_holdings": {
                "records": holdings_count,
                "update_frequency": "quarterly",
            },
        },
        "alternative_datasets": {
            "gov_contracts":   {"live": True, "source": "USASpending.gov"},
            "fda_pipeline":    {"live": True, "source": "openFDA"},
            "tsa_traffic":     {"live": True, "source": "TSA.gov"},
            "sentiment":       {"live": True, "source": "Reddit"},
            "job_postings":    {"live": True, "source": "BLS JOLTS"},
            "patent_activity": {"live": True, "source": "USPTO PatentsView"},
        },
        "clusters": {
            "active": cluster_count,
        },
        "ai_data_lab": {
            "enabled": True,
            "pending_requests": pending_requests,
        },
    }


# ---------------------------------------------------------------------------
# Routes — Backtest
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/backtest", summary="Signal backtest vs SPY (real historical prices)")
def get_backtest(
    request:      Request,
    min_score:    float = Query(2.0, description="Minimum signal score threshold"),
    lookback_days: int  = Query(365, ge=30, le=730, description="Days of history to backtest"),
    refresh:      bool  = Query(False, description="Force re-run even if cached results exist"),
):
    """
    Backtest insider purchase signals with real yfinance prices.

    Returns avg return, win rate, and alpha vs SPY at 30/60/90-day holding
    periods, grouped by signal score bucket (0-1, 1-2, 2-3, 3+).

    Cached results returned immediately; set ?refresh=true to recompute.
    Note: refresh=true triggers live price fetches and may take 10-30 seconds.
    """
    key_record = authenticate(request)

    from backend.processors.backtest import get_backtest_summary, run_backtest

    if refresh:
        run_backtest(min_score=min_score, lookback_days=lookback_days)

    summary = get_backtest_summary(min_score=min_score)

    _log_request(key_record["id"], "/backtest", dict(request.query_params), len(summary.get("buckets", [])))

    return summary


# ---------------------------------------------------------------------------
# Routes — Cross-Signals (all signals for one ticker)
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/cross-signals", summary="All signal types for a single ticker")
def get_cross_signals(
    request: Request,
    ticker:  str = Query(..., description="Ticker symbol (e.g. NVDA)"),
):
    """
    Aggregates all available signals for a single ticker across datasets:
    insider transactions, congressional trades, institutional holdings,
    government contracts, FDA pipeline, Reddit sentiment, and patents.

    Useful for building a conviction view before a position.
    """
    key_record = authenticate(request)
    t = ticker.upper()

    conn = get_connection()
    try:
        insider = rows_to_dicts(conn.execute(
            "SELECT trade_date, insider_name, insider_title, transaction_type, "
            "shares, total_value, signal_score FROM insider_transactions "
            "WHERE ticker=? ORDER BY trade_date DESC LIMIT 20", (t,)
        ).fetchall())

        congress = rows_to_dicts(conn.execute(
            "SELECT disclosure_date, member_name, chamber, party, transaction_type, "
            "amount_range_low, amount_range_high FROM congressional_trades "
            "WHERE ticker=? ORDER BY disclosure_date DESC LIMIT 10", (t,)
        ).fetchall())

        holdings = rows_to_dicts(conn.execute(
            "SELECT period_date, filer_name, shares_held, value_thousands, "
            "share_change, pct_change, is_new_position FROM institutional_holdings "
            "WHERE ticker=? ORDER BY period_date DESC LIMIT 15", (t,)
        ).fetchall())

        gov = rows_to_dicts(conn.execute(
            "SELECT award_date, recipient_name, awarding_agency, contract_value, description "
            "FROM alt_gov_contracts WHERE recipient_ticker=? ORDER BY award_date DESC LIMIT 10", (t,)
        ).fetchall())

        fda = rows_to_dicts(conn.execute(
            "SELECT approval_date, drug_name, application_type, action_type, indication "
            "FROM alt_fda_pipeline WHERE ticker=? ORDER BY approval_date DESC LIMIT 10", (t,)
        ).fetchall())

        sentiment = rows_to_dicts(conn.execute(
            "SELECT sentiment_date, source, mention_count, sentiment_score "
            "FROM alt_sentiment WHERE ticker=? ORDER BY sentiment_date DESC LIMIT 14", (t,)
        ).fetchall())

        patents = rows_to_dicts(conn.execute(
            "SELECT patent_date, patent_title, category, num_claims "
            "FROM alt_patent_activity WHERE ticker=? ORDER BY patent_date DESC LIMIT 10", (t,)
        ).fetchall())

        backtest = rows_to_dicts(conn.execute(
            "SELECT score_bucket, holding_days, return_pct, spy_return_pct, alpha_pct "
            "FROM backtest_results WHERE ticker=? ORDER BY holding_days", (t,)
        ).fetchall())

    finally:
        conn.close()

    _log_request(key_record["id"], "/cross-signals", {"ticker": t}, 1)

    return {
        "ticker":   t,
        "signals": {
            "insider_transactions":  insider,
            "congressional_trades":  congress,
            "institutional_holdings": holdings,
            "gov_contracts":         gov,
            "fda_pipeline":          fda,
            "sentiment":             sentiment,
            "patents":               patents,
            "backtest":              backtest,
        },
        "signal_counts": {
            "insider":     len(insider),
            "congressional": len(congress),
            "institutional": len(holdings),
            "gov_contracts": len(gov),
            "fda":          len(fda),
            "sentiment":    len(sentiment),
            "patents":      len(patents),
        },
    }


# ---------------------------------------------------------------------------
# Routes — Sector Heatmap
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/sector-heatmap", summary="Sector-level insider buying activity heatmap")
def get_sector_heatmap(
    request:  Request,
    days:     int   = Query(30, ge=7, le=180, description="Lookback window in days"),
    min_score: float = Query(1.0, description="Minimum signal score to include"),
):
    """
    Aggregate insider buying intensity by sector over the lookback window.
    Returns buy count, avg signal score, total dollar value, and net buy/sell ratio
    for each sector — ideal for macro rotation decisions.
    """
    key_record = authenticate(request)

    cutoff = (date.today() - timedelta(days=days)).isoformat()
    conn   = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT sector,
                   SUM(CASE WHEN transaction_type='P' THEN 1 ELSE 0 END) AS buy_count,
                   SUM(CASE WHEN transaction_type='S' THEN 1 ELSE 0 END) AS sell_count,
                   AVG(CASE WHEN transaction_type='P' THEN signal_score END) AS avg_buy_score,
                   SUM(CASE WHEN transaction_type='P' THEN COALESCE(total_value,0) END) AS total_buy_value,
                   SUM(CASE WHEN transaction_type='S' THEN COALESCE(total_value,0) END) AS total_sell_value,
                   COUNT(DISTINCT ticker) AS ticker_count
            FROM insider_transactions
            WHERE trade_date >= ?
              AND signal_score >= ?
              AND sector IS NOT NULL
            GROUP BY sector
            ORDER BY buy_count DESC
            """,
            (cutoff, min_score),
        ).fetchall()
    finally:
        conn.close()

    heatmap = []
    for r in rows_to_dicts(rows):
        buys  = r["buy_count"]  or 0
        sells = r["sell_count"] or 0
        total = buys + sells
        heatmap.append({
            **r,
            "net_buy_sell_ratio": round(buys / max(sells, 1), 2),
            "buy_pct":            round(buys / max(total, 1) * 100, 1),
            "avg_buy_score":      round(r["avg_buy_score"] or 0, 2),
            "total_buy_value":    round(r["total_buy_value"] or 0, 0),
        })

    _log_request(key_record["id"], "/sector-heatmap", dict(request.query_params), len(heatmap))

    return {
        "dataset":      "sector_heatmap",
        "lookback_days": days,
        "min_score":    min_score,
        "results":      heatmap,
    }


# ---------------------------------------------------------------------------
# Routes — Watchlist
# ---------------------------------------------------------------------------


class WatchlistAddRequest(BaseModel):
    ticker: str
    note:   str = ""


@app.get(f"{API_PREFIX}/watchlist", summary="Get your ticker watchlist")
def get_watchlist(request: Request):
    key_record = authenticate(request)
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT ticker, note, created_at FROM watchlists WHERE api_key_id=? ORDER BY created_at DESC",
            (key_record["id"],),
        ).fetchall()
    finally:
        conn.close()
    return {"watchlist": rows_to_dicts(rows)}


@app.post(f"{API_PREFIX}/watchlist", summary="Add ticker to watchlist")
def add_to_watchlist(body: WatchlistAddRequest, request: Request):
    key_record = authenticate(request)
    ticker = body.ticker.upper().strip()
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO watchlists (api_key_id, ticker, note)
            VALUES (?, ?, ?)
            ON CONFLICT(api_key_id, ticker) DO UPDATE SET note=excluded.note
            """,
            (key_record["id"], ticker, body.note),
        )
        conn.commit()
    finally:
        conn.close()
    return {"status": "added", "ticker": ticker}


@app.delete(f"{API_PREFIX}/watchlist/{{ticker}}", summary="Remove ticker from watchlist")
def remove_from_watchlist(ticker: str, request: Request):
    key_record = authenticate(request)
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM watchlists WHERE api_key_id=? AND ticker=?",
            (key_record["id"], ticker.upper()),
        )
        conn.commit()
    finally:
        conn.close()
    return {"status": "removed", "ticker": ticker.upper()}


# ---------------------------------------------------------------------------
# Routes — Alerts
# ---------------------------------------------------------------------------


class AlertRequest(BaseModel):
    ticker:      str | None = None
    dataset:     str | None = None
    min_score:   float = 2.0
    webhook_url: str | None = None
    email:       str | None = None


@app.get(f"{API_PREFIX}/alerts", summary="List your signal alerts")
def get_alerts(request: Request):
    key_record = authenticate(request)
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT id, ticker, dataset, min_score, webhook_url, email, is_active, last_triggered, created_at "
            "FROM alerts WHERE api_key_id=? ORDER BY created_at DESC",
            (key_record["id"],),
        ).fetchall()
    finally:
        conn.close()
    return {"alerts": rows_to_dicts(rows)}


@app.post(f"{API_PREFIX}/alerts", summary="Create a signal alert")
def create_alert(body: AlertRequest, request: Request):
    """
    Create an alert that fires when a signal exceeds min_score for ticker/dataset.
    Supports webhook (POST JSON to your URL) or email notification.
    """
    key_record = authenticate(request)
    if not body.webhook_url and not body.email:
        raise HTTPException(status_code=400, detail="Provide webhook_url or email.")
    conn = get_connection()
    try:
        cursor = conn.execute(
            """
            INSERT INTO alerts (api_key_id, ticker, dataset, min_score, webhook_url, email)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                key_record["id"],
                body.ticker.upper() if body.ticker else None,
                body.dataset,
                body.min_score,
                body.webhook_url,
                body.email,
            ),
        )
        conn.commit()
        alert_id = cursor.lastrowid
    finally:
        conn.close()
    return {"status": "created", "alert_id": alert_id}


@app.delete(f"{API_PREFIX}/alerts/{{alert_id}}", summary="Delete an alert")
def delete_alert(alert_id: int, request: Request):
    key_record = authenticate(request)
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM alerts WHERE id=? AND api_key_id=?",
            (alert_id, key_record["id"]),
        )
        conn.commit()
    finally:
        conn.close()
    return {"status": "deleted", "alert_id": alert_id}


# ---------------------------------------------------------------------------
# Routes — Canadian Insider Transactions
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/ca-insider-transactions", summary="Canadian insider transactions (SEDAR+/SEDI)")
def get_ca_insider_transactions(
    request:          Request,
    ticker:           str | None = Query(None, description="TSX ticker (e.g. SHOP.TO)"),
    transaction_type: str | None = Query(None, description="Purchase, Sale, Grant"),
    limit:            int  = Query(100, ge=1, le=MAX_ROWS_PER_REQUEST),
    refresh:          bool = Query(False, description="Re-collect from SEDAR+"),
    format:           str  = Query("json"),
):
    """
    Canadian insider filings from SEDAR+ (Canada's SEC EDGAR equivalent).
    Covers all TSX-listed companies. Includes CEO/CFO purchases, director grants,
    and 10% owner dispositions.
    """
    key_record = authenticate(request)

    from backend.collectors.canadian_insider import (
        collect_canadian_insider,
        get_ca_insider_transactions as _query,
    )

    if refresh:
        collect_canadian_insider(lookback_days=30)

    records = _query(ticker=ticker, transaction_type=transaction_type, limit=limit)

    # If DB empty (first run), seed it
    if not records:
        collect_canadian_insider(lookback_days=90)
        records = _query(ticker=ticker, transaction_type=transaction_type, limit=limit)

    _log_request(key_record["id"], "/ca-insider-transactions", dict(request.query_params), len(records))

    if format == "csv":
        return _records_to_csv(records, f"ca_insider_{date.today()}.csv")

    return {
        "dataset":       "ca_insider_transactions",
        "exchange":      "TSX",
        "total_results": len(records),
        "source":        "SEDAR+ / SEDI",
        "results":       records,
    }


# ---------------------------------------------------------------------------
# Routes — Canadian Economic Data
# ---------------------------------------------------------------------------


@app.get(f"{API_PREFIX}/ca-economic", summary="Canadian macro data (Statistics Canada + Bank of Canada)")
def get_ca_economic(
    request:   Request,
    category:  str | None = Query(None, description="Inflation, Growth, Labour, Housing, Rates, FX, Bonds, Trade"),
    series_id: str | None = Query(None, description="Specific series ID (e.g. BOC_OVERNIGHT_RATE)"),
    limit:     int  = Query(200, ge=1, le=MAX_ROWS_PER_REQUEST),
    refresh:   bool = Query(False, description="Re-fetch from Statistics Canada + Bank of Canada"),
    format:    str  = Query("json"),
):
    """
    Canadian macro indicators from Statistics Canada (CPI, GDP, unemployment,
    housing starts, retail trade) and Bank of Canada Valet API (overnight rate,
    bond yields, CAD/USD, M2 money supply).

    Ideal for CAD FX positioning, Canadian equity sector rotation, and
    cross-border comparison between US and Canadian economic cycles.
    """
    key_record = authenticate(request)

    from backend.collectors.canadian_stats import (
        collect_all_canadian_economic,
        get_ca_economic_data,
    )

    if refresh:
        collect_all_canadian_economic(lookback_days=90)

    records = get_ca_economic_data(category=category, series_id=series_id, limit=limit)

    # Seed on first run
    if not records:
        collect_all_canadian_economic(lookback_days=365)
        records = get_ca_economic_data(category=category, series_id=series_id, limit=limit)

    _log_request(key_record["id"], "/ca-economic", dict(request.query_params), len(records))

    if format == "csv":
        return _records_to_csv(records, f"ca_economic_{date.today()}.csv")

    return {
        "dataset":       "ca_economic_data",
        "total_results": len(records),
        "sources":       ["Statistics Canada", "Bank of Canada"],
        "results":       records,
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    from backend.config import API_HOST, API_PORT

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    )
    uvicorn.run("backend.api.main:app", host=API_HOST, port=API_PORT, reload=True)
