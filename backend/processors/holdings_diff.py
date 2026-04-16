"""
Tidemark Data — 13F quarter-over-quarter holdings change calculator.

After a new batch of 13F rows is stored, this module:
  1. Groups holdings by (filer_cik, cusip).
  2. Sorts each group by period_date.
  3. Computes share_change = current - previous period.
  4. Computes pct_change = share_change / previous_shares.
  5. Flags is_new_position (no prior record) and is_exit (shares_held = 0).
  6. Computes pct_of_portfolio = value / total_portfolio_value for that filer/period.
  7. Updates the database in-place.
"""

import logging
from collections import defaultdict

from backend.config import DB_PATH
from backend.database.connection import get_connection

logger = logging.getLogger(__name__)


def compute_holdings_diff(db_path: str = DB_PATH) -> int:
    """
    Recompute all quarter-over-quarter deltas in institutional_holdings.
    Returns the number of rows updated.
    """
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, filer_cik, cusip, period_date, shares_held, value_thousands
            FROM institutional_holdings
            ORDER BY filer_cik, cusip, period_date
            """
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return 0

    # Group by (filer_cik, cusip)
    groups: dict[tuple, list] = defaultdict(list)
    for r in rows:
        groups[(r["filer_cik"], r["cusip"])].append(dict(r))

    # Portfolio totals: (filer_cik, period_date) → total value_thousands
    portfolio_totals: dict[tuple, float] = defaultdict(float)
    for r in rows:
        portfolio_totals[(r["filer_cik"], r["period_date"])] += (
            r["value_thousands"] or 0.0
        )

    updates: list[dict] = []

    for (filer_cik, cusip), holdings in groups.items():
        sorted_h = sorted(holdings, key=lambda x: x["period_date"])

        for i, h in enumerate(sorted_h):
            prev = sorted_h[i - 1] if i > 0 else None
            curr_shares = h["shares_held"] or 0.0
            prev_shares = (prev["shares_held"] or 0.0) if prev else None

            if prev is None:
                share_change = None
                pct_change = None
                is_new = 1
                is_exit = 0
            else:
                share_change = curr_shares - (prev_shares or 0.0)
                pct_change = (
                    round(share_change / prev_shares * 100, 2)
                    if prev_shares and prev_shares != 0
                    else None
                )
                is_new = 0
                is_exit = 1 if curr_shares == 0 and (prev_shares or 0) > 0 else 0

            port_total = portfolio_totals.get(
                (filer_cik, h["period_date"]), 0.0
            )
            pct_of_portfolio = (
                round(h["value_thousands"] / port_total * 100, 4)
                if port_total > 0 and h["value_thousands"]
                else None
            )

            updates.append({
                "id":               h["id"],
                "share_change":     round(share_change, 0) if share_change is not None else None,
                "pct_change":       pct_change,
                "is_new_position":  is_new,
                "is_exit":          is_exit,
                "pct_of_portfolio": pct_of_portfolio,
            })

    conn = get_connection(db_path)
    updated = 0
    try:
        for upd in updates:
            conn.execute(
                """
                UPDATE institutional_holdings
                SET share_change     = :share_change,
                    pct_change       = :pct_change,
                    is_new_position  = :is_new_position,
                    is_exit          = :is_exit,
                    pct_of_portfolio = :pct_of_portfolio
                WHERE id = :id
                """,
                upd,
            )
            updated += 1
        conn.commit()
    finally:
        conn.close()

    logger.info("Updated Q-o-Q deltas for %d holding rows", updated)
    return updated
