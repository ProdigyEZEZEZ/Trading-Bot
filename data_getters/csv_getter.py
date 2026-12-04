"""Data getter for saved bar CSVs (the files download_data.py writes)."""

from collections import deque
from pathlib import Path

import pandas as pd

from core.data_handler import DataHandler
from data_formatters.csv_formatter import CsvBarFormatter
from data_getters.bar_getter import BarGetter


def symbol_from_csv_path(csv_path: Path) -> str:
    """Recover the symbol from download_data.py's naming, e.g. msft_1min.csv -> MSFT."""
    return csv_path.stem.split("_")[0].upper()


class CsvBarGetter(BarGetter):
    """Bars from one saved CSV.

    By default the whole file is history: load_history() delivers every bar.

    With replay_bar_by_bar=True the file stands in for a live feed (this is
    what a backtest uses): load_history() only reads the file, and each
    wait_for_next_bar() call delivers the next bar, oldest first.
    """

    def __init__(self, data_handler: DataHandler, csv_path: Path, replay_bar_by_bar: bool = False):
        super().__init__(data_handler, CsvBarFormatter(symbol_from_csv_path(csv_path)))
        self.csv_path = csv_path
        self.replay_bar_by_bar = replay_bar_by_bar
        self._unsent_raw_rows: deque[dict] = deque()

    @property
    def unsent_bar_count(self) -> int:
        """How many bars have been read from the file but not delivered yet."""
        return len(self._unsent_raw_rows)

    def load_history(self) -> bool:
        if not self.csv_path.exists():
            print(
                f"CSV not found at {self.csv_path}. "
                "Generate one with: python3 download_data.py"
            )
            return False

        self.data_handler.clear()
        csv_dataframe = pd.read_csv(self.csv_path, parse_dates=["time"], index_col="time")
        self._unsent_raw_rows = deque(
            csv_dataframe.sort_index().reset_index().to_dict(orient="records")
        )
        if not self.replay_bar_by_bar:
            while self._unsent_raw_rows:
                self._deliver_next_bar()
        return True

    def wait_for_next_bar(self, timeout_seconds: float | None = None) -> bool:
        """Deliver the next unsent bar. Never waits: False means the file is used up."""
        if not self._unsent_raw_rows:
            return False
        self._deliver_next_bar()
        return True

    def _deliver_next_bar(self) -> None:
        self._send_to_data_handler(self._unsent_raw_rows.popleft())
