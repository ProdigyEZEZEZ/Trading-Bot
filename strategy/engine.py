import pandas as pd

from strategy.indicators import calculate_sma
from strategy.strategies import STRATEGY_RULES


class Strategy:
    """Orchestrator: compute indicators, then delegate to a rule from strategies.py.

    Indicator columns must match what the selected rule expects (e.g.
    sma_crossover needs SMA_short and SMA_long).
    """

    NAME = "sma_crossover"
    SHORT_WINDOW = 9
    LONG_WINDOW = 21

    def __init__(self, name: str | None = None):
        self.name = name or self.NAME
        if self.name not in STRATEGY_RULES:
            available = ", ".join(sorted(STRATEGY_RULES))
            raise ValueError(f"Unknown strategy {self.name!r}. Available: {available}")
        self._rule_fn = STRATEGY_RULES[self.name]

    def _compute_indicators(self, price_dataframe: pd.DataFrame) -> pd.DataFrame:
        indicator_dataframe = price_dataframe.copy()
        indicator_dataframe["SMA_short"] = calculate_sma(indicator_dataframe["Close"], self.SHORT_WINDOW)
        indicator_dataframe["SMA_long"] = calculate_sma(indicator_dataframe["Close"], self.LONG_WINDOW)
        return indicator_dataframe

    def generate_signals(self, price_dataframe: pd.DataFrame) -> str:
        """Return 'BUY', 'SELL', or 'HOLD' based on the latest bar."""
        indicator_dataframe = self._compute_indicators(price_dataframe)
        return self._rule_fn(indicator_dataframe, long_window=self.LONG_WINDOW)
