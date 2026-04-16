# Tidemark Data

**Structured alternative data for institutional investors.**

Clean, timestamped, scored datasets from US government filings — delivered via REST API.

---

## What's in the box

| Dataset | Source | Frequency | Records (seed) |
|---|---|---|---|
| SEC Insider Transaction Signals | EDGAR Form 4 | Daily | ~900 |
| Congressional Trading Activity | Senate eFD / House Clerk | As filed | ~150 |
| Institutional Holdings Flow (13F) | EDGAR 13F-HR | Quarterly | ~1,500 |

---

## Quick Start (5 minutes)

### 1. Clone and install

```bash
git clone https://github.com/yourorg/tidemark-data.git
cd tidemark-data
pip install -r backend/requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env — only SEC_USER_AGENT needs changing for local dev
```

### 3. Seed the database with realistic sample data

```bash
python scripts/seed_data.py
```

This generates ~2,550 records across all three datasets, creates 5 insider buying
clusters, and prints a demo API key.

### 4. Start the API

```bash
python -m backend.api.main
```

API runs at `http://localhost:8000`. Swagger UI at `http://localhost:8000/docs`.

### 5. Test it

```bash
# Health check
curl http://localhost:8000/health

# Insider transactions (replace with your key from step 3)
curl "http://localhost:8000/api/v1/insider-transactions?api_key=YOUR_KEY&limit=10"

# Active buying clusters
curl "http://localhost:8000/api/v1/clusters?api_key=YOUR_KEY"

# Congressional trades with committee relevance
curl "http://localhost:8000/api/v1/congressional-trades?api_key=YOUR_KEY&committee_relevant=true"
```

### 6. Start the landing page (optional)

```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:3000
```

---

## API Reference

All endpoints require `?api_key=<key>` or `X-API-Key: <key>` header.

### POST /api/v1/trial

Generate a 30-day trial API key.

```bash
curl -X POST http://localhost:8000/api/v1/trial \
  -H "Content-Type: application/json" \
  -d '{"client_name": "Jane Smith", "client_email": "jane@alphafund.com", "firm": "Alpha Capital"}'
```

### GET /api/v1/insider-transactions

| Parameter | Type | Description |
|---|---|---|
| `ticker` | string | Filter by ticker (e.g. AAPL) |
| `date_from` | date | Trade date from (YYYY-MM-DD) |
| `date_to` | date | Trade date to |
| `transaction_type` | string | Purchase, Sale, Grant, etc. |
| `min_signal_score` | float | Minimum signal score |
| `min_value` | float | Minimum total_value (USD) |
| `clusters_only` | bool | Only cluster members |
| `limit` | int | Max rows (default 100, max 1000) |
| `offset` | int | Pagination offset |
| `format` | string | json (default) or csv |

### GET /api/v1/congressional-trades

| Parameter | Type | Description |
|---|---|---|
| `ticker` | string | Filter by ticker |
| `member` | string | Member name (partial match) |
| `chamber` | string | Senate or House |
| `party` | string | D, R, or I |
| `date_from` | date | Disclosure date from |
| `date_to` | date | Disclosure date to |
| `committee_relevant` | bool | Filter committee-relevant trades |
| `format` | string | json or csv |

### GET /api/v1/institutional-holdings

| Parameter | Type | Description |
|---|---|---|
| `ticker` | string | Filter by ticker |
| `filer` | string | Fund name (partial match) |
| `period` | date | Period date (e.g. 2024-09-30) |
| `new_positions_only` | bool | Only new positions |
| `exits_only` | bool | Only exits |
| `min_value` | float | Minimum value_thousands |
| `format` | string | json or csv |

### GET /api/v1/clusters

| Parameter | Type | Description |
|---|---|---|
| `days` | int | Lookback window (default 14, max 90) |
| `min_insiders` | int | Minimum distinct insiders (default 2) |

### GET /health

Returns record counts and dataset status. No API key required.

---

## Sample Output

### Insider transactions response
```json
{
  "dataset": "insider_transactions",
  "total_results": 47,
  "limit": 10,
  "offset": 0,
  "results": [
    {
      "trade_date": "2024-11-08",
      "ticker": "NVDA",
      "company_name": "NVIDIA Corporation",
      "insider_name": "Jensen Huang",
      "insider_title": "Chief Executive Officer",
      "is_officer": 1,
      "transaction_type": "Purchase",
      "shares": 24000,
      "price_per_share": 200.83,
      "total_value": 4819920.0,
      "signal_score": 2.34,
      "cluster_id": "7f3a8b2c-...",
      "sector": "Technology",
      "source_url": "https://www.sec.gov/Archives/edgar/data/..."
    }
  ]
}
```

---

## Deployment ($0 Budget)

### Backend — Render.com Free Tier

1. Fork this repo to your GitHub account
2. Create a [Render.com](https://render.com) account
3. New → Web Service → connect your fork
4. Render detects `render.yaml` automatically
5. Deploy. Your API will be at `https://tidemark-data-api.onrender.com`

**Note**: Render free tier spins down after 15 minutes of inactivity. Upgrade to Starter ($7/month) to avoid cold starts for customer demos.

### Frontend — Vercel

1. `cd frontend && npm run build`
2. Install [Vercel CLI](https://vercel.com/cli): `npm i -g vercel`
3. `vercel --prod`
4. Set environment variable: `VITE_API_URL=https://tidemark-data-api.onrender.com`

### Automated Collection — GitHub Actions

The `.github/workflows/collect.yml` workflow runs the EDGAR collector at 2 PM UTC on weekdays.

Setup:
1. Push to GitHub
2. The workflow runs automatically on the schedule
3. Add `SEC_USER_AGENT` as a GitHub repository secret

### Upgrading to Real SEC Data

Once the platform is live and you're satisfied with the architecture:

```bash
# Backfill 180 days of real EDGAR Form 4 data
python scripts/backfill.py --days 180 --dataset insider

# Backfill 13F filings (last 2 quarters)
python scripts/backfill.py --days 90 --dataset 13f
```

This will populate the database with real SEC data, replacing the seed data.

---

## Project Structure

```
tidemark-data/
├── backend/
│   ├── config.py               # All constants, tier config, signal weights
│   ├── collectors/
│   │   ├── base_collector.py   # Abstract base: throttled HTTP, retry, run()
│   │   ├── edgar_insider.py    # Form 4 XML parser + storage
│   │   ├── edgar_13f.py        # 13F infotable parser + storage
│   │   ├── congressional.py    # Congressional disclosure collector (stub)
│   │   └── enrichment.py       # Ticker → sector/market-cap lookup
│   ├── processors/
│   │   ├── signal_scorer.py    # Insider signal scoring formula
│   │   ├── cluster_detector.py # Multi-insider buying cluster detection
│   │   ├── holdings_diff.py    # 13F Q-o-Q change calculator
│   │   └── committee_mapper.py # Congress member → committee relevance
│   ├── api/
│   │   └── main.py             # FastAPI app: all routes + auth middleware
│   ├── database/
│   │   └── connection.py       # SQLite connection, schema init
│   └── requirements.txt
├── frontend/                   # React (Vite) landing page
│   ├── src/
│   │   ├── App.jsx
│   │   └── pages/Landing.jsx   # Full landing page component
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── data/
│   └── samples/                # Generated sample CSVs
├── docs/
│   ├── data-dictionary-insider.md
│   ├── data-dictionary-congress.md
│   ├── data-dictionary-13f.md
│   └── methodology.md
├── scripts/
│   ├── seed_data.py            # Generate realistic seed data
│   └── backfill.py             # Backfill real SEC data
├── .github/workflows/
│   └── collect.yml             # Daily cron collection job
├── render.yaml                 # Render.com deployment config
├── .env.example
└── .gitignore
```

---

## Sales Outreach Template

For hedge fund alt data analysts:

```
Subject: Clean insider transaction signal data — free trial

Hi [Name],

We built an alternative data product that cleans and scores SEC insider 
transactions with signal strength ranking and multi-insider cluster detection.

Source: SEC EDGAR Form 4 filings, updated daily.
Format: REST API or CSV.
Scoring: Model weights insider seniority, trade size, and cluster activity.

Happy to send a 90-day sample dataset and a free trial API key if useful.

Best,
[Your name]
Tidemark Data
tidemarkdata.com
```

**Target criteria**:
- Long/short equity hedge funds, $500M–$5B AUM
- Funds with "quantamental" or "data-driven" in strategy description
- Title: Alt Data Analyst, Quant Researcher, Portfolio Manager
- Start with 100 targets via LinkedIn Sales Navigator

---

## License

All data is sourced from public US government filings (SEC EDGAR, congressional disclosure systems). The collection and processing infrastructure is proprietary.

Data is provided for informational purposes only. Not investment advice.
