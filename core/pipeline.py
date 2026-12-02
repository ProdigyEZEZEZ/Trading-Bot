"""The shared pipeline downstream of DataHandler.

Every time DataHandler has a fresh DataFrame, the live loop (main.py) and the
backtest (backtest.py) both hand it to TradingPipeline.process, which runs:

    plot_data                                   (if a plot was supplied)
    Strategy -> Risk -> Position sizing -> Create order   (if a strategy was supplied)

Leaving the plot or the strategy out is how ENABLE_PLOT / ENABLE_STRATEGY
switch those stages off. Whether an order reaches a venue depends on which
order executor is supplied (see core/orders.py and core/simulated_orders.py).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

import pandas as pd

from core.position_sizing import calculate_shares
from core.risk import PositionState, check_risk_stops

if TYPE_CHECKING:
    from core.plot_data import PricePlot
    from strategy.engine import Strategy


class OrderExecutor(Protocol):
    """Create-order stage: what the pipeline needs from any venue or simulator."""

    @property
    def available_cash(self) -> float | None: ...

    def buy(self, shares: int, price: float) -> bool: ...

    def sell(self, shares: int, price: float) -> bool: ...


class TradingPipeline:
    """Runs one DataFrame through plot and/or strategy -> risk -> sizing -> order.

    Long-only, one position at a time, sized as a percent of available cash.
    """

    def __init__(
        self,
        symbol: str,
        strategy: Strategy | None,
        order_executor: OrderExecutor | None,
        price_plot: PricePlot | None,
        position_size_pct: float,
        trailing_stop_pct: float,
        max_hold_bars: int,
        warmup_bar_count: int = 0,
        print_events: bool = False,
    ):
        if strategy is not None and order_executor is None:
            raise ValueError("A strategy needs an order executor (simulated or real).")

        self.symbol = symbol
        self.strategy = strategy
        self.order_executor = order_executor
        self.price_plot = price_plot
        self.position_size_pct = position_size_pct
        self.trailing_stop_pct = trailing_stop_pct
        self.max_hold_bars = max_hold_bars
        # The trading path is skipped until the DataFrame has more rows than this.
        self.warmup_bar_count = warmup_bar_count
        # Live runs print each event as it happens; backtests report from trade_log.
        self.print_events = print_events

        self.position_state: PositionState | None = None
        self.trade_log: list[dict] = []
        self._last_seen_bar_time = None

    def process(self, price_dataframe: pd.DataFrame) -> None:
        """Run the latest DataFrame through every enabled stage."""
        if price_dataframe.empty:
            return

        if self.price_plot is not None:
            self.price_plot.update(self.symbol, price_dataframe)

        if self.strategy is not None and len(price_dataframe) > self.warmup_bar_count:
            self._run_trading_path(price_dataframe)

    def _run_trading_path(self, price_dataframe: pd.DataFrame) -> None:
        current_bar_time = price_dataframe.index[-1]
        is_new_bar = current_bar_time != self._last_seen_bar_time
        self._last_seen_bar_time = current_bar_time
        current_close = float(price_dataframe["Close"].iloc[-1])

        # STRATEGY — what does the rule want to do on this bar?
        signal = self.strategy.generate_signals(price_dataframe)

        # RISK — stops have priority over the signal: if one fires, flatten the
        # position and ignore whatever the strategy asked for on this bar.
        stop_reason = self._check_risk(current_close, is_new_bar)
        if stop_reason is not None:
            if self.print_events:
                print(f"{stop_reason} fired for {self.symbol} @ ${current_close:.2f}")
            self._close_position(stop_reason, current_bar_time, current_close)
            return

        if signal == "BUY" and self.position_state is None:
            self._open_position(current_bar_time, current_close)
        elif signal == "SELL" and self.position_state is not None:
            self._close_position("SELL", current_bar_time, current_close)

    def _check_risk(self, current_close: float, is_new_bar: bool) -> str | None:
        """Return the stop that fires on this bar for the open position, or None."""
        if self.position_state is None:
            return None

        # Tick bars_held only on completed bars so mid-bar updates from a live
        # feed don't burn through max_hold_bars.
        if is_new_bar:
            self.position_state.tick()
        self.position_state.update_trailing_high(current_close)

        return check_risk_stops(
            position_state=self.position_state,
            current_price=current_close,
            trailing_stop_pct=self.trailing_stop_pct,
            max_hold_bars=self.max_hold_bars,
        )

    def _open_position(self, bar_time, current_close: float) -> None:
        available_cash = self.order_executor.available_cash
        if available_cash is None:
            return

        # POSITION SIZING
        shares = calculate_shares(available_cash, current_close, self.position_size_pct)
        if shares <= 0:
            if self.print_events:
                print(
                    f"Skip BUY {self.symbol}: cash=${available_cash:.2f} "
                    f"@ ${current_close:.2f} would size 0 shares"
                )
            return

        # CREATE ORDER
        if not self.order_executor.buy(shares, current_close):
            return

        self.position_state = PositionState(
            shares=shares,
            entry_price=current_close,
            highest_price_since_entry=current_close,
        )
        self.trade_log.append({
            "time": bar_time,
            "action": "BUY",
            "price": current_close,
            "shares": shares,
            "pnl": None,
        })

    def _close_position(self, action: str, bar_time, current_close: float) -> None:
        """Sell the whole position. `action` is "SELL" or the stop that fired."""
        position_state = self.position_state

        # CREATE ORDER
        if not self.order_executor.sell(position_state.shares, current_close):
            return

        self.trade_log.append({
            "time": bar_time,
            "action": action,
            "price": current_close,
            "shares": position_state.shares,
            "pnl": position_state.realized_pnl_at(current_close),
        })
        self.position_state = None
