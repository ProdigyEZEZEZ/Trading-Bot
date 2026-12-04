"""Data formatter for IBKR: raw ibapi BarData -> BarPacket.

The only module that knows what an IBKR bar looks like.
"""

import pandas as pd

from core.bar_packet import BarPacket
from data_formatters.bar_formatter import BarFormatter


class IbkrBarFormatter(BarFormatter):
    SOURCE_NAME = "ibkr"

    def __init__(self, symbol: str):
        super().__init__(symbol)
        self._unparseable_time_already_reported = False

    def format_bar(self, raw_bar, is_update: bool = False) -> BarPacket:
        """Map one raw ibapi BarData into a BarPacket.

        `is_update` is False for bars from the initial history download and
        True for the live bars TWS keeps re-sending while keepUpToDate is on.
        """
        return BarPacket(
            time=self._parse_bar_time(raw_bar.date),
            open=float(raw_bar.open),
            high=float(raw_bar.high),
            low=float(raw_bar.low),
            close=float(raw_bar.close),
            volume=float(raw_bar.volume),
            symbol=self.symbol,
            source=self.SOURCE_NAME,
            is_update=is_update,
        )

    def _parse_bar_time(self, raw_bar_time: str) -> pd.Timestamp:
        """Parse the `date` field of an ibapi BarData (formatDate=1).

        TWS sends "yyyymmdd" for daily bars and "yyyymmdd HH:mm:ss" for
        intraday bars, optionally followed by a time zone name, e.g.
        "20261201 09:30:00 US/Eastern". The time zone name is dropped: the
        result is the timezone-naive wall-clock time exactly as TWS reported it.

        Returns NaT (and prints one warning) if the text cannot be parsed.
        """
        date_and_time_text = " ".join(str(raw_bar_time).split()[:2])
        bar_time = pd.to_datetime(date_and_time_text, errors="coerce")

        if pd.isna(bar_time) and not self._unparseable_time_already_reported:
            self._unparseable_time_already_reported = True
            print(
                f"WARNING: could not parse IBKR bar time {raw_bar_time!r}; "
                "bars will have no timestamp (NaT). Check data_formatters/ibkr_formatter.py."
            )
        return bar_time
