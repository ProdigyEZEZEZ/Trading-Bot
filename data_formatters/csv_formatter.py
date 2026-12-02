"""Data formatter for saved CSV bars: raw CSV row -> BarPacket.

The only module that knows the column layout written by download_data.py.
"""

import pandas as pd

from core.bar_packet import BarPacket

SOURCE_NAME = "csv"


def format_csv_row(raw_row: dict, symbol: str) -> BarPacket:
    """Map one raw CSV row (time, Open, High, Low, Close, Volume) into a BarPacket.

    Replayed history is always a completed bar, so `is_update` is False.
    """
    return BarPacket(
        time=pd.Timestamp(raw_row["time"]),
        open=float(raw_row["Open"]),
        high=float(raw_row["High"]),
        low=float(raw_row["Low"]),
        close=float(raw_row["Close"]),
        volume=float(raw_row["Volume"]),
        symbol=symbol,
        source=SOURCE_NAME,
        is_update=False,
    )
