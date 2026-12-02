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

## Planned pieces

| Piece | Role |
|-------|------|
| Data getters | Venue-specific raw fetch / stream / replay |
| Data formatter | Raw → shared interface (one formatter per venue or one module with adapters) |
| DataHandler | Interface → DataFrame append/update |
| plot_data | DataFrame → charts (IBKR vs Kalshi overlay, etc.) |
| Strategy / Risk / Sizing | Existing trading logic |
| Create order | Venue-specific send (later: IBKR / Kalshi / Tiger) |
| Mode flags | `ENABLE_PLOT` / `ENABLE_STRATEGY` / `ENABLE_ORDERS` |

## Rules

1. Getters never talk to Strategy or Orders directly.
2. Formatter is the only place that knows raw venue shapes.
3. DataHandler only accepts the shared interface.
4. Plot and Strategy both consume the DataFrame; plot does not create orders.
5. Orders are behind `ENABLE_ORDERS` so testing cannot accidentally trade.
