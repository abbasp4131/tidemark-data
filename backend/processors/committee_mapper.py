"""
Tidemark Data — Congressional committee relevance mapper.

Maps Congress member names → their known committee assignments, and
flags whether a trade in a specific sector or company is potentially
related to their committee oversight (information asymmetry risk).

Committee assignments change each Congress session.  This static map
covers the known assignments for the congress members in our seed dataset.
A production version would scrape congress.gov or use the ProPublica
Congress API for current assignments.
"""

from __future__ import annotations

# committee_name → list of relevant sectors / ticker keywords
COMMITTEE_SECTOR_MAP: dict[str, list[str]] = {
    "Senate Banking": ["Financials", "JPM", "BAC", "GS", "MS", "V", "MA"],
    "Senate Finance": ["Financials", "Healthcare", "KO", "PG", "COST"],
    "Senate Armed Services": ["Defense", "LMT", "RTX", "NOC", "GD", "BA"],
    "Senate Commerce": ["Technology", "AAPL", "MSFT", "GOOGL", "META", "AMZN"],
    "Senate Energy": ["Energy", "CVX", "XOM", "COP", "SLB", "OXY"],
    "Senate Health": ["Healthcare", "UNH", "LLY", "ABBV", "PFE", "MRK"],
    "Senate Intelligence": ["Technology", "CRWD", "ZS", "PANW", "NET"],
    "Senate Agriculture": ["Consumer Staples", "ADM", "BG"],
    "House Financial Services": ["Financials", "JPM", "BAC", "GS"],
    "House Energy and Commerce": ["Energy", "Technology", "Healthcare", "CVX", "AAPL"],
    "House Armed Services": ["Defense", "LMT", "RTX", "NOC", "GD"],
    "House Ways and Means": ["Financials", "Healthcare"],
    "House Intelligence": ["Technology", "CRWD", "ZS"],
    "House Oversight": ["Financials", "Technology"],
}

# Member → list of committee names
# Based on publicly available 118th Congress assignments
MEMBER_COMMITTEES: dict[str, list[str]] = {
    "Pelosi Nancy":       ["House Intelligence", "House Oversight"],
    "Tuberville Tommy":   ["Senate Armed Services", "Senate Agriculture"],
    "Crenshaw Dan":       ["House Intelligence", "House Energy and Commerce"],
    "Ossoff Jon":         ["Senate Banking", "Senate Intelligence"],
    "Gottheimer Josh":    ["House Financial Services", "House Intelligence"],
    "Scott Rick":         ["Senate Banking", "Senate Commerce", "Senate Finance"],
    "Khanna Ro":          ["House Armed Services", "House Oversight"],
    "Hagerty Bill":       ["Senate Banking", "Senate Foreign Relations"],
    "Garcia Mike":        ["House Armed Services", "House Science"],
    "Hickenlooper John":  ["Senate Commerce", "Senate Energy"],
}


def get_member_committees(member_name: str) -> list[str]:
    """Return list of committee names for a member, or empty list."""
    return MEMBER_COMMITTEES.get(member_name, [])


def get_committee_relevance(
    member_name: str,
    ticker: str | None,
    sector: str | None,
) -> bool:
    """
    Return True if any of the member's committees have oversight
    jurisdiction relevant to the traded ticker or sector.
    """
    committees = get_member_committees(member_name)
    if not committees:
        return False

    for committee in committees:
        watchlist = COMMITTEE_SECTOR_MAP.get(committee, [])
        if sector and sector in watchlist:
            return True
        if ticker and ticker.upper() in watchlist:
            return True

    return False
