"""Download historical bars from a data source and save them as data/<symbol>_<barsize>.csv.

    python3 download_data.py "1 D" "1 min"
    python3 download_data.py "2 W" "1 min" --symbol NVDA
    python3 download_data.py "2 W" "1 min" --symbol KXNVDACEO-29JAN-JENS --source kalshi

Every source takes the same arguments and writes the same CSV layout, so
backtest.py and plot_csv.py read the files without knowing where they came from.
"""

import argparse
from pathlib import Path

import pandas as pd

import config
from api.ib_client import connect_ib_client
from core.contracts import create_configured_instrument
from core.data_handler import DataHandler
from data_getters.bar_getter import BarGetter
from data_getters.ibkr_getter import IbkrBarGetter
from data_getters.kalshi_getter import KalshiBarGetter

OUTPUT_DIR = Path("data")


def ibkr_end_date_time(value: str) -> str:
    """Turn a CLI time into IBKR endDateTime, e.g. '2026-11-23 20:00' -> '... US/Eastern'."""
    return pd.Timestamp(value).strftime("%Y%m%d %H:%M:%S") + " US/Eastern"


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download historical bars to data/*.csv")
    parser.add_argument("duration", nargs="?", default="1 D", help='how far back from now, e.g. "2 W"')
    parser.add_argument("bar_size", nargs="?", default="1 min", help='e.g. "1 min", "1 hour", "1 day"')
    parser.add_argument(
        "--source",
        choices=("ibkr", "kalshi"),
        default="ibkr",
        help="where to download from (default: ibkr)",
    )
    parser.add_argument(
        "--symbol",
        default=None,
        help="IBKR stock symbol (default: config.TARGET_TICKERS[0]) or Kalshi market ticker",
    )
    parser.add_argument(
        "--extended-hours",
        action="store_true",
        help="IBKR only: include premarket and after-hours bars (default: regular hours only)",
    )
    parser.add_argument(
        "--end",
        type=ibkr_end_date_time,
        default="",
        help='IBKR only: end of the history window as US/Eastern, e.g. "2026-11-23 20:00" (default: now)',
    )
    arguments = parser.parse_args()
    if arguments.source == "kalshi" and arguments.symbol is None:
        parser.error("--source kalshi needs --symbol <Kalshi market ticker>")
    if arguments.source == "kalshi" and arguments.extended_hours:
        parser.error("--extended-hours only applies to --source ibkr")
    if arguments.source == "kalshi" and arguments.end:
        parser.error("--end only applies to --source ibkr")
    return arguments


def save_history(bar_getter: BarGetter, data_handler: DataHandler, bar_size: str) -> None:
    """DATA GETTER -> DATA FORMATTER -> DATA HANDLER, then save the DataFrame.

    Works the same for every source because it only uses the BarGetter interface.
    """
    if not bar_getter.load_history():
        return

    price_dataframe = data_handler.get_dataframe()
    if price_dataframe.empty:
        print(
            f"No {bar_size} bars came back for {bar_getter.symbol}, so nothing was saved. "
            "A longer duration may reach further back."
        )
        return

    OUTPUT_DIR.mkdir(exist_ok=True)
    sanitized_bar_size = bar_size.replace(" ", "")
    output_path = OUTPUT_DIR / f"{bar_getter.symbol.lower()}_{sanitized_bar_size}.csv"
    price_dataframe.to_csv(output_path)
    print(f"Saved {len(price_dataframe)} bars of {bar_getter.symbol} ({bar_size}) to {output_path}")


def main() -> None:
    arguments = parse_arguments()
    data_handler = DataHandler()

    if arguments.source == "kalshi":
        bar_getter = KalshiBarGetter(
            data_handler, arguments.symbol, arguments.duration, arguments.bar_size
        )
        save_history(bar_getter, data_handler, arguments.bar_size)
        return

    ib_client = connect_ib_client(config.TWS_HOST, config.TWS_PORT, config.DOWNLOAD_CLIENT_ID)
    if ib_client is None:
        return

    instrument = create_configured_instrument(
        config.DOWNLOAD_INSTRUMENT,
        stock_symbol=arguments.symbol,
        include_extended_hours=arguments.extended_hours,
    )
    bar_getter = IbkrBarGetter(
        data_handler,
        ib_client,
        instrument,
        arguments.duration,
        arguments.bar_size,
        keep_up_to_date=False,
        end_date_time=arguments.end,
    )
    save_history(bar_getter, data_handler, arguments.bar_size)
    ib_client.disconnect()


if __name__ == "__main__":
    main()
