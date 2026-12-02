"""Trade rule functions — one per strategy.

Each function receives an indicator DataFrame (OHLCV + computed columns)
and returns 'BUY', 'SELL', or 'HOLD'. Add new strategies here; wire them
into STRATEGY_RULES and set STRATEGY_NAME in config.py to use them.
"""

import pandas as pd


def sma_crossover(indicator_dataframe: pd.DataFrame, *, long_window: int = 21) -> str:
    """9/21 SMA crossover: BUY on golden cross, SELL on death cross."""
    if len(indicator_dataframe) < long_window + 1:
        return "HOLD"

    previous_bar = indicator_dataframe.iloc[-2]
    current_bar = indicator_dataframe.iloc[-1]

    if pd.isna(previous_bar["SMA_long"]) or pd.isna(current_bar["SMA_long"]):
        return "HOLD"

    crossed_up = (
        previous_bar["SMA_short"] < previous_bar["SMA_long"]
        and current_bar["SMA_short"] > current_bar["SMA_long"]
    )
    crossed_down = (
        previous_bar["SMA_short"] > previous_bar["SMA_long"]
        and current_bar["SMA_short"] < current_bar["SMA_long"]
    )

    if crossed_up:
        return "BUY"
    if crossed_down:
        return "SELL"
    return "HOLD"


# Registry — map config STRATEGY_NAME -> rule function.
STRATEGY_RULES = {
    "sma_crossover": sma_crossover,
}
