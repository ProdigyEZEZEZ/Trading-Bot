"""Create-order stage without a venue: fills are simulated locally.

Used by every backtest, and by the live loop when ENABLE_ORDERS is off, so
strategy, risk, and sizing can run without anything being sent to a broker.
"""

from core.order_executor import OrderExecutor


class SimulatedOrderExecutor(OrderExecutor):
    """Fills every order immediately at the given price and tracks cash.

    No commissions or slippage. Nothing here can reach a broker.
    """

    def __init__(self, starting_cash: float, symbol: str = "", print_fills: bool = False):
        self.cash_balance = starting_cash
        self.symbol = symbol
        self.print_fills = print_fills

    @property
    def available_cash(self) -> float:
        return self.cash_balance

    def buy(self, shares: int, price: float) -> bool:
        self.cash_balance -= shares * price
        if self.print_fills:
            print(
                f"[orders off] simulated BUY {shares} {self.symbol} @ ${price:.2f} "
                f"(simulated cash=${self.cash_balance:,.2f})"
            )
        return True

    def sell(self, shares: int, price: float) -> bool:
        self.cash_balance += shares * price
        if self.print_fills:
            print(
                f"[orders off] simulated SELL {shares} {self.symbol} @ ${price:.2f} "
                f"(simulated cash=${self.cash_balance:,.2f})"
            )
        return True
