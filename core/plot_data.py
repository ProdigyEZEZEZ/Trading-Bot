"""plot_data stage: charts OHLCV DataFrames in the shared interface.

Only ever receives DataFrames (the shape DataHandler produces), so it does
not know or care which venue the bars came from. It never creates orders.

Each series is a labelled line on one shared time axis. Give `update` a
second label to layer another DataFrame on the same chart.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


class PricePlot:
    """Line chart of one price column for one or more labelled DataFrames."""

    def __init__(self, title: str, price_column: str = "Close"):
        self.price_column = price_column
        self._figure, self._axes = plt.subplots(figsize=(12, 6))
        self._axes.set_title(title)
        self._axes.set_ylabel(price_column)
        self._axes.grid(True, alpha=0.3)
        self._lines = {}
        self._latest_dataframes: dict[str, pd.DataFrame] = {}
        self._window_shown = False

    def update(self, series_label: str, price_dataframe: pd.DataFrame) -> None:
        """Hand over the latest DataFrame for one series.

        Cheap: nothing is drawn until draw() or show() is called, so this is
        safe to call on every bar.
        """
        self._latest_dataframes[series_label] = price_dataframe

    def draw(self) -> None:
        """Redraw without blocking. Use while bars are still arriving (live)."""
        self._render()
        if not self._window_shown:
            plt.show(block=False)
            self._window_shown = True
        self._figure.canvas.draw_idle()
        self._figure.canvas.flush_events()

    def process_gui_events(self) -> None:
        """Keep the window responsive between draws. Call from the main thread."""
        self._figure.canvas.flush_events()

    def show(self) -> None:
        """Draw the final chart and block until the window is closed (backtest)."""
        self._render()
        plt.show()

    def _render(self) -> None:
        for series_label, price_dataframe in self._latest_dataframes.items():
            horizontal_values, horizontal_label = self._horizontal_axis(price_dataframe)
            price_values = price_dataframe[self.price_column].to_numpy()

            line = self._lines.get(series_label)
            if line is None:
                (line,) = self._axes.plot(
                    horizontal_values, price_values, label=series_label, linewidth=1.2
                )
                self._lines[series_label] = line
                self._axes.legend(loc="best")
            else:
                line.set_data(horizontal_values, price_values)
            self._axes.set_xlabel(horizontal_label)

        self._axes.relim()
        self._axes.autoscale_view()

    @staticmethod
    def _horizontal_axis(price_dataframe: pd.DataFrame):
        """Use bar times, or bar numbers when the data has no usable timestamps."""
        if price_dataframe.index.isna().any():
            return np.arange(len(price_dataframe)), "bar number (data has no timestamps)"
        return price_dataframe.index, "time"


class DualAxisOverlayPlot:
    """Overlay two differently-scaled series (e.g. stock $ vs Kalshi YES 0–1).

    Left axis = first series, right axis = second series. Both share the time
    axis. Still DataFrame-only — no venue knowledge, no orders.
    """

    def __init__(
        self,
        title: str,
        left_label: str,
        right_label: str,
        left_ylabel: str,
        right_ylabel: str,
        price_column: str = "Close",
    ):
        self.price_column = price_column
        self.left_label = left_label
        self.right_label = right_label
        self._figure, self._left_axes = plt.subplots(figsize=(12, 6))
        self._right_axes = self._left_axes.twinx()
        self._left_axes.set_title(title)
        self._left_axes.set_ylabel(left_ylabel)
        self._right_axes.set_ylabel(right_ylabel)
        self._left_axes.grid(True, alpha=0.3)
        self._series: dict[str, pd.DataFrame] = {}

    def update(self, series_label: str, price_dataframe: pd.DataFrame) -> None:
        self._series[series_label] = price_dataframe

    def show(self) -> None:
        left_frame = self._series.get(self.left_label)
        right_frame = self._series.get(self.right_label)
        if left_frame is None or right_frame is None:
            raise ValueError(
                f"need both {self.left_label!r} and {self.right_label!r} before show()"
            )

        left_x, x_label = PricePlot._horizontal_axis(left_frame)
        right_x, _ = PricePlot._horizontal_axis(right_frame)
        left_line, = self._left_axes.plot(
            left_x, left_frame[self.price_column], color="C0", label=self.left_label, linewidth=1.4
        )
        right_line, = self._right_axes.plot(
            right_x, right_frame[self.price_column], color="C1", label=self.right_label, linewidth=1.4
        )
        self._left_axes.set_xlabel(x_label)
        self._left_axes.legend(handles=[left_line, right_line], loc="best")
        plt.show()
