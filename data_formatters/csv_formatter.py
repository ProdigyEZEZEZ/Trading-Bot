"""Data formatter for saved CSV bars: raw CSV row -> BarPacket.

The only module that knows the column layout written by download_data.py.
"""

import pandas as pd

from core.bar_packet import BarPacket
from data_formatters.bar_formatter import BarFormatter


class CsvBarFormatter(BarFormatter):
    SOURCE_NAME = "csv"

    def format_bar(self, raw_bar: dict, is_update: bool = False) -> BarPacket:
        """Map one raw CSV row (time, Open, High, Low, Close, Volume) into a BarPacket."""
        return BarPacket(
            time=pd.Timestamp(raw_bar["time"]),
            open=float(raw_bar["Open"]),
            high=float(raw_bar["High"]),
            low=float(raw_bar["Low"]),
            close=float(raw_bar["Close"]),
            volume=float(raw_bar["Volume"]),
            symbol=self.symbol,
            source=self.SOURCE_NAME,
            is_update=is_update,
        )
