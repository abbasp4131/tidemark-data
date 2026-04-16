"""
Tidemark Data — SEC EDGAR Form 4 collector.

Workflow:
  1. Query EDGAR full-text search for Form 4 filings in the lookback window.
  2. For each filing hit, fetch the filing index JSON to locate the XML document.
  3. Parse the XML, extracting issuer, reporting owner, and transaction rows.
  4. Map transaction codes to human-readable types.
  5. Enrich with sector/market-cap from config.TICKER_META.
  6. Deduplicate by (filing_url, transaction line) and store.

EDGAR rate limit: 10 req/s.  We stay well below via BaseCollector._throttled_get.
"""

import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from xml.etree import ElementTree as ET

from backend.collectors.base_collector import BaseCollector
from backend.config import (
    SEC_EFTS_URL,
    SEC_BASE_URL,
    TICKER_META,
    DB_PATH,
)
from backend.database.connection import get_connection, rows_to_dicts
from backend.processors.signal_scorer import score_transaction

logger = logging.getLogger(__name__)

# Form 4 transaction code → plain English label
TRANSACTION_CODES = {
    "P": "Purchase",
    "S": "Sale",
    "A": "Grant",
    "D": "Disposition to Issuer",
    "F": "Payment of Exercise Price",
    "G": "Gift",
    "I": "Discretionary Transaction",
    "J": "Other",
    "M": "Option Exercise",
    "X": "In-the-money Option Expiration",
    "Z": "Trust / Voting",
    "C": "Conversion",
    "E": "Expiration of Short Derivative",
    "H": "Expiration of Long Derivative",
    "L": "Small Acquisition",
    "O": "Out-of-the-money Option Expiration",
    "U": "Tender of Shares",
    "W": "Acquisition / Disposition by Will",
}


class EdgarInsiderCollector(BaseCollector):
    name = "edgar_insider"

    def __init__(self, db_path: str = DB_PATH, lookback_days: int = 5):
        super().__init__(db_path=db_path, lookback_days=lookback_days)

    # ------------------------------------------------------------------
    # collect()
    # ------------------------------------------------------------------

    def collect(self) -> list[dict]:
        end_date = date.today()
        start_date = end_date - timedelta(days=self.lookback_days)
        logger.info(
            "Searching EDGAR Form 4 filings %s → %s",
            start_date.isoformat(),
            end_date.isoformat(),
        )

        filing_urls = self._search_form4_filings(start_date, end_date)
        logger.info("Found %d Form 4 filing URLs", len(filing_urls))

        records: list[dict] = []
        for filing_url in filing_urls:
            try:
                parsed = self._parse_filing(filing_url)
                records.extend(parsed)
            except Exception as exc:
                logger.warning("Failed to parse %s: %s", filing_url, exc)

        return records

    # ------------------------------------------------------------------
    # store()
    # ------------------------------------------------------------------

    def store(self, records: list[dict]) -> int:
        if not records:
            return 0
        conn = get_connection(self.db_path)
        inserted = 0
        try:
            for rec in records:
                try:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO insider_transactions (
                            filing_url, filing_date, trade_date, ticker,
                            company_name, company_cik,
                            insider_name, insider_title,
                            is_officer, is_director, is_ten_pct_owner,
                            transaction_type, shares, price_per_share,
                            total_value, shares_owned_after,
                            signal_score, cluster_id,
                            sector, market_cap, source_url, collected_at
                        ) VALUES (
                            :filing_url, :filing_date, :trade_date, :ticker,
                            :company_name, :company_cik,
                            :insider_name, :insider_title,
                            :is_officer, :is_director, :is_ten_pct_owner,
                            :transaction_type, :shares, :price_per_share,
                            :total_value, :shares_owned_after,
                            :signal_score, :cluster_id,
                            :sector, :market_cap, :source_url, :collected_at
                        )
                        """,
                        rec,
                    )
                    if conn.execute("SELECT changes()").fetchone()[0]:
                        inserted += 1
                except Exception as exc:
                    logger.warning("Row insert failed: %s | %s", exc, rec.get("filing_url"))
            conn.commit()
        finally:
            conn.close()
        return inserted

    # ------------------------------------------------------------------
    # EDGAR search
    # ------------------------------------------------------------------

    def _search_form4_filings(
        self, start_date: date, end_date: date
    ) -> list[str]:
        """
        Use EDGAR full-text search to get a list of Form 4 filing index URLs.
        Returns list of accession index URLs like:
          https://www.sec.gov/Archives/edgar/data/{CIK}/{ACCESSION}/
        """
        params = {
            "forms": "4",
            "dateRange": "custom",
            "startdt": start_date.isoformat(),
            "enddt": end_date.isoformat(),
            "_source": "filing_index",
            "from": 0,
            "size": 100,
        }

        filing_urls: list[str] = []
        page = 0

        while True:
            params["from"] = page * 100
            try:
                resp = self._throttled_get(SEC_EFTS_URL, params=params)
                data = resp.json()
            except Exception as exc:
                logger.error("EDGAR search request failed: %s", exc)
                break

            hits = data.get("hits", {}).get("hits", [])
            if not hits:
                break

            for hit in hits:
                source = hit.get("_source", {})
                entity_id = source.get("entity_id", "")
                accession = source.get("file_num", "") or hit.get("_id", "")
                # Prefer the direct filing URL from _source
                file_path = source.get("file_date", "")
                # Build the index URL from entity_id (CIK) and accession number
                cik = str(source.get("entity_id", "")).lstrip("0") or ""
                acc_raw = hit.get("_id", "")
                if cik and acc_raw:
                    acc_dashes = acc_raw  # already dashed in EDGAR search
                    acc_no_dashes = acc_raw.replace("-", "")
                    url = (
                        f"{SEC_BASE_URL}/Archives/edgar/data/"
                        f"{cik}/{acc_no_dashes}/{acc_raw}-index.htm"
                    )
                    filing_urls.append(url)

            total = data.get("hits", {}).get("total", {}).get("value", 0)
            fetched_so_far = (page + 1) * 100
            if fetched_so_far >= min(total, 500):  # cap at 500 filings per run
                break
            page += 1

        return filing_urls

    # ------------------------------------------------------------------
    # Filing index → XML URL
    # ------------------------------------------------------------------

    def _get_xml_url(self, index_url: str) -> str | None:
        """
        Fetch the filing index page (HTML or JSON) and return the URL of
        the primary XML document (the Form 4 XML).
        """
        # Try the JSON index first (faster)
        json_url = re.sub(r"-index\.htm$", "", index_url) + "/index.json"
        try:
            resp = self._throttled_get(json_url)
            data = resp.json()
            for item in data.get("directory", {}).get("item", []):
                name = item.get("name", "")
                if name.endswith(".xml") and not name.startswith("R"):
                    base = re.sub(r"/[^/]+$", "/", json_url.replace("index.json", ""))
                    return f"{SEC_BASE_URL}/Archives/edgar/data/{base.split('edgar/data/')[1]}{name}"
        except Exception:
            pass

        # Fallback: parse HTML index
        try:
            resp = self._throttled_get(index_url)
            xml_match = re.search(
                r'href="(/Archives/edgar/data/[^"]+\.xml)"', resp.text
            )
            if xml_match:
                return SEC_BASE_URL + xml_match.group(1)
        except Exception:
            pass

        return None

    # ------------------------------------------------------------------
    # XML parsing
    # ------------------------------------------------------------------

    def _parse_filing(self, index_url: str) -> list[dict]:
        """
        Download and parse a Form 4 XML filing.
        Returns one dict per non-derivative transaction row.
        """
        xml_url = self._get_xml_url(index_url)
        if not xml_url:
            logger.debug("No XML found for %s", index_url)
            return []

        try:
            resp = self._throttled_get(xml_url)
            root = ET.fromstring(resp.content)
        except Exception as exc:
            logger.warning("XML parse error %s: %s", xml_url, exc)
            return []

        # ---------- issuer info ----------
        issuer_el = root.find(".//issuer")
        if issuer_el is None:
            return []

        ticker = (issuer_el.findtext("issuerTradingSymbol") or "").strip().upper()
        company_name = (issuer_el.findtext("issuerName") or "").strip()
        company_cik = (issuer_el.findtext("issuerCik") or "").strip()

        if not ticker:
            return []

        # ---------- reporting owner ----------
        owner_el = root.find(".//reportingOwner")
        if owner_el is None:
            return []

        insider_name = (
            owner_el.findtext(".//rptOwnerName") or ""
        ).strip()
        insider_title = (
            owner_el.findtext(".//officerTitle") or ""
        ).strip()
        is_officer = (
            owner_el.findtext(".//isOfficer") or "0"
        ).strip() == "1"
        is_director = (
            owner_el.findtext(".//isDirector") or "0"
        ).strip() == "1"
        is_ten_pct = (
            owner_el.findtext(".//isTenPercentOwner") or "0"
        ).strip() == "1"

        # ---------- filing date ----------
        period_of_report = (
            root.findtext(".//periodOfReport") or ""
        ).strip()
        filing_date_str = (
            root.findtext(".//signatureDate") or period_of_report or ""
        ).strip()
        filing_date = self._parse_date(filing_date_str) or date.today().isoformat()

        # ---------- enrichment ----------
        meta = TICKER_META.get(ticker, {})
        sector = meta.get("sector")
        market_cap = meta.get("market_cap")

        # ---------- transactions ----------
        records: list[dict] = []

        for txn in root.findall(".//nonDerivativeTransaction"):
            try:
                rec = self._parse_transaction(
                    txn=txn,
                    index_url=index_url,
                    xml_url=xml_url,
                    filing_date=filing_date,
                    ticker=ticker,
                    company_name=company_name,
                    company_cik=company_cik,
                    insider_name=insider_name,
                    insider_title=insider_title,
                    is_officer=is_officer,
                    is_director=is_director,
                    is_ten_pct=is_ten_pct,
                    sector=sector,
                    market_cap=market_cap,
                )
                if rec:
                    records.append(rec)
            except Exception as exc:
                logger.debug("Transaction parse error: %s", exc)

        return records

    def _parse_transaction(
        self,
        txn: ET.Element,
        index_url: str,
        xml_url: str,
        filing_date: str,
        ticker: str,
        company_name: str,
        company_cik: str,
        insider_name: str,
        insider_title: str,
        is_officer: bool,
        is_director: bool,
        is_ten_pct: bool,
        sector,
        market_cap,
    ) -> dict | None:
        code_raw = (
            txn.findtext(".//transactionCode") or ""
        ).strip().upper()
        if not code_raw:
            return None

        transaction_type = TRANSACTION_CODES.get(code_raw, code_raw)
        trade_date_str = (
            txn.findtext(".//transactionDate/value") or filing_date
        ).strip()
        trade_date = self._parse_date(trade_date_str) or filing_date

        shares = self.safe_float(
            txn.findtext(".//transactionShares/value")
        )
        price = self.safe_float(
            txn.findtext(".//transactionPricePerShare/value")
        )
        shares_owned_after = self.safe_float(
            txn.findtext(".//sharesOwnedFollowingTransaction/value")
        )

        total_value: float | None = None
        if shares is not None and price is not None:
            total_value = round(abs(shares) * price, 2)

        signal_score = score_transaction(
            transaction_code=code_raw,
            insider_title=insider_title,
            is_officer=is_officer,
            is_director=is_director,
            total_value=total_value,
        )

        # Unique key = xml_url + trade_date + shares (good enough for dedup)
        filing_key = f"{xml_url}::{trade_date}::{code_raw}::{shares}"

        return {
            "filing_url":        filing_key,
            "filing_date":       filing_date,
            "trade_date":        trade_date,
            "ticker":            ticker,
            "company_name":      company_name,
            "company_cik":       company_cik,
            "insider_name":      insider_name,
            "insider_title":     insider_title or None,
            "is_officer":        int(is_officer),
            "is_director":       int(is_director),
            "is_ten_pct_owner":  int(is_ten_pct),
            "transaction_type":  transaction_type,
            "shares":            shares,
            "price_per_share":   price,
            "total_value":       total_value,
            "shares_owned_after": shares_owned_after,
            "signal_score":      signal_score,
            "cluster_id":        None,  # set by cluster_detector post-process
            "sector":            sector,
            "market_cap":        market_cap,
            "source_url":        xml_url,
            "collected_at":      self.utcnow_iso(),
        }

    @staticmethod
    def _parse_date(raw: str) -> str | None:
        """Try to parse various date formats → ISO 8601 (YYYY-MM-DD)."""
        if not raw:
            return None
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y%m%d"):
            try:
                return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
            except ValueError:
                pass
        return None
