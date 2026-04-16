"""
Tidemark Data — Social Sentiment collector (Reddit).

Source: Reddit public JSON API (no auth required for public subreddits).
Targets: r/wallstreetbets, r/investing, r/stocks

Hedge fund use case:
  - Retail positioning monitor — high positive sentiment + rising mentions = crowded long
  - Short-squeeze early warning — sudden mention spike + negative sentiment on shorted stock
  - Sentiment divergence signal — institution selling while retail is bullish
  - Event-driven: earnings, news, macro catalyst amplification by retail

Scoring:
  Naive bag-of-words on post titles and top-level selftext.
  Positive words add +1, negative words add -1.
  score = (pos - neg) / total_mentions  →  range [-1.0, 1.0]
"""

import logging
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Optional

import requests

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": "TidemarkData:1.0 (hedge fund alt data; research@tidemarkdata.com)"
}

# Simple lexicon for title-level sentiment
_POSITIVE_WORDS = {
    "buy", "bull", "bullish", "long", "calls", "moon", "mooning", "squeeze",
    "breakout", "upgrade", "beat", "beats", "strong", "rally", "up", "gain",
    "gains", "profit", "profits", "win", "wins", "green", "rocket", "ripping",
    "pumping", "explosive", "surge", "surging", "soaring", "higher", "recovery",
    "bounce", "accumulate", "accumulating", "undervalued", "cheap", "opportunity",
    "catalyst", "approval", "approved", "contract", "revenue", "growth",
}

_NEGATIVE_WORDS = {
    "sell", "bear", "bearish", "short", "puts", "dump", "dumping", "crash",
    "crashing", "downgrade", "miss", "misses", "weak", "decline", "down",
    "loss", "losses", "red", "drop", "dropping", "falling", "lower", "halt",
    "halted", "bankrupt", "bankruptcy", "fraud", "lawsuit", "sec", "investigation",
    "warning", "cut", "cutting", "slashing", "layoff", "layoffs", "recession",
    "overvalued", "expensive", "avoid", "panic", "sell-off", "selloff",
}

_SUBREDDITS = ["wallstreetbets", "investing", "stocks"]


def _score_text(text: str) -> tuple[int, int]:
    """Return (positive_count, negative_count) for a text blob."""
    words = set(re.findall(r"\b[a-z]+\b", (text or "").lower()))
    pos = len(words & _POSITIVE_WORDS)
    neg = len(words & _NEGATIVE_WORDS)
    return pos, neg


def _fetch_reddit_mentions(ticker: str, subreddit: str, days: int = 7) -> list[dict]:
    """
    Search a subreddit for recent posts mentioning a ticker.
    Uses Reddit's public search JSON endpoint (no auth).
    """
    url = (
        f"https://www.reddit.com/r/{subreddit}/search.json"
        f"?q={ticker}&sort=new&t=month&limit=25&restrict_sr=1"
    )

    try:
        resp = requests.get(url, headers=_HEADERS, timeout=15)
        if resp.status_code == 429:
            logger.warning("Reddit rate limited on r/%s — sleeping 2s", subreddit)
            time.sleep(2)
            resp = requests.get(url, headers=_HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        logger.error("Reddit API error (r/%s, %s): %s", subreddit, ticker, exc)
        return []

    posts = []
    cutoff = (date.today() - timedelta(days=days)).isoformat()

    for child in data.get("data", {}).get("children", []):
        post = child.get("data", {})
        created_utc = post.get("created_utc", 0)
        post_date = datetime.fromtimestamp(created_utc, tz=timezone.utc).date().isoformat()

        if post_date < cutoff:
            continue

        title   = post.get("title", "")
        selftext = post.get("selftext", "")
        text_blob = f"{title} {selftext}"

        # Confirm the ticker is actually mentioned (not just a match in selftext)
        pattern = r"\b" + re.escape(ticker) + r"\b"
        if not re.search(pattern, text_blob, re.IGNORECASE):
            continue

        posts.append({
            "date":       post_date,
            "title":      title[:200],
            "url":        f"https://reddit.com{post.get('permalink', '')}",
            "score":      post.get("score", 0),
            "num_comments": post.get("num_comments", 0),
            "text_blob":  text_blob,
        })

    return posts


def collect_sentiment(filters: dict) -> list[dict]:
    """
    Collect Reddit sentiment for one or more tickers.

    Args:
        filters: Dict with optional:
            ticker (required for targeted analysis),
            date_from, date_to

    Returns:
        List of daily sentiment aggregate records per ticker/source.
    """
    ticker = (filters.get("ticker") or "").upper()

    # Default to a basket of high-interest tickers if none specified
    tickers = [ticker] if ticker else ["NVDA", "TSLA", "AAPL", "META", "AMZN", "GME", "AMC", "PLTR"]

    date_from = filters.get("date_from") or (date.today() - timedelta(days=7)).isoformat()
    date_to   = filters.get("date_to")   or date.today().isoformat()
    days_back = max(1, (date.today() - date.fromisoformat(date_from)).days + 1)

    results: list[dict] = []

    for tkr in tickers[:5]:  # Cap at 5 to stay within rate limits
        all_posts: list[dict] = []

        for sub in _SUBREDDITS:
            posts = _fetch_reddit_mentions(tkr, sub, days=days_back)
            for p in posts:
                p["subreddit"] = sub
            all_posts.extend(posts)
            time.sleep(0.5)  # Polite rate limiting

        if not all_posts:
            continue

        # Aggregate by date
        by_date: dict[str, dict] = {}
        for post in all_posts:
            d = post["date"]
            if d < date_from or d > date_to:
                continue
            if d not in by_date:
                by_date[d] = {"pos": 0, "neg": 0, "count": 0, "top_post": None, "top_score": -1}

            bucket = by_date[d]
            pos, neg = _score_text(post["text_blob"])
            bucket["pos"]   += pos
            bucket["neg"]   += neg
            bucket["count"] += 1

            if post["score"] > bucket["top_score"]:
                bucket["top_score"] = post["score"]
                bucket["top_post"]  = post

        for d, agg in sorted(by_date.items()):
            total = agg["pos"] + agg["neg"]
            sent_score = round((agg["pos"] - agg["neg"]) / max(total, 1), 3)

            top = agg.get("top_post") or {}
            results.append({
                "ticker":         tkr,
                "source":         "reddit",
                "sentiment_date": d,
                "mention_count":  agg["count"],
                "positive_count": agg["pos"],
                "negative_count": agg["neg"],
                "sentiment_score": sent_score,
                "top_post_title": top.get("title"),
                "top_post_url":   top.get("url"),
                "collected_at":   datetime.now(timezone.utc).isoformat(),
            })

    logger.info("Sentiment: %d date-ticker records compiled", len(results))
    return results
