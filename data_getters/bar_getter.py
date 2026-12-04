"""Data getter stage: the interface every source's getter implements."""

from abc import ABC, abstractmethod

from core.data_handler import DataHandler
from data_formatters.bar_formatter import BarFormatter


class BarGetter(ABC):
    """Fetches raw bars from one source for one symbol.

    Every raw bar goes through the source's formatter and on to the
    DataHandler. A getter never talks to strategy, risk, sizing, or orders.

    Callers use the same two methods whatever the source is:
      load_history()       bars that already exist
      wait_for_next_bar()  bars that arrive afterwards, one at a time
    """

    def __init__(self, data_handler: DataHandler, bar_formatter: BarFormatter):
        self.data_handler = data_handler
        self.bar_formatter = bar_formatter

    @property
    def symbol(self) -> str:
        return self.bar_formatter.symbol

    @abstractmethod
    def load_history(self) -> bool:
        """Put the source's historical bars into the DataHandler.

        Returns False, after printing why, if they could not be loaded.
        """

    @abstractmethod
    def wait_for_next_bar(self, timeout_seconds: float | None = None) -> bool:
        """Block until one more bar, or an update to the latest bar, is in the DataHandler.

        Returns False if none arrived: the wait timed out, or the source has
        no more bars to give.
        """

    def _send_to_data_handler(self, raw_bar, is_update: bool = False) -> None:
        """raw bar -> DATA FORMATTER -> DATA HANDLER."""
        bar_packet = self.bar_formatter.format_bar(raw_bar, is_update)
        if bar_packet is not None:
            self.data_handler.apply_bar_packet(bar_packet)
