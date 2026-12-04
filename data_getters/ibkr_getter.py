"""Data getter for IBKR: historical and live bars from TWS."""

from api.ib_client import IBClient
from core.contracts import Instrument
from core.data_handler import DataHandler
from data_formatters.ibkr_formatter import IbkrBarFormatter
from data_getters.bar_getter import BarGetter

HISTORICAL_REQ_ID = 1


class IbkrBarGetter(BarGetter):
    """Bars for one instrument, requested through the IBKR connection.

    TWS answers on the API thread, so the bars reach the DataHandler from
    there; the calling thread only waits on events.
    """

    def __init__(
        self,
        data_handler: DataHandler,
        ib_client: IBClient,
        instrument: Instrument,
        duration: str,
        bar_size: str,
        keep_up_to_date: bool,
        end_date_time: str = "",
        history_timeout_seconds: float = 120.0,
    ):
        """`duration` and `bar_size` are IBKR strings, e.g. "2 W" and "1 min".

        `end_date_time` is IBKR's endDateTime: "" means now; otherwise a time
        like "20261123 20:00:00 US/Eastern". With keep_up_to_date=True, TWS
        keeps streaming live updates after the history has been delivered.
        """
        super().__init__(data_handler, IbkrBarFormatter(instrument.symbol))
        self.ib_client = ib_client
        self.instrument = instrument
        self.duration = duration
        self.bar_size = bar_size
        self.keep_up_to_date = keep_up_to_date
        self.end_date_time = end_date_time
        self.history_timeout_seconds = history_timeout_seconds
        # Runs on the API thread for every bar TWS sends.
        ib_client.raw_bar_listener = self._send_to_data_handler

    def load_history(self) -> bool:
        """Ask TWS for history ending at end_date_time and wait until it has all arrived."""
        self.data_handler.clear()
        self.ib_client.historical_data_end_event.clear()
        self.ib_client.new_bar_event.clear()
        self.ib_client.reqHistoricalData(
            HISTORICAL_REQ_ID,
            self.instrument.contract,
            self.end_date_time,
            self.duration,   # durationStr
            self.bar_size,   # barSizeSetting
            "TRADES",        # whatToShow
            self.instrument.use_regular_trading_hours_only,
            1,               # formatDate: yyyymmdd HH:mm:ss
            self.keep_up_to_date,
            [],              # chartOptions
        )

        history_arrived = self.ib_client.historical_data_end_event.wait(
            timeout=self.history_timeout_seconds
        )
        if not history_arrived:
            print("Timed out waiting for historical data download.")
        return history_arrived

    def wait_for_next_bar(self, timeout_seconds: float | None = None) -> bool:
        """Block until TWS sends a live bar update. Needs keep_up_to_date=True."""
        update_arrived = self.ib_client.new_bar_event.wait(timeout=timeout_seconds)
        if update_arrived:
            self.ib_client.new_bar_event.clear()
        return update_arrived
