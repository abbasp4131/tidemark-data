"""
Tidemark Data — FDA Drug & Device Pipeline collector.

Source: openFDA public API (no key required, rate-limited at 240 req/min).
Endpoint: GET /drug/drugsfda.json

Hedge fund use case:
  - Biotech/pharma catalyst calendar — NDA/BLA/sNDA approval tracking
  - PDUFA date proxy — recent submission_status_date changes flag upcoming decisions
  - Pipeline read-across: if Company A's similar drug gets approved, read across to B
  - Sector rotation signal: accelerating approvals in oncology vs rare disease
"""

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode

import requests

from backend.config import OPENFDA_API

logger = logging.getLogger(__name__)

_HEADERS = {"User-Agent": "TidemarkData research@tidemarkdata.com"}

_SPONSOR_TICKER: dict[str, str] = {
    "pfizer":           "PFE",
    "johnson":          "JNJ",
    "merck":            "MRK",
    "abbvie":           "ABBV",
    "astrazeneca":      "AZN",
    "bristol-myers":    "BMY",
    "bristol myers":    "BMY",
    "eli lilly":        "LLY",
    "lilly":            "LLY",
    "amgen":            "AMGN",
    "gilead":           "GILD",
    "biogen":           "BIIB",
    "regeneron":        "REGN",
    "moderna":          "MRNA",
    "novartis":         "NVS",
    "roche":            "RHHBY",
    "genentech":        "RHHBY",
    "vertex":           "VRTX",
    "alnylam":          "ALNY",
    "sarepta":          "SRPT",
    "blueprint":        "BPMC",
    "iovance":          "IOVA",
    "incyte":           "INCY",
    "jazz pharma":      "JAZZ",
    "jazz pharmaceuticals": "JAZZ",
    "halozyme":         "HALO",
    "seagen":           "SGEN",
    "alexion":          "AZN",
    "bluebird":         "BLUE",
    "crispr":           "CRSP",
    "beam":             "BEAM",
    "intellia":         "NTLA",
    "ultragenyx":       "RARE",
    "neurocrine":       "NBIX",
    "arena":            "SGEN",
    "intra-cellular":   "ITCI",
    "karuna":           "KRTX",
    "acadia":           "ACAD",
    "sage":             "SAGE",
    "axsome":           "AXSM",
    "biohaven":         "BHVN",
    "rhythm":           "RYTM",
    "blueprint medicines": "BPMC",
    "spring bioscience": None,
    "sun pharma":       None,
    "teva":             "TEVA",
    "mylan":            "VTRS",
    "viatris":          "VTRS",
    "hikma":            None,
    "takeda":           "TAK",
    "daiichi":          None,
    "astellas":         None,
}


def _infer_ticker(sponsor: str) -> Optional[str]:
    s = (sponsor or "").lower()
    for key, ticker in _SPONSOR_TICKER.items():
        if key in s:
            return ticker
    return None


def collect_fda_pipeline(filters: dict) -> list[dict]:
    """
    Pull recent FDA drug application actions from openFDA.

    Args:
        filters: Dict with optional keys: ticker, company, date_from, date_to

    Returns:
        List of FDA application records with sponsor, drug name, and action.
    """
    date_from = filters.get("date_from") or (date.today() - timedelta(days=90)).isoformat()
    date_to   = filters.get("date_to")   or date.today().isoformat()

    # openFDA uses YYYYMMDD format for date range queries
    d_from = date_from.replace("-", "")
    d_to   = date_to.replace("-", "")

    search_parts = [f"submissions.submission_status_date:[{d_from}+TO+{d_to}]"]

    if filters.get("company"):
        company_q = filters["company"].replace(" ", "+")
        search_parts.append(f'sponsor_name:"{company_q}"')

    search = "+AND+".join(search_parts)
    url = f"{OPENFDA_API}/drug/drugsfda.json?search={search}&limit=100"

    try:
        resp = requests.get(url, headers=_HEADERS, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        logger.error("openFDA API error: %s", exc)
        return []

    want_ticker = (filters.get("ticker") or "").upper() or None
    results: list[dict] = []

    for item in data.get("results", []):
        sponsor = item.get("sponsor_name") or ""
        ticker  = _infer_ticker(sponsor)

        if want_ticker and ticker != want_ticker:
            continue

        products    = item.get("products") or []
        drug_names  = ", ".join(
            p["brand_name"] for p in products[:3] if p.get("brand_name")
        )
        ingredients = ", ".join(
            p["active_ingredients"][0]["name"]
            for p in products[:2]
            if p.get("active_ingredients")
        )

        submissions = item.get("submissions") or []
        latest = max(
            submissions,
            key=lambda s: s.get("submission_status_date") or "",
            default={},
        )

        # Dosage form as a rough indication proxy
        indication = next(
            (p.get("dosage_form") for p in products if p.get("dosage_form")),
            None,
        )

        results.append({
            "application_number": item.get("application_number"),
            "sponsor_name":       sponsor,
            "ticker":             ticker,
            "drug_name":          drug_names or item.get("application_number", ""),
            "active_ingredients": ingredients,
            "application_type":   item.get("application_type"),
            "submission_type":    latest.get("submission_type"),
            "action_type":        latest.get("submission_status"),
            "approval_date":      latest.get("submission_status_date"),
            "indication":         indication,
            "collected_at":       datetime.now(timezone.utc).isoformat(),
        })

    logger.info("openFDA: %d applications returned", len(results))
    return results
