"""
Tidemark Data — Insider transaction signal scoring engine.

Scoring methodology (documented in docs/methodology.md):

  base_score = SIGNAL_BASE[transaction_code]

  role_multiplier = max applicable multiplier from SIGNAL_ROLE_MULTIPLIER
                    (matched against insider_title, case-insensitive)

  value_multiplier = tiered by total_value:
    > $1,000,000  → 1.5×
    > $500,000    → 1.3×
    > $100,000    → 1.15×
    else          → 1.0×

  raw_score = base_score × role_multiplier × value_multiplier

  cluster_boost = 1.5× applied post-hoc by cluster_detector when
                  2+ distinct insiders buy the same ticker within 14 days.

Final score is rounded to 3 decimal places.
Sales and non-economic transactions are negative or zero and not boosted.
"""

from backend.config import (
    SIGNAL_BASE,
    SIGNAL_ROLE_MULTIPLIER,
    SIGNAL_VALUE_MULTIPLIER,
    CLUSTER_BOOST,
)


def score_transaction(
    transaction_code: str,
    insider_title: str | None,
    is_officer: bool,
    is_director: bool,
    total_value: float | None,
) -> float:
    """
    Compute the raw signal score (pre-cluster-boost) for a single
    insider transaction.

    Parameters
    ----------
    transaction_code : str
        Single-letter SEC code (e.g. "P" = Purchase, "S" = Sale).
    insider_title : str | None
        The SEC-reported officer title or relationship.
    is_officer : bool
        Parsed from the Form 4 isOfficer flag.
    is_director : bool
        Parsed from the Form 4 isDirector flag.
    total_value : float | None
        shares × price_per_share.  None if price not reported.

    Returns
    -------
    float
        Signal score rounded to 3 decimal places.
        Positive = bullish signal, negative = bearish, zero = neutral.
    """
    code = (transaction_code or "").upper()
    base = SIGNAL_BASE.get(code, 0.0)

    if base == 0.0:
        return 0.0

    # Role multiplier — only boost purchases; sales are already negative
    role_mult = 1.0
    if base > 0 and insider_title:
        title_upper = insider_title.upper()
        for keyword, mult in SIGNAL_ROLE_MULTIPLIER.items():
            if keyword in title_upper:
                role_mult = max(role_mult, mult)

    # Director fallback if title is blank but flag is set
    if base > 0 and role_mult == 1.0 and is_director:
        role_mult = SIGNAL_ROLE_MULTIPLIER["DIRECTOR"]

    # Value multiplier
    value_mult = 1.0
    if base > 0 and total_value is not None:
        for threshold, mult in SIGNAL_VALUE_MULTIPLIER:
            if total_value >= threshold:
                value_mult = mult
                break

    raw = base * role_mult * value_mult
    return round(raw, 3)


def apply_cluster_boost(score: float) -> float:
    """
    Multiply a purchase score by CLUSTER_BOOST.
    Only called by cluster_detector on confirmed cluster members.
    """
    if score <= 0:
        return score
    return round(score * CLUSTER_BOOST, 3)
