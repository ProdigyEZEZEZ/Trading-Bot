TWS_HOST = "127.0.0.1"
TWS_PORT = 7497

# Each script that connects to TWS needs a unique client ID (same host/port).
LIVE_CLIENT_ID = 1       # main.py — live paper trading
DOWNLOAD_CLIENT_ID = 2   # download_data.py — one-shot historical download

TARGET_TICKERS = ["MSFT", "GOOGL", "NVDA", "META"]

# Futures — copy from TWS → Find Contract.
FUTURES_SYMBOL = "ZC"
FUTURES_EXCHANGE = "CBOT"
FUTURES_CONTRACT_MONTH = "202607"

# "stock" or "future" for each script.
LIVE_INSTRUMENT = "stock"
DOWNLOAD_INSTRUMENT = "stock"

# Pipeline modes — which stages run after DataHandler (see docs/architecture.md).
#   ENABLE_PLOT      send the DataFrame to plot_data (chart window)
#   ENABLE_STRATEGY  run strategy -> risk -> position sizing
#   ENABLE_ORDERS    send the sized orders to the broker (main.py only)
# ENABLE_ORDERS needs ENABLE_STRATEGY; with strategy off, orders stay off.
# With orders off, main.py simulates fills locally and sends nothing to TWS.
# backtest.py never sends orders: its fills are always simulated.
ENABLE_PLOT = True
ENABLE_STRATEGY = True
ENABLE_ORDERS = False

# Active strategy — must be a key in strategy.strategies.STRATEGY_RULES.
STRATEGY_NAME = "sma_crossover"

# Position sizing — fraction of available cash to deploy per trade.
# Common rule of thumb for a single-asset long-only bot is 0.90–1.00.
# Drop it lower (e.g. 0.50) to keep dry powder for slippage, fees, or other trades.
POSITION_SIZE_PCT = 0.95

# Starting equity used by backtest.py only (live uses the real TWS account).
STARTING_CASH = 100_000.0

# Risk management — applied to every open position in both backtest and live.
TRAILING_STOP_PCT = 0.05   # close the position if price falls this far from its peak
MAX_HOLD_BARS = 100        # close the position after this many completed bars

# Kalshi market plotted by plot_kalshi.py (market data only: no account, no orders).
# KXJENSENOUT-26 = "Will the CEO of NVIDIA Corporation leave in 2026?"
KALSHI_SERIES_TICKER = "KXJENSENOUT"
KALSHI_MARKET_TICKER = "KXJENSENOUT-26"
# Kalshi candle size in minutes: 1, 60, or 1440 (one day).
KALSHI_CANDLE_PERIOD_MINUTES = 1440
