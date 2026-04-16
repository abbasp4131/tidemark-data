"""
Tidemark Data — Job Postings & Labor Flow collector.

Source: Bureau of Labor Statistics (BLS) JOLTS API — free, no key required.
Endpoint: GET https://api.bls.gov/publicAPI/v1/timeseries/data/{series_id}

BLS JOLTS series used:
  JTS000000000000000JOL  Total nonfarm job openings (thousands)
  JTS000000000000000HIL  Total nonfarm hires (thousands)
  JTS000000000000000QUL  Total nonfarm quits (thousands)
  JTS000000000000000LDL  Total nonfarm layoffs & discharges (thousands)
  JTS000000000000000JOR  Total nonfarm job openings rate (%)
  JTS000000000000000QUR  Total nonfarm quits rate (%)

Sector-level series (industry codes):
  000000 = Total nonfarm
  510000 = Information (tech proxy)
  540099 = Professional & business services
  620000 = Healthcare & social assistance
  440000 = Retail trade
  480099 = Transportation & warehousing
  230000 = Construction
  300000 = Durable goods manufacturing

Hedge fund use case:
  - Quits rate as a leading indicator of wage inflation
  - Job openings velocity → revenue/hiring intentions of sector
  - Healthcare openings → HCA, THC, UHS labor cost outlook
  - Tech openings divergence → FAANG earnings read-through
  - Layoffs spike → banks/insurers benefiting from severance clawbacks
"""

import logging
from datetime import date, datetime, timezone
from typing import Optional

import requests

from backend.config import BLS_API

logger = logging.getLogger(__name__)

# JOLTS series: (label, series_id, metric, sector_label)
_JOLTS_SERIES = [
    # Total nonfarm
    ("total",       "JTS000000000000000JOL", "openings_thousands",  "Total Nonfarm"),
    ("total",       "JTS000000000000000HIL", "hires_thousands",     "Total Nonfarm"),
    ("total",       "JTS000000000000000QUL", "quits_thousands",     "Total Nonfarm"),
    ("total",       "JTS000000000000000LDL", "layoffs_thousands",   "Total Nonfarm"),
    ("total",       "JTS000000000000000QUR", "quits_rate",          "Total Nonfarm"),
    # Information / Tech
    ("tech",        "JTS510000000000000JOL", "openings_thousands",  "Information (Tech)"),
    ("tech",        "JTS510000000000000QUL", "quits_thousands",     "Information (Tech)"),
    # Healthcare
    ("healthcare",  "JTS620000000000000JOL", "openings_thousands",  "Healthcare"),
    ("healthcare",  "JTS620000000000000HIL", "hires_thousands",     "Healthcare"),
    # Retail
    ("retail",      "JTS440000000000000JOL", "openings_thousands",  "Retail Trade"),
    # Professional / Business services
    ("professional","JTS540099000000000JOL", "openings_thousands",  "Professional & Business Svcs"),
]


def _fetch_bls_series(series_id: str, start_year: Optional[str] = None) -> list[dict]:
    """Fetch a single BLS time series."""
    year = start_year or str(date.today().year - 2)
    url  = f"{BLS_API}/timeseries/data/{series_id}?startyear={year}&endyear={date.today().year}"

    try:
        resp = requests.get(
            url,
            headers={"User-Agent": "TidemarkData research@tidemarkdata.com"},
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        logger.error("BLS API error for %s: %s", series_id, exc)
        return []

    if data.get("status") != "REQUEST_SUCCEEDED":
        logger.warning("BLS series %s returned status: %s", series_id, data.get("status"))
        return []

    observations = []
    for series in data.get("Results", {}).get("series", []):
        for obs in series.get("data", []):
            # Convert "2024 M06" → "2024-06-01"
            period = obs.get("period", "")  # e.g. "M06"
            year_s = obs.get("year", "")
            if not period.startswith("M"):
                continue
            month = period[1:]
            observations.append({
                "period_date": f"{year_s}-{month}-01",
                "value":       float(obs.get("value", 0)),
            })

    return observations


def collect_job_postings(filters: dict) -> list[dict]:
    """
    Fetch BLS JOLTS labor market data across key sectors.

    Args:
        filters: Dict with optional date_from, date_to, sector (partial match).

    Returns:
        List of monthly labor metric records by sector.
    """
    date_from = filters.get("date_from") or f"{date.today().year - 1}-01-01"
    date_to   = filters.get("date_to")   or date.today().isoformat()
    sector_filter = (filters.get("sector") or "").lower()

    start_year = date_from[:4]

    # Group series by (sector_key, sector_label) to build unified rows
    sector_data: dict[tuple, dict[str, dict]] = {}

    for sector_key, series_id, metric, sector_label in _JOLTS_SERIES:
        if sector_filter and sector_filter not in sector_label.lower():
            continue

        key = (sector_key, sector_label)
        if key not in sector_data:
            sector_data[key] = {}

        observations = _fetch_bls_series(series_id, start_year)
        for obs in observations:
            d = obs["period_date"]
            if d < date_from or d > date_to:
                continue
            if d not in sector_data[key]:
                sector_data[key][d] = {
                    "series_id":           series_id,
                    "sector":              sector_label,
                    "period_date":         d,
                    "openings_thousands":  None,
                    "hires_thousands":     None,
                    "quits_thousands":     None,
                    "layoffs_thousands":   None,
                    "quits_rate":          None,
                    "collected_at":        datetime.now(timezone.utc).isoformat(),
                }
            sector_data[key][d][metric] = obs["value"]

    # Flatten
    results: list[dict] = []
    for (_, _label), periods in sector_data.items():
        for d, row in sorted(periods.items()):
            results.append(row)

    results.sort(key=lambda r: r["period_date"], reverse=True)
    logger.info("BLS JOLTS: %d sector-period records", len(results))
    return results
