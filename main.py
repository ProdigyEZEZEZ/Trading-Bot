import config
from api.ib_client import IBClient, connect_ib_client
from core.contracts import create_configured_instrument
from core.data_handler import DataHandler
from core.orders import IbkrOrderExecutor
from core.pipeline import TradingPipeline
from core.simulated_orders import SimulatedOrderExecutor
from data_getters.ibkr_getter import IbkrBarGetter
from strategy.engine import Strategy

ACCOUNT_SUMMARY_REQ_ID = 9001
WARMUP_DURATION = "1 D"
BAR_SIZE = "10 secs"
# How often the main thread wakes to keep the chart window responsive while it
# waits for the next bar. Only used when ENABLE_PLOT is on.
PLOT_EVENT_INTERVAL_SECONDS = 0.1


def request_available_cash(ib_client: IBClient) -> float | None:
    """Subscribe to the account cash balance and return the first value.

    TWS keeps pushing updates on this rolling subscription, so
    ib_client.available_cash stays roughly fresh during the session.
    Returns None (after printing why) if no balance arrived.
    """
    ib_client.account_summary_event.clear()
    ib_client.reqAccountSummary(ACCOUNT_SUMMARY_REQ_ID, "All", "TotalCashValue")
    if not ib_client.account_summary_event.wait(timeout=10):
        print("Timed out waiting for account summary from TWS.")
        return None

    if ib_client.available_cash is None:
        print("Account summary returned but no TotalCashValue tag was provided.")
        return None
    print(f"Account cash: ${ib_client.available_cash:,.2f}")
    return ib_client.available_cash


def main() -> None:
    plot_enabled = config.ENABLE_PLOT
    strategy_enabled = config.ENABLE_STRATEGY
    # Orders need a strategy to size them: with strategy off, orders stay off.
    orders_enabled = strategy_enabled and config.ENABLE_ORDERS
    print(
        f"Modes: plot={'on' if plot_enabled else 'off'}, "
        f"strategy={'on' if strategy_enabled else 'off'}, "
        f"orders={'ON - sending to TWS' if orders_enabled else 'off'}"
    )
    if not plot_enabled and not strategy_enabled:
        print("Nothing to do: ENABLE_PLOT and ENABLE_STRATEGY are both off in config.py.")
        return

    ib_client = connect_ib_client(config.TWS_HOST, config.TWS_PORT, config.LIVE_CLIENT_ID)
    if ib_client is None:
        return

    account_summary_subscribed = False
    try:
        instrument = create_configured_instrument(config.LIVE_INSTRUMENT)
        symbol = instrument.symbol

        strategy = None
        order_executor = None
        if strategy_enabled:
            account_summary_subscribed = True
            available_cash = request_available_cash(ib_client)
            if available_cash is None:
                return

            strategy = Strategy(config.STRATEGY_NAME)
            if orders_enabled:
                order_executor = IbkrOrderExecutor(ib_client, instrument.contract, symbol)
            else:
                # Same sizing as a real run, but fills are simulated locally.
                order_executor = SimulatedOrderExecutor(
                    starting_cash=available_cash, symbol=symbol, print_fills=True
                )

        # DATA GETTER -> DATA FORMATTER -> DATA HANDLER (runs on the API thread).
        data_handler = DataHandler()
        bar_getter = IbkrBarGetter(
            ib_client,
            data_handler,
            instrument.contract,
            symbol,
            instrument.use_regular_trading_hours_only,
        )
        # keep_up_to_date: TWS switches to live updates once history is delivered.
        bar_getter.request_bars(WARMUP_DURATION, BAR_SIZE, keep_up_to_date=True)
        if not bar_getter.wait_for_history(timeout_seconds=60):
            print("Timed out waiting for historical data download.")
            return

        initial_dataframe = data_handler.get_dataframe()
        print(f"Warm-up complete. {len(initial_dataframe)} bars loaded. Entering live loop for {symbol}.")

        price_plot = None
        if plot_enabled:
            from core.plot_data import PricePlot

            price_plot = PricePlot(title=f"{symbol} — live {BAR_SIZE} bars")
            price_plot.update(symbol, initial_dataframe)
            price_plot.draw()

        pipeline = TradingPipeline(
            symbol=symbol,
            strategy=strategy,
            order_executor=order_executor,
            price_plot=price_plot,
            position_size_pct=config.POSITION_SIZE_PCT,
            trailing_stop_pct=config.TRAILING_STOP_PCT,
            max_hold_bars=config.MAX_HOLD_BARS,
            print_events=True,
        )

        while True:
            if price_plot is None:
                bar_getter.wait_for_bar_update()
            else:
                # Same wait, but wake regularly so the chart window stays responsive.
                while not bar_getter.wait_for_bar_update(PLOT_EVENT_INTERVAL_SECONDS):
                    price_plot.process_gui_events()

            # DATA HANDLER -> plot / strategy -> risk -> sizing -> order
            pipeline.process(data_handler.get_dataframe())
            if price_plot is not None:
                price_plot.draw()
    except KeyboardInterrupt:
        print("Shutting down.")
    finally:
        if account_summary_subscribed:
            ib_client.cancelAccountSummary(ACCOUNT_SUMMARY_REQ_ID)
        ib_client.disconnect()


if __name__ == "__main__":
    main()
