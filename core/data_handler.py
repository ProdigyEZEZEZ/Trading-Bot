import threading

import numpy as np
import pandas as pd

from core.bar_packet import BarPacket


class DataHandler:
    """Turns BarPackets into an OHLCV DataFrame.

    Only understands the shared BarPacket interface — never raw venue data.
    A new bar is appended; an update replaces the latest row when the
    timestamps match (see BarPacket.is_update).

    A lock guards the buffers so the strategy thread can read while the API
    thread is still applying packets.
    """

    OHLCV_COLUMNS = ["Open", "High", "Low", "Close", "Volume"]
    INITIAL_CAPACITY = 1024

    def __init__(self):
        self._lock = threading.Lock()
        self._bar_count = 0
        # Preallocated buffers that double when full, so applying a packet and
        # reading the DataFrame stay cheap when bars arrive one at a time.
        self._bar_times = np.empty(self.INITIAL_CAPACITY, dtype="datetime64[ns]")
        self._bar_values = np.empty(
            (self.INITIAL_CAPACITY, len(self.OHLCV_COLUMNS)), dtype=float
        )

    def apply_bar_packet(self, bar_packet: BarPacket) -> None:
        """Append a new bar, or replace the latest row if this is an update to it."""
        bar_time = pd.Timestamp(bar_packet.time).to_datetime64()
        bar_values = (
            bar_packet.open,
            bar_packet.high,
            bar_packet.low,
            bar_packet.close,
            bar_packet.volume,
        )

        with self._lock:
            latest_row = self._bar_count - 1
            replaces_latest_bar = (
                bar_packet.is_update
                and latest_row >= 0
                and self._bar_times[latest_row] == bar_time
            )
            if replaces_latest_bar:
                target_row = latest_row
            else:
                self._grow_if_full()
                target_row = self._bar_count
                self._bar_count += 1

            self._bar_times[target_row] = bar_time
            self._bar_values[target_row] = bar_values

    def _grow_if_full(self) -> None:
        """Double the buffers when the next append would not fit. Caller holds the lock."""
        current_capacity = len(self._bar_times)
        if self._bar_count < current_capacity:
            return

        larger_times = np.empty(current_capacity * 2, dtype=self._bar_times.dtype)
        larger_values = np.empty(
            (current_capacity * 2, len(self.OHLCV_COLUMNS)), dtype=float
        )
        larger_times[:current_capacity] = self._bar_times
        larger_values[:current_capacity] = self._bar_values
        self._bar_times = larger_times
        self._bar_values = larger_values

    def get_dataframe(self) -> pd.DataFrame:
        """Return a snapshot DataFrame indexed by datetime with numeric OHLCV columns."""
        with self._lock:
            bar_times = self._bar_times[: self._bar_count].copy()
            bar_values = self._bar_values[: self._bar_count].copy()

        price_dataframe = pd.DataFrame(
            bar_values,
            index=pd.DatetimeIndex(bar_times, name="time"),
            columns=self.OHLCV_COLUMNS,
        )
        return price_dataframe.sort_index()

    def clear(self) -> None:
        with self._lock:
            self._bar_count = 0
