"""Data getter for Kalshi: public market-data REST (no API key, no trading).

Returns raw JSON payloads. Turning them into BarPackets is the formatter's job.
"""

from __future__ import annotations

import requests

KALSHI_API_BASE = "https://external-api.kalshi.com/trade-api/v2"
# Kalshi candlestick sizes (minutes). Only these three are valid on the API.
CANDLE_PERIOD_MINUTES = (1, 60, 1440)


def get_market(market_ticker: str) -> dict:
    """Fetch one market's metadata (title, status, latest yes bid/ask, etc.)."""
    response = requests.get(f"{KALSHI_API_BASE}/markets/{market_ticker}", timeout=30)
    response.raise_for_status()
    return response.json()["market"]


def get_markets_for_series(series_ticker: str, status: str | None = "open") -> list[dict]:
    """List markets in a series. Pass status=None to include settled/closed markets."""
    parameters = {"series_ticker": series_ticker, "limit": 200}
    if status is not None:
        parameters["status"] = status

    response = requests.get(f"{KALSHI_API_BASE}/markets", params=parameters, timeout=30)
    response.raise_for_status()
    return response.json().get("markets", [])


def get_candlesticks(
    series_ticker: str,
    market_ticker: str,
    start_ts: int,
    end_ts: int,
    period_interval_minutes: int,
) -> list[dict]:
    """Fetch OHLC candlesticks for a market.

    `start_ts` / `end_ts` are Unix seconds. `period_interval_minutes` must be
    1, 60, or 1440. One request spans at most 5,000 periods — split longer
    ranges yourself if needed.
    """
    if period_interval_minutes not in CANDLE_PERIOD_MINUTES:
        raise ValueError(
            f"period_interval_minutes must be one of {CANDLE_PERIOD_MINUTES}, "
            f"got {period_interval_minutes}"
        )

    response = requests.get(
        f"{KALSHI_API_BASE}/series/{series_ticker}/markets/{market_ticker}/candlesticks",
        params={
            "start_ts": start_ts,
            "end_ts": end_ts,
            "period_interval": period_interval_minutes,
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json().get("candlesticks", [])
