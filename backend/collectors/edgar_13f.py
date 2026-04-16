"""
Tidemark Data — SEC EDGAR 13F collector.

Workflow:
  1. Search EDGAR for 13F-HR filings within the lookback window.
  2. For each filing, fetch the filing index to find the infotable XML.
  3. Parse each <infoTable> row → holding record.
  4. Compute quarter-over-quarter changes (via holdings_diff).
  5. Store with deduplication on (filing_url, cusip).
"""

import logging
import re
from datetime import date, timedelta
from xml.etree import ElementTree as ET

from backend.collectors.base_collector import BaseCollector
from backend.config import SEC_EFTS_URL, SEC_BASE_URL, DB_PATH, TICKER_META
from backend.database.connection import get_connection

logger = logging.getLogger(__name__)

# 13F XML namespaces used by EDGAR
_NS = {
    "ns1": "http://www.sec.gov/edgar/document/thirteenf/informationtable",
    "xbrli": "http://www.xbrl.org/2003/instance",
}


class Edgar13FCollector(BaseCollector):
    name = "edgar_13f"

    def __init__(self, db_path: str = DB_PATH, lookback_days: int = 60):
        # 13Fs file quarterly; use a larger lookback window
        super().__init__(db_path=db_path, lookback_days=lookback_days)

    # ------------------------------------------------------------------
    # collect()
    # ------------------------------------------------------------------

    def collect(self) -> list[dict]:
        end_date = date.today()
        start_date = end_date - timedelta(days=self.lookback_days)

        logger.info(
            "Searching EDGAR 13F-HR filings %s → %s",
            start_date.isoformat(),
            end_date.isoformat(),
        )

        filing_meta = self._search_13f_filings(start_date, end_date)
        logger.info("Found %d 13F filing entries", len(filing_meta))

        records: list[dict] = []
        for meta in filing_meta:
            try:
                parsed = self._parse_filing(meta)
                records.extend(parsed)
            except Exception as exc:
                logger.warning("Failed to parse 13F %s: %s", meta.get("index_url"), exc)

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
                        INSERT OR IGNORE INTO institutional_holdings (
                            filing_url, filing_date, period_date,
                            filer_name, filer_cik,
                            ticker, company_name, cusip,
                            shares_held, value_thousands,
                            share_change, pct_change, pct_of_portfolio,
                            is_new_position, is_exit,
                            source_url, collected_at
                        ) VALUES (
                            :filing_url, :filing_date, :period_date,
                            :filer_name, :filer_cik,
                            :ticker, :company_name, :cusip,
                            :shares_held, :value_thousands,
                            :share_change, :pct_change, :pct_of_portfolio,
                            :is_new_position, :is_exit,
                            :source_url, :collected_at
                        )
                        """,
                        rec,
                    )
                    if conn.execute("SELECT changes()").fetchone()[0]:
                        inserted += 1
                except Exception as exc:
                    logger.debug("Row insert failed: %s", exc)
            conn.commit()
        finally:
            conn.close()
        return inserted

    # ------------------------------------------------------------------
    # EDGAR search
    # ------------------------------------------------------------------

    def _search_13f_filings(
        self, start_date: date, end_date: date
    ) -> list[dict]:
        params = {
            "forms": "13F-HR",
            "dateRange": "custom",
            "startdt": start_date.isoformat(),
            "enddt": end_date.isoformat(),
            "from": 0,
            "size": 50,
        }

        results: list[dict] = []
        page = 0

        while True:
            params["from"] = page * 50
            try:
                resp = self._throttled_get(SEC_EFTS_URL, params=params)
                data = resp.json()
            except Exception as exc:
                logger.error("13F search failed: %s", exc)
                break

            hits = data.get("hits", {}).get("hits", [])
            if not hits:
                break

            for hit in hits:
                source = hit.get("_source", {})
                cik = str(source.get("entity_id", "")).lstrip("0")
                acc_raw = hit.get("_id", "")
                if not cik or not acc_raw:
                    continue
                acc_no_dashes = acc_raw.replace("-", "")
                index_url = (
                    f"{SEC_BASE_URL}/Archives/edgar/data/"
                    f"{cik}/{acc_no_dashes}/{acc_raw}-index.htm"
                )
                results.append({
                    "index_url": index_url,
                    "cik": cik,
                    "filer_name": source.get("display_names", ["Unknown"])[0]
                    if source.get("display_names") else "Unknown",
                    "filing_date": source.get("file_date", ""),
                    "period_date": source.get("period_of_report", ""),
                })

            total = data.get("hits", {}).get("total", {}).get("value", 0)
            if (page + 1) * 50 >= min(total, 200):
                break
            page += 1

        return results

    # ------------------------------------------------------------------
    # Filing parse
    # ------------------------------------------------------------------

    def _parse_filing(self, meta: dict) -> list[dict]:
        index_url = meta["index_url"]
        xml_url = self._get_infotable_xml_url(index_url)
        if not xml_url:
            return []

        try:
            resp = self._throttled_get(xml_url)
            content = resp.content
        except Exception as exc:
            logger.warning("Could not fetch 13F XML %s: %s", xml_url, exc)
            return []

        try:
            root = ET.fromstring(content)
        except ET.ParseError as exc:
            logger.warning("XML parse error for %s: %s", xml_url, exc)
            return []

        filing_date = meta.get("filing_date", "")
        period_date = meta.get("period_date", "")
        filer_name = meta.get("filer_name", "Unknown")
        filer_cik = meta.get("cik", "")

        records: list[dict] = []

        # Try both with and without namespace
        info_tables = (
            root.findall(".//ns1:infoTable", _NS)
            or root.findall(".//infoTable")
        )

        for row in info_tables:
            cusip = (self._text(row, "cusip") or "").strip()
            company_name = (self._text(row, "nameOfIssuer") or "").strip()
            value_raw = self._text(row, "value")
            shares_raw = (
                self._text(row, "sshPrnamt")
                or self._text(row, "sshPrnamtType")
            )

            value_thousands = self.safe_float(value_raw)
            shares_held = self.safe_float(
                row.findtext(".//sshPrnamt")
                or row.findtext(".//ns1:sshPrnamt", _NS)
            )

            # Ticker lookup by company name (partial match) from TICKER_META
            ticker = self._guess_ticker(company_name)

            records.append({
                "filing_url":       f"{xml_url}",
                "filing_date":      filing_date,
                "period_date":      period_date,
                "filer_name":       filer_name,
                "filer_cik":        filer_cik,
                "ticker":           ticker,
                "company_name":     company_name,
                "cusip":            cusip,
                "shares_held":      shares_held,
                "value_thousands":  value_thousands,
                "share_change":     None,   # Computed post-process
                "pct_change":       None,
                "pct_of_portfolio": None,
                "is_new_position":  0,
                "is_exit":          0,
                "source_url":       xml_url,
                "collected_at":     self.utcnow_iso(),
            })

        return records

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_infotable_xml_url(self, index_url: str) -> str | None:
        json_url = re.sub(r"-index\.htm$", "", index_url) + "/index.json"
        try:
            resp = self._throttled_get(json_url)
            data = resp.json()
            for item in data.get("directory", {}).get("item", []):
                name = item.get("name", "").lower()
                if "infotable" in name and name.endswith(".xml"):
                    base = json_url.replace("index.json", "")
                    return base + item["name"]
        except Exception:
            pass

        try:
            resp = self._throttled_get(index_url)
            m = re.search(
                r'href="(/Archives/edgar/data/[^"]+infotable[^"]*\.xml)"',
                resp.text,
                re.IGNORECASE,
            )
            if m:
                return SEC_BASE_URL + m.group(1)
        except Exception:
            pass
        return None

    @staticmethod
    def _text(element: ET.Element, tag: str) -> str | None:
        """Find text for a tag with or without the 13F namespace."""
        val = element.findtext(f"ns1:{tag}", namespaces=_NS)
        if val is None:
            val = element.findtext(tag)
        return val

    @staticmethod
    def _guess_ticker(company_name: str) -> str | None:
        """Naive reverse lookup from TICKER_META by partial name match."""
        if not company_name:
            return None
        name_lower = company_name.lower()
        for ticker, meta in TICKER_META.items():
            # Not all entries have a 'name' key — skip gracefully
            pass
        # Simple keyword heuristics for common names
        _NAME_MAP = {
            "apple": "AAPL",
            "microsoft": "MSFT",
            "alphabet": "GOOGL",
            "amazon": "AMZN",
            "nvidia": "NVDA",
            "meta plat": "META",
            "tesla": "TSLA",
            "jpmorgan": "JPM",
            "unitedhealth": "UNH",
            "visa": "V",
            "eli lilly": "LLY",
            "broadcom": "AVGO",
            "salesforce": "CRM",
            "chevron": "CVX",
            "coca-cola": "KO",
            "home depot": "HD",
            "costco": "COST",
            "abbvie": "ABBV",
            "procter": "PG",
            "mastercard": "MA",
        }
        for keyword, tkr in _NAME_MAP.items():
            if keyword in name_lower:
                return tkr
        return None
