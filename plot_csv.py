"""Plot one saved bar CSV, or compare several on one chart.

    python3 plot_csv.py data/nvda_1min.csv
    python3 plot_csv.py data/nvda_1min.csv data/kxnvdaceo-29jan-jens_1min.csv
    python3 plot_csv.py data/nvda_1min.csv data/kxnvdaceo-29jan-jens_1min.csv \
        --start "2026-11-23 08:00" --end "2026-11-23 16:00"

The CSVs are the files download_data.py writes, whatever source they came
from. The first CSV is drawn against the left price axis; any others are
drawn against a second price axis on the right.
"""

import argparse
from pathlib import Path

import pandas as pd

from core.data_handler import DataHandler
from core.plot_data import PricePlot
from data_getters.csv_getter import CsvBarGetter


def load_price_dataframe(csv_path: Path) -> pd.DataFrame | None:
    """DATA GETTER -> DATA FORMATTER -> DATA HANDLER for one CSV. None if it can't be read."""
    data_handler = DataHandler()
    if not CsvBarGetter(data_handler, csv_path).load_history():
        return None
    return data_handler.get_dataframe()


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plot one saved bar CSV, or compare several.")
    parser.add_argument("csv_paths", nargs="+", type=Path, metavar="csv", help="saved bar CSV(s)")
    parser.add_argument(
        "--start",
        type=pd.Timestamp,
        default=None,
        help='only plot bars from this time on, in the CSV\'s own clock, e.g. "2026-11-23 08:00"',
    )
    parser.add_argument(
        "--end",
        type=pd.Timestamp,
        default=None,
        help='only plot bars up to this time, in the CSV\'s own clock, e.g. "2026-11-23 16:00"',
    )
    return parser.parse_args()


def main() -> None:
    arguments = parse_arguments()

    # A series is named after its file, e.g. data/nvda_1min.csv -> "nvda_1min".
    price_dataframes: dict[str, pd.DataFrame] = {}
    for csv_path in arguments.csv_paths:
        price_dataframe = load_price_dataframe(csv_path)
        if price_dataframe is None:
            return
        price_dataframe = price_dataframe.loc[arguments.start : arguments.end]
        print(f"{csv_path}: {len(price_dataframe)} bars")
        if price_dataframe.empty:
            print("Nothing to plot: that CSV has no bars in this time window.")
            return
        price_dataframes[csv_path.stem] = price_dataframe

    price_plot = PricePlot(title=" vs ".join(price_dataframes))
    for series_number, (series_label, price_dataframe) in enumerate(price_dataframes.items()):
        # First CSV on the left price axis, the rest on the right.
        price_plot.update(series_label, price_dataframe, on_right_axis=series_number > 0)
    price_plot.show()


if __name__ == "__main__":
    main()
