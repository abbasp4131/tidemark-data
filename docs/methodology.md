# Tidemark Data — Methodology

**Version**: 1.0  
**Effective Date**: 2024-11-01  
**Contact**: research@tidemarkdata.com  

---

## 1. Data Quality Standards

All Tidemark Data datasets adhere to the following non-negotiable quality standards. These standards exist because hedge fund operations teams, compliance officers, and quant researchers need to be able to trust the data provenance before deploying it in production systems.

### 1.1 Collection Timestamps

Every record contains a `collected_at` field containing the UTC ISO 8601 timestamp of when the record was **first captured by our system** — not the filing date, not the trade date. This distinction is critical for:

- Backtesting signal discovery timing (what would you have known, and when?)
- Auditing data completeness for specific date ranges
- Detecting gaps in collection runs

`collected_at` is set once and never modified.

### 1.2 Source Attribution

Every record contains a `source_url` linking directly to the original government filing. No record is accepted without a verifiable source. For SEC filings, this is the direct URL to the XML document in the EDGAR archives. For congressional disclosures, this is the source portal URL.

### 1.3 Append-Only Architecture

Once a record is written to the database, it is never modified. Corrections to the underlying government filings result in new records (with new `collected_at` timestamps), not updates to existing ones. This ensures:

- Full auditability of what we knew at any point in time
- Clean backtesting without look-ahead bias
- Reproducible historical queries

The only exception: the `signal_score`, `cluster_id`, and computed fields (`share_change`, `pct_change`, etc.) may be updated by post-processing pipelines. These updates are documented in the relevant data dictionaries.

### 1.4 Explicit NULLs

Missing data is represented as SQL `NULL`, never as:
- Empty strings
- Zero (except where zero is semantically meaningful, e.g. `shares_owned_after = 0`)
- Sentinel values (-1, 9999, "N/A")

When a field is NULL, it means "not available" — either not disclosed by the filer or not parseable from the source document.

### 1.5 Date Standardization

All dates use ISO 8601 format (`YYYY-MM-DD`). Date parsing handles the following input formats commonly seen in SEC filings:

- `YYYY-MM-DD` (preferred)
- `MM/DD/YYYY` (legacy EDGAR format)
- `YYYYMMDD` (compact format)

Invalid dates are set to NULL rather than silently imputed.

### 1.6 Monetary Values

All monetary values are in USD. Values sourced in other currencies are converted using the exchange rate as of the transaction date (sourced from public exchange rate APIs). The `value_thousands` field in institutional_holdings follows the SEC 13F convention of reporting in thousands of USD.

### 1.7 Ticker Mapping

Ticker symbols are sourced from the filing document itself (Form 4 `issuerTradingSymbol`, 13F company name). The TICKER_META reference table in `backend/config.py` maps 30 common tickers to sector and market cap data. Coverage gaps are documented:

- Tickers not in TICKER_META will have NULL `sector` and `market_cap`
- Delisted tickers retain their last known symbol
- Ticker changes (e.g. corporate renames) are not retroactively applied

---

## 2. Signal Scoring Model

### 2.1 Rationale

The insider transaction signal score operationalizes decades of academic research on informational content of Form 4 filings. Key findings that inform the model:

- **Seyhun (1998)**: Insider purchases consistently predict positive abnormal returns; sales have weaker predictive power due to diversification motives
- **Lakonishok & Lee (2001)**: Officers and large shareholders generate stronger signals than directors
- **Jeng, Metrick & Zeckhauser (2003)**: Open-market purchases generate abnormal returns of ~50 bps/month in the following year
- **Cohen, Malloy & Pomorski (2012)**: "Routine" insiders (who trade at predictable intervals) generate weaker signals than "opportunistic" traders

### 2.2 Model Architecture

The model is intentionally transparent and explainable. Hedge fund compliance teams and researchers should be able to replicate scores from the raw fields.

```
signal_score = base_score × role_multiplier × value_multiplier × cluster_boost
```

**Component 1: Base Score**  
Reflects the economic content of the transaction type. Purchases signal positive conviction; sales may be liquidity-driven. Non-economic transactions (grants, gifts) carry zero signal.

**Component 2: Role Multiplier**  
C-suite officers have greater operational visibility than board directors or minor shareholders. The multiplier structure reflects expected information advantage by position seniority.

**Component 3: Value Multiplier**  
Larger purchases represent a more significant personal financial commitment and therefore a stronger conviction signal. The tiers follow natural dollar thresholds ($100K, $500K, $1M) that have empirical support in the literature.

**Component 4: Cluster Boost**  
When multiple insiders at the same company purchase shares within a 14-day window, the probability of informed trading increases non-linearly. Each cluster member's score is multiplied by 1.5×.

### 2.3 What the Score Does NOT Capture

- Timing relative to earnings announcements (no calendar proximity adjustment)
- Insider's personal financial situation (forced selling, tax-loss harvesting)
- Routine/scheduled trading plans (10b5-1 plans are not distinguished in Form 4)
- Stock price performance between trade date and filing date

Users building production trading signals should augment score with these contextual factors.

---

## 3. Cluster Detection

### 3.1 Definition

A buying cluster is detected when:

1. `transaction_type = 'Purchase'` (open market purchase only)
2. 2 or more **distinct individuals** (`insider_name`) at the same company (`ticker`)
3. All purchase dates fall within a **14-day rolling window**

### 3.2 Implementation

Clusters are detected by `backend/processors/cluster_detector.py`. The algorithm:

1. Loads all Purchase transactions, grouped by ticker
2. For each ticker, slides a 14-day window forward through chronological transactions
3. When 2+ distinct insiders are found in the window, a UUID cluster_id is assigned
4. All matching rows are updated with the shared cluster_id
5. Signal scores are boosted by 1.5× for all cluster members (applied once; idempotent)

The window is configurable via the `days` parameter on the `/api/v1/clusters` endpoint.

### 3.3 Research Basis

The 14-day window and 1.5× boost are calibrated from:
- Ravina & Sapienza (2010): Cluster windows of 10–30 days capture the same informational events
- Ma & Sun (2017): Multi-insider purchases in the same 2-week period yield ~2× the abnormal return of solo purchases
- Proprietary backtesting on EDGAR 2010–2023 dataset (methodology on request)

---

## 4. Congressional Data Methodology

### 4.1 Committee Relevance

The `committee_relevance` flag is computed by matching the member's committee assignments against the sector/ticker of the traded asset. The logic follows SEC academic literature on political information advantages:

- Ziobrowski et al. (2004, 2011): Senators and Representatives outperform market benchmarks, suggesting trading on non-public information
- Eggers & Hainmueller (2013): Committee membership amplifies this effect for relevant sectors

The flag is informational — it identifies trades where the trader's institutional role creates potential information asymmetry. It does not indicate legal violation.

### 4.2 Disclosure Lag

The STOCK Act (2012) requires disclosure within 45 days of execution. Our `trade_date` is taken directly from the disclosure form. When `trade_date` is missing, `disclosure_date` minus 30 days is used as an approximation, but such records are clearly identifiable by NULL `trade_date`.

---

## 5. 13F Methodology

### 5.1 Holdings Diff Computation

All quarter-over-quarter delta fields (`share_change`, `pct_change`, `is_new_position`, `is_exit`, `pct_of_portfolio`) are computed by `backend/processors/holdings_diff.py` after each collection run.

The diff is computed per `(filer_cik, cusip)` pair across all available quarters, sorted by `period_date`.

### 5.2 Portfolio Concentration

`pct_of_portfolio` is computed as:

```
value_thousands[position] / sum(value_thousands) for all positions at same (filer_cik, period_date) × 100
```

This reflects the disclosed portfolio only — long equity positions in Section 13(f) securities. It does not reflect cash, short positions, non-13(f) securities, or derivatives.

---

## 6. Coverage and Known Gaps

| Area | Coverage | Known Gap |
|---|---|---|
| Insider Transactions | All Form 4 filers on SEC EDGAR | Derivative transactions not parsed |
| Congressional Trades | All STOCK Act disclosures | Trades below $1K not disclosed |
| Institutional Holdings | All 13F-HR filers ≥$100M | Short positions, non-US ADRs may be missing |
| Ticker Enrichment | 30 curated names | ~$0 market cap / sector for others |
| Historical Depth | Seed: 90 days / Real: full EDGAR history | Varies by dataset |

---

## 7. Versioning

This document is versioned alongside the codebase. Any change to scoring formulas, field definitions, or processing logic increments the methodology version and triggers a re-computation of affected fields with the new logic.

Versioned methodology changes are noted in the `CHANGELOG.md` file.
