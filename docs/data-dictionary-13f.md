# Tidemark Data — Institutional Holdings Data Dictionary

**Dataset**: `institutional_holdings`  
**Source**: SEC EDGAR 13F-HR filings  
**API Endpoint**: `GET /api/v1/institutional-holdings`  
**Update Frequency**: Quarterly, within 48 hours of SEC filing deadline  
**Coverage**: All institutional investment managers with ≥$100M in US equity AUM  

---

## Field Reference

| Field | Type | Description | Source |
|---|---|---|---|
| `filing_date` | DATE (YYYY-MM-DD) | Date the 13F was filed with the SEC | SEC EDGAR filing metadata |
| `period_date` | DATE (YYYY-MM-DD) | Quarter-end date the holdings reflect (e.g. 2024-09-30) | Form 13F header `periodOfReport` |
| `filer_name` | TEXT | Full legal name of the institutional manager | SEC EDGAR entity name |
| `filer_cik` | TEXT | SEC Central Index Key of the filer | SEC EDGAR entity CIK |
| `ticker` | TEXT \| NULL | Stock ticker symbol (uppercase); NULL if CUSIP cannot be mapped | Derived from company name match or CUSIP lookup |
| `company_name` | TEXT \| NULL | Name of the held company as reported in the 13F | 13F `nameOfIssuer` field |
| `cusip` | TEXT | 9-character CUSIP identifier for the security | 13F `cusip` field |
| `shares_held` | REAL | Number of shares held as of period_date | 13F `sshPrnamt` field |
| `value_thousands` | REAL | Fair market value of position in thousands of USD | 13F `value` field (already in thousands) |
| `share_change` | REAL \| NULL | `shares_held` minus prior quarter's `shares_held`; NULL for first appearance | Computed by holdings_diff.py |
| `pct_change` | REAL \| NULL | `share_change / prior_shares × 100`; NULL for first appearance | Computed by holdings_diff.py |
| `pct_of_portfolio` | REAL \| NULL | `value_thousands / total_portfolio_value × 100` | Computed by holdings_diff.py |
| `is_new_position` | BOOLEAN (0/1) | 1 if no record of this filer holding this CUSIP in the prior quarter | Computed by holdings_diff.py |
| `is_exit` | BOOLEAN (0/1) | 1 if `shares_held = 0` and prior quarter had shares > 0 | Computed by holdings_diff.py |
| `source_url` | TEXT | Direct URL to the 13F filing on SEC EDGAR | Constructed from EDGAR archives URL |
| `collected_at` | TIMESTAMP (ISO 8601) | UTC timestamp when this record was first captured | Set at collection time, never updated |

---

## Quarter-over-Quarter Change Calculation

The `share_change`, `pct_change`, `is_new_position`, and `is_exit` fields are computed by the `holdings_diff.py` processor after each collection run.

### Algorithm

For each `(filer_cik, cusip)` pair, holdings are sorted by `period_date` ascending:

```
share_change[Q]   = shares_held[Q] - shares_held[Q-1]
pct_change[Q]     = (share_change[Q] / shares_held[Q-1]) × 100
is_new_position   = 1 if no prior record exists for this (filer, CUSIP)
is_exit           = 1 if shares_held[Q] == 0 AND shares_held[Q-1] > 0
pct_of_portfolio  = value_thousands[Q] / sum(value_thousands for all positions at same filer/period)
```

For the **first filing** of a given `(filer_cik, cusip)` combination:
- `share_change = NULL`
- `pct_change = NULL`
- `is_new_position = 1`

### Filing Deadlines

13F filings are due 45 days after each quarter end:

| Quarter End | Filing Deadline |
|---|---|
| March 31 | May 15 |
| June 30 | August 14 |
| September 30 | November 14 |
| December 31 | February 14 |

Our collector runs within 48 hours of each deadline and processes all new 13F-HR filings.

---

## Common Query Patterns

### New conviction positions (fund entered a new position this quarter)
```sql
SELECT filer_name, ticker, company_name, shares_held, value_thousands
FROM institutional_holdings
WHERE is_new_position = 1
  AND period_date = '2024-09-30'
  AND value_thousands > 10000  -- > $10M
ORDER BY value_thousands DESC
```

### Consensus exit detection (multiple funds exited same ticker)
```sql
SELECT ticker, company_name, COUNT(*) AS funds_exiting, SUM(shares_held) AS shares_exited
FROM institutional_holdings
WHERE is_exit = 1 AND period_date = '2024-09-30'
GROUP BY ticker
HAVING COUNT(*) >= 3
ORDER BY funds_exiting DESC
```

### Position concentration (top positions by fund)
```sql
SELECT filer_name, ticker, pct_of_portfolio
FROM institutional_holdings
WHERE period_date = '2024-09-30'
  AND pct_of_portfolio > 5.0
ORDER BY filer_name, pct_of_portfolio DESC
```

---

## Known Limitations

1. **Quarterly frequency**: 13F filings are quarterly. Intra-quarter position changes are invisible. A fund may have entered and exited a position within a quarter without it appearing.

2. **45-day lag**: As of the filing deadline, holdings data is 45+ days stale. The snapshot reflects the portfolio as of quarter-end, not filing date.

3. **Long-only disclosure**: 13F is required only for long equity positions worth ≥$10,000. Short positions, options positions, and non-US securities are not captured.

4. **CUSIP-to-ticker mapping**: Not all CUSIPs can be mapped to current ticker symbols. Tickers for recently de-listed, merged, or renamed companies may be NULL or incorrect.

5. **Confidential treatment**: Funds may apply for confidential treatment of sensitive positions. These are omitted from the public 13F and thus absent from our dataset.

6. **Value in thousands**: The `value_thousands` field is reported by filers in thousands of USD (standard 13F format). Multiply by 1,000 for the full position value in dollars.

7. **AUM threshold**: Only managers with ≥$100M in Section 13(f) securities are required to file. Many smaller funds are not represented.

---

## Sample API Calls

### New positions opened by a specific fund last quarter
```bash
curl "https://api.tidemarkdata.com/api/v1/institutional-holdings
  ?api_key=td_YOUR_KEY
  &filer=Berkshire
  &new_positions_only=true
  &period=2024-09-30"
```

### All holders of NVDA with position changes
```bash
curl "https://api.tidemarkdata.com/api/v1/institutional-holdings
  ?api_key=td_YOUR_KEY
  &ticker=NVDA
  &period=2024-09-30
  &limit=100"
```

### Institutional exits this quarter — CSV
```bash
curl "https://api.tidemarkdata.com/api/v1/institutional-holdings
  ?api_key=td_YOUR_KEY
  &exits_only=true
  &period=2024-09-30
  &format=csv" -o exits_q3_2024.csv
```
