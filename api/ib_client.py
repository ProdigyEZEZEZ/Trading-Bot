import threading
from typing import Callable

from ibapi.client import EClient, MAX_CLIENT_VER
from ibapi.common import BarData
from ibapi.wrapper import EWrapper

MIN_API_VERSION_FOR_FRACTIONAL_SIZES = 163

# Called on the API thread with (raw_bar, is_update) for every bar TWS sends.
RawBarListener = Callable[[BarData, bool], None]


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
        # Set by the data getter. Raw bars are handed over untouched; the
        # connection itself never formats or stores market data.
        self.raw_bar_listener: RawBarListener | None = None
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

    def _forward_raw_bar(self, bar: BarData, is_update: bool) -> None:
        if self.raw_bar_listener is not None:
            self.raw_bar_listener(bar, is_update)

    def historicalData(self, reqId: int, bar: BarData):
        self._forward_raw_bar(bar, is_update=False)

    def historicalDataEnd(self, reqId: int, start: str, end: str):
        print(f"Historical data download complete | reqId={reqId} | {start} -> {end}")
        self.historical_data_end_event.set()

    def historicalDataUpdate(self, reqId: int, bar: BarData):
        # Fired only when reqHistoricalData was called with keepUpToDate=True.
        # Forward first so the bar is stored before the main thread is woken.
        self._forward_raw_bar(bar, is_update=True)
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


def connect_ib_client(
    host: str,
    port: int,
    client_id: int,
    timeout_seconds: float = 10,
) -> IBClient | None:
    """Connect to TWS and run the ibapi message loop on a background thread.

    Returns the client once the handshake completes (nextValidId received),
    or None if TWS did not respond in time.
    """
    ib_client = IBClient()
    ib_client.connect(host, port, client_id)
    threading.Thread(target=ib_client.run, daemon=True).start()

    # Wait for the handshake to complete (nextValidId sets this) before sending
    # requests, rather than guessing with a fixed sleep.
    if not ib_client.connected_event.wait(timeout=timeout_seconds):
        print("Timed out waiting for TWS connection (nextValidId not received).")
        ib_client.disconnect()
        return None
    return ib_client
