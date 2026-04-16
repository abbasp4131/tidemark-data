"""
Tidemark Data — Database connection and schema initialisation.

Uses SQLite in WAL mode for concurrent reads.
Row factory returns dict-like sqlite3.Row objects for easy JSON serialisation.
"""

import sqlite3
import logging
from pathlib import Path
from backend.config import DB_PATH

logger = logging.getLogger(__name__)

_SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

-- -----------------------------------------------------------------------
-- Insider Transactions (Form 4)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS insider_transactions (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    filing_url          TEXT UNIQUE NOT NULL,
    filing_date         DATE NOT NULL,
    trade_date          DATE NOT NULL,
    ticker              TEXT NOT NULL,
    company_name        TEXT,
    company_cik         TEXT,
    insider_name        TEXT NOT NULL,
    insider_title       TEXT,
    is_officer          BOOLEAN DEFAULT 0,
    is_director         BOOLEAN DEFAULT 0,
    is_ten_pct_owner    BOOLEAN DEFAULT 0,
    transaction_type    TEXT NOT NULL,
    shares              REAL,
    price_per_share     REAL,
    total_value         REAL,
    shares_owned_after  REAL,
    signal_score        REAL,
    cluster_id          TEXT,
    sector              TEXT,
    market_cap          REAL,
    source_url          TEXT,
    collected_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------
-- Congressional Trades
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS congressional_trades (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    disclosure_id       TEXT UNIQUE NOT NULL,
    disclosure_date     DATE NOT NULL,
    trade_date          DATE,
    member_name         TEXT NOT NULL,
    chamber             TEXT,
    party               TEXT,
    state               TEXT,
    district            TEXT,
    committees          TEXT,         -- JSON array as text
    ticker              TEXT,
    asset_description   TEXT NOT NULL,
    transaction_type    TEXT,
    amount_range_low    REAL,
    amount_range_high   REAL,
    sector              TEXT,
    committee_relevance BOOLEAN DEFAULT 0,
    source_url          TEXT,
    collected_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------
-- Institutional Holdings (13F)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS institutional_holdings (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    filing_url          TEXT NOT NULL,
    filing_date         DATE NOT NULL,
    period_date         DATE NOT NULL,
    filer_name          TEXT NOT NULL,
    filer_cik           TEXT NOT NULL,
    ticker              TEXT,
    company_name        TEXT,
    cusip               TEXT,
    shares_held         REAL,
    value_thousands     REAL,
    share_change        REAL,
    pct_change          REAL,
    pct_of_portfolio    REAL,
    is_new_position     BOOLEAN DEFAULT 0,
    is_exit             BOOLEAN DEFAULT 0,
    source_url          TEXT,
    collected_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(filing_url, cusip)
);

-- -----------------------------------------------------------------------
-- API Keys
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS api_keys (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    api_key          TEXT UNIQUE NOT NULL,
    client_name      TEXT NOT NULL,
    client_email     TEXT NOT NULL,
    tier             TEXT DEFAULT 'trial',
    datasets         TEXT DEFAULT '["insider_transactions","congressional_trades","institutional_holdings"]',
    daily_limit      INTEGER DEFAULT 100,
    calls_today      INTEGER DEFAULT 0,
    last_reset_date  DATE,
    trial_expires_at DATE,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active        BOOLEAN DEFAULT 1
);

-- -----------------------------------------------------------------------
-- Request Logging
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS api_requests (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    api_key_id    INTEGER REFERENCES api_keys(id),
    endpoint      TEXT,
    params        TEXT,
    response_rows INTEGER,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------
-- Alternative Data: Government Contracts (USASpending.gov)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alt_gov_contracts (
    id                       INTEGER PRIMARY KEY AUTOINCREMENT,
    award_id                 TEXT UNIQUE,
    award_date               DATE,
    recipient_name           TEXT,
    recipient_ticker         TEXT,
    awarding_agency          TEXT,
    awarding_sub_agency      TEXT,
    contract_value           REAL,
    description              TEXT,
    award_type               TEXT,
    naics_code               TEXT,
    place_of_performance     TEXT,
    collected_at             TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------
-- Alternative Data: FDA Drug/Device Pipeline (openFDA)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alt_fda_pipeline (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    application_number  TEXT UNIQUE,
    sponsor_name        TEXT,
    ticker              TEXT,
    drug_name           TEXT,
    application_type    TEXT,
    submission_type     TEXT,
    action_type         TEXT,
    approval_date       DATE,
    indication          TEXT,
    collected_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------
-- Alternative Data: TSA Checkpoint Traffic
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alt_tsa_traffic (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    checkpoint_date     DATE UNIQUE,
    traveler_count      INTEGER,
    prior_year_count    INTEGER,
    pct_change_yoy      REAL,
    collected_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------
-- Alternative Data: Social Sentiment (Reddit)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alt_sentiment (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker              TEXT NOT NULL,
    source              TEXT,
    sentiment_date      DATE NOT NULL,
    mention_count       INTEGER,
    positive_count      INTEGER,
    negative_count      INTEGER,
    sentiment_score     REAL,
    top_post_title      TEXT,
    top_post_url        TEXT,
    collected_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(ticker, source, sentiment_date)
);

-- -----------------------------------------------------------------------
-- Alternative Data: Job Postings / Labor Flow (BLS JOLTS)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alt_job_postings (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    series_id           TEXT,
    sector              TEXT NOT NULL,
    period_date         DATE NOT NULL,
    openings_thousands  REAL,
    hires_thousands     REAL,
    quits_thousands     REAL,
    layoffs_thousands   REAL,
    quits_rate          REAL,
    collected_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(series_id, period_date)
);

-- -----------------------------------------------------------------------
-- Alternative Data: Patent Activity (USPTO PatentsView)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alt_patent_activity (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    patent_id           TEXT UNIQUE,
    ticker              TEXT,
    assignee_name       TEXT,
    patent_date         DATE,
    patent_title        TEXT,
    category            TEXT,
    num_claims          INTEGER,
    collected_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------
-- AI Data Lab: Request Queue
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS data_requests (
    id              TEXT PRIMARY KEY,
    user_query      TEXT NOT NULL,
    parsed_plan     TEXT,
    status          TEXT DEFAULT 'pending',
    result_count    INTEGER DEFAULT 0,
    results_json    TEXT,
    error_msg       TEXT,
    api_key_id      INTEGER REFERENCES api_keys(id),
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at    TIMESTAMP
);

-- -----------------------------------------------------------------------
-- Indexes
-- -----------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_insider_ticker      ON insider_transactions(ticker);
CREATE INDEX IF NOT EXISTS idx_insider_filing_date ON insider_transactions(filing_date);
CREATE INDEX IF NOT EXISTS idx_insider_trade_date  ON insider_transactions(trade_date);
CREATE INDEX IF NOT EXISTS idx_insider_signal      ON insider_transactions(signal_score);
CREATE INDEX IF NOT EXISTS idx_insider_type        ON insider_transactions(transaction_type);
CREATE INDEX IF NOT EXISTS idx_insider_cluster     ON insider_transactions(cluster_id);

CREATE INDEX IF NOT EXISTS idx_congress_ticker  ON congressional_trades(ticker);
CREATE INDEX IF NOT EXISTS idx_congress_member  ON congressional_trades(member_name);
CREATE INDEX IF NOT EXISTS idx_congress_date    ON congressional_trades(disclosure_date);

CREATE INDEX IF NOT EXISTS idx_holdings_filer   ON institutional_holdings(filer_cik);
CREATE INDEX IF NOT EXISTS idx_holdings_ticker  ON institutional_holdings(ticker);
CREATE INDEX IF NOT EXISTS idx_holdings_period  ON institutional_holdings(period_date);

CREATE INDEX IF NOT EXISTS idx_api_key_value    ON api_keys(api_key);
CREATE INDEX IF NOT EXISTS idx_requests_key     ON api_requests(api_key_id);

CREATE INDEX IF NOT EXISTS idx_gov_contracts_ticker  ON alt_gov_contracts(recipient_ticker);
CREATE INDEX IF NOT EXISTS idx_gov_contracts_date    ON alt_gov_contracts(award_date);
CREATE INDEX IF NOT EXISTS idx_fda_ticker            ON alt_fda_pipeline(ticker);
CREATE INDEX IF NOT EXISTS idx_fda_date              ON alt_fda_pipeline(approval_date);
CREATE INDEX IF NOT EXISTS idx_tsa_date              ON alt_tsa_traffic(checkpoint_date);
CREATE INDEX IF NOT EXISTS idx_sentiment_ticker      ON alt_sentiment(ticker);
CREATE INDEX IF NOT EXISTS idx_sentiment_date        ON alt_sentiment(sentiment_date);
CREATE INDEX IF NOT EXISTS idx_job_sector            ON alt_job_postings(sector);
CREATE INDEX IF NOT EXISTS idx_patent_ticker         ON alt_patent_activity(ticker);
CREATE INDEX IF NOT EXISTS idx_patent_date           ON alt_patent_activity(patent_date);
CREATE INDEX IF NOT EXISTS idx_data_requests_status  ON data_requests(status);
CREATE INDEX IF NOT EXISTS idx_data_requests_key     ON data_requests(api_key_id);

-- -----------------------------------------------------------------------
-- Backtest Results Cache
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS backtest_results (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date        DATE NOT NULL,
    min_score       REAL NOT NULL,
    score_bucket    TEXT NOT NULL,
    ticker          TEXT,
    trade_date      DATE,
    holding_days    INTEGER NOT NULL,
    entry_price     REAL,
    exit_price      REAL,
    return_pct      REAL,
    spy_return_pct  REAL,
    alpha_pct       REAL,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------
-- Canadian Insider Transactions (SEDI / SEDAR+)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ca_insider_transactions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    filing_id       TEXT UNIQUE,
    filing_date     DATE NOT NULL,
    trade_date      DATE,
    ticker          TEXT,
    company_name    TEXT,
    insider_name    TEXT,
    insider_title   TEXT,
    transaction_type TEXT,
    shares          REAL,
    price_per_share REAL,
    total_value     REAL,
    exchange        TEXT DEFAULT 'TSX',
    source_url      TEXT,
    collected_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------
-- Canadian Economic Data (Statistics Canada + Bank of Canada)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ca_economic_data (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    series_id       TEXT NOT NULL,
    series_name     TEXT,
    category        TEXT,
    period_date     DATE NOT NULL,
    value           REAL,
    unit            TEXT,
    source          TEXT,
    collected_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(series_id, period_date)
);

-- -----------------------------------------------------------------------
-- Watchlists (per API key)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS watchlists (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    api_key_id  INTEGER REFERENCES api_keys(id),
    ticker      TEXT NOT NULL,
    note        TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(api_key_id, ticker)
);

-- -----------------------------------------------------------------------
-- Alerts (signal notifications)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alerts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    api_key_id      INTEGER REFERENCES api_keys(id),
    ticker          TEXT,
    dataset         TEXT,
    min_score       REAL,
    webhook_url     TEXT,
    email           TEXT,
    is_active       INTEGER DEFAULT 1,
    last_triggered  TIMESTAMP,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_backtest_bucket   ON backtest_results(score_bucket);
CREATE INDEX IF NOT EXISTS idx_backtest_date     ON backtest_results(run_date);
CREATE INDEX IF NOT EXISTS idx_ca_insider_ticker ON ca_insider_transactions(ticker);
CREATE INDEX IF NOT EXISTS idx_ca_insider_date   ON ca_insider_transactions(filing_date);
CREATE INDEX IF NOT EXISTS idx_ca_econ_series    ON ca_economic_data(series_id);
CREATE INDEX IF NOT EXISTS idx_watchlist_key     ON watchlists(api_key_id);
CREATE INDEX IF NOT EXISTS idx_alerts_key        ON alerts(api_key_id);
"""


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    """
    Return a new SQLite connection.  Each call creates a fresh connection;
    callers are responsible for closing (or use as context manager).
    """
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db(db_path: str = DB_PATH) -> None:
    """Create all tables and indexes if they don't already exist."""
    logger.info("Initialising database at %s", db_path)
    conn = get_connection(db_path)
    try:
        conn.executescript(_SCHEMA_SQL)
        conn.commit()
        logger.info("Database schema ready.")
    finally:
        conn.close()


def row_to_dict(row: sqlite3.Row) -> dict:
    """Convert a sqlite3.Row to a plain dict."""
    return dict(row)


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict]:
    """Convert a list of sqlite3.Row objects to plain dicts."""
    return [dict(r) for r in rows]
