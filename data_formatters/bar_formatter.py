"""Data formatter stage: the interface every source's formatter implements."""

from abc import ABC, abstractmethod

from core.bar_packet import BarPacket


class BarFormatter(ABC):
    """Turns one source's raw bars into BarPackets for one symbol.

    Each subclass is the only code that knows what its source's raw bars look
    like. Everything downstream only ever sees BarPackets.
    """

    SOURCE_NAME: str  # written into BarPacket.source, e.g. "ibkr"

    def __init__(self, symbol: str):
        self.symbol = symbol

    @abstractmethod
    def format_bar(self, raw_bar, is_update: bool = False) -> BarPacket | None:
        """Return the BarPacket for one raw bar, or None if it has no usable prices.

        `is_update` is True when the source re-sent a bar that may still be
        forming (see BarPacket.is_update).
        """
