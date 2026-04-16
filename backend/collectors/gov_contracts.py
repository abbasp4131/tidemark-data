"""
Tidemark Data — Government Contract Awards collector.

Source: USASpending.gov public API (no key required).
Endpoint: POST /api/v2/search/spending_by_award/

Hedge fund use case:
  - Defense budget winners (LMT, RTX, NOC, GD, LHX)
  - Government IT spend (MSFT, AMZN, GOOGL, PLTR, SAIC)
  - Healthcare government contracting (HUM, UNH, CVS)
  - R&D contract flow as pipeline signal
"""

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional

import requests

from backend.config import USASPENDING_API

logger = logging.getLogger(__name__)

# Static company-name → ticker mapping for enrichment.
# Covers the most common government contractors relevant to L/S equity.
_COMPANY_TICKER: dict[str, str] = {
    "lockheed":          "LMT",
    "boeing":            "BA",
    "raytheon":          "RTX",
    "rtx":               "RTX",
    "general dynamics":  "GD",
    "northrop":          "NOC",
    "l3harris":          "LHX",
    "leidos":            "LDOS",
    "booz allen":        "BAH",
    "saic":              "SAIC",
    "caci":              "CACI",
    "palantir":          "PLTR",
    "microsoft":         "MSFT",
    "amazon":            "AMZN",
    "google":            "GOOGL",
    "alphabet":          "GOOGL",
    "oracle":            "ORCL",
    "ibm":               "IBM",
    "accenture":         "ACN",
    "humana":            "HUM",
    "unitedhealth":      "UNH",
    "cvs":               "CVS",
    "pfizer":            "PFE",
    "johnson & johnson": "JNJ",
    "johnson and johnson": "JNJ",
    "moderna":           "MRNA",
    "biontech":          "BNTX",
    "general electric":  "GE",
    "ge aerospace":      "GE",
    "honeywell":         "HON",
    "textron":           "TXT",
    "curtiss-wright":    "CW",
    "heico":             "HEI",
    "transdigm":         "TDG",
    "vectrus":           "VEC",
    "perspecta":         "LDOS",
    "amentum":           "AMTM",
}


def _infer_ticker(company_name: str) -> Optional[str]:
    name_lower = (company_name or "").lower()
    for key, ticker in _COMPANY_TICKER.items():
        if key in name_lower:
            return ticker
    return None


def collect_gov_contracts(filters: dict) -> list[dict]:
    """
    Pull contract awards from USASpending.gov.

    Args:
        filters: Dict with optional keys:
            ticker, company, date_from, date_to, min_value, keywords

    Returns:
        List of contract award dicts, enriched with ticker where possible.
    """
    date_from = filters.get("date_from") or (date.today() - timedelta(days=30)).isoformat()
    date_to   = filters.get("date_to")   or date.today().isoformat()

    keywords: list[str] = list(filters.get("keywords") or [])
    if filters.get("company"):
        keywords.append(filters["company"])

    payload: dict = {
        "filters": {
            "time_period":      [{"start_date": date_from, "end_date": date_to}],
            "award_type_codes": ["A", "B", "C", "D"],  # Contract types only
        },
        "fields": [
            "Award ID",
            "Recipient Name",
            "Award Amount",
            "Awarding Agency",
            "Awarding Sub Agency",
            "Start Date",
            "Contract Award Type",
            "Description",
            "Place of Performance State Code",
            "NAICS Code",
        ],
        "sort":  "Award Amount",
        "order": "desc",
        "limit": 100,
        "page":  1,
    }

    if keywords:
        payload["filters"]["keywords"] = keywords

    if filters.get("min_value"):
        payload["filters"]["award_amount"] = {"lower_bound": float(filters["min_value"])}

    try:
        resp = requests.post(
            f"{USASPENDING_API}/search/spending_by_award/",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        logger.error("USASpending API error: %s", exc)
        return []

    want_ticker = (filters.get("ticker") or "").upper() or None
    results: list[dict] = []

    for item in data.get("results", []):
        company = item.get("Recipient Name") or ""
        ticker  = _infer_ticker(company)

        if want_ticker and ticker != want_ticker:
            continue

        results.append({
            "award_id":           item.get("Award ID"),
            "award_date":         item.get("Start Date"),
            "recipient_name":     company,
            "recipient_ticker":   ticker,
            "awarding_agency":    item.get("Awarding Agency"),
            "awarding_sub_agency": item.get("Awarding Sub Agency"),
            "contract_value":     item.get("Award Amount"),
            "description":        (item.get("Description") or "")[:200],
            "award_type":         item.get("Contract Award Type"),
            "naics_code":         item.get("NAICS Code"),
            "place_of_performance": item.get("Place of Performance State Code"),
            "collected_at":       datetime.now(timezone.utc).isoformat(),
        })

    logger.info("USASpending: %d contracts returned", len(results))
    return results
