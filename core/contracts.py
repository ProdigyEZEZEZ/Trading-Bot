from ibapi.contract import Contract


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
