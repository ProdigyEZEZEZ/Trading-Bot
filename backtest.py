import sys
from pathlib import Path

import config
from core.data_handler import DataHandler
from core.pipeline import TradingPipeline
from core.simulated_orders import SimulatedOrderExecutor
from data_getters.csv_getter import CsvBarGetter
from strategy.engine import Strategy


def summarize_results(
    trade_log: list[dict],
    starting_cash: float,
    final_cash: float,
    open_position_shares: int,
    final_close: float,
) -> dict:
    final_equity = final_cash + open_position_shares * final_close

    completed_trades = [trade for trade in trade_log if trade["pnl"] is not None]
    winning_trades = [trade for trade in completed_trades if trade["pnl"] > 0]
    win_rate = len(winning_trades) / len(completed_trades) if completed_trades else 0.0
    total_return = (final_equity - starting_cash) / starting_cash

    return {
        "num_signals": len(trade_log),
        "num_completed_trades": len(completed_trades),
        "win_rate": win_rate,
        "starting_cash": starting_cash,
        "final_equity": final_equity,
        "total_return": total_return,
        "open_position_shares": open_position_shares,
        "trade_log": trade_log,
    }


def print_results(results: dict) -> None:
    print("=" * 60)
    print(f"Signals fired:       {results['num_signals']}")
    print(f"Completed trades:    {results['num_completed_trades']}")
    print(f"Win rate:            {results['win_rate']:.1%}")
    print(f"Starting cash:       ${results['starting_cash']:,.2f}")
    print(f"Final equity:        ${results['final_equity']:,.2f}")
    print(f"Total return:        {results['total_return']:+.2%}")
    print(f"Open position:       {results['open_position_shares']} shares")
    print("=" * 60)

    if results["trade_log"]:
        print("\nTrade log (last 10):")
        for trade in results["trade_log"][-10:]:
            pnl_str = f"pnl=${trade['pnl']:+,.2f}" if trade["pnl"] is not None else "pnl=—"
            print(f"  {trade['time']} | {trade['action']:4} @ ${trade['price']:.2f} x{trade['shares']} | {pnl_str}")


def main() -> None:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/historical.csv")

    # DATA GETTER — a saved CSV, replayed one bar at a time as if it were a live feed.
    data_handler = DataHandler()
    bar_getter = CsvBarGetter(data_handler, csv_path, replay_bar_by_bar=True)
    if not bar_getter.load_history():
        return
    symbol = bar_getter.symbol
    print(f"Loaded {bar_getter.unsent_bar_count} bars from {csv_path}")
    print(
        f"Modes: plot={'on' if config.ENABLE_PLOT else 'off'}, "
        f"strategy={'on' if config.ENABLE_STRATEGY else 'off'}, "
        "orders=simulated (a backtest never sends orders)"
    )

    if bar_getter.unsent_bar_count == 0:
        print("No bars to replay.")
        return
    if not config.ENABLE_PLOT and not config.ENABLE_STRATEGY:
        print("Nothing to do: ENABLE_PLOT and ENABLE_STRATEGY are both off in config.py.")
        return

    strategy = None
    order_executor = None
    warmup_bar_count = 0
    if config.ENABLE_STRATEGY:
        print("risk management: trailing stop percentage =", config.TRAILING_STOP_PCT, "max hold bars =", config.MAX_HOLD_BARS)
        strategy = Strategy(config.STRATEGY_NAME)
        order_executor = SimulatedOrderExecutor(starting_cash=config.STARTING_CASH, symbol=symbol)
        # Skip warm-up bars where the strategy can't produce a real signal.
        warmup_bar_count = strategy.LONG_WINDOW + 1

    price_plot = None
    if config.ENABLE_PLOT:
        from core.plot_data import PricePlot

        price_plot = PricePlot(title=f"{symbol} — backtest replay of {csv_path}")

    pipeline = TradingPipeline(
        symbol=symbol,
        strategy=strategy,
        order_executor=order_executor,
        price_plot=price_plot,
        position_size_pct=config.POSITION_SIZE_PCT,
        trailing_stop_pct=config.TRAILING_STOP_PCT,
        max_hold_bars=config.MAX_HOLD_BARS,
        warmup_bar_count=warmup_bar_count,
    )

    # Same loop as live: wait for the next bar (the getter sends it through the
    # DATA FORMATTER into the DATA HANDLER), then
    # DATA HANDLER -> plot / strategy -> risk -> sizing -> order
    while bar_getter.wait_for_next_bar():
        pipeline.process(data_handler.get_dataframe())

    if config.ENABLE_STRATEGY:
        final_dataframe = data_handler.get_dataframe()
        open_position_shares = (
            pipeline.position_state.shares if pipeline.position_state is not None else 0
        )
        results = summarize_results(
            trade_log=pipeline.trade_log,
            starting_cash=config.STARTING_CASH,
            final_cash=order_executor.cash_balance,
            open_position_shares=open_position_shares,
            final_close=float(final_dataframe["Close"].iloc[-1]),
        )
        print_results(results)

    if price_plot is not None:
        price_plot.show()


if __name__ == "__main__":
    main()
