"""Shared bar interface — the one shape every data formatter emits.

Data getters produce raw venue data, a data formatter turns it into a
BarPacket, and DataHandler only ever sees BarPackets. Nothing downstream of
the formatter knows which venue a bar came from.
"""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class BarPacket:
    """One OHLCV bar in the venue-agnostic shape.

    `is_update` tells DataHandler what to do with the bar:
      False -> a new bar: append it.
      True  -> the venue re-sent a bar that may still be forming: replace the
               latest row if it has the same `time`, otherwise append.
    """

    time: pd.Timestamp  # bar start, timezone-naive, as the venue reported it
    open: float
    high: float
    low: float
    close: float
    volume: float
    symbol: str
    source: str  # which formatter produced it: "ibkr", "csv", ...
    is_update: bool = False
