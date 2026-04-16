"""
Tidemark Data — Central configuration
All constants, environment variables, and tier definitions live here.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# SEC EDGAR
# ---------------------------------------------------------------------------
SEC_BASE_URL = "https://www.sec.gov"
SEC_EFTS_URL = "https://efts.sec.gov/LATEST/search-index"
SEC_ARCHIVES_URL = "https://www.sec.gov/Archives/edgar/data"

# EDGAR requires a descriptive User-Agent — identify your application
SEC_USER_AGENT = os.getenv(
    "SEC_USER_AGENT",
    "Tidemark Data research@tidemarkdata.com"
)

# Hard cap imposed by EDGAR: 10 requests/second
SEC_RATE_LIMIT_RPS = 10
SEC_REQUEST_DELAY = 1.0 / SEC_RATE_LIMIT_RPS  # 0.1 s between requests

# Retry config for transient 503/429 from EDGAR
SEC_MAX_RETRIES = 3
SEC_RETRY_BACKOFF = 2.0  # seconds, doubled each retry

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
DB_PATH = os.getenv("DB_PATH", "data/tidemark.db")

# ---------------------------------------------------------------------------
# API server
# ---------------------------------------------------------------------------
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
API_PREFIX = "/api/v1"

# ---------------------------------------------------------------------------
# Subscription tiers
# ---------------------------------------------------------------------------
TIER_CONFIG = {
    "trial": {
        "daily_limit": 100,
        "datasets": ["insider_transactions", "congressional_trades", "institutional_holdings"],
        "csv_export": True,
        "trial_days": 30,
    },
    "starter": {
        "daily_limit": 1_000,
        "datasets": ["insider_transactions"],
        "csv_export": False,
        "trial_days": 0,
    },
    "professional": {
        "daily_limit": 10_000,
        "datasets": ["insider_transactions", "congressional_trades", "institutional_holdings"],
        "csv_export": True,
        "trial_days": 0,
    },
    "enterprise": {
        "daily_limit": 0,  # 0 = unlimited
        "datasets": ["insider_transactions", "congressional_trades", "institutional_holdings"],
        "csv_export": True,
        "trial_days": 0,
    },
}

# ---------------------------------------------------------------------------
# Signal scoring weights  (insider_transactions)
# ---------------------------------------------------------------------------
SIGNAL_BASE = {
    "P": 1.0,    # Purchase
    "S": -0.3,   # Sale
    "A": 0.0,    # Grant / award
    "G": 0.0,    # Gift
    "M": 0.0,    # Option exercise
    "F": -0.1,   # Tax withholding sale
    "D": 0.0,    # Disposition to issuer
    "I": 0.0,    # Discretionary transaction
    "J": 0.0,    # Other
}

SIGNAL_ROLE_MULTIPLIER = {
    "CEO": 1.6,
    "CHIEF EXECUTIVE": 1.6,
    "CFO": 1.5,
    "CHIEF FINANCIAL": 1.5,
    "COO": 1.4,
    "CHIEF OPERATING": 1.4,
    "PRESIDENT": 1.4,
    "DIRECTOR": 1.3,
}

SIGNAL_VALUE_MULTIPLIER = [
    (1_000_000, 1.5),
    (500_000,   1.3),
    (100_000,   1.15),
]

CLUSTER_BOOST = 1.5        # Applied when 2+ insiders buy same ticker within window
CLUSTER_WINDOW_DAYS = 14   # Lookback window for cluster detection
CLUSTER_MIN_INSIDERS = 2   # Minimum distinct insiders to form a cluster

# ---------------------------------------------------------------------------
# Congressional trades
# ---------------------------------------------------------------------------
SENATE_SEARCH_URL = "https://efdsearch.senate.gov/search/home/"
HOUSE_SEARCH_URL  = "https://disclosures-clerk.house.gov/FinancialDisclosure"

# ---------------------------------------------------------------------------
# 13F filings
# ---------------------------------------------------------------------------
THIRTEENF_FILING_DEADLINES = {
    "Q1": "05-15",  # 45 days after March 31
    "Q2": "08-14",  # 45 days after June 30
    "Q3": "11-14",  # 45 days after September 30
    "Q4": "02-14",  # 45 days after December 31
}

# ---------------------------------------------------------------------------
# Collection defaults
# ---------------------------------------------------------------------------
DEFAULT_LOOKBACK_DAYS = 5   # How far back to look on each collection run
MAX_ROWS_PER_REQUEST = 1_000  # API pagination ceiling

# ---------------------------------------------------------------------------
# Anthropic API (AI Data Lab)
# ---------------------------------------------------------------------------
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# ---------------------------------------------------------------------------
# Alternative data source URLs
# ---------------------------------------------------------------------------
USASPENDING_API   = "https://api.usaspending.gov/api/v2"
OPENFDA_API       = "https://api.fda.gov"
TSA_DATA_URL      = "https://www.tsa.gov/travel/passenger-volumes"
PATENTSVIEW_API   = "https://search.patentsview.org/api/v1"
BLS_API           = "https://api.bls.gov/publicAPI/v2"
REDDIT_BASE       = "https://www.reddit.com"

# ---------------------------------------------------------------------------
# AI Data Lab dataset routing
# ---------------------------------------------------------------------------
AI_LAB_DATASETS = [
    "gov_contracts",
    "fda_pipeline",
    "tsa_traffic",
    "sentiment",
    "job_postings",
    "patent_activity",
    "insider_transactions",
    "congressional_trades",
    "institutional_holdings",
]

# ---------------------------------------------------------------------------
# CORS — allow all origins for API (hedge funds run varied infra)
# ---------------------------------------------------------------------------
CORS_ORIGINS = ["*"]

# ---------------------------------------------------------------------------
# Canadian data sources
# ---------------------------------------------------------------------------
STATCAN_API      = "https://www150.statcan.gc.ca/t1/tbl1/en"
BOC_VALET_API    = "https://www.bankofcanada.ca/valet"
SEDARPLUS_SEARCH = "https://efts.sedarplus.ca/registrant-search/registrants"

# Canadian tickers tracked (TSX-listed)
CA_TICKER_META: dict[str, dict] = {
    "RY.TO":   {"name": "Royal Bank of Canada",        "sector": "Financials",      "exchange": "TSX"},
    "TD.TO":   {"name": "Toronto-Dominion Bank",       "sector": "Financials",      "exchange": "TSX"},
    "SHOP.TO": {"name": "Shopify Inc.",                "sector": "Technology",      "exchange": "TSX"},
    "BN.TO":   {"name": "Brookfield Corporation",      "sector": "Financials",      "exchange": "TSX"},
    "CNQ.TO":  {"name": "Canadian Natural Resources",  "sector": "Energy",          "exchange": "TSX"},
    "SU.TO":   {"name": "Suncor Energy",               "sector": "Energy",          "exchange": "TSX"},
    "ABX.TO":  {"name": "Barrick Gold",                "sector": "Materials",       "exchange": "TSX"},
    "ENB.TO":  {"name": "Enbridge Inc.",               "sector": "Energy",          "exchange": "TSX"},
    "BCE.TO":  {"name": "BCE Inc.",                    "sector": "Communication",   "exchange": "TSX"},
    "MFC.TO":  {"name": "Manulife Financial",          "sector": "Financials",      "exchange": "TSX"},
    "CP.TO":   {"name": "Canadian Pacific Kansas City","sector": "Industrials",     "exchange": "TSX"},
    "CNR.TO":  {"name": "Canadian National Railway",   "sector": "Industrials",     "exchange": "TSX"},
    "WCN.TO":  {"name": "Waste Connections",           "sector": "Industrials",     "exchange": "TSX"},
    "ATD.TO":  {"name": "Alimentation Couche-Tard",    "sector": "Consumer Staples","exchange": "TSX"},
    "CSU.TO":  {"name": "Constellation Software",      "sector": "Technology",      "exchange": "TSX"},
    "TRI.TO":  {"name": "Thomson Reuters",             "sector": "Technology",      "exchange": "TSX"},
    "BAM.TO":  {"name": "Brookfield Asset Management", "sector": "Financials",      "exchange": "TSX"},
    "AEM.TO":  {"name": "Agnico Eagle Mines",          "sector": "Materials",       "exchange": "TSX"},
    "WPM.TO":  {"name": "Wheaton Precious Metals",     "sector": "Materials",       "exchange": "TSX"},
    "TFII.TO": {"name": "TFI International",           "sector": "Industrials",     "exchange": "TSX"},
}

# ---------------------------------------------------------------------------
# Ticker → sector/market-cap enrichment (static fallback map)
# Updated periodically; gaps are left NULL.
# ---------------------------------------------------------------------------
TICKER_META: dict[str, dict] = {
    "AAPL":  {"sector": "Technology",      "market_cap": 3_000_000_000_000},
    "MSFT":  {"sector": "Technology",      "market_cap": 2_800_000_000_000},
    "GOOGL": {"sector": "Technology",      "market_cap": 2_100_000_000_000},
    "AMZN":  {"sector": "Consumer Disc.",  "market_cap": 1_900_000_000_000},
    "NVDA":  {"sector": "Technology",      "market_cap": 2_200_000_000_000},
    "META":  {"sector": "Technology",      "market_cap": 1_300_000_000_000},
    "TSLA":  {"sector": "Consumer Disc.",  "market_cap":   800_000_000_000},
    "JPM":   {"sector": "Financials",      "market_cap":   550_000_000_000},
    "UNH":   {"sector": "Healthcare",      "market_cap":   480_000_000_000},
    "V":     {"sector": "Financials",      "market_cap":   530_000_000_000},
    "LLY":   {"sector": "Healthcare",      "market_cap":   750_000_000_000},
    "AVGO":  {"sector": "Technology",      "market_cap":   680_000_000_000},
    "CRM":   {"sector": "Technology",      "market_cap":   270_000_000_000},
    "CRWD":  {"sector": "Technology",      "market_cap":    80_000_000_000},
    "DDOG":  {"sector": "Technology",      "market_cap":    40_000_000_000},
    "NET":   {"sector": "Technology",      "market_cap":    35_000_000_000},
    "ZS":    {"sector": "Technology",      "market_cap":    30_000_000_000},
    "BILL":  {"sector": "Technology",      "market_cap":    12_000_000_000},
    "GTLB":  {"sector": "Technology",      "market_cap":    10_000_000_000},
    "CFLT":  {"sector": "Technology",      "market_cap":     9_000_000_000},
    "SMAR":  {"sector": "Technology",      "market_cap":     8_500_000_000},
    "DV":    {"sector": "Technology",      "market_cap":     6_000_000_000},
    "INTA":  {"sector": "Technology",      "market_cap":     5_500_000_000},
    "CVX":   {"sector": "Energy",          "market_cap":   290_000_000_000},
    "KO":    {"sector": "Consumer Staples","market_cap":   260_000_000_000},
    "HD":    {"sector": "Consumer Disc.",  "market_cap":   360_000_000_000},
    "COST":  {"sector": "Consumer Staples","market_cap":   350_000_000_000},
    "ABBV":  {"sector": "Healthcare",      "market_cap":   290_000_000_000},
    "PG":    {"sector": "Consumer Staples","market_cap":   370_000_000_000},
    "MA":    {"sector": "Financials",      "market_cap":   430_000_000_000},
}
