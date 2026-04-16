"""
Tidemark Data — Patent Activity collector.

Source: USPTO PatentsView API — free, no key required.
Endpoint: GET https://search.patentsview.org/api/v1/patent/

Hedge fund use case:
  - Semiconductor / deep tech R&D pipeline signal — NVDA, AMD, INTC, QCOM, ASML
  - Pharma/biotech IP estate — pipeline breadth as moat indicator
  - Competitive patent race — e.g. TSLA vs BYD EV battery IP
  - Patent cliff warning — expiration calendar for pharma names
  - Activist angle: patent count vs peers as "hidden asset" in sum-of-parts

Patent categories mapped to GICS sectors for sector rotation context.
"""

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode
import json

import requests

from backend.config import PATENTSVIEW_API

logger = logging.getLogger(__name__)

_HEADERS = {"User-Agent": "TidemarkData research@tidemarkdata.com"}

# Assignee name → ticker mapping for enrichment
_ASSIGNEE_TICKER: dict[str, str] = {
    "nvidia":           "NVDA",
    "advanced micro devices": "AMD",
    "amd":              "AMD",
    "intel":            "INTC",
    "qualcomm":         "QCOM",
    "broadcom":         "AVGO",
    "apple":            "AAPL",
    "microsoft":        "MSFT",
    "alphabet":         "GOOGL",
    "google":           "GOOGL",
    "amazon":           "AMZN",
    "meta platform":    "META",
    "facebook":         "META",
    "tesla":            "TSLA",
    "samsung":          None,
    "asml":             "ASML",
    "taiwan semiconductor": "TSM",
    "tsmc":             "TSM",
    "applied materials": "AMAT",
    "lam research":     "LRCX",
    "kla":              "KLAC",
    "pfizer":           "PFE",
    "johnson":          "JNJ",
    "eli lilly":        "LLY",
    "lilly":            "LLY",
    "merck":            "MRK",
    "abbvie":           "ABBV",
    "boston scientific": "BSX",
    "medtronic":        "MDT",
    "intuitive surgical": "ISRG",
    "illumina":         "ILMN",
}

# IPC section codes → sector labels
_IPC_SECTORS: dict[str, str] = {
    "A": "Healthcare/Life Sciences",
    "B": "Manufacturing/Materials",
    "C": "Chemistry/Biotech",
    "D": "Textiles",
    "E": "Construction/Civil",
    "F": "Mechanical/Automotive",
    "G": "Physics/Semiconductors/Computing",
    "H": "Electrical/Electronics/Telecom",
}


def _infer_ticker(assignee_name: str) -> Optional[str]:
    name_lower = (assignee_name or "").lower()
    for key, ticker in _ASSIGNEE_TICKER.items():
        if key in name_lower:
            return ticker
    return None


def collect_patent_activity(filters: dict) -> list[dict]:
    """
    Pull recent patent grants from USPTO PatentsView.

    Args:
        filters: Dict with optional:
            ticker, company, date_from, date_to, keywords

    Returns:
        List of patent records enriched with ticker and sector category.
    """
    date_from = filters.get("date_from") or (date.today() - timedelta(days=90)).isoformat()
    date_to   = filters.get("date_to")   or date.today().isoformat()

    # Build query object for PatentsView v1 API
    query_parts: list[dict] = [
        {"_gte": {"patent_date": date_from}},
        {"_lte": {"patent_date": date_to}},
    ]

    # Company name filter
    company = filters.get("company") or ""
    if company:
        query_parts.append({"_contains": {"assignee_organization": company}})
    elif filters.get("keywords"):
        keyword = filters["keywords"][0] if filters["keywords"] else ""
        if keyword:
            query_parts.append({"_text_phrase": {"patent_title": keyword}})
    elif not company:
        # Default: limit to tech/pharma heavy filers
        query_parts.append({
            "_or": [
                {"_contains": {"assignee_organization": "nvidia"}},
                {"_contains": {"assignee_organization": "apple"}},
                {"_contains": {"assignee_organization": "microsoft"}},
                {"_contains": {"assignee_organization": "alphabet"}},
                {"_contains": {"assignee_organization": "qualcomm"}},
                {"_contains": {"assignee_organization": "intel"}},
                {"_contains": {"assignee_organization": "eli lilly"}},
                {"_contains": {"assignee_organization": "merck"}},
            ]
        })

    query = {"_and": query_parts}

    payload = {
        "q": query,
        "f": [
            "patent_id",
            "patent_date",
            "patent_title",
            "assignee_organization",
            "ipc_section_id",
            "claim_count",
        ],
        "s": [{"patent_date": "desc"}],
        "o": {"per_page": 100},
    }

    try:
        resp = requests.post(
            f"{PATENTSVIEW_API}/patent/",
            json=payload,
            headers={**_HEADERS, "Content-Type": "application/json"},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        logger.error("PatentsView API error: %s", exc)
        return []

    want_ticker = (filters.get("ticker") or "").upper() or None
    results: list[dict] = []

    for patent in data.get("patents", []):
        assignees = patent.get("assignees") or [{}]
        assignee  = assignees[0] if assignees else {}
        org_name  = assignee.get("assignee_organization") or ""
        ticker    = _infer_ticker(org_name)

        if want_ticker and ticker != want_ticker:
            continue

        # Sector from IPC section
        ipcs     = patent.get("ipcs") or [{}]
        ipc_sec  = (ipcs[0].get("ipc_section_id") or "").upper()
        category = _IPC_SECTORS.get(ipc_sec, "General")

        results.append({
            "patent_id":    patent.get("patent_id"),
            "ticker":       ticker,
            "assignee_name": org_name,
            "patent_date":  patent.get("patent_date"),
            "patent_title": (patent.get("patent_title") or "")[:250],
            "category":     category,
            "num_claims":   patent.get("claim_count"),
            "collected_at": datetime.now(timezone.utc).isoformat(),
        })

    logger.info("PatentsView: %d patents returned", len(results))
    return results
