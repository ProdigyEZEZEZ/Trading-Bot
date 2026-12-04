"""Data getter for Kalshi: public market-data REST (no API key, no trading)."""

import pandas as pd
import requests

from core.data_handler import DataHandler
from data_formatters.kalshi_formatter import KalshiBarFormatter
from data_getters.bar_getter import BarGetter

KALSHI_API_BASE = "https://external-api.kalshi.com/trade-api/v2"
# Kalshi only has these three candle sizes. Keys are the IBKR bar-size strings
# every getter is given; values are Kalshi's period_interval in minutes.
CANDLE_PERIOD_MINUTES_BY_BAR_SIZE = {"1 min": 1, "1 hour": 60, "1 day": 1440}
# One candlestick request may span at most this many candle periods.
MAX_CANDLES_PER_REQUEST = 5000
# IBKR duration units ("2 W" = two weeks) -> pandas DateOffset argument.
DURATION_UNITS = {"S": "seconds", "D": "days", "W": "weeks", "M": "months", "Y": "years"}


def parse_duration(duration: str) -> pd.DateOffset:
    """Turn an IBKR-style duration such as "2 W" into a length of time."""
    amount_text, _, unit = duration.strip().upper().partition(" ")
    unit = unit.strip()
    if not amount_text.isdigit() or unit not in DURATION_UNITS:
        raise ValueError(
            f"duration must look like '2 W' (units: {', '.join(DURATION_UNITS)}), got {duration!r}"
        )
    return pd.DateOffset(**{DURATION_UNITS[unit]: int(amount_text)})


class KalshiBarGetter(BarGetter):
    """YES-price candles for one Kalshi market.

    History only: Kalshi candles are not streamed live here.
    """

    def __init__(
        self,
        data_handler: DataHandler,
        market_ticker: str,
        duration: str,
        bar_size: str,
        request_timeout_seconds: float = 30.0,
    ):
        """`duration` and `bar_size` are IBKR-style strings, e.g. "2 W" and "1 min"."""
        if bar_size not in CANDLE_PERIOD_MINUTES_BY_BAR_SIZE:
            raise ValueError(
                f"Kalshi bar size must be one of {list(CANDLE_PERIOD_MINUTES_BY_BAR_SIZE)}, "
                f"got {bar_size!r}"
            )
        self.candle_period_minutes = CANDLE_PERIOD_MINUTES_BY_BAR_SIZE[bar_size]
        super().__init__(data_handler, KalshiBarFormatter(market_ticker, self.candle_period_minutes))
        self.market_ticker = market_ticker
        self.history_length = parse_duration(duration)
        self.request_timeout_seconds = request_timeout_seconds

    def load_history(self) -> bool:
        """Fetch the candles of the last `duration`, ending now.

        The window is trimmed to the time the market was open, so a market
        that has already closed only yields candles up to its close.
        """
        self.data_handler.clear()
        try:
            market = self._get_json(f"/markets/{self.market_ticker}")["market"]
            # The candlestick endpoint is addressed by series, which only the event names.
            event = self._get_json(f"/events/{market['event_ticker']}")["event"]

            now = pd.Timestamp.now("UTC")
            first_candle_time = max(pd.Timestamp(market["open_time"]), now - self.history_length)
            # Candles are stamped with the end of their period, so the candle the
            # market closed in ends up to one period after the close.
            final_candle_end = pd.Timestamp(market["close_time"]) + pd.Timedelta(
                minutes=self.candle_period_minutes
            )
            last_candle_time = min(final_candle_end, now)
            raw_candles = self._get_candlesticks(
                event["series_ticker"], first_candle_time, last_candle_time
            )
        except requests.RequestException as request_error:
            print(f"Kalshi request failed: {request_error}")
            return False

        for raw_candle in raw_candles:
            self._send_to_data_handler(raw_candle)
        return True

    def wait_for_next_bar(self, timeout_seconds: float | None = None) -> bool:
        """Always False: this getter has no live feed, so no further bar arrives."""
        return False

    def _get_candlesticks(
        self,
        series_ticker: str,
        first_candle_time: pd.Timestamp,
        last_candle_time: pd.Timestamp,
    ) -> list[dict]:
        """Every raw candle in the window, oldest first.

        A window longer than MAX_CANDLES_PER_REQUEST periods is fetched as
        several back-to-back requests.
        """
        longest_request_seconds = MAX_CANDLES_PER_REQUEST * self.candle_period_minutes * 60
        window_end_ts = int(last_candle_time.timestamp())
        request_start_ts = int(first_candle_time.timestamp())

        raw_candles: list[dict] = []
        while request_start_ts <= window_end_ts:
            request_end_ts = min(request_start_ts + longest_request_seconds, window_end_ts)
            response_json = self._get_json(
                f"/series/{series_ticker}/markets/{self.market_ticker}/candlesticks",
                parameters={
                    "start_ts": request_start_ts,
                    "end_ts": request_end_ts,
                    "period_interval": self.candle_period_minutes,
                },
            )
            raw_candles.extend(response_json.get("candlesticks", []))
            # Both ends of a request are inclusive, so the next one starts a second later.
            request_start_ts = request_end_ts + 1
        return raw_candles

    def _get_json(self, path: str, parameters: dict | None = None) -> dict:
        response = requests.get(
            f"{KALSHI_API_BASE}{path}", params=parameters, timeout=self.request_timeout_seconds
        )
        response.raise_for_status()
        return response.json()
