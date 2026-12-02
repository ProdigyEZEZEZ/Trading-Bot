# Trading Bot

Automated trading bot in Python using the native Interactive Brokers TWS API (`ibapi`) and pandas. Runs against **Trader Workstation (TWS) paper trading** on port **7497**.

## Architecture

One pipeline, shared by live trading and backtesting. Diagrams and rules: [`docs/architecture.md`](docs/architecture.md).

```
data getter → data formatter → DataHandler → DataFrame ─┬─► plot_data
(raw venue    (raw → BarPacket,  (append or              └─► strategy → risk → position sizing → create order
 data)         shared interface)  update a bar)
```

- **Data getters** fetch raw bars (live/historical from IBKR, or replayed from a saved CSV).
- **Data formatters** turn raw bars into the shared `BarPacket` interface — the only code that knows venue formats.
- **`DataHandler`** only accepts `BarPacket`s and builds/updates the OHLCV DataFrame.
- **`TradingPipeline`** takes each fresh DataFrame through plot and/or strategy → risk → sizing → order.

`main.py` (live) and `backtest.py` (replay) wire up the same stages; only the getter and the order executor differ.

### Modes

Set in `config.py`:

| Flag | Effect |
|------|--------|
| `ENABLE_PLOT` | Send the DataFrame to `plot_data` (chart window) |
| `ENABLE_STRATEGY` | Run strategy → risk → position sizing |
| `ENABLE_ORDERS` | Send the sized orders to TWS (`main.py` only) |

- `ENABLE_ORDERS` needs `ENABLE_STRATEGY`; with strategy off, orders stay off.
- With orders off, `main.py` still runs the strategy but fills are simulated locally and printed as `[orders off] simulated BUY ...` — nothing is sent to TWS.
- `backtest.py` never sends orders, whatever the flags say: its fills are always simulated.
- **`ENABLE_ORDERS` ships as `False`.** Set it to `True` when you want `main.py` to place (paper) orders.

### Threads

ibapi is entirely **asynchronous and event-driven** — there are no blocking request/response pairs. The bot uses a multithreaded design:

- **`EClient.run()`** runs on a background daemon thread.
- **Callbacks** (`EWrapper`) handle incoming data on the API thread.
- The **main thread** runs the pipeline and waits on `threading.Event` signals (e.g. `nextValidId`, historical data complete, new bar) instead of polling.
- Shared bar data is protected with a **`threading.Lock`** in `DataHandler`.

```
Main thread                          API thread (ib_client.run())
───────────                          ────────────────────────────
connect + start thread
connected_event.wait()  ───────────► nextValidId → set event
request_bars()          ───────────► historicalData → formatter → DataHandler
                                     historicalDataEnd → set event
                                     historicalDataUpdate → formatter → DataHandler → set event
get_dataframe() + pipeline
```

## Project structure

| File | Pipeline stage | Purpose |
|------|----------------|---------|
| `config.py` | — | Connection settings, instrument, mode flags, strategy/risk/sizing settings |
| `main.py` | entry point | Live loop against TWS |
| `backtest.py` | entry point | Replay a saved CSV through the same pipeline |
| `download_data.py` | entry point | Download historical bars from TWS to `data/*.csv` |
| `api/ib_client.py` | — | `IBClient(EWrapper, EClient)` — the IBKR connection: callbacks and message routing |
| `data_getters/ibkr_getter.py` | data getter | Requests historical / live bars from TWS |
| `data_getters/csv_getter.py` | data getter | Reads raw rows from a saved CSV (backtest replay) |
| `data_formatters/ibkr_formatter.py` | data formatter | Raw ibapi `BarData` → `BarPacket` |
| `data_formatters/csv_formatter.py` | data formatter | Raw CSV row → `BarPacket` |
| `core/bar_packet.py` | shared interface | `BarPacket` — the one bar shape every formatter emits |
| `core/data_handler.py` | DataHandler | Thread-safe `BarPacket` → pandas DataFrame (append / update) |
| `core/pipeline.py` | — | `TradingPipeline` — runs plot and strategy → risk → sizing → order for each DataFrame |
| `core/plot_data.py` | plot_data | `PricePlot` — charts DataFrames in the shared interface |
| `strategy/` | strategy | Indicators, rules, and the `Strategy` that combines them (default: 9/21 SMA crossover) |
| `core/risk.py` | risk | Trailing stop and time stop |
| `core/position_sizing.py` | position sizing | Percent-of-cash share count |
| `core/orders.py` | create order | IBKR market orders (`IbkrOrderExecutor`) |
| `core/simulated_orders.py` | create order | Local simulated fills (`SimulatedOrderExecutor`) — backtests and orders-off runs |
| `core/contracts.py` | — | IBKR stock / futures contracts for the instrument in `config.py` |

## Requirements

- Python 3.9+
- TWS or IB Gateway with **API enabled** (paper port **7497**)
- **ibapi API version ≥ 163** (ships with IB TWS API **10.10+**) — required for current TWS builds
- `pandas`, `matplotlib`

### Install ibapi

PyPI `pip install ibapi` is outdated (9.81, version 157) and can trigger **error 10285** with current TWS.

1. Download **API Latest** from [interactivebrokers.github.io](https://interactivebrokers.github.io/)
2. Open `source/pythonclient/` in the unzipped folder
3. Build and install:

```bash
cd source/pythonclient
python3 setup.py bdist_wheel
python3 -m pip install --upgrade dist/ibapi-*.whl
```

4. Verify:

```bash
python3 -c "from ibapi.client import MAX_CLIENT_VER; print(MAX_CLIENT_VER)"
```

Print **163** or higher.

```bash
python3 -m pip install pandas matplotlib
```

## TWS setup

1. Open TWS and log into your **paper trading** account.
2. Go to **Edit → Global Configuration → API → Settings**.
3. Enable **"ActiveX and Socket Clients"**.
4. Confirm socket port is **7497** (default for paper).

## Run

Use `python3` (macOS has no `python` command by default). TWS must be running for `download_data.py` and `main.py`; `backtest.py` works offline.

### Download historical bars

```bash
python3 download_data.py "1 D" "1 min"
```

Arguments are the IBKR duration and bar size. Saves to `data/<symbol>_<barsize>.csv`, e.g. `data/msft_1min.csv`, for the instrument selected in `config.py`.

### Backtest a saved CSV

```bash
python3 backtest.py data/msft_1min.csv
```

Replays the file bar by bar through the pipeline, prints the results, then opens the chart if `ENABLE_PLOT` is on (close the window to exit). With `ENABLE_STRATEGY` off it only charts the data.

```
Loaded 390 bars from data/msft_1min.csv
Modes: plot=on, strategy=on, orders=simulated (a backtest never sends orders)
risk management: trailing stop percentage = 0.05 max hold bars = 100
============================================================
Signals fired:       22
...
```

### Plot a stock against a Kalshi market (market data only)

No Kalshi account or API key needed for public candles.

```bash
python3 plot_kalshi.py data/nvda_1day.csv
```

Fetches the YES-price candles of the Kalshi market set in `config.py` (`KALSHI_SERIES_TICKER`, `KALSHI_MARKET_TICKER`, `KALSHI_CANDLE_PERIOD_MINUTES`) and charts them with the stock CSV: stock price on the left axis, Kalshi YES price on the right. The default is `KXJENSENOUT-26` ("Will the CEO of NVIDIA Corporation leave in 2026?").

The stock CSV should cover the same dates as the Kalshi market, or the two lines will not overlap on the chart.

### Live loop

```bash
python3 main.py
```

Loads one day of warm-up bars, then processes every live bar update. Stop with Ctrl-C.

```
Modes: plot=on, strategy=on, orders=off
Account cash: $...
Historical data download complete | reqId=1 | ...
Warm-up complete. 2340 bars loaded. Entering live loop for MSFT.
```

## Strategy

Simple **moving average crossover** (trend-following):
(This is the default strategy for testing purposes only)
- 9-period SMA (fast) and 21-period SMA (slow) on `Close`
- **BUY** when the 9 crosses above the 21
- **SELL** when the 9 crosses below the 21
- **HOLD** otherwise

Add a rule function to `strategy/strategies.py`, register it in `STRATEGY_RULES`, and select it with `STRATEGY_NAME` in `config.py`.

Indicators (`strategy/indicators.py`) and rules (`strategy/strategies.py`) are separate, and `strategy/engine.py` combines them, so either can be swapped independently.

## API reference

- [IBKR Campus — TWS API](https://www.interactivebrokers.com/campus/ibkr-api-page/trader-workstation-api/)
- [TWS API class reference](https://interactivebrokers.github.io/tws-api/)

## Disclaimer

For educational and paper-trading use only. Not financial advice.
