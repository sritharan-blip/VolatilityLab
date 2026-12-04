# Volatility Lab

**Crypto Volatility Visualizer** for Mathematics for AI-II · Formative Assessment 2

Volatility Lab is a Python and Streamlit dashboard for exploring real historical Bitcoin data and experimenting with the mathematics behind price swings.

[Open the live Streamlit dashboard](https://volatility-lab-fa2.streamlit.app/)

## Run locally

Open a terminal in this folder. Use Python 3.12 or newer.

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Explore the dashboard

| View | What to do | What it shows |
| --- | --- | --- |
| Market explorer | Choose 7, 30 or 90 days, the full dataset, or a custom window. Hover and zoom to inspect specific dates. | Daily closing prices, the high–low range, volume against absolute price changes, and stable and volatile periods. |
| Simulation lab | Change the wave type, amplitude, frequency, drift, or random seed. | A stable and a volatile path side by side on the same scale, plus an overlay chart. Both paths begin at 100. |
| Data & methods | Check the raw preview, cleaning audit, cleaned preview, and formulas. | How the source CSV becomes a daily time series with interpretable metrics. |

Plotly’s chart toolbar saves individual charts as PNGs. CSV downloads are available in all three views.

## Data preparation

The bundled snapshot contains 274 real daily BTC/USD candles from Coinbase Exchange, covering 1 January through 1 October 2025 (UTC), with prices in USD and volume in BTC. The source returned arrays in the order `[timestamp, low, high, open, close, volume]`. The CSV puts these fields into the assignment’s OHLCV column order and preserves its original values. The dashboard opens with a 90-day slice so individual movements are easy to read.

- [Coinbase candle endpoint documentation](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles)
- [Exact public API request used for the snapshot](https://api.exchange.coinbase.com/products/BTC-USD/candles?start=2025-01-01T00%3A00%3A00Z&end=2025-10-01T00%3A00%3A00Z&granularity=86400)

`analysis.py` uses pandas to read the CSV, inspect its shape and preview, parse UTC dates, rename `Close` to `Price`, validate numeric values and OHLC ranges, remove missing and duplicate rows, and sort by date. The original snapshot yields 274 valid unique dates. The audit is computed from the input. If a date is missing, the app leaves its daily return undefined and excludes affected observations from rolling calculations.

## Maths and interpretation

- **Daily log return** is `100 × ln(today's close / yesterday's close)`.
- **Volatility index** is the sample standard deviation of daily log returns in the selection. **Average daily drift** is the mean of those returns. Both are expressed as percentages per day.
- **Stable and volatile days** use the lower and upper thirds of the selected window’s 7-day rolling volatility. The labels are relative to that window. A missing day interrupts the rolling calculation.
- **Volume and movement** compares exchange volume with absolute daily log return. Pearson’s `r` describes the direction and strength of a linear association.
- **Simulation** generates sine, cosine, random jumps, or a wave-and-jumps blend. It integrates the daily baseline drift by cumulative sum. The stable path uses 20% of the volatile path’s log-price swing, with the same drift and random shocks. The simulation is an educational model of price movement.

## Community Cloud setup

In Streamlit Community Cloud, select the GitHub repository’s `main` branch and `app.py` as the entry point. Python 3.12 works with the pinned dependencies. The app starts from the bundled data and requires no API key or Secrets configuration.
