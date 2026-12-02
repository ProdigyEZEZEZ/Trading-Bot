"""Data getter for IBKR: historical and live bars from TWS.

Requests bars through the IBKR connection and passes every raw bar it gets
back to the IBKR formatter, then on to DataHandler. It never talks to
strategy, risk, sizing, or orders.
"""

from api.ib_client import IBClient
from core.data_handler import DataHandler
from data_formatters.ibkr_formatter import format_ibkr_bar

HISTORICAL_REQ_ID = 1


class IbkrBarGetter:
    """Raw IBKR bars -> formatter -> DataHandler, for one instrument."""

    def __init__(
        self,
        ib_client: IBClient,
        data_handler: DataHandler,
        contract,
        symbol: str,
        use_regular_trading_hours_only: int,
    ):
        self.ib_client = ib_client
        self.data_handler = data_handler
        self.contract = contract
        self.symbol = symbol
        self.use_regular_trading_hours_only = use_regular_trading_hours_only
        ib_client.raw_bar_listener = self._on_raw_bar

    def _on_raw_bar(self, raw_bar, is_update: bool) -> None:
        """Runs on the API thread for every bar TWS sends."""
        bar_packet = format_ibkr_bar(raw_bar, symbol=self.symbol, is_update=is_update)
        self.data_handler.apply_bar_packet(bar_packet)

    def request_bars(self, duration: str, bar_size: str, keep_up_to_date: bool) -> None:
        """Ask TWS for history ending now.

        With keep_up_to_date=True, TWS keeps streaming live updates to the
        latest bar after the history has been delivered.
        """
        self.data_handler.clear()
        self.ib_client.historical_data_end_event.clear()
        self.ib_client.new_bar_event.clear()
        self.ib_client.reqHistoricalData(
            HISTORICAL_REQ_ID,
            self.contract,
            "",            # endDateTime: "" means now
            duration,      # durationStr
            bar_size,      # barSizeSetting
            "TRADES",      # whatToShow
            self.use_regular_trading_hours_only,
            1,             # formatDate: yyyymmdd HH:mm:ss
            keep_up_to_date,
            [],            # chartOptions
        )

    def wait_for_history(self, timeout_seconds: float) -> bool:
        """Block until the history download finishes. False on timeout."""
        return self.ib_client.historical_data_end_event.wait(timeout=timeout_seconds)

    def wait_for_bar_update(self, timeout_seconds: float | None = None) -> bool:
        """Block until TWS sends a live bar update. False on timeout."""
        update_arrived = self.ib_client.new_bar_event.wait(timeout=timeout_seconds)
        if update_arrived:
            self.ib_client.new_bar_event.clear()
        return update_arrived
