"""Data formatter for Kalshi: raw candlestick JSON -> BarPacket.

The only module that knows Kalshi's candle shape. Prices are YES-contract
dollars in [0, 1]. Times are converted from UTC end-of-period stamps into
US/Eastern wall-clock (timezone-naive) so they line up with IBKR stock bars.
"""

from __future__ import annotations

import pandas as pd

from core.bar_packet import BarPacket

SOURCE_NAME = "kalshi"
# IBKR US equity history is Eastern wall-clock; convert Kalshi UTC to that.
STOCK_COMPARE_TIMEZONE = "US/Eastern"


def _dollars_to_float(value) -> float | None:
    if value is None:
        return None
    return float(value)


def _ohlc_from_candle(raw_candle: dict) -> tuple[float, float, float, float] | None:
    """Prefer last-trade OHLC; fall back to mid of yes bid/ask when no trades."""
    trade_prices = raw_candle.get("price") or {}
    open_price = _dollars_to_float(trade_prices.get("open_dollars"))
    high_price = _dollars_to_float(trade_prices.get("high_dollars"))
    low_price = _dollars_to_float(trade_prices.get("low_dollars"))
    close_price = _dollars_to_float(trade_prices.get("close_dollars"))

    if None not in (open_price, high_price, low_price, close_price):
        return open_price, high_price, low_price, close_price

    yes_bid = raw_candle.get("yes_bid") or {}
    yes_ask = raw_candle.get("yes_ask") or {}
    mid_prices = []
    for field_name in ("open_dollars", "high_dollars", "low_dollars", "close_dollars"):
        bid_price = _dollars_to_float(yes_bid.get(field_name))
        ask_price = _dollars_to_float(yes_ask.get(field_name))
        if bid_price is None or ask_price is None:
            return None
        mid_prices.append((bid_price + ask_price) / 2.0)
    return tuple(mid_prices)


def format_kalshi_candle(
    raw_candle: dict,
    market_ticker: str,
    period_interval_minutes: int,
) -> BarPacket | None:
    """Map one raw Kalshi candlestick into a BarPacket, or None if unusable."""
    ohlc = _ohlc_from_candle(raw_candle)
    if ohlc is None:
        return None

    end_period_utc = pd.Timestamp(int(raw_candle["end_period_ts"]), unit="s", tz="UTC")
    # BarPacket.time is the bar start, matching how IBKR bars are indexed.
    bar_start_utc = end_period_utc - pd.Timedelta(minutes=period_interval_minutes)
    bar_time = bar_start_utc.tz_convert(STOCK_COMPARE_TIMEZONE).tz_localize(None)

    volume = float(raw_candle.get("volume_fp") or 0.0)
    open_price, high_price, low_price, close_price = ohlc
    return BarPacket(
        time=bar_time,
        open=open_price,
        high=high_price,
        low=low_price,
        close=close_price,
        volume=volume,
        symbol=market_ticker,
        source=SOURCE_NAME,
        is_update=False,
    )
