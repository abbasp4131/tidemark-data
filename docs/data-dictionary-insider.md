# Tidemark Data — Insider Transactions Data Dictionary

**Dataset**: `insider_transactions`  
**Source**: SEC EDGAR Form 4 filings  
**API Endpoint**: `GET /api/v1/insider-transactions`  
**Update Frequency**: Daily, 6:00 PM UTC on business days  
**Coverage**: All SEC-reporting US public companies  

---

## Field Reference

| Field | Type | Description | Source |
|---|---|---|---|
| `filing_date` | DATE (YYYY-MM-DD) | Date the Form 4 was filed with the SEC | SEC EDGAR filing metadata |
| `trade_date` | DATE (YYYY-MM-DD) | Date the transaction was executed | Form 4 `periodOfReport` field |
| `ticker` | TEXT | Stock ticker symbol (uppercase) | Form 4 `issuerTradingSymbol` |
| `company_name` | TEXT | Full legal company name | Form 4 `issuerName` |
| `company_cik` | TEXT | SEC Central Index Key (10-digit padded) | Form 4 `issuerCik` |
| `insider_name` | TEXT | Full name of the reporting insider | Form 4 `rptOwnerName` |
| `insider_title` | TEXT \| NULL | Position at the company | Form 4 `officerTitle`; NULL if not provided |
| `is_officer` | BOOLEAN (0/1) | Whether the filer is a corporate officer | Form 4 `isOfficer` flag |
| `is_director` | BOOLEAN (0/1) | Whether the filer is a board director | Form 4 `isDirector` flag |
| `is_ten_pct_owner` | BOOLEAN (0/1) | Whether the filer owns >10% of shares | Form 4 `isTenPercentOwner` flag |
| `transaction_type` | TEXT | Human-readable transaction label | Mapped from SEC transaction code (see table below) |
| `shares` | REAL \| NULL | Number of shares transacted | Form 4 `transactionShares/value` |
| `price_per_share` | REAL \| NULL | Price per share in USD | Form 4 `transactionPricePerShare/value` |
| `total_value` | REAL \| NULL | `shares × price_per_share` in USD | Computed; NULL if price not reported |
| `shares_owned_after` | REAL \| NULL | Total shares held after transaction | Form 4 `sharesOwnedFollowingTransaction/value` |
| `signal_score` | REAL | Proprietary signal strength score | Computed by signal_scorer.py (see below) |
| `cluster_id` | TEXT \| NULL | UUID shared by all members of a buying cluster | Assigned by cluster_detector.py; NULL if no cluster |
| `sector` | TEXT \| NULL | GICS sector of the company | Static TICKER_META map in config.py |
| `market_cap` | REAL \| NULL | Approximate market cap in USD | Static TICKER_META map in config.py |
| `source_url` | TEXT | Direct URL to the Form 4 XML filing | Constructed from EDGAR archives URL |
| `collected_at` | TIMESTAMP (ISO 8601) | UTC timestamp when this record was first captured | Set at collection time, never updated |

---

## Transaction Code → Type Mapping

| SEC Code | Type Label | Base Signal |
|---|---|---|
| P | Purchase | +1.0 |
| S | Sale | -0.3 |
| A | Grant | 0.0 |
| G | Gift | 0.0 |
| M | Option Exercise | 0.0 |
| F | Tax Withholding Sale | -0.1 |
| D | Disposition to Issuer | 0.0 |
| I | Discretionary Transaction | 0.0 |
| J | Other | 0.0 |
| C | Conversion | 0.0 |

---

## Signal Score Methodology

The `signal_score` field quantifies the predictive value of an insider transaction based on three factors:

### Formula

```
signal_score = base_score × role_multiplier × value_multiplier
```

After cluster detection:
```
signal_score = signal_score × cluster_boost (1.5×) if cluster_id is not NULL
```

### Base Score

Derived from transaction code (see table above). Purchases are positive, sales are negative, non-economic transactions are zero.

### Role Multiplier

Applied only to purchases (`base_score > 0`). Matched case-insensitively against `insider_title`:

| Title Keyword | Multiplier |
|---|---|
| CEO / Chief Executive | 1.6× |
| CFO / Chief Financial | 1.5× |
| COO / Chief Operating | 1.4× |
| President | 1.4× |
| Director (board) | 1.3× |
| Default (officer, no title match) | 1.0× |

### Value Multiplier

Tiered by `total_value` (USD):

| Transaction Value | Multiplier |
|---|---|
| > $1,000,000 | 1.5× |
| > $500,000 | 1.3× |
| > $100,000 | 1.15× |
| < $100,000 | 1.0× |
| NULL (price not reported) | 1.0× |

### Score Ranges

| Score Range | Interpretation |
|---|---|
| ≥ 2.0 | Very strong buy signal (cluster CEO/CFO + high value) |
| 1.5–2.0 | Strong buy signal |
| 1.0–1.5 | Moderate buy signal |
| 0.5–1.0 | Mild buy signal |
| 0.0 | Neutral (grant, gift, conversion) |
| < 0.0 | Sell signal (negative conviction) |

---

## Cluster Detection

A **cluster** is defined as 2 or more **distinct** insiders making `Purchase` transactions at the same company (same `ticker`) within a **14-day rolling window**.

When detected:
1. All qualifying rows receive a shared `cluster_id` (UUID4 string)
2. Each row's `signal_score` is boosted by **1.5×**

The cluster boost reflects academic findings (Jeng, Metrick & Zeckhauser 2003; Cohen, Malloy & Pomorski 2012) that multi-insider coordinated buying is a substantially stronger return predictor than individual purchases.

**Cluster endpoint**: `GET /api/v1/clusters?days=14&min_insiders=2`

---

## Known Limitations

1. **Filing lag**: SEC requires Form 4 filing within 2 business days of trade execution. Data reflects filing date, not necessarily immediate trade discovery.

2. **Ticker gaps**: `sector` and `market_cap` are populated from a static reference table covering the 30 most commonly traded names. Tickers outside this table will have NULL sector/market_cap.

3. **$0 price grants**: Equity grants (`transaction_type = Grant`) frequently have `price_per_share = 0` or NULL. `total_value` will be NULL for these rows. They do not generate a positive signal score.

4. **Derivative transactions**: Form 4 `derivativeTransaction` elements (options, warrants) are not currently parsed. Only `nonDerivativeTransaction` elements are captured.

5. **Name variation**: SEC does not enforce a canonical name format for reporting owners. The same individual may appear with slightly different name spellings across filings.

6. **XML encoding errors**: A small fraction of EDGAR Form 4 filings contain malformed XML. These are skipped and logged; the `collected_at` gap may indicate a skip.

---

## Sample API Calls

### All recent insider purchases with signal score ≥ 1.5
```bash
curl "https://api.tidemarkdata.com/api/v1/insider-transactions
  ?api_key=td_YOUR_KEY
  &transaction_type=Purchase
  &min_signal_score=1.5
  &limit=50"
```

### Cluster members only — last 14 days
```bash
curl "https://api.tidemarkdata.com/api/v1/insider-transactions
  ?api_key=td_YOUR_KEY
  &clusters_only=true
  &date_from=2024-11-01"
```

### Apple insider activity — CSV export
```bash
curl "https://api.tidemarkdata.com/api/v1/insider-transactions
  ?api_key=td_YOUR_KEY
  &ticker=AAPL
  &format=csv" -o aapl_insider.csv
```

### Active clusters right now
```bash
curl "https://api.tidemarkdata.com/api/v1/clusters
  ?api_key=td_YOUR_KEY
  &days=14
  &min_insiders=2"
```
