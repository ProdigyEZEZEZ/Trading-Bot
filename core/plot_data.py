"""plot_data stage: charts OHLCV DataFrames in the shared interface.

Only ever receives DataFrames (the shape DataHandler produces), so it does
not know or care which venue the bars came from. It never creates orders.
"""

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


class PricePlot:
    """Line chart of one price column for one or more labelled DataFrames.

    Every series shares the time axis. A series can be drawn against a second
    price axis on the right, so two series on different scales (a stock in
    dollars and a Kalshi price between 0 and 1) can be compared on one chart.
    """

    def __init__(self, title: str, price_column: str = "Close"):
        self.price_column = price_column
        self._figure, self._left_axes = plt.subplots(figsize=(12, 6))
        self._right_axes = None  # created when the first right-axis series is drawn
        self._left_axes.set_title(title)
        self._left_axes.set_ylabel(price_column)
        self._left_axes.grid(True, alpha=0.3)
        self._legend = None
        self._lines = {}
        self._latest_dataframes: dict[str, pd.DataFrame] = {}
        self._right_axis_series_labels: set[str] = set()
        self._window_shown = False

    def update(
        self,
        series_label: str,
        price_dataframe: pd.DataFrame,
        on_right_axis: bool = False,
    ) -> None:
        """Hand over the latest DataFrame for one series.

        Cheap: nothing is drawn until draw() or show() is called, so this is
        safe to call on every bar.
        """
        self._latest_dataframes[series_label] = price_dataframe
        if on_right_axis:
            self._right_axis_series_labels.add(series_label)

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
        """Draw the final chart and block until the window is closed."""
        self._render()
        plt.show()

    def _render(self) -> None:
        line_was_added = False
        for series_label, price_dataframe in self._latest_dataframes.items():
            horizontal_values, horizontal_label = self._horizontal_axis(price_dataframe)
            price_values = price_dataframe[self.price_column].to_numpy()

            line = self._lines.get(series_label)
            if line is None:
                (line,) = self._price_axes_for(series_label).plot(
                    horizontal_values,
                    price_values,
                    label=series_label,
                    linewidth=1.2,
                    color=f"C{len(self._lines)}",  # one colour per series across both axes
                )
                self._lines[series_label] = line
                line_was_added = True
            else:
                line.set_data(horizontal_values, price_values)
            self._left_axes.set_xlabel(horizontal_label)

        if line_was_added:
            self._redraw_legend()
        for price_axes in self._all_price_axes():
            price_axes.relim()
            price_axes.autoscale_view()
        self._format_time_axis()

    def _format_time_axis(self) -> None:
        """Pick a readable time-tick format from how wide the chart is.

        Matplotlib's default AutoDateFormatter prints compact labels like
        "11-23 08" (month-day hour, no minutes). That is hard to read on a
        one-day chart, so we choose the format ourselves.
        """
        if any(price_dataframe.index.isna().any() for price_dataframe in self._latest_dataframes.values()):
            return  # the horizontal axis is bar numbers, not times

        earliest_time = min(frame.index.min() for frame in self._latest_dataframes.values())
        latest_time = max(frame.index.max() for frame in self._latest_dataframes.values())
        span = latest_time - earliest_time

        if span <= pd.Timedelta(days=1):
            # One session: show the clock, e.g. "09:30".
            tick_format = "%H:%M"
            locator = mdates.AutoDateLocator(minticks=4, maxticks=12)
        elif span <= pd.Timedelta(days=14):
            # A couple of weeks: day and time, e.g. "11-23 09:30".
            tick_format = "%m-%d %H:%M"
            locator = mdates.AutoDateLocator(minticks=4, maxticks=10)
        else:
            # Longer runs: the calendar date, e.g. "2026-11-23".
            tick_format = "%Y-%m-%d"
            locator = mdates.AutoDateLocator(minticks=4, maxticks=10)

        self._left_axes.xaxis.set_major_locator(locator)
        self._left_axes.xaxis.set_major_formatter(mdates.DateFormatter(tick_format))
        self._figure.autofmt_xdate()  # slant the labels so they don't overlap

    def _price_axes_for(self, series_label: str):
        if series_label not in self._right_axis_series_labels:
            return self._left_axes
        if self._right_axes is None:
            self._right_axes = self._left_axes.twinx()
            self._right_axes.set_ylabel(self.price_column)
        return self._right_axes

    def _all_price_axes(self) -> list:
        if self._right_axes is None:
            return [self._left_axes]
        return [self._left_axes, self._right_axes]

    def _redraw_legend(self) -> None:
        """One legend for every series. With two price axes it says which axis each uses."""
        legend_labels = []
        for series_label, line in self._lines.items():
            if self._right_axes is None:
                legend_labels.append(series_label)
            elif line.axes is self._right_axes:
                legend_labels.append(f"{series_label} (right axis)")
            else:
                legend_labels.append(f"{series_label} (left axis)")

        if self._legend is not None:
            self._legend.remove()
        # The last axes is drawn on top, so its legend is not hidden behind lines.
        top_axes = self._all_price_axes()[-1]
        self._legend = top_axes.legend(
            handles=list(self._lines.values()), labels=legend_labels, loc="best"
        )

    @staticmethod
    def _horizontal_axis(price_dataframe: pd.DataFrame):
        """Use bar times, or bar numbers when the data has no usable timestamps."""
        if price_dataframe.index.isna().any():
            return np.arange(len(price_dataframe)), "bar number (data has no timestamps)"
        return price_dataframe.index, "time"
