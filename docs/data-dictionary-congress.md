# Tidemark Data — Congressional Trades Data Dictionary

**Dataset**: `congressional_trades`  
**Source**: Senate eFD (efdsearch.senate.gov) / House Clerk Financial Disclosures  
**API Endpoint**: `GET /api/v1/congressional-trades`  
**Update Frequency**: As filed (typically 30–45 day lag from trade date)  
**Coverage**: US Senate and House of Representatives members  

---

## Field Reference

| Field | Type | Description | Source |
|---|---|---|---|
| `disclosure_date` | DATE (YYYY-MM-DD) | Date the disclosure was filed with the relevant clerk | Senate eFD / House Clerk filing metadata |
| `trade_date` | DATE (YYYY-MM-DD) \| NULL | Date the transaction was executed | Disclosure form; NULL if not specified (common in some filings) |
| `member_name` | TEXT | Full name of the Congress member (Last First format) | Disclosure form header |
| `chamber` | TEXT | `Senate` or `House` | Derived from source system |
| `party` | TEXT | `D` (Democrat), `R` (Republican), or `I` (Independent) | Disclosure form header |
| `state` | TEXT | Two-letter state code (e.g. `CA`, `TX`) | Disclosure form header |
| `district` | TEXT \| NULL | House district number; NULL for Senators | Disclosure form header |
| `committees` | TEXT (JSON array) | Array of committee assignments as of disclosure date | Static committee_mapper.py reference |
| `ticker` | TEXT \| NULL | Stock ticker symbol (uppercase); NULL if not identifiable | Derived from asset_description; NULL if asset is not a US-listed equity |
| `asset_description` | TEXT | Full asset name as disclosed (may include fund names, ETFs, bonds) | Disclosure form |
| `transaction_type` | TEXT | `Purchase` or `Sale` | Disclosure form |
| `amount_range_low` | REAL | Lower bound of the disclosed dollar range (USD) | Disclosure form (see ranges below) |
| `amount_range_high` | REAL | Upper bound of the disclosed dollar range (USD) | Disclosure form |
| `sector` | TEXT \| NULL | GICS sector of the traded asset | Derived from ticker via TICKER_META |
| `committee_relevance` | BOOLEAN (0/1) | Whether the member's committees have oversight jurisdiction over the traded sector or company | Computed by committee_mapper.py (see below) |
| `source_url` | TEXT | URL to the source disclosure portal | Congressional disclosure system URLs |
| `collected_at` | TIMESTAMP (ISO 8601) | UTC timestamp when this record was first captured | Set at collection time, never updated |

---

## Disclosure Amount Ranges

Congressional disclosure law (STOCK Act) requires amount ranges, not exact values. The `amount_range_low` and `amount_range_high` fields reflect these brackets:

| Low | High | Range Label |
|---|---|---|
| 1,001 | 15,000 | $1K–$15K |
| 15,001 | 50,000 | $15K–$50K |
| 50,001 | 100,000 | $50K–$100K |
| 100,001 | 250,000 | $100K–$250K |
| 250,001 | 500,000 | $250K–$500K |
| 500,001 | 1,000,000 | $500K–$1M |
| 1,000,001 | 5,000,000 | $1M–$5M |
| 5,000,001 | 25,000,000 | $5M–$25M |
| 25,000,001 | 50,000,000 | $25M–$50M |

**Note**: Exact transaction sizes are not disclosed. Use `(amount_range_low + amount_range_high) / 2` as a mid-point estimate for modeling purposes.

---

## Committee Relevance Flag

The `committee_relevance` flag (0 or 1) indicates whether a Congress member's committee assignments create potential information asymmetry with respect to the traded asset.

### Logic

For each trade, the committee_mapper checks:
1. The member's known committee assignments
2. The sector of the traded ticker
3. Whether the sector or specific ticker appears in the committee's oversight scope

### Committee → Sector Mapping

| Committee | Relevant Sectors / Tickers |
|---|---|
| Senate Banking | Financials, JPM, BAC, GS, V, MA |
| Senate Finance | Financials, Healthcare |
| Senate Armed Services | Defense (LMT, RTX, NOC, GD, BA) |
| Senate Commerce | Technology (AAPL, MSFT, GOOGL, META, AMZN) |
| Senate Energy | Energy (CVX, XOM, COP) |
| Senate Health | Healthcare (UNH, LLY, ABBV, PFE) |
| Senate Intelligence | Cybersecurity (CRWD, ZS, PANW, NET) |
| House Financial Services | Financials |
| House Energy and Commerce | Energy, Technology, Healthcare |
| House Armed Services | Defense |
| House Ways and Means | Financials, Healthcare |

### Interpretation

`committee_relevance = 1` **does not imply** that the trade was improper or based on non-public information. It flags that the trade is in a sector where the member has institutional access to information that may precede public announcements (hearings, regulatory changes, budget allocations).

Traders typically filter for: `committee_relevance = 1 AND transaction_type = 'Purchase'`

---

## Known Limitations

1. **Disclosure lag**: The STOCK Act requires disclosure within 30–45 days of trade execution. `trade_date` may be missing in some early filings — use `disclosure_date` as a proxy.

2. **No exact values**: Amount ranges limit precision. Large trades (>$5M) are disclosed in broad brackets. Exact trade size cannot be determined.

3. **Asset identification**: Many disclosures list fund names, ETF tickers, or partial descriptions. The `ticker` field is NULL when the asset cannot be mapped to a US-listed equity symbol.

4. **Committee data freshness**: Committee assignments change each Congress session (every 2 years). The static map in committee_mapper.py reflects 118th Congress assignments. Some members listed here may no longer serve on the same committees.

5. **Joint accounts and spousal trades**: Some disclosures cover joint accounts or spousal trades. The `member_name` reflects the disclosing member regardless.

6. **Family member trades**: The STOCK Act does not require disclosure of dependent children's trades. Only the member's own and spousal accounts are captured.

---

## Sample API Calls

### All committee-relevant purchases in tech sector
```bash
curl "https://api.tidemarkdata.com/api/v1/congressional-trades
  ?api_key=td_YOUR_KEY
  &transaction_type=Purchase
  &committee_relevant=true"
```

### Trades by a specific member
```bash
curl "https://api.tidemarkdata.com/api/v1/congressional-trades
  ?api_key=td_YOUR_KEY
  &member=Pelosi"
```

### Senate trades in 2024 — CSV export
```bash
curl "https://api.tidemarkdata.com/api/v1/congressional-trades
  ?api_key=td_YOUR_KEY
  &chamber=Senate
  &date_from=2024-01-01
  &date_to=2024-12-31
  &format=csv" -o senate_trades_2024.csv
```
