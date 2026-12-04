from ibapi.order import Order

from core.order_executor import OrderExecutor


def create_market_order(action: str, quantity: float) -> Order:
    """Build a simple market order. `action` must be 'BUY' or 'SELL'."""
    action = action.upper()
    if action not in ("BUY", "SELL"):
        raise ValueError(f"action must be 'BUY' or 'SELL', got {action!r}")

    order = Order()
    order.action = action
    order.orderType = "MKT"
    order.totalQuantity = quantity

    # ibapi 9.x defaults these to True, but TWS rejects them with error 10268.
    # Disable to keep orders compatible with current TWS builds.
    order.eTradeOnly = False
    order.firmQuoteOnly = False

    return order


class IbkrOrderExecutor(OrderExecutor):
    """Create-order stage for IBKR: sends real market orders through TWS.

    Only used when ENABLE_ORDERS is on. See core/simulated_orders.py for the
    executor that never contacts a venue.
    """

    def __init__(self, ib_client, contract, symbol: str):
        self.ib_client = ib_client
        self.contract = contract
        self.symbol = symbol

    @property
    def available_cash(self) -> float | None:
        return self.ib_client.available_cash

    def buy(self, shares: int, price: float) -> bool:
        """Submit a market BUY. Returns True once the order has been sent."""
        if self.ib_client.next_order_id is None:
            return False

        order = create_market_order("BUY", shares)
        order_id = self.ib_client.next_order_id
        self.ib_client.next_order_id += 1
        print(
            f"Placing BUY {shares} {self.symbol} @~${price:.2f} "
            f"(cash=${self.ib_client.available_cash:.2f}) | orderId={order_id}"
        )
        self.ib_client.placeOrder(order_id, self.contract, order)

        # Optimistic local decrement so back-to-back signals don't over-allocate.
        # TWS will push the authoritative balance via the account-summary feed.
        self.ib_client.available_cash -= shares * price
        return True

    def sell(self, shares: int, price: float) -> bool:
        """Submit a market SELL that closes out `shares`. Returns True once sent."""
        if self.ib_client.next_order_id is None or shares <= 0:
            return False

        order = create_market_order("SELL", shares)
        order_id = self.ib_client.next_order_id
        self.ib_client.next_order_id += 1
        print(f"Placing SELL {shares} {self.symbol} @~${price:.2f} | orderId={order_id}")
        self.ib_client.placeOrder(order_id, self.contract, order)

        if self.ib_client.available_cash is not None:
            self.ib_client.available_cash += shares * price
        return True
