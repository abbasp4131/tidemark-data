"""
Tidemark Data — AI Data Lab task executor.

Takes a parsed collection plan, runs the appropriate collectors,
stores results, and updates the data_requests status table.

Designed to run in a background thread so the API response is instant
and clients poll GET /api/v1/data-requests/{id} for results.
"""

import json
import logging
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

from backend.database.connection import get_connection, rows_to_dicts

logger = logging.getLogger(__name__)

# Map dataset names → lazy-imported collector functions
# Importing lazily so the API starts even if optional deps are missing.
_COLLECTOR_MAP = {
    "gov_contracts":   "backend.collectors.gov_contracts:collect_gov_contracts",
    "fda_pipeline":    "backend.collectors.fda_pipeline:collect_fda_pipeline",
    "tsa_traffic":     "backend.collectors.tsa_traffic:collect_tsa_traffic",
    "sentiment":       "backend.collectors.sentiment:collect_sentiment",
    "job_postings":    "backend.collectors.job_postings:collect_job_postings",
    "patent_activity": "backend.collectors.patent_activity:collect_patent_activity",
}

# Existing DB tables (no external API needed)
_DB_TABLES = {
    "insider_transactions":  ("insider_transactions",  "trade_date"),
    "congressional_trades":  ("congressional_trades",  "disclosure_date"),
    "institutional_holdings": ("institutional_holdings", "period_date"),
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def create_request(user_query: str, api_key_id: int, parsed_plan: dict) -> str:
    """
    Write a pending data_request record and return the UUID.
    Called synchronously before the background thread starts.
    """
    request_id = str(uuid.uuid4())
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO data_requests
                (id, user_query, parsed_plan, status, api_key_id)
            VALUES (?, ?, ?, 'pending', ?)
            """,
            (request_id, user_query, json.dumps(parsed_plan), api_key_id),
        )
        conn.commit()
    finally:
        conn.close()
    return request_id


def execute_request_async(request_id: str) -> None:
    """
    Launch a daemon thread to process the data request.
    Returns immediately — client should poll for status.
    """
    t = threading.Thread(
        target=_execute_request,
        args=(request_id,),
        daemon=True,
        name=f"data-req-{request_id[:8]}",
    )
    t.start()


def get_request_status(request_id: str) -> dict | None:
    """Return the current state of a data request, or None if not found."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM data_requests WHERE id = ?", (request_id,)
        ).fetchone()
        if not row:
            return None

        d = dict(row)

        # Deserialise JSON blobs
        if d.get("parsed_plan"):
            try:
                d["parsed_plan"] = json.loads(d["parsed_plan"])
            except Exception:
                pass

        if d.get("results_json"):
            try:
                d["results"] = json.loads(d["results_json"])
            except Exception:
                d["results"] = {}
            del d["results_json"]

        return d
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Internal execution
# ---------------------------------------------------------------------------

def _execute_request(request_id: str) -> None:
    """Core execution logic — runs in background thread."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM data_requests WHERE id = ?", (request_id,)
        ).fetchone()
    finally:
        conn.close()

    if not row:
        logger.error("Request %s not found in DB", request_id)
        return

    plan = {}
    try:
        plan = json.loads(row["parsed_plan"] or "{}")
    except Exception:
        pass

    datasets = plan.get("datasets", [])
    filters  = plan.get("filters", {})

    _update_status(request_id, "processing")

    results_by_dataset: dict[str, Any] = {}
    total_records = 0

    try:
        for dataset in datasets:
            try:
                if dataset in _DB_TABLES:
                    records = _query_db_table(dataset, filters)
                elif dataset in _COLLECTOR_MAP:
                    records = _call_collector(dataset, filters)
                else:
                    logger.warning("Unknown dataset '%s' — skipping", dataset)
                    continue

                results_by_dataset[dataset] = records
                total_records += len(records)
                logger.info("Dataset '%s' → %d records", dataset, len(records))

            except Exception as exc:
                logger.error("Collector error for '%s': %s", dataset, exc)
                results_by_dataset[dataset] = {"error": str(exc), "records": []}

        _update_status(
            request_id,
            "complete",
            result_count=total_records,
            results=results_by_dataset,
        )

    except Exception as exc:
        logger.exception("Fatal error executing request %s", request_id)
        _update_status(request_id, "error", error_msg=str(exc))


def _call_collector(dataset: str, filters: dict) -> list[dict]:
    """Dynamically import and call a collector function."""
    module_path, func_name = _COLLECTOR_MAP[dataset].split(":")
    import importlib
    mod = importlib.import_module(module_path)
    func = getattr(mod, func_name)
    return func(filters)


def _query_db_table(dataset: str, filters: dict) -> list[dict]:
    """Query one of the three existing core tables with basic filter support."""
    table, date_col = _DB_TABLES[dataset]
    where_parts: list[str] = []
    params: list[Any] = []

    if filters.get("ticker"):
        where_parts.append("ticker = ?")
        params.append(filters["ticker"].upper())

    if filters.get("date_from"):
        where_parts.append(f"{date_col} >= ?")
        params.append(filters["date_from"])

    if filters.get("date_to"):
        where_parts.append(f"{date_col} <= ?")
        params.append(filters["date_to"])

    # Insider-specific extras
    if dataset == "insider_transactions":
        if filters.get("min_value"):
            where_parts.append("total_value >= ?")
            params.append(float(filters["min_value"]))
        # Default: only show purchases with meaningful signal
        if not filters.get("ticker") and not filters.get("min_value"):
            where_parts.append("signal_score >= 1.5")
            where_parts.append("transaction_type = 'Purchase'")

    where = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    conn = get_connection()
    try:
        rows = conn.execute(
            f"SELECT * FROM {table} {where} ORDER BY {date_col} DESC LIMIT 500",
            params,
        ).fetchall()
        return rows_to_dicts(rows)
    finally:
        conn.close()


def _update_status(
    request_id: str,
    status: str,
    result_count: int = 0,
    results: dict | None = None,
    error_msg: str | None = None,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    try:
        if status == "complete":
            conn.execute(
                """
                UPDATE data_requests
                SET status=?, result_count=?, results_json=?, completed_at=?
                WHERE id=?
                """,
                (status, result_count, json.dumps(results), now, request_id),
            )
        elif status == "error":
            conn.execute(
                """
                UPDATE data_requests
                SET status=?, error_msg=?, completed_at=?
                WHERE id=?
                """,
                (status, error_msg, now, request_id),
            )
        else:
            conn.execute(
                "UPDATE data_requests SET status=? WHERE id=?",
                (status, request_id),
            )
        conn.commit()
    finally:
        conn.close()
