"""
Tidemark Data — Canadian Economic Data Collector

Sources:
  - Statistics Canada API (www150.statcan.gc.ca)  — macro indicators, CPI, housing, trade
  - Bank of Canada Valet API (bankofcanada.ca/valet) — interest rates, FX, bond yields

All data is stored in ca_economic_data table.
No API keys required — both are free, open government APIs.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

import requests

from backend.database.connection import get_connection
from backend.config import STATCAN_API, BOC_VALET_API, DB_PATH

logger = logging.getLogger(__name__)

REQUEST_HEADERS = {"User-Agent": "Tidemark Data research@tidemarkdata.com"}
TIMEOUT = 20

# ---------------------------------------------------------------------------
# Statistics Canada series to collect
# Table IDs and their vector IDs for key indicators
# ---------------------------------------------------------------------------
STATCAN_SERIES = [
    # (series_id, series_name, category, table_id, vector_id)
    ("STATCAN_CPI_ALL",       "CPI All-Items",               "Inflation",    "18-10-0004-01", "v41690973"),
    ("STATCAN_CPI_CORE",      "CPI Core (ex food/energy)",   "Inflation",    "18-10-0004-01", "v41690914"),
    ("STATCAN_GDP_MONTHLY",   "GDP at Basic Prices Monthly", "Growth",       "36-10-0434-01", "v65201210"),
    ("STATCAN_UNEMPLOYMENT",  "Unemployment Rate",           "Labour",       "14-10-0287-01", "v2062815"),
    ("STATCAN_EMPLOYMENT",    "Employment (thousands)",      "Labour",       "14-10-0287-01", "v2062811"),
    ("STATCAN_HOUSING_STARTS","Housing Starts",              "Housing",      "34-10-0158-01", "v729955"),
    ("STATCAN_RETAIL_SALES",  "Retail Trade (Millions CAD)", "Consumer",     "20-10-0063-01", "v52367098"),
    ("STATCAN_MFGR_SALES",    "Manufacturing Sales (MCAD)", "Industry",     "16-10-0047-01", "v800450"),
    ("STATCAN_EXPORTS",       "Merchandise Exports (MCAD)", "Trade",        "12-10-0119-01", "v1001774640"),
    ("STATCAN_IMPORTS",       "Merchandise Imports (MCAD)", "Trade",        "12-10-0119-01", "v1001774641"),
]

# ---------------------------------------------------------------------------
# Bank of Canada Valet series
# ---------------------------------------------------------------------------
BOC_SERIES = [
    # (series_id, series_name, category, valet_series_name)
    ("BOC_OVERNIGHT_RATE",   "Bank of Canada Overnight Rate",    "Rates",    "V39079"),
    ("BOC_PRIME_RATE",       "Prime Business Lending Rate",      "Rates",    "V80691311"),
    ("BOC_5Y_BOND",          "5-Year Benchmark Bond Yield",      "Bonds",    "V39052"),
    ("BOC_10Y_BOND",         "10-Year Benchmark Bond Yield",     "Bonds",    "V39055"),
    ("BOC_USD_CAD",          "USD/CAD Exchange Rate",            "FX",       "FXUSDCAD"),
    ("BOC_EUR_CAD",          "EUR/CAD Exchange Rate",            "FX",       "FXEURCAD"),
    ("BOC_GBP_CAD",          "GBP/CAD Exchange Rate",            "FX",       "FXGBPCAD"),
    ("BOC_M2_MONEY",         "M2 Money Supply",                  "Monetary", "V37157"),
]


# ---------------------------------------------------------------------------
# Statistics Canada collector
# ---------------------------------------------------------------------------

def collect_statcan(lookback_days: int = 90, db_path: str = DB_PATH) -> int:
    """
    Fetch StatsCan time series data and upsert into ca_economic_data.
    Uses the StatsCan getSeriesInfoFromVector + getDataFromVectorByReferencePeriodRange API.
    Returns number of rows inserted/updated.
    """
    end_date   = datetime.utcnow()
    start_date = end_date - timedelta(days=lookback_days)
    inserted   = 0

    conn = get_connection(db_path)
    try:
        for series_id, series_name, category, table_id, vector_id in STATCAN_SERIES:
            rows = _fetch_statcan_vector(vector_id, start_date, end_date, series_name)
            for period_date, value in rows:
                conn.execute(
                    """
                    INSERT INTO ca_economic_data
                        (series_id, series_name, category, period_date, value, unit, source)
                    VALUES (?, ?, ?, ?, ?, 'index', 'Statistics Canada')
                    ON CONFLICT(series_id, period_date) DO UPDATE SET
                        value = excluded.value
                    """,
                    (series_id, series_name, category, period_date, value),
                )
                inserted += 1
        conn.commit()
    finally:
        conn.close()

    logger.info("StatsCan: upserted %d rows.", inserted)
    return inserted


def _fetch_statcan_vector(
    vector_id: str,
    start: datetime,
    end: datetime,
    series_name: str,
) -> list[tuple[str, float]]:
    """
    Call StatsCan getDataFromVectorsAndLatestNPeriods endpoint.
    Returns list of (period_date_str, value).
    """
    url = f"https://www150.statcan.gc.ca/t1/tbl1/en/dtbl/getDataFromVectorsAndLatestNPeriods"
    # Request last 36 periods to cover quarterly/monthly data in lookback window
    payload = [{"vectorId": int(vector_id.lstrip("vV")), "latestN": 36}]

    try:
        resp = requests.post(url, json=payload, headers=REQUEST_HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        logger.warning("StatsCan fetch failed for vector %s (%s): %s", vector_id, series_name, exc)
        return []

    results = []
    for obj in data.get("object", []):
        for point in obj.get("vectorDataPoint", []):
            ref_period = point.get("refPer", "")
            value_raw  = point.get("value")
            if value_raw is None or ref_period == "":
                continue
            # refPer comes as "2024-01" or "2024-01-01"
            if len(ref_period) == 7:
                period_date = ref_period + "-01"
            else:
                period_date = ref_period[:10]

            try:
                dt = datetime.strptime(period_date, "%Y-%m-%d")
                if start <= dt <= end:
                    results.append((period_date, float(value_raw)))
            except (ValueError, TypeError):
                continue

    return results


# ---------------------------------------------------------------------------
# Bank of Canada Valet collector
# ---------------------------------------------------------------------------

def collect_boc(lookback_days: int = 90, db_path: str = DB_PATH) -> int:
    """
    Fetch Bank of Canada Valet API time series and upsert into ca_economic_data.
    Returns number of rows inserted/updated.
    """
    end_date   = datetime.utcnow()
    start_date = end_date - timedelta(days=lookback_days)
    inserted   = 0

    start_str = start_date.strftime("%Y-%m-%d")
    end_str   = end_date.strftime("%Y-%m-%d")

    conn = get_connection(db_path)
    try:
        for series_id, series_name, category, valet_code in BOC_SERIES:
            rows = _fetch_boc_series(valet_code, start_str, end_str, series_name)
            for period_date, value in rows:
                conn.execute(
                    """
                    INSERT INTO ca_economic_data
                        (series_id, series_name, category, period_date, value, unit, source)
                    VALUES (?, ?, ?, ?, ?, 'rate', 'Bank of Canada')
                    ON CONFLICT(series_id, period_date) DO UPDATE SET
                        value = excluded.value
                    """,
                    (series_id, series_name, category, period_date, value),
                )
                inserted += 1
        conn.commit()
    finally:
        conn.close()

    logger.info("BoC Valet: upserted %d rows.", inserted)
    return inserted


def _fetch_boc_series(
    series_code: str,
    start: str,
    end: str,
    series_name: str,
) -> list[tuple[str, float]]:
    """Fetch a single BoC Valet series. Returns [(period_date, value), ...]."""
    url = f"https://www.bankofcanada.ca/valet/observations/{series_code}/json"
    params = {"start_date": start, "end_date": end, "order_dir": "asc"}

    try:
        resp = requests.get(url, params=params, headers=REQUEST_HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        logger.warning("BoC Valet fetch failed for %s (%s): %s", series_code, series_name, exc)
        return []

    results = []
    for obs in data.get("observations", []):
        period_date = obs.get("d", "")
        val_obj     = obs.get(series_code, {})
        value_raw   = val_obj.get("v") if isinstance(val_obj, dict) else val_obj

        if not period_date or value_raw is None:
            continue
        try:
            results.append((period_date, float(value_raw)))
        except (ValueError, TypeError):
            continue

    return results


# ---------------------------------------------------------------------------
# Combined collector entry point
# ---------------------------------------------------------------------------

def collect_all_canadian_economic(lookback_days: int = 90, db_path: str = DB_PATH) -> dict:
    """Run both StatsCan and BoC collectors. Returns summary dict."""
    statcan_rows = collect_statcan(lookback_days=lookback_days, db_path=db_path)
    boc_rows     = collect_boc(lookback_days=lookback_days, db_path=db_path)
    return {
        "statcan_rows": statcan_rows,
        "boc_rows":     boc_rows,
        "total":        statcan_rows + boc_rows,
    }


def get_ca_economic_data(
    category: Optional[str] = None,
    series_id: Optional[str] = None,
    limit: int = 200,
    db_path: str = DB_PATH,
) -> list[dict]:
    """Query ca_economic_data with optional filters."""
    from backend.database.connection import rows_to_dicts

    clauses = []
    params: list = []

    if category:
        clauses.append("category = ?")
        params.append(category)
    if series_id:
        clauses.append("series_id = ?")
        params.append(series_id.upper())

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    params.append(limit)

    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            f"""
            SELECT series_id, series_name, category, period_date, value, unit, source
            FROM ca_economic_data
            {where}
            ORDER BY period_date DESC
            LIMIT ?
            """,
            params,
        ).fetchall()
    finally:
        conn.close()

    return rows_to_dicts(rows)
