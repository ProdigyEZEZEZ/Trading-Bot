import threading

from ibapi.client import EClient, MAX_CLIENT_VER
from ibapi.common import BarData
from ibapi.wrapper import EWrapper

from core.data_handler import DataHandler

MIN_API_VERSION_FOR_FRACTIONAL_SIZES = 163


def warn_if_ibapi_too_old() -> None:
    """TWS 10.10+ needs API >= 163 for fractional-size market data."""
    if MAX_CLIENT_VER >= MIN_API_VERSION_FOR_FRACTIONAL_SIZES:
        return
    print(
        f"WARNING: installed ibapi MAX_CLIENT_VER={MAX_CLIENT_VER} "
        f"(need >= {MIN_API_VERSION_FOR_FRACTIONAL_SIZES}). "
        "Some TWS requests may fail with error 10285.\n"
        "Fix: install IB's official API 10.10+ from "
        "https://interactivebrokers.github.io/ (pythonclient wheel)."
    )


class IBClient(EWrapper, EClient):
    """IB API client: connection callbacks and message routing only."""

    def __init__(self):
        warn_if_ibapi_too_old()
        EClient.__init__(self, self)
        self.next_order_id = None
        self.connected_event = threading.Event()
        self.data_handler = DataHandler()
        self.historical_data_end_event = threading.Event()
        self.new_bar_event = threading.Event()
        self.available_cash: float | None = None
        self.account_summary_event = threading.Event()

    def error(
        self,
        reqId: int,
        errorTime: int,
        errorCode: int,
        errorString: str,
        advancedOrderRejectJson: str = "",
    ):
        # ibapi 10.x+ added errorTime as 2nd arg; 2104/2106/2158 are informational only.
        if errorCode in (2104, 2106, 2158):
            return

        message = f"API Error | reqId={reqId} | code={errorCode} | {errorString}"
        if errorCode == 10285:
            message += (
                f"  ← upgrade ibapi to API {MIN_API_VERSION_FOR_FRACTIONAL_SIZES}+ "
                "(see README)"
            )
        elif errorCode == 162:
            message += "  ← no historical data for this bar size/contract (try coarser bars)"
        elif errorCode in (200, 354, 10186, 10090):
            message += "  ← contract or market-data subscription issue"
        elif errorCode == 326:
            message += "  ← client ID already in use; change LIVE_CLIENT_ID or DOWNLOAD_CLIENT_ID"
        print(message)

    def accountSummary(self, reqId: int, account: str, tag: str, value: str, currency: str):
        if tag == "TotalCashValue":
            try:
                self.available_cash = float(value)
            except ValueError:
                return
            self.account_summary_event.set()

    def accountSummaryEnd(self, reqId: int):
        # Unblock waiters even if the requested tag never arrived.
        self.account_summary_event.set()

    def nextValidId(self, orderId: int):
        self.next_order_id = orderId
        self.connected_event.set()

    def historicalData(self, reqId: int, bar: BarData):
        self.data_handler.add_bar(bar)

    def historicalDataEnd(self, reqId: int, start: str, end: str):
        print(f"Historical data download complete | reqId={reqId} | {start} -> {end}")
        self.historical_data_end_event.set()

    def historicalDataUpdate(self, reqId: int, bar: BarData):
        # Fired only when reqHistoricalData was called with keepUpToDate=True.
        self.data_handler.add_or_update_bar(bar)
        self.new_bar_event.set()

    def orderStatus(self, orderId, status, filled, remaining, avgFillPrice,
                    permId, parentId, lastFillPrice, clientId, whyHeld, mktCapPrice):
        print(
            f"Order {orderId} | status={status} | filled={filled} | "
            f"remaining={remaining} | avgFillPrice={avgFillPrice}"
        )

    def openOrder(self, orderId, contract, order, orderState):
        print(f"Open order {orderId} | {contract.symbol} {order.action} {order.totalQuantity} {order.orderType}")

    def execDetails(self, reqId, contract, execution):
        print(f"Exec | {contract.symbol} | {execution.side} {execution.shares} @ {execution.price}")
