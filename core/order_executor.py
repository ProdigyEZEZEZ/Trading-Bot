"""Create-order stage: the interface every order executor implements."""

from abc import ABC, abstractmethod


class OrderExecutor(ABC):
    """What the pipeline needs from any venue or simulator to place orders.

    See core/orders.py (IBKR) and core/simulated_orders.py (no venue).
    """

    @property
    @abstractmethod
    def available_cash(self) -> float | None:
        """Cash that can be spent right now, or None if it is not known yet."""

    @abstractmethod
    def buy(self, shares: int, price: float) -> bool:
        """Buy `shares` at about `price`. Returns True if the order went ahead."""

    @abstractmethod
    def sell(self, shares: int, price: float) -> bool:
        """Sell `shares` at about `price`. Returns True if the order went ahead."""
