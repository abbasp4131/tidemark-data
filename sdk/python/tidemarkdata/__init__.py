"""
Tidemark Data Python SDK
~~~~~~~~~~~~~~~~~~~~~~~~~
pip install tidemarkdata

Quick start:
    import tidemarkdata as td
    client = td.Client(api_key="td_your_key_here")

    # High-signal insider purchases
    df = client.insider_transactions(min_signal_score=2.0, format="df")

    # AI Data Lab
    result = client.query("Defense contracts over $500M last 30 days")
"""

from .client import Client, TidemarkError, RateLimitError, AuthError

__version__ = "1.0.0"
__all__      = ["Client", "TidemarkError", "RateLimitError", "AuthError"]
