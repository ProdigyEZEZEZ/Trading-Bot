"""Data formatter for IBKR: raw ibapi BarData -> BarPacket.

The only module that knows what an IBKR bar looks like.
"""

import pandas as pd

from core.bar_packet import BarPacket

SOURCE_NAME = "ibkr"

_unparseable_time_already_reported = False


def parse_ibkr_bar_time(raw_bar_time: str) -> pd.Timestamp:
    """Parse the `date` field of an ibapi BarData (formatDate=1).

    TWS sends "yyyymmdd" for daily bars and "yyyymmdd HH:mm:ss" for intraday
    bars, optionally followed by a time zone name, e.g.
    "20261201 09:30:00 US/Eastern". The time zone name is dropped: the result
    is the timezone-naive wall-clock time exactly as TWS reported it.

    Returns NaT (and prints one warning) if the text cannot be parsed.
    """
    global _unparseable_time_already_reported

    date_and_time_text = " ".join(str(raw_bar_time).split()[:2])
    bar_time = pd.to_datetime(date_and_time_text, errors="coerce")

    if pd.isna(bar_time) and not _unparseable_time_already_reported:
        _unparseable_time_already_reported = True
        print(
            f"WARNING: could not parse IBKR bar time {raw_bar_time!r}; "
            "bars will have no timestamp (NaT). Check data_formatters/ibkr_formatter.py."
        )
    return bar_time


def format_ibkr_bar(raw_bar, symbol: str, is_update: bool) -> BarPacket:
    """Map one raw ibapi BarData into the shared BarPacket interface.

    `is_update` is False for bars from the initial history download and True
    for the live bars TWS keeps re-sending while keepUpToDate is on.
    """
    return BarPacket(
        time=parse_ibkr_bar_time(raw_bar.date),
        open=float(raw_bar.open),
        high=float(raw_bar.high),
        low=float(raw_bar.low),
        close=float(raw_bar.close),
        volume=float(raw_bar.volume),
        symbol=symbol,
        source=SOURCE_NAME,
        is_update=is_update,
    )
