"""Data preparation and mathematical models for Volatility Lab."""

from pathlib import Path

import numpy as np
import pandas as pd


DATA_PATH = Path(__file__).parent / "data" / "coinbase_btc_usd_2025.csv"
SOURCE = "https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles"
PRICE_COLUMNS = ["Open", "High", "Low", "Price"]
COLUMNS = ["Timestamp", "Open", "High", "Low", "Close", "Volume"]
PATTERNS = ("Sine wave", "Cosine wave", "Random jumps", "Wave + jumps")


def load_market(path=DATA_PATH):
    """Load daily OHLCV data and audit each cleaning step."""
    raw = pd.read_csv(path)
    raw.columns = raw.columns.str.strip().str.title()
    absent = set(COLUMNS).difference(raw.columns)
    if absent:
        raise ValueError(f"Missing CSV columns: {', '.join(sorted(absent))}")

    clean = raw[COLUMNS].copy().rename(columns={"Close": "Price", "Timestamp": "Date"})
    stamp = clean["Date"]
    epoch = pd.to_numeric(stamp, errors="coerce")
    parsed_epoch = pd.to_datetime(epoch, unit="s", utc=True, errors="coerce")
    parsed_text = pd.to_datetime(stamp.where(epoch.isna()), format="mixed", utc=True, errors="coerce")
    clean["Date"] = parsed_epoch.fillna(parsed_text).dt.normalize()
    numeric_columns = PRICE_COLUMNS + ["Volume"]
    clean[numeric_columns] = clean[numeric_columns].apply(pd.to_numeric, errors="coerce")
    clean[numeric_columns] = clean[numeric_columns].replace([np.inf, -np.inf], np.nan)
    complete = clean.dropna()
    valid = complete.loc[
        complete[PRICE_COLUMNS].gt(0).all(axis=1)
        & complete["Volume"].ge(0)
        & complete["Low"].le(complete[["Open", "Price"]].min(axis=1))
        & complete["High"].ge(complete[["Open", "Price"]].max(axis=1))
    ]
    clean = valid.drop_duplicates("Date", keep="first").sort_values("Date").reset_index(drop=True)
    if len(clean) < 2:
        raise ValueError("The CSV needs at least two valid daily candles.")

    # Reindex the calendar so a missing trading day never becomes a one-day return.
    daily_price = clean.set_index("Date")["Price"].asfreq("D")
    daily_return = np.log(daily_price).diff().mul(100)
    clean["Return"] = clean["Date"].map(daily_return)
    clean["Rolling volatility"] = clean["Date"].map(daily_return.rolling(7).std())
    audit = {
        "raw_rows": len(raw), "raw_columns": len(raw.columns), "clean_rows": len(clean),
        "missing": len(raw) - len(complete), "invalid": len(complete) - len(valid),
        "duplicate": len(valid) - len(clean), "calendar_gaps": len(daily_price) - len(clean),
    }
    return clean, raw.head(), audit


def market_window(clean, start, end):
    """Filter UTC dates and label the selected window by rolling volatility tercile."""
    low, high = sorted((pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")))
    view = clean.loc[clean["Date"].between(low, high)].copy()
    if not view.empty:
        view.loc[view.index[0], "Return"] = np.nan
    rolling = view["Rolling volatility"]
    if rolling.notna().any():
        quiet, active = rolling.quantile([1 / 3, 2 / 3])
        view["Regime"] = np.select(
            [rolling.lt(quiet), rolling.gt(active), rolling.notna()],
            ["Stable", "Volatile", "Typical"],
            default="Insufficient history",
        )
    else:
        view["Regime"] = "Insufficient history"
    return view


def simulate(pattern, amplitude, frequency, drift, days, seed):
    """Use a shared pattern and drift to compare stable and volatile paths."""
    rng = np.random.default_rng(seed)
    day = np.arange(days + 1)
    angle = 2 * np.pi * frequency * day / 30
    wave = np.sin(angle)
    if pattern == "Cosine wave":
        wave = np.cos(angle) - 1

    shocks = rng.choice([-1, 1], size=days) * rng.uniform(0.5, 1, size=days)
    shock_mask = rng.random(days) < min(frequency / 15, 0.85)
    jumps = np.r_[0, np.cumsum(shocks * shock_mask)]
    swing = {
        "Sine wave": wave, "Cosine wave": wave,
        "Random jumps": jumps, "Wave + jumps": 0.65 * wave + 0.65 * jumps,
    }[pattern]

    # The cumulative sum is a discrete integral of the daily baseline drift.
    baseline = np.r_[0, np.cumsum(np.full(days, drift / 100))]
    variation = amplitude / 100 * swing
    return pd.DataFrame({
        "Day": day,
        "Stable": 100 * np.exp(baseline + 0.2 * variation),
        "Volatile": 100 * np.exp(baseline + variation),
        "Drift only": 100 * np.exp(baseline),
    })


def export_market(view):
    columns = ["Date", "Open", "High", "Low", "Price", "Volume", "Return", "Rolling volatility", "Regime"]
    return view[columns].to_csv(index=False, date_format="%Y-%m-%d").encode("utf-8")


def drawdown(prices):
    """Percentage below the highest value seen so far in this window."""
    return (prices.div(prices.cummax()) - 1).mul(100)


def biggest_moves(view, direction, limit=8):
    """Rank days with a usable close-to-close log return."""
    valid = view.dropna(subset=["Return"])
    if direction == "Gains":
        return valid.loc[valid["Return"].gt(0)].nlargest(limit, "Return")
    if direction == "Losses":
        return valid.loc[valid["Return"].lt(0)].nsmallest(limit, "Return")
    return valid.loc[valid["Return"].abs().nlargest(limit).index]
