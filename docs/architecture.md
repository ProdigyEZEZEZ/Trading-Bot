# Architecture plan

Single pipeline. Every source emits raw data; a formatter turns it into one shared interface; `DataHandler` builds/updates the DataFrame; then we optionally plot and/or run strategy → risk → sizing → order.

Modes control whether strategy and/or orders run, so testing can plot without trading.

## Pipeline

```mermaid
flowchart TD
  getters[Data getters<br/>live or historical<br/>IBKR / Kalshi / Tiger]
  formatter[Data formatter<br/>raw → shared interface]
  handler[DataHandler<br/>new bar → append<br/>update → replace last]
  frame[OHLCV DataFrame]

  plot[plot_data<br/>update / overlay charts]
  strategy[Strategy]
  risk[Risk]
  sizing[Position sizing]
  orders[Create order<br/>IBKR / Kalshi / Tiger]

  getters --> formatter
  formatter -->|BarPacket / shared interface| handler
  handler --> frame
  frame --> plot
  frame --> strategy
  strategy --> risk
  risk --> sizing
  sizing --> orders
```

### Steps

1. **Data getters** — pull raw live or historical data from a venue.
2. **Data formatter** — map raw venue payloads into the shared interface (`BarPacket`: OHLCV + whether this is a new bar or an update).
3. **DataHandler** — if new bar, append; if update, replace the matching/latest row; expose a pandas DataFrame.
4. **Always can go to `plot_data`** — refresh overlays from the DataFrame.
5. **Trading path** — Strategy → Risk → Position sizing → Create order (only if enabled).

## Modes (testing vs trading)

| Flag | Effect |
|------|--------|
| `ENABLE_PLOT` | Pass DataFrame to `plot_data` |
| `ENABLE_STRATEGY` | Run strategy → risk → sizing |
| `ENABLE_ORDERS` | Send sized intent to create-order / venue |

Useful combos:

- **Plot only (safe testing):** `ENABLE_PLOT=on`, `ENABLE_STRATEGY=off`, `ENABLE_ORDERS=off`
- **Paper signals, no orders:** `ENABLE_PLOT=on`, `ENABLE_STRATEGY=on`, `ENABLE_ORDERS=off`
- **Full live / paper trade:** all on

`ENABLE_ORDERS` requires `ENABLE_STRATEGY`. If strategy is off, orders stay off.

How the flags behave in the code (`config.py`):

- **Strategy on, orders off (`main.py`):** strategy → risk → sizing still run, but the create-order stage is the local simulator. It prints `[orders off] simulated BUY ...` and sends nothing to the venue.
- **`backtest.py`:** never sends orders, whatever `ENABLE_ORDERS` says. Fills are always simulated.
- **Strategy off:** `main.py` does not request the account balance or size anything; it only feeds `plot_data`.
- `ENABLE_ORDERS` ships as `False`.

## Sequence — one bar / update

```mermaid
sequenceDiagram
  autonumber
  participant Getter as Data getter
  participant Fmt as Data formatter
  participant DH as DataHandler
  participant Plot as plot_data
  participant Strat as Strategy
  participant Risk as Risk
  participant Size as Position sizing
  participant Order as Create order

  Getter->>Fmt: raw venue data
  Fmt->>DH: shared interface<br/>(new bar or update)
  alt new bar
    DH->>DH: append row
  else update
    DH->>DH: replace matching / latest row
  end
  DH-->>Getter: DataFrame ready

  opt ENABLE_PLOT
    Note over Plot: update charts from DataFrame
    DH->>Plot: price_dataframe
  end

  opt ENABLE_STRATEGY
    DH->>Strat: price_dataframe
    Strat->>Risk: signal
    Risk->>Size: allowed signal / flatten
    Size->>Size: quantity
    opt ENABLE_ORDERS
      Size->>Order: order intent
      Order->>Order: route to IBKR / Kalshi / Tiger
    end
  end
```

## Shared interface (formatter output)

Not a pipeline stage with its own runtime service — the contract produced by the formatter:

| Field | Meaning |
|-------|---------|
| `time` | bar timestamp |
| `open`, `high`, `low`, `close`, `volume` | OHLCV |
| `symbol` | instrument id |
| `source` | `ibkr` / `kalshi` / `tiger` / … |
| `is_update` | `false` = new bar append; `true` = update existing bar |

`DataHandler` only understands this interface, not raw IBKR/Kalshi/Tiger payloads.

Details as implemented (`core/bar_packet.py`):

- `time` is timezone-naive: the wall-clock time the venue reported (for IBKR, the time zone name TWS appends is dropped). Venues are not yet normalised to one time zone.
- An update (`is_update = true`) replaces the latest row only if it has the same `time`; an update with a newer `time` is the start of the next bar and is appended.

## Where each piece lives

Implemented so far: IBKR (live + historical), CSV replay, and Kalshi **market data** (historical candles from the public REST API). Kalshi trading and Tiger are not built yet.

| Piece | Role | Code |
|-------|------|------|
| Data getters | Venue-specific raw fetch / stream / replay | `data_getters/bar_getter.py` (abstract `BarGetter`), `ibkr_getter.py`, `kalshi_getter.py`, `csv_getter.py` |
| Data formatter | Raw → shared interface, one formatter per source | `data_formatters/bar_formatter.py` (abstract `BarFormatter`), `ibkr_formatter.py`, `kalshi_formatter.py`, `csv_formatter.py` |
| Shared interface | `BarPacket` | `core/bar_packet.py` |
| DataHandler | Interface → DataFrame append/update | `core/data_handler.py` |
| plot_data | DataFrame → charts | `core/plot_data.py` |
| Strategy | Signal | `strategy/` |
| Risk | Stops: allow / flatten | `core/risk.py` |
| Position sizing | Quantity | `core/position_sizing.py` |
| Create order | Venue-specific send, or simulated fill | `core/order_executor.py` (abstract `OrderExecutor`), `core/orders.py` (IBKR), `core/simulated_orders.py` |
| Mode flags | `ENABLE_PLOT` / `ENABLE_STRATEGY` / `ENABLE_ORDERS` | `config.py` |

Getters, formatters and order executors each inherit one abstract class, so every source is used through the same methods: `BarGetter.load_history()` / `wait_for_next_bar()`, `BarFormatter.format_bar()`, `OrderExecutor.buy()` / `sell()`.

`core/pipeline.py` (`TradingPipeline`) is the code that walks one DataFrame through plot_data and strategy → risk → position sizing → create order. `main.py` (live) and `backtest.py` (replay) both build the stages above and feed it; `api/ib_client.py` is the IBKR connection the IBKR getter and order executor share.

Every source is saved to the same CSV layout by `download_data.py`, and `plot_csv.py` charts one saved CSV or compares several.

## Rules

1. Getters never talk to Strategy or Orders directly.
2. Formatter is the only place that knows raw venue shapes.
3. DataHandler only accepts the shared interface.
4. Plot and Strategy both consume the DataFrame; plot does not create orders.
5. Orders are behind `ENABLE_ORDERS` so testing cannot accidentally trade.
