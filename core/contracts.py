from dataclasses import dataclass

from ibapi.contract import Contract

import config


@dataclass(frozen=True)
class Instrument:
    """The IBKR instrument a script works on, as selected in config.py."""

    symbol: str
    contract: Contract
    use_regular_trading_hours_only: int  # reqHistoricalData useRTH: 1 = regular hours only


def create_configured_instrument(
    instrument_type: str,
    stock_symbol: str | None = None,
    include_extended_hours: bool = False,
) -> Instrument:
    """Build the instrument for "future" or "stock".

    For stocks, `stock_symbol` overrides config.TARGET_TICKERS[0] when given.
    Regular-hours-only is the default for stocks; pass
    include_extended_hours=True to include premarket and after-hours bars
    (IBKR useRTH=0). Futures always include all sessions.
    """
    if instrument_type == "future":
        return Instrument(
            symbol=config.FUTURES_SYMBOL,
            contract=create_future_contract(
                config.FUTURES_SYMBOL,
                config.FUTURES_EXCHANGE,
                config.FUTURES_CONTRACT_MONTH,
            ),
            use_regular_trading_hours_only=0,
        )

    symbol = stock_symbol or config.TARGET_TICKERS[0]
    return Instrument(
        symbol=symbol.upper(),
        contract=create_us_stock(symbol),
        use_regular_trading_hours_only=0 if include_extended_hours else 1,
    )


def create_us_stock(symbol: str) -> Contract:
    """Build a Smart-routed US stock contract for the given ticker symbol."""
    contract = Contract()
    contract.symbol = symbol.upper()
    contract.secType = "STK"
    contract.exchange = "SMART"
    contract.primaryExchange = "NASDAQ"
    contract.currency = "USD"
    return contract


def create_future_contract(
    symbol: str,
    exchange: str,
    contract_month: str,
) -> Contract:
    """Build a futures contract. `contract_month` is YYYYMM from TWS → Find Contract."""
    contract = Contract()
    contract.symbol = symbol.upper()
    contract.secType = "FUT"
    contract.exchange = exchange
    contract.currency = "USD"
    contract.lastTradeDateOrContractMonth = contract_month
    return contract
