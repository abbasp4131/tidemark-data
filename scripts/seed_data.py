#!/usr/bin/env python3
"""
Tidemark Data — Seed data generator.

Generates realistic sample data for all three datasets and exports
CSV files to data/samples/.  Also populates the SQLite database so
the API is immediately queryable after setup.

Usage:
    python scripts/seed_data.py

Records generated:
    ~900 insider transactions across 30 companies over 90 days
    ~150 congressional trades across 10 congress members over 90 days
    ~1,500 institutional holdings across 15 funds over 4 quarters
    5 insider buying clusters (2–4 insiders per cluster)
"""

import csv
import json
import os
import random
import string
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# Ensure the project root is in sys.path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.database.connection import get_connection, init_db
from backend.config import DB_PATH
from backend.processors.signal_scorer import score_transaction, apply_cluster_boost
from backend.processors.committee_mapper import get_committee_relevance, get_member_committees
from backend.collectors.enrichment import get_sector, get_market_cap

random.seed(42)

# ────────────────────────────────────────────────────────────────────────────
# Reference data
# ────────────────────────────────────────────────────────────────────────────

TICKERS = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "JPM",
    "UNH", "V", "LLY", "AVGO", "CRM", "CRWD", "DDOG", "NET", "ZS",
    "BILL", "GTLB", "CFLT", "SMAR", "DV", "INTA", "CVX", "KO", "HD",
    "COST", "ABBV", "PG", "MA",
]

COMPANY_NAMES = {
    "AAPL": "Apple Inc.", "MSFT": "Microsoft Corporation", "GOOGL": "Alphabet Inc.",
    "AMZN": "Amazon.com Inc.", "NVDA": "NVIDIA Corporation", "META": "Meta Platforms Inc.",
    "TSLA": "Tesla Inc.", "JPM": "JPMorgan Chase & Co.", "UNH": "UnitedHealth Group Inc.",
    "V": "Visa Inc.", "LLY": "Eli Lilly and Company", "AVGO": "Broadcom Inc.",
    "CRM": "Salesforce Inc.", "CRWD": "CrowdStrike Holdings Inc.", "DDOG": "Datadog Inc.",
    "NET": "Cloudflare Inc.", "ZS": "Zscaler Inc.", "BILL": "BILL Holdings Inc.",
    "GTLB": "GitLab Inc.", "CFLT": "Confluent Inc.", "SMAR": "Smartsheet Inc.",
    "DV": "DoubleVerify Holdings Inc.", "INTA": "Intapp Inc.", "CVX": "Chevron Corporation",
    "KO": "The Coca-Cola Company", "HD": "The Home Depot Inc.", "COST": "Costco Wholesale Corp.",
    "ABBV": "AbbVie Inc.", "PG": "Procter & Gamble Co.", "MA": "Mastercard Inc.",
}

COMPANY_CIKS = {
    "AAPL": "0000320193", "MSFT": "0000789019", "GOOGL": "0001652044",
    "AMZN": "0001018724", "NVDA": "0001045810", "META": "0001326801",
    "TSLA": "0001318605", "JPM": "0000019617", "UNH": "0000731766",
    "V": "0001403161", "LLY": "0000059478", "AVGO": "0001730168",
    "CRM": "0001108524", "CRWD": "0001535527", "DDOG": "0001701684",
    "NET": "0001477333", "ZS": "0001713683", "BILL": "0001786352",
    "GTLB": "0001653482", "CFLT": "0001861795", "SMAR": "0001642229",
    "DV": "0001819394", "INTA": "0001642545", "CVX": "0000093410",
    "KO": "0000021344", "HD": "0000354950", "COST": "0000909832",
    "ABBV": "0001551152", "PG": "0000080424", "MA": "0001141391",
}

INSIDER_ROLES = [
    ("Chief Executive Officer", True, False),
    ("Chief Financial Officer", True, False),
    ("Chief Operating Officer", True, False),
    ("Chief Technology Officer", True, False),
    ("Chief Revenue Officer", True, False),
    ("President", True, False),
    ("EVP, General Counsel", True, False),
    ("SVP, Finance", True, False),
    ("Director", False, True),
    ("Independent Director", False, True),
    ("Lead Independent Director", False, True),
]

FIRST_NAMES = [
    "James", "Robert", "Michael", "William", "David", "Richard", "Joseph", "Thomas",
    "Charles", "Christopher", "Jennifer", "Patricia", "Linda", "Barbara", "Elizabeth",
    "Susan", "Jessica", "Sarah", "Karen", "Lisa", "Mary", "Sandra", "Ashley", "Emily",
]
LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Wilson", "Taylor", "Anderson", "Thomas", "Jackson", "White", "Harris", "Martin",
    "Thompson", "Young", "Allen", "King", "Wright", "Scott", "Green", "Baker",
]

CONGRESS_MEMBERS = [
    {"name": "Pelosi Nancy",     "chamber": "House", "party": "D", "state": "CA", "district": "11"},
    {"name": "Tuberville Tommy", "chamber": "Senate","party": "R", "state": "AL", "district": None},
    {"name": "Crenshaw Dan",     "chamber": "House", "party": "R", "state": "TX", "district": "2"},
    {"name": "Ossoff Jon",       "chamber": "Senate","party": "D", "state": "GA", "district": None},
    {"name": "Gottheimer Josh",  "chamber": "House", "party": "D", "state": "NJ", "district": "5"},
    {"name": "Scott Rick",       "chamber": "Senate","party": "R", "state": "FL", "district": None},
    {"name": "Khanna Ro",        "chamber": "House", "party": "D", "state": "CA", "district": "17"},
    {"name": "Hagerty Bill",     "chamber": "Senate","party": "R", "state": "TN", "district": None},
    {"name": "Garcia Mike",      "chamber": "House", "party": "R", "state": "CA", "district": "27"},
    {"name": "Hickenlooper John","chamber": "Senate","party": "D", "state": "CO", "district": None},
]

INSTITUTIONS = [
    {"name": "Berkshire Hathaway",       "cik": "0001067983"},
    {"name": "Bridgewater Associates",   "cik": "0001350694"},
    {"name": "Citadel Advisors",         "cik": "0001423298"},
    {"name": "Renaissance Technologies", "cik": "0001037389"},
    {"name": "Two Sigma Investments",    "cik": "0001179392"},
    {"name": "D.E. Shaw & Co.",          "cik": "0001009207"},
    {"name": "AQR Capital Management",   "cik": "0001167557"},
    {"name": "Tiger Global Management",  "cik": "0001167483"},
    {"name": "Pershing Square Capital",  "cik": "0001336528"},
    {"name": "Viking Global Investors",  "cik": "0001103804"},
    {"name": "Coatue Management",        "cik": "0001336029"},
    {"name": "Third Point LLC",          "cik": "0001418819"},
    {"name": "Lone Pine Capital",        "cik": "0001061165"},
    {"name": "Greenlight Capital",       "cik": "0001079114"},
    {"name": "Point72 Asset Management", "cik": "0001603466"},
]

# ────────────────────────────────────────────────────────────────────────────
# Helper functions
# ────────────────────────────────────────────────────────────────────────────

def random_date(start: date, end: date) -> date:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, delta))


def random_name() -> str:
    return f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"


def business_days_back(n: int) -> date:
    d = date.today()
    count = 0
    while count < n:
        d -= timedelta(days=1)
        if d.weekday() < 5:
            count += 1
    return d


# ────────────────────────────────────────────────────────────────────────────
# Insider transactions
# ────────────────────────────────────────────────────────────────────────────

def generate_insider_transactions(n: int = 900) -> list[dict]:
    records = []
    end_date = date.today()
    start_date = end_date - timedelta(days=90)

    insider_pool: dict[str, list[dict]] = {}
    for ticker in TICKERS:
        insiders = []
        n_insiders = random.randint(3, 6)
        for _ in range(n_insiders):
            role, is_officer, is_director = random.choice(INSIDER_ROLES)
            insiders.append({
                "name": random_name(),
                "title": role,
                "is_officer": is_officer,
                "is_director": is_director,
            })
        insider_pool[ticker] = insiders

    # Pre-define 5 clusters
    cluster_specs = []
    cluster_tickers = random.sample(TICKERS[:20], 5)
    for ct in cluster_tickers:
        cluster_anchor = random_date(start_date, end_date - timedelta(days=14))
        n_cluster_insiders = random.randint(2, 4)
        cluster_insiders = random.sample(insider_pool[ct], min(n_cluster_insiders, len(insider_pool[ct])))
        cluster_id = str(uuid.uuid4())
        cluster_specs.append({
            "ticker": ct,
            "anchor_date": cluster_anchor,
            "insiders": cluster_insiders,
            "cluster_id": cluster_id,
        })

    cluster_rows: list[dict] = []

    for spec in cluster_specs:
        ticker = spec["ticker"]
        for insider in spec["insiders"]:
            trade_date = spec["anchor_date"] + timedelta(days=random.randint(0, 12))
            filing_date = trade_date + timedelta(days=random.randint(2, 4))
            shares = round(random.uniform(1_000, 50_000))
            # Cluster purchases should be meaningful
            price = round(random.uniform(50, 800), 2)
            total_value = round(shares * price, 2)
            score = score_transaction(
                "P", insider["title"], insider["is_officer"], insider["is_director"], total_value
            )
            score = apply_cluster_boost(score)
            filing_url = f"https://www.sec.gov/Archives/edgar/data/{COMPANY_CIKS.get(ticker,'0')}/cluster_{spec['cluster_id'][:8]}_{insider['name'].replace(' ','_')}.xml::P::{shares}"
            row = {
                "filing_url":       filing_url,
                "filing_date":      filing_date.isoformat(),
                "trade_date":       trade_date.isoformat(),
                "ticker":           ticker,
                "company_name":     COMPANY_NAMES.get(ticker, ticker),
                "company_cik":      COMPANY_CIKS.get(ticker, ""),
                "insider_name":     insider["name"],
                "insider_title":    insider["title"],
                "is_officer":       int(insider["is_officer"]),
                "is_director":      int(insider["is_director"]),
                "is_ten_pct_owner": 0,
                "transaction_type": "Purchase",
                "shares":           shares,
                "price_per_share":  price,
                "total_value":      total_value,
                "shares_owned_after": shares + random.randint(5_000, 200_000),
                "signal_score":     score,
                "cluster_id":       spec["cluster_id"],
                "sector":           get_sector(ticker),
                "market_cap":       get_market_cap(ticker),
                "source_url":       f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={COMPANY_CIKS.get(ticker,'')}&type=4",
                "collected_at":     datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            cluster_rows.append(row)

    # Generate remaining random transactions
    target = n - len(cluster_rows)
    for _ in range(target):
        ticker = random.choice(TICKERS)
        insider = random.choice(insider_pool[ticker])
        trade_date = random_date(start_date, end_date)
        filing_date = trade_date + timedelta(days=random.randint(2, 5))

        # Weight toward purchases (more signal-relevant)
        code_weights = [("P", 0.55), ("S", 0.30), ("A", 0.10), ("G", 0.05)]
        codes, weights = zip(*code_weights)
        code = random.choices(codes, weights=weights)[0]
        tx_type_map = {"P": "Purchase", "S": "Sale", "A": "Grant", "G": "Gift"}
        tx_type = tx_type_map[code]

        shares = round(random.uniform(500, 100_000))
        if code == "A":
            price = 0.0
        else:
            price = round(random.uniform(10, 1_000), 2)
        total_value = round(shares * price, 2) if price else None

        score = score_transaction(
            code, insider["title"], insider["is_officer"], insider["is_director"], total_value
        )

        filing_url = (
            f"https://www.sec.gov/Archives/edgar/data/"
            f"{COMPANY_CIKS.get(ticker,'0')}/"
            f"rand_{ticker}_{trade_date.isoformat()}_{insider['name'].replace(' ','_')}.xml"
            f"::{code}::{shares}"
        )

        records.append({
            "filing_url":       filing_url,
            "filing_date":      filing_date.isoformat(),
            "trade_date":       trade_date.isoformat(),
            "ticker":           ticker,
            "company_name":     COMPANY_NAMES.get(ticker, ticker),
            "company_cik":      COMPANY_CIKS.get(ticker, ""),
            "insider_name":     insider["name"],
            "insider_title":    insider["title"],
            "is_officer":       int(insider["is_officer"]),
            "is_director":      int(insider["is_director"]),
            "is_ten_pct_owner": 0,
            "transaction_type": tx_type,
            "shares":           shares,
            "price_per_share":  price if price else None,
            "total_value":      total_value,
            "shares_owned_after": (shares + random.randint(0, 500_000)) if code != "S" else max(0, random.randint(0, 200_000)),
            "signal_score":     score,
            "cluster_id":       None,
            "sector":           get_sector(ticker),
            "market_cap":       get_market_cap(ticker),
            "source_url":       f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={COMPANY_CIKS.get(ticker,'')}&type=4",
            "collected_at":     datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })

    return cluster_rows + records


# ────────────────────────────────────────────────────────────────────────────
# Congressional trades
# ────────────────────────────────────────────────────────────────────────────

AMOUNT_RANGES = [
    (1_001, 15_000),
    (15_001, 50_000),
    (50_001, 100_000),
    (100_001, 250_000),
    (250_001, 500_000),
    (500_001, 1_000_000),
]

def generate_congressional_trades(n: int = 150) -> list[dict]:
    records = []
    end_date = date.today()
    start_date = end_date - timedelta(days=90)

    for i in range(n):
        member = random.choice(CONGRESS_MEMBERS)
        ticker = random.choice(TICKERS)
        sector = get_sector(ticker)

        # Determine committee relevance
        is_relevant = get_committee_relevance(member["name"], ticker, sector)
        committees = get_member_committees(member["name"])

        trade_date = random_date(start_date, end_date - timedelta(days=30))
        # Congress has 30-45 day filing lag
        disclosure_date = trade_date + timedelta(days=random.randint(30, 45))

        code = random.choices(["P", "S"], weights=[0.6, 0.4])[0]
        tx_type = "Purchase" if code == "P" else "Sale"

        low, high = random.choice(AMOUNT_RANGES)
        disclosure_id = f"congress_{member['name'].replace(' ','_')}_{i:04d}_{trade_date.isoformat()}"

        records.append({
            "disclosure_id":      disclosure_id,
            "disclosure_date":    disclosure_date.isoformat(),
            "trade_date":         trade_date.isoformat(),
            "member_name":        member["name"],
            "chamber":            member["chamber"],
            "party":              member["party"],
            "state":              member["state"],
            "district":           member.get("district"),
            "committees":         json.dumps(committees),
            "ticker":             ticker,
            "asset_description":  COMPANY_NAMES.get(ticker, ticker),
            "transaction_type":   tx_type,
            "amount_range_low":   float(low),
            "amount_range_high":  float(high),
            "sector":             sector,
            "committee_relevance": int(is_relevant),
            "source_url":         f"https://disclosures-clerk.house.gov/FinancialDisclosure",
            "collected_at":       datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })

    return records


# ────────────────────────────────────────────────────────────────────────────
# Institutional Holdings (13F)
# ────────────────────────────────────────────────────────────────────────────

QUARTERS = [
    ("2023-12-31", "2024-02-14"),
    ("2024-03-31", "2024-05-15"),
    ("2024-06-30", "2024-08-14"),
    ("2024-09-30", "2024-11-14"),
]


def generate_institutional_holdings(n_holdings: int = 1500) -> list[dict]:
    records = []

    # Each institution holds a basket of ~15 positions, tracked over 4 quarters
    holdings_per_inst = max(1, n_holdings // len(INSTITUTIONS))

    for institution in INSTITUTIONS:
        # Pick a basket of tickers for this institution
        basket_size = min(len(TICKERS), holdings_per_inst)
        basket = random.sample(TICKERS, basket_size)

        prev_shares: dict[str, float] = {}

        for period_date, filing_date in QUARTERS:
            for ticker in basket:
                market_price = random.uniform(50, 800)

                if ticker in prev_shares:
                    # Simulate position changes: hold / increase / reduce / exit
                    action = random.choices(
                        ["hold", "increase", "reduce", "exit", "new"],
                        weights=[0.40, 0.25, 0.20, 0.05, 0.10],
                    )[0]
                    if action == "hold":
                        shares = prev_shares[ticker]
                    elif action == "increase":
                        shares = prev_shares[ticker] * random.uniform(1.05, 1.40)
                    elif action == "reduce":
                        shares = prev_shares[ticker] * random.uniform(0.50, 0.95)
                    elif action == "exit":
                        shares = 0.0
                    else:
                        shares = round(random.uniform(10_000, 2_000_000))
                else:
                    shares = round(random.uniform(10_000, 2_000_000))
                    action = "new"

                shares = round(shares)
                value_thousands = round(shares * market_price / 1_000, 1)

                prev_val = prev_shares.get(ticker)
                share_change = (shares - prev_val) if prev_val is not None else None
                pct_change = (
                    round((share_change / prev_val) * 100, 2)
                    if prev_val and prev_val > 0 and share_change is not None
                    else None
                )
                is_new = 1 if prev_val is None else 0
                is_exit = 1 if shares == 0 and prev_val and prev_val > 0 else 0

                filing_url = (
                    f"https://www.sec.gov/Archives/edgar/data/"
                    f"{institution['cik']}/13f_{period_date}"
                )

                records.append({
                    "filing_url":       filing_url,
                    "filing_date":      filing_date,
                    "period_date":      period_date,
                    "filer_name":       institution["name"],
                    "filer_cik":        institution["cik"],
                    "ticker":           ticker,
                    "company_name":     COMPANY_NAMES.get(ticker, ticker),
                    "cusip":            f"{hash(ticker) % 900000000 + 100000000:09d}",
                    "shares_held":      float(shares),
                    "value_thousands":  value_thousands,
                    "share_change":     float(share_change) if share_change is not None else None,
                    "pct_change":       pct_change,
                    "pct_of_portfolio": None,  # computed after total is known
                    "is_new_position":  is_new,
                    "is_exit":          is_exit,
                    "source_url":       f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={institution['cik']}&type=13F-HR",
                    "collected_at":     datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                })

                if shares > 0:
                    prev_shares[ticker] = shares
                else:
                    prev_shares.pop(ticker, None)

    # Compute pct_of_portfolio
    portfolio_totals: dict[tuple, float] = {}
    for r in records:
        key = (r["filer_cik"], r["period_date"])
        portfolio_totals[key] = portfolio_totals.get(key, 0.0) + (r["value_thousands"] or 0.0)

    for r in records:
        key = (r["filer_cik"], r["period_date"])
        total = portfolio_totals.get(key, 0.0)
        r["pct_of_portfolio"] = (
            round(r["value_thousands"] / total * 100, 4) if total > 0 and r["value_thousands"] else None
        )

    return records


# ────────────────────────────────────────────────────────────────────────────
# Database storage
# ────────────────────────────────────────────────────────────────────────────

def store_insider_transactions(records: list[dict]) -> int:
    conn = get_connection(DB_PATH)
    inserted = 0
    try:
        for rec in records:
            conn.execute(
                """
                INSERT OR IGNORE INTO insider_transactions (
                    filing_url, filing_date, trade_date, ticker,
                    company_name, company_cik, insider_name, insider_title,
                    is_officer, is_director, is_ten_pct_owner,
                    transaction_type, shares, price_per_share, total_value,
                    shares_owned_after, signal_score, cluster_id,
                    sector, market_cap, source_url, collected_at
                ) VALUES (
                    :filing_url, :filing_date, :trade_date, :ticker,
                    :company_name, :company_cik, :insider_name, :insider_title,
                    :is_officer, :is_director, :is_ten_pct_owner,
                    :transaction_type, :shares, :price_per_share, :total_value,
                    :shares_owned_after, :signal_score, :cluster_id,
                    :sector, :market_cap, :source_url, :collected_at
                )
                """,
                rec,
            )
            if conn.execute("SELECT changes()").fetchone()[0]:
                inserted += 1
        conn.commit()
    finally:
        conn.close()
    return inserted


def store_congressional_trades(records: list[dict]) -> int:
    conn = get_connection(DB_PATH)
    inserted = 0
    try:
        for rec in records:
            conn.execute(
                """
                INSERT OR IGNORE INTO congressional_trades (
                    disclosure_id, disclosure_date, trade_date,
                    member_name, chamber, party, state, district,
                    committees, ticker, asset_description,
                    transaction_type, amount_range_low, amount_range_high,
                    sector, committee_relevance, source_url, collected_at
                ) VALUES (
                    :disclosure_id, :disclosure_date, :trade_date,
                    :member_name, :chamber, :party, :state, :district,
                    :committees, :ticker, :asset_description,
                    :transaction_type, :amount_range_low, :amount_range_high,
                    :sector, :committee_relevance, :source_url, :collected_at
                )
                """,
                rec,
            )
            if conn.execute("SELECT changes()").fetchone()[0]:
                inserted += 1
        conn.commit()
    finally:
        conn.close()
    return inserted


def store_institutional_holdings(records: list[dict]) -> int:
    conn = get_connection(DB_PATH)
    inserted = 0
    try:
        for rec in records:
            conn.execute(
                """
                INSERT OR IGNORE INTO institutional_holdings (
                    filing_url, filing_date, period_date,
                    filer_name, filer_cik, ticker, company_name, cusip,
                    shares_held, value_thousands, share_change, pct_change,
                    pct_of_portfolio, is_new_position, is_exit,
                    source_url, collected_at
                ) VALUES (
                    :filing_url, :filing_date, :period_date,
                    :filer_name, :filer_cik, :ticker, :company_name, :cusip,
                    :shares_held, :value_thousands, :share_change, :pct_change,
                    :pct_of_portfolio, :is_new_position, :is_exit,
                    :source_url, :collected_at
                )
                """,
                rec,
            )
            if conn.execute("SELECT changes()").fetchone()[0]:
                inserted += 1
        conn.commit()
    finally:
        conn.close()
    return inserted


# ────────────────────────────────────────────────────────────────────────────
# CSV export
# ────────────────────────────────────────────────────────────────────────────

def export_csv(records: list[dict], filepath: str) -> None:
    if not records:
        return
    Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)
    print(f"  Exported {len(records)} rows → {filepath}")


# ────────────────────────────────────────────────────────────────────────────
# Demo API key
# ────────────────────────────────────────────────────────────────────────────

def create_demo_api_key() -> str:
    import json as _json
    api_key = "td_demo_" + "".join(random.choices(string.ascii_letters + string.digits, k=32))
    conn = get_connection(DB_PATH)
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO api_keys
                (api_key, client_name, client_email, tier, datasets,
                 daily_limit, trial_expires_at, last_reset_date)
            VALUES (?, ?, ?, 'trial',
                    '["insider_transactions","congressional_trades","institutional_holdings"]',
                    100, ?, ?)
            """,
            (
                api_key,
                "Demo Account",
                "demo@tidemarkdata.com",
                (date.today() + timedelta(days=365)).isoformat(),
                date.today().isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return api_key


# ────────────────────────────────────────────────────────────────────────────
# Main
# ────────────────────────────────────────────────────────────────────────────

def main():
    print("Tidemark Data — Seed Data Generator")
    print("=" * 50)

    # Init DB
    print("\n[1/6] Initialising database...")
    init_db(DB_PATH)
    print(f"  Database: {DB_PATH}")

    # Insider transactions
    print("\n[2/6] Generating insider transactions...")
    insider_records = generate_insider_transactions(900)
    n_inserted = store_insider_transactions(insider_records)
    print(f"  Generated: {len(insider_records)} | Inserted: {n_inserted}")
    export_csv(insider_records, "data/samples/insider_transactions_sample.csv")

    # Congressional trades
    print("\n[3/6] Generating congressional trades...")
    congress_records = generate_congressional_trades(150)
    n_inserted = store_congressional_trades(congress_records)
    print(f"  Generated: {len(congress_records)} | Inserted: {n_inserted}")
    export_csv(congress_records, "data/samples/congressional_trades_sample.csv")

    # Institutional holdings
    print("\n[4/6] Generating institutional holdings...")
    holdings_records = generate_institutional_holdings(1500)
    n_inserted = store_institutional_holdings(holdings_records)
    print(f"  Generated: {len(holdings_records)} | Inserted: {n_inserted}")
    export_csv(holdings_records, "data/samples/institutional_holdings_sample.csv")

    # Cluster count
    print("\n[5/6] Verifying clusters...")
    conn = get_connection(DB_PATH)
    cluster_count = conn.execute(
        "SELECT COUNT(DISTINCT cluster_id) FROM insider_transactions WHERE cluster_id IS NOT NULL"
    ).fetchone()[0]
    conn.close()
    print(f"  Active clusters in DB: {cluster_count}")

    # Demo API key
    print("\n[6/6] Creating demo API key...")
    api_key = create_demo_api_key()
    print(f"  Demo API key: {api_key}")

    print("\n" + "=" * 50)
    print("Seed data complete.  Start the API:")
    print("  cd tidemark-data")
    print("  pip install -r backend/requirements.txt")
    print("  python -m backend.api.main")
    print(f"\nTest it:")
    print(f"  curl 'http://localhost:8000/health'")
    print(f"  curl 'http://localhost:8000/api/v1/insider-transactions?api_key={api_key}&limit=5'")
    print(f"  curl 'http://localhost:8000/api/v1/clusters?api_key={api_key}'")


if __name__ == "__main__":
    main()
