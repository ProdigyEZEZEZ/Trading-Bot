"""Data getter for backtests: replays bars saved by download_data.py.

Returns raw CSV rows. Turning them into BarPackets is the formatter's job.
"""

from pathlib import Path

import pandas as pd


def read_csv_bar_rows(csv_path: Path) -> list[dict]:
    """Read a saved bar CSV and return its raw rows, oldest first."""
    if not csv_path.exists():
        raise FileNotFoundError(
            f"CSV not found at {csv_path}. "
            f"Generate one with: python3 download_data.py"
        )
    csv_dataframe = pd.read_csv(csv_path, parse_dates=["time"], index_col="time")
    return csv_dataframe.sort_index().reset_index().to_dict(orient="records")


def symbol_from_csv_path(csv_path: Path) -> str:
    """Recover the symbol from download_data.py's naming, e.g. msft_1min.csv -> MSFT."""
    return csv_path.stem.split("_")[0].upper()
