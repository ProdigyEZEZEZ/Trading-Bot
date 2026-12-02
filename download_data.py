import sys
from pathlib import Path

import config
from api.ib_client import connect_ib_client
from core.contracts import create_configured_instrument
from core.data_handler import DataHandler
from data_getters.ibkr_getter import IbkrBarGetter

OUTPUT_DIR = Path("data")


def main() -> None:
    duration_str = sys.argv[1] if len(sys.argv) > 1 else "1 D"
    bar_size = sys.argv[2] if len(sys.argv) > 2 else "1 min"

    OUTPUT_DIR.mkdir(exist_ok=True)

    ib_client = connect_ib_client(config.TWS_HOST, config.TWS_PORT, config.DOWNLOAD_CLIENT_ID)
    if ib_client is None:
        return

    instrument = create_configured_instrument(config.DOWNLOAD_INSTRUMENT)

    # DATA GETTER -> DATA FORMATTER -> DATA HANDLER, then save the DataFrame.
    data_handler = DataHandler()
    bar_getter = IbkrBarGetter(
        ib_client,
        data_handler,
        instrument.contract,
        instrument.symbol,
        instrument.use_regular_trading_hours_only,
    )
    bar_getter.request_bars(duration_str, bar_size, keep_up_to_date=False)

    if not bar_getter.wait_for_history(timeout_seconds=120):
        print("Timed out waiting for historical data download.")
        ib_client.disconnect()
        return

    price_dataframe = data_handler.get_dataframe()
    sanitized_bar_size = bar_size.replace(" ", "")
    output_path = OUTPUT_DIR / f"{instrument.symbol.lower()}_{sanitized_bar_size}.csv"
    price_dataframe.to_csv(output_path)
    print(f"Saved {len(price_dataframe)} bars of {instrument.symbol} ({bar_size}) to {output_path}")

    ib_client.disconnect()


if __name__ == "__main__":
    main()
