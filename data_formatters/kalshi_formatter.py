"""Data formatter for Kalshi: raw candlestick JSON -> BarPacket.

The only module that knows Kalshi's candle shape. Prices are YES-contract
dollars in [0, 1]. Times are converted from UTC end-of-period stamps into
US/Eastern wall-clock (timezone-naive) so they line up with IBKR stock bars.
"""

from __future__ import annotations

import pandas as pd

from core.bar_packet import BarPacket
from data_formatters.bar_formatter import BarFormatter

# IBKR US equity history is Eastern wall-clock; convert Kalshi UTC to that.
STOCK_COMPARE_TIMEZONE = "US/Eastern"
PRICE_FIELD_NAMES = ("open_dollars", "high_dollars", "low_dollars", "close_dollars")


class KalshiBarFormatter(BarFormatter):
    SOURCE_NAME = "kalshi"

    def __init__(self, symbol: str, candle_period_minutes: int):
        super().__init__(symbol)
        self.candle_period_minutes = candle_period_minutes

    def format_bar(self, raw_bar: dict, is_update: bool = False) -> BarPacket | None:
        """Map one raw Kalshi candlestick into a BarPacket, or None if it has no prices."""
        ohlc_prices = self._ohlc_prices(raw_bar)
        if ohlc_prices is None:
            return None
        open_price, high_price, low_price, close_price = ohlc_prices

        return BarPacket(
            time=self._bar_start_time(raw_bar),
            open=open_price,
            high=high_price,
            low=low_price,
            close=close_price,
            volume=float(raw_bar.get("volume_fp") or 0.0),
            symbol=self.symbol,
            source=self.SOURCE_NAME,
            is_update=is_update,
        )

    def _bar_start_time(self, raw_candle: dict) -> pd.Timestamp:
        """Kalshi stamps the end of the period; BarPacket.time is the bar start, like IBKR."""
        end_of_period_utc = pd.Timestamp(int(raw_candle["end_period_ts"]), unit="s", tz="UTC")
        bar_start_utc = end_of_period_utc - pd.Timedelta(minutes=self.candle_period_minutes)
        return bar_start_utc.tz_convert(STOCK_COMPARE_TIMEZONE).tz_localize(None)

    @staticmethod
    def _ohlc_prices(raw_candle: dict) -> tuple[float, ...] | None:
        """Prefer last-trade OHLC; fall back to the mid of yes bid/ask when no trades."""
        trade_prices = raw_candle.get("price") or {}
        if all(trade_prices.get(field_name) is not None for field_name in PRICE_FIELD_NAMES):
            return tuple(float(trade_prices[field_name]) for field_name in PRICE_FIELD_NAMES)

        yes_bid = raw_candle.get("yes_bid") or {}
        yes_ask = raw_candle.get("yes_ask") or {}
        mid_prices = []
        for field_name in PRICE_FIELD_NAMES:
            bid_price = yes_bid.get(field_name)
            ask_price = yes_ask.get(field_name)
            if bid_price is None or ask_price is None:
                return None
            mid_prices.append((float(bid_price) + float(ask_price)) / 2.0)
        return tuple(mid_prices)
