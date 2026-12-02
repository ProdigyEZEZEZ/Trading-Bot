"""Plot a saved stock CSV against a Kalshi market's YES price.

Market data only: no Kalshi account, no orders. The Kalshi market is chosen
in config.py (KALSHI_SERIES_TICKER / KALSHI_MARKET_TICKER).

    python3 plot_kalshi.py data/nvda_1day.csv
"""

import sys
from pathlib import Path

import pandas as pd

import config
from core.bar_packet import BarPacket
from core.data_handler import DataHandler
from core.plot_data import DualAxisOverlayPlot
from data_formatters.csv_formatter import format_csv_row
from data_formatters.kalshi_formatter import format_kalshi_candle
from data_getters.csv_getter import read_csv_bar_rows, symbol_from_csv_path
from data_getters.kalshi_getter import get_candlesticks, get_market


def build_dataframe(bar_packets: list[BarPacket]) -> pd.DataFrame:
    """BarPackets -> DataHandler -> OHLCV DataFrame."""
    data_handler = DataHandler()
    for bar_packet in bar_packets:
        data_handler.apply_bar_packet(bar_packet)
    return data_handler.get_dataframe()


def load_stock_dataframe(csv_path: Path, symbol: str) -> pd.DataFrame:
    raw_bar_rows = read_csv_bar_rows(csv_path)
    return build_dataframe([format_csv_row(raw_row, symbol) for raw_row in raw_bar_rows])


def load_kalshi_dataframe(market: dict) -> pd.DataFrame:
    """Every candle from the market's open until now."""
    period_minutes = config.KALSHI_CANDLE_PERIOD_MINUTES
    raw_candles = get_candlesticks(
        series_ticker=config.KALSHI_SERIES_TICKER,
        market_ticker=market["ticker"],
        start_ts=int(pd.Timestamp(market["open_time"]).timestamp()),
        end_ts=int(pd.Timestamp.now("UTC").timestamp()),
        period_interval_minutes=period_minutes,
    )
    bar_packets = [
        format_kalshi_candle(raw_candle, market["ticker"], period_minutes)
        for raw_candle in raw_candles
    ]
    # The formatter returns None for candles with no usable prices.
    return build_dataframe([bar_packet for bar_packet in bar_packets if bar_packet is not None])


def main() -> None:
    if len(sys.argv) < 2:
        print("usage: python3 plot_kalshi.py <stock csv>, e.g. data/nvda_1day.csv")
        return
    csv_path = Path(sys.argv[1])

    stock_symbol = symbol_from_csv_path(csv_path)
    stock_dataframe = load_stock_dataframe(csv_path, stock_symbol)

    market = get_market(config.KALSHI_MARKET_TICKER)
    kalshi_dataframe = load_kalshi_dataframe(market)

    print(f"Stock:  {stock_symbol} | {len(stock_dataframe)} bars from {csv_path}")
    print(f"Kalshi: {market['ticker']} | {market['title']} | {len(kalshi_dataframe)} candles")
    if stock_dataframe.empty or kalshi_dataframe.empty:
        print("Nothing to plot: one of the two series has no bars.")
        return

    kalshi_label = f"Kalshi {market['ticker']} YES"
    overlay_plot = DualAxisOverlayPlot(
        title=f"{stock_symbol} vs {market['title']}",
        left_label=stock_symbol,
        right_label=kalshi_label,
        left_ylabel=f"{stock_symbol} price ($)",
        right_ylabel="Kalshi YES price ($)",
    )
    overlay_plot.update(stock_symbol, stock_dataframe)
    overlay_plot.update(kalshi_label, kalshi_dataframe)
    overlay_plot.show()


if __name__ == "__main__":
    main()
