"""
Tidemark Data — AI-powered natural language data request parser.

Uses Claude claude-opus-4-6 with adaptive thinking to translate plain-English
hedge fund queries into structured multi-dataset collection plans.

Usage:
    from backend.ai_pipeline.request_parser import parse_data_request
    plan = parse_data_request("Show me government contracts awarded to defense stocks in Q1")
"""

import json
import logging
import re
from datetime import date, timedelta

from backend.config import ANTHROPIC_API_KEY, AI_LAB_DATASETS

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a senior quantitative analyst at a top-tier long/short equity hedge fund.

Your task: parse natural language data requests from portfolio managers and researchers into
structured data collection plans. Think carefully about what signals the analyst is hunting
for and which datasets will provide the most alpha-generative information.

Available datasets and their hedge fund use cases:

GOVERNMENT DATA (real-time from USASpending.gov / openFDA / BLS):
- gov_contracts: US government contract awards. Filter by company/ticker, agency, value, date.
  Use case: Defense budget winners, government IT spend, healthcare contract flow.
- fda_pipeline: FDA drug approval actions from openFDA. Filter by company, drug, application type.
  Use case: Biotech catalyst calendar, NDA/BLA approval tracking, PDUFA date proxies.
- tsa_traffic: Daily TSA airport checkpoint volumes. Date range filters.
  Use case: Real-time travel demand for airlines (DAL, UAL, LUV), hotels (MAR, HLT), rental cars.
- job_postings: BLS JOLTS labor flow data by sector. Period date filters.
  Use case: Leading earnings indicator — quits rate, openings velocity by sector.
- patent_activity: USPTO patent filings by company. Ticker/company/date filters.
  Use case: R&D pipeline intelligence, competitive moat tracking, semiconductor/pharma.

SOCIAL INTELLIGENCE:
- sentiment: Reddit r/WallStreetBets + r/investing mention counts and sentiment scores by ticker.
  Use case: Retail positioning, short-squeeze early warning, crowded trade detection.

ALREADY IN DATABASE (query existing records):
- insider_transactions: SEC Form 4 insider transactions (scored signals 0–5).
  Use case: Smart money flow, CEO/CFO conviction buys, cluster analysis.
- congressional_trades: Congressional stock disclosures with committee relevance flags.
  Use case: Regulatory alpha, committee chair positioning before hearings.
- institutional_holdings: 13F quarterly positions with Q-o-Q flow.
  Use case: Smart money accumulation, new positions from top funds, exit signals.

Today's date: {today}
Default lookback window: 30 days unless user specifies otherwise.

Return ONLY a valid JSON object — no explanation, no markdown, no backticks:
{{
  "datasets": ["dataset1", "dataset2"],
  "filters": {{
    "ticker": null,
    "company": null,
    "sector": null,
    "date_from": "YYYY-MM-DD",
    "date_to": "YYYY-MM-DD",
    "keywords": [],
    "min_value": null,
    "custom_params": {{}}
  }},
  "description": "One sentence: what this query will compile",
  "cross_reference": false,
  "confidence": 0.95,
  "analyst_note": "Brief insight on the signal thesis — why these datasets together, what to watch for"
}}

Rules:
- Always include date_from and date_to (default: last 30 days)
- datasets must be a list of strings from the available datasets above
- cross_reference = true when the analyst wants to combine signals across datasets (e.g. insider buys + FDA approvals)
- confidence reflects how clearly the user's intent maps to available data (0.0–1.0)
- analyst_note should be genuinely useful — what signal pattern to look for
"""

_FALLBACK_PLAN = {
    "datasets": ["insider_transactions"],
    "filters": {
        "ticker": None,
        "company": None,
        "sector": None,
        "date_from": None,
        "date_to": None,
        "keywords": [],
        "min_value": None,
        "custom_params": {},
    },
    "description": "Recent high-signal insider purchases",
    "cross_reference": False,
    "confidence": 0.7,
    "analyst_note": "Defaulting to insider transaction signals. Set ANTHROPIC_API_KEY in .env for AI-powered query parsing.",
    "ai_powered": False,
}


def parse_data_request(user_query: str) -> dict:
    """
    Parse a natural language hedge fund data request into a structured collection plan.

    Falls back to a reasonable default plan if the Anthropic API key is not set
    or if the API call fails — so the endpoint always returns something useful.

    Args:
        user_query: Plain-English request from a portfolio manager or analyst.

    Returns:
        Structured collection plan dict with datasets, filters, and analyst note.
    """
    if not ANTHROPIC_API_KEY:
        logger.warning("ANTHROPIC_API_KEY not set — returning fallback plan")
        plan = dict(_FALLBACK_PLAN)
        plan["filters"] = dict(_FALLBACK_PLAN["filters"])
        return plan

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        system = _SYSTEM_PROMPT.format(today=date.today().isoformat())

        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=1024,
            thinking={"type": "adaptive"},
            system=system,
            messages=[{"role": "user", "content": user_query}],
        )

        # Extract text content from the response (skip thinking blocks)
        text_content = None
        for block in response.content:
            if hasattr(block, "text"):
                text_content = block.text
                break

        if not text_content:
            raise ValueError("No text content in Claude response")

        # Pull out the JSON object — Claude might wrap it in text
        json_match = re.search(r"\{[\s\S]*\}", text_content)
        if not json_match:
            raise ValueError(f"No JSON found in response: {text_content[:300]}")

        plan = json.loads(json_match.group())

        # Validate and sanitise
        valid_datasets = [d for d in plan.get("datasets", []) if d in AI_LAB_DATASETS]
        if not valid_datasets:
            valid_datasets = ["insider_transactions"]
        plan["datasets"] = valid_datasets
        plan["ai_powered"] = True

        # Set date defaults if Claude forgot
        filters = plan.setdefault("filters", {})
        if not filters.get("date_from"):
            filters["date_from"] = (date.today() - timedelta(days=30)).isoformat()
        if not filters.get("date_to"):
            filters["date_to"] = date.today().isoformat()

        logger.info(
            "AI parsed '%s…' → datasets=%s confidence=%.2f",
            user_query[:50],
            plan["datasets"],
            plan.get("confidence", 0),
        )
        return plan

    except Exception as exc:
        logger.error("AI request parsing failed: %s", exc)
        plan = dict(_FALLBACK_PLAN)
        plan["filters"] = dict(_FALLBACK_PLAN["filters"])
        plan["error"] = str(exc)
        return plan
