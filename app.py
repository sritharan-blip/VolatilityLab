"""Volatility Lab Streamlit dashboard for Mathematics for AI-II, FA-2."""

from base64 import b64encode
from datetime import timedelta
from hashlib import blake2s
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from analysis import PATTERNS, SOURCE, biggest_moves, drawdown, export_market, load_market, market_window, simulate
from charts import close_chart, drawdown_chart, range_chart, scenario_chart, simulation_chart, volatility_chart, volume_chart


st.set_page_config(page_title="Volatility Lab", page_icon="📈", layout="wide", initial_sidebar_state="auto")
asset_dir = Path(__file__).parent
starfield = b64encode((asset_dir / "silver-nebula.webp").read_bytes()).decode("ascii")
st.html(f"<style>:root{{--stars:url(data:image/webp;base64,{starfield})}}</style>")
st.html(asset_dir / "style.css")


@st.cache_data
def dataset():
    return load_market()


def percent(value, signed=False):
    if not np.isfinite(value):
        return "—"
    return f"{value:+.2f}%" if signed else f"{value:.2f}%"


def draw(fig, key):
    # Remount only the changed chart so its chronological reveal can run again.
    revision = blake2s(fig.to_json().encode(), digest_size=6).hexdigest()
    replay_key = f"replays_{key}"
    def replay():
        st.session_state[replay_key] = st.session_state.get(replay_key, 0) + 1
    generation = st.session_state.get(replay_key, 0)
    st.plotly_chart(fig, theme=None, width="stretch", key=f"{key}_{revision}_{generation}", config={
        "displaylogo": False, "scrollZoom": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"],
        "toImageButtonOptions": {"filename": key, "scale": 2},
    })
    st.button("Replay chart", icon=":material/replay:", key=f"replay_{key}", on_click=replay)


SCENES = {
    "Market explorer": ("market", "Bitcoin volatility", "Explore real BTC/USD price swings through interactive charts and volatility metrics."),
    "Simulation lab": ("simulation", "Price simulation", "Change the wave, add jumps and compare two paths from the same starting point."),
    "Data & methods": ("data", "Data & methods", "Inspect the historical candles and see how the dashboard measures volatility."),
}

NAV_LABELS = {
    "Market explorer": ":material/space_dashboard: Overview",
    "Simulation lab": ":material/timeline: Simulation",
    "Data & methods": ":material/database: Data & methods",
}

THEME_LABELS = {"day": ":material/light_mode: Day", "night": ":material/dark_mode: Night"}


@st.cache_data(show_spinner=False)
def coin_loop_uri():
    """Embed the uploaded clip in a browser-friendly format with no audio."""
    clip = (asset_dir / "static" / "overview-coin.webp").read_bytes()
    return "data:image/webp;base64," + b64encode(clip).decode("ascii")


def space_background():
    # Keep this element in the same render position across all views.
    st.html(f"""
        <div class="space-background" aria-hidden="true">
            <div class="launch-shade"></div>
            <img class="space-coin" src="{coin_loop_uri()}" alt="" width="320" height="320">
            <div class="launch-title">Volatility Lab</div>
        </div>
    """)


def hero():
    # This element stays mounted when the page changes so the same coins move between positions.
    copy = "".join(
        f'<div class="hero-copy {scene}"><h1>{heading}</h1><p>{description}</p></div>'
        for scene, heading, description in SCENES.values()
    )
    rim = "".join(f'<i class="coin-rim" style="--layer:{index}"></i>' for index in range(-4, 5))
    token = f"""
        <div class="coin-spin">
            {rim}
            <div class="coin-face front"><b>₿</b></div>
            <div class="coin-face back"><b>₿</b></div>
        </div>
    """
    st.html(f"""
        <header class="lab-hero">
            <div class="coin-stage" aria-hidden="true">
                <div class="orbital-horizon"></div>
                <div class="coin-halo"></div>
                <div class="coin-orbit"></div>
                <div class="coin-route main-coin"><div class="coin-float">{token}</div></div>
                <div class="coin-route small-coin"><div class="coin-float">{token}</div></div>
                <div class="coin-route far-coin"><div class="coin-float">{token}</div></div>
            </div>
            <div class="hero-content">
                <div class="hero-course">MATHEMATICS FOR AI-II <i></i> FA-02</div>
                {copy}
            </div>
        </header>
    """)


def sidebar_brand():
    with st.sidebar:
        st.html("""
        <div class="lab-brand"><div class="brand-symbol" aria-hidden="true">↗</div>
        <div><b>Volatility Lab</b><small>Crypto Volatility Visualizer</small></div></div>
        """)


def market_filters(clean):
    first = clean["Date"].min().date()
    last = clean["Date"].max().date()
    with st.sidebar:
        st.markdown("### Market filters")
        st.caption("Coinbase Exchange · BTC/USD · daily UTC candles")
        timeframe = st.radio("Date window", ["7 days", "30 days", "90 days", "Full dataset", "Custom"],
                             index=2, key="market_window", persist_state="session")
        if timeframe == "Custom":
            dates = st.date_input("Start and end dates", (max(first, last - timedelta(days=29)), last),
                                  min_value=first, max_value=last, format="YYYY-MM-DD",
                                  key="custom_window", persist_state="session")
            if len(dates) != 2:
                st.info("Choose both the start and end date.")
                st.stop()
            start, end = dates
        else:
            start = first if timeframe == "Full dataset" else max(first, last - timedelta(days=int(timeframe.split()[0]) - 1))
            end = last
        show_regimes = st.toggle("Highlight volatility regimes", value=True, key="market_regimes", persist_state="session")
        st.divider()
        st.caption(f"Snapshot coverage · {first:%d %b %Y} – {last:%d %b %Y}")
        st.markdown(f"[Coinbase data source]({SOURCE})")
    return start, end, show_regimes


def render_market(clean):
    start, end, show_regimes = market_filters(clean)
    view = market_window(clean, start, end)
    if view.empty:
        st.info("This date window has no candles. Choose a wider range.")
        return

    daily = view["Return"].dropna()
    change = 100 * (view["Price"].iloc[-1] / view["Price"].iloc[0] - 1) if len(view) > 1 else np.nan
    with st.container(key="market_snapshot", gap="medium"):
        with st.container(key="section_snapshot"):
            st.subheader("Market snapshot")
            st.caption(f"{len(view):,} daily candles · {start:%d %b %Y} – {end:%d %b %Y} · USD")
        close, change_card, volatility, drift = st.columns([1.35, 1, 1, 1], gap="medium")
        close.metric(
            "Last close", f"${view['Price'].iloc[-1]:,.2f}", border=True,
            help="Closing price on the last selected candle.",
        )
        change_card.metric(
            "Window change", percent(change, signed=True), border=True,
            help="Percentage change from first close to last close.",
        )
        volatility.metric(
            "Volatility index", percent(daily.std()), border=True,
            help="Sample standard deviation of daily log returns, in percent.",
        )
        drift.metric(
            "Average daily drift", percent(daily.mean(), signed=True), border=True,
            help="Mean daily log return within the selected interval.",
        )
    with st.container(key="section_market_charts"):
        st.subheader("Market charts")
        st.caption("Compare price, trading volume and changes in volatility.")

    with st.container(border=True, key="panel_close"):
        st.subheader("Bitcoin price explorer")
        format_col, average_col = st.columns(2)
        display = format_col.segmented_control("Chart type", ["Close", "Candlesticks"], default="Close",
                                               required=True, key="price_display", persist_state="session")
        window = average_col.selectbox("Moving average", [0, 7, 30], format_func=lambda n: f"{n} days" if n else "Off",
                                       key="price_average", persist_state="session")
        regime_note = " Blue markers show days in the upper volatility third." if show_regimes else ""
        st.caption("Hover for prices. Drag to zoom and double-click to reset." + regime_note)
        displayed = view if show_regimes else view.assign(Regime="Hidden")
        average = None
        if window:
            daily_prices = clean.set_index("Date")["Price"].asfreq("D")
            average = view["Date"].map(daily_prices.rolling(window).mean())
            st.caption(f"The {window}-day average can use days before the selected window.")
        draw(close_chart(displayed, candles=display == "Candlesticks", average=average), "bitcoin_close")

    with st.container(key="market_comparisons"):
        left, right = st.columns(2, gap="medium")
    with left.container(border=True, key="panel_range"):
        st.subheader("Daily high vs low")
        spreads = view["High"] - view["Low"]
        widest_day = view.loc[spreads.idxmax(), "Date"]
        st.caption(f"The widest daily range was ${spreads.max():,.0f} on {widest_day:%d %b %Y}.")
        draw(range_chart(view), "bitcoin_range")
    with right.container(border=True, key="panel_volume"):
        st.subheader("Volume and price movement")
        pairs = view[["Volume", "Return"]].dropna()
        correlation = pairs["Volume"].corr(pairs["Return"].abs()) if len(pairs) >= 3 else np.nan
        if np.isfinite(correlation):
            direction = "little linear association" if abs(correlation) < 0.2 else ("a positive association" if correlation > 0 else "a negative association")
            st.caption(f"Volume and absolute returns show {direction} in this window (Pearson r = {correlation:+.2f}).")
        else:
            st.caption("Choose a wider window with varying volume and returns to estimate their correlation.")
        draw(volume_chart(view), "bitcoin_volume")

    with st.container(border=True, key="panel_regimes"):
        st.subheader("Stable and volatile periods")
        if view["Rolling volatility"].notna().any():
            stable = view["Regime"].eq("Stable").sum()
            volatile = view["Regime"].eq("Volatile").sum()
            st.caption(f"{stable} stable days and {volatile} volatile days. The labels use the lower and upper thirds of this window’s 7-day volatility values.")
            draw(volatility_chart(displayed), "bitcoin_volatility")
        else:
            st.info("The chart needs seven consecutive daily returns. Try a later or wider range.")

    with st.expander("Explore drawdowns and biggest daily moves", key="market_tools"):
        loss = drawdown(view["Price"])
        st.subheader("Drawdown from the window peak")
        worst_day = view.loc[loss.idxmin(), "Date"]
        st.caption(f"Deepest drawdown: {percent(loss.min())} on {worst_day:%d %b %Y}. Each day is measured against the highest close so far in this window.")
        draw(drawdown_chart(view, loss), "bitcoin_drawdown")
        st.subheader("Biggest daily moves")
        direction = st.segmented_control("Rank moves by", ["Size", "Gains", "Losses"], default="Size",
                                         required=True, key="moves_direction", persist_state="session")
        moves = biggest_moves(view, direction)
        if moves.empty:
            st.info("There are no matching daily moves in this date window.")
        else:
            moves = moves[["Date", "Price", "Return", "Volume"]].rename(columns={"Price": "Close (USD)", "Return": "Log return (%)", "Volume": "Volume (BTC)"})
            st.dataframe(moves, hide_index=True, column_config={
                "Date": st.column_config.DateColumn(format="DD MMM YYYY"),
                "Close (USD)": st.column_config.NumberColumn(format="$%.2f"),
                "Log return (%)": st.column_config.NumberColumn(format="%.2f"),
                "Volume (BTC)": st.column_config.NumberColumn(format="%.2f"),
            })
            st.download_button("Download ranked moves", moves.to_csv(index=False, date_format="%Y-%m-%d"),
                               "bitcoin-biggest-moves.csv", "text/csv")

    st.download_button("Download this window as CSV", export_market(view), "bitcoin-market-window.csv", "text/csv")


def simulation_controls():
    with st.sidebar:
        st.markdown("### Simulation controls")
        st.caption("Changes update both paths and their metrics.")
        pattern = st.selectbox("Price pattern", PATTERNS, index=3, key="sim_pattern", persist_state="session")
        amplitude = st.slider("Amplitude (%)", 0.0, 20.0, 6.0, 0.5,
                              key="sim_amplitude", persist_state="session",
                              help="Size of the swing in log-price percentage points.")
        frequency = st.slider("Frequency", 0.25, 6.0, 1.5, 0.25,
                               key="sim_frequency", persist_state="session",
                              help="Cycles per 30 days for a wave. For jumps, this also controls how often shocks happen.")
        drift = st.slider("Drift (% per day)", -1.0, 1.0, 0.12, 0.01,
                          key="sim_drift", persist_state="session",
                          help="Daily baseline slope, accumulated across the simulation.")
        days = st.slider("Simulation days", 30, 180, 90, 15, key="sim_days", persist_state="session")
        seed = st.number_input("Random seed", min_value=0, max_value=999999, value=42, step=1,
                               key="sim_seed", persist_state="session",
                               help="Use the same seed to reproduce the same random jumps.")
        st.divider()
        overlay = st.toggle("Show drift baseline", value=True, key="sim_overlay", persist_state="session")
    return simulate(pattern, amplitude, frequency, drift, days, seed), pattern, overlay


def compare_runs(values, pattern):
    with st.container(border=True, key="panel_runs"):
        st.subheader("Compare simulation runs")
        st.caption("Save a run, change a control, and compare the volatile paths from day zero.")
        save, clear = st.columns(2)
        if save.button("Save current run", icon=":material/bookmark_add:"):
            st.session_state["saved_run"] = (values.copy(), pattern)
        if clear.button("Clear saved run", disabled="saved_run" not in st.session_state):
            st.session_state.pop("saved_run", None)
        if "saved_run" in st.session_state:
            baseline, saved_pattern = st.session_state["saved_run"]
            shared_day = min(values["Day"].iloc[-1], baseline["Day"].iloc[-1])
            current = values.iloc[:shared_day + 1]
            saved = baseline.iloc[:shared_day + 1]
            comparison = pd.DataFrame({"Day": current["Day"], "Current run": current["Volatile"], "Saved run": saved["Volatile"]})
            st.caption(f"Saved pattern: {saved_pattern}. Both runs are compared through day {shared_day}.")
            draw(scenario_chart(current, saved), "run_comparison")
            st.download_button("Download comparison", comparison.to_csv(index=False),
                               "simulation-comparison.csv", "text/csv")


def render_simulation():
    values, pattern, overlay = simulation_controls()
    returns = np.log(values[["Stable", "Volatile"]]).diff().mul(100)
    vol = returns.std()
    drift = returns.mean()
    with st.container(key="simulation_snapshot", gap="medium"):
        with st.container(key="section_simulation_summary"):
            st.subheader("Simulation summary")
            st.caption(f"Pattern: {pattern}")
        stable, volatile, stable_drift, volatile_drift = st.columns(4, gap="medium")
        stable.metric("Stable volatility", percent(vol["Stable"]), border=True)
        volatile.metric("Volatile volatility", percent(vol["Volatile"]), border=True)
        stable_drift.metric("Stable average daily drift", percent(drift["Stable"], signed=True), border=True)
        volatile_drift.metric("Volatile average daily drift", percent(drift["Volatile"], signed=True), border=True)

    with st.container(key="section_simulation_charts"):
        st.subheader("Simulation charts")
        st.caption("Compare the same paths side by side or on a shared chart.")

    with st.container(border=True, key="panel_paths"):
        st.subheader("Compare price paths")
        st.caption("Both paths start at 100 and share the same baseline slope. The stable path uses one fifth of the swing.")
        draw(simulation_chart(values, compare=True, overlay=overlay), "simulation_side_by_side")
    with st.container(border=True, key="panel_overlay"):
        st.subheader("Both paths on one chart")
        st.caption("Set amplitude to zero to see both paths follow the drift baseline.")
        draw(simulation_chart(values, overlay=overlay), "simulation_overlay")
    compare_runs(values, pattern)
    with st.expander("How the model works"):
        st.markdown("A sine or cosine wave gives repeating swings. Random jumps are seeded, signed shocks that accumulate. Wave + jumps blends them.")
        st.latex(r"P_t=100\exp(D_t+k A S_t),\qquad D_t=\sum_{i=1}^{t} d_i")
        st.markdown("Here A is the amplitude as a decimal, S is the selected swing, d is the daily baseline drift as a decimal, and k is 0.2 for the stable path or 1 for the volatile path. The sum is a discrete integral of the drift.")
    st.download_button("Download simulated paths as CSV", values.to_csv(index=False).encode(), "simulated-price-paths.csv", "text/csv")


def render_data(clean, preview, audit):
    st.sidebar.markdown("### Dataset and methods")
    st.sidebar.caption("Inspect the original columns, then download the cleaned records for your own checks.")
    with st.container(border=True, key="panel_source"):
        st.subheader("Coinbase Exchange historical candles")
        st.markdown(f"Daily BTC/USD candles from {clean['Date'].min():%d %B %Y} to {clean['Date'].max():%d %B %Y}. Prices are in USD and traded volume is in BTC. [Source documentation]({SOURCE}).")
        first, second, third = st.columns(3, gap="medium")
        first.metric("Raw dataset", f"{audit['raw_rows']} × {audit['raw_columns']}", border=True)
        second.metric("Cleaned daily records", f"{audit['clean_rows']}", border=True)
        third.metric("Missing calendar dates", f"{audit['calendar_gaps']}", border=True)
        st.caption(f"Rows removed · {audit['missing']} missing or unparseable · {audit['invalid']} invalid price or volume · {audit['duplicate']} duplicate dates")
        st.markdown("**First five source records**")
        st.dataframe(preview, hide_index=True, width="stretch", column_config={"Timestamp": st.column_config.NumberColumn(format="%d")})
    with st.container(border=True, key="panel_method"):
        st.subheader("Cleaning and derived fields")
        st.markdown("""
1. Load the CSV and inspect its shape and first five rows.
2. Convert Unix timestamps to UTC dates and rename `Close` to `Price`.
3. Drop incomplete and nonnumeric records, impossible OHLC ranges, negative volume and duplicate days. Sort in date order.
4. Compute daily log returns only between consecutive dates. Compute the rolling sample standard deviation after seven consecutive daily returns.
5. Filter the chart window and use the selected window’s rolling volatility values to label stable and volatile periods. Rolling calculations can use earlier candles in the snapshot.
        """)
        st.latex(r"r_t=100\ln(P_t/P_{t-1}),\qquad \mathrm{volatility}=s(r_t),\qquad \mathrm{average\ drift}=\overline{r_t}")
        st.caption("Here s is the sample standard deviation. Volatility and average drift are daily and expressed as percentages.")
        st.markdown("**First seven cleaned records**")
        st.dataframe(clean[["Date", "Open", "High", "Low", "Price", "Volume"]].head(7), hide_index=True,
                     width="stretch", column_config={"Date": st.column_config.DatetimeColumn(format="YYYY-MM-DD")})
        all_rows = market_window(clean, clean["Date"].min().date(), clean["Date"].max().date())
        st.download_button("Download full cleaned dataset", export_market(all_rows), "bitcoin-cleaned.csv", "text/csv")


space_background()
sidebar_brand()
with st.sidebar:
    motion = st.toggle("Animated background", value=True, key="space_motion", help="Turn off the looping coin.")
# Old links with night_mode=false still open in day mode.
default_theme = "day" if st.query_params.get("night_mode", "").lower() == "false" else "night"
with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center", key="glass_dock"):
    st.html(
        '<div class="lab-sign"><span class="lab-glyph" aria-hidden="true"><b></b><b></b><b></b></span>Volatility Lab</div>',
        width="content",
    )
    page = st.segmented_control(
        "Dashboard view", list(SCENES), default="Market explorer", required=True,
        format_func=NAV_LABELS.__getitem__, label_visibility="collapsed", key="dashboard_view",
    )
    appearance = st.segmented_control(
        "Color theme", ["day", "night"], default=default_theme, required=True,
        format_func=THEME_LABELS.__getitem__, label_visibility="collapsed", key="appearance", bind="query-params",
    )

scene = SCENES[page][0]
st.html(f'<span class="theme-marker" data-mode="{appearance}" data-scene="{scene}" data-motion="{str(motion).lower()}"></span>')
hero()
with st.container(key=f"scene_{scene}", gap="large"):
    if page == "Simulation lab":
        render_simulation()
    else:
        try:
            cleaned, raw_preview, cleaning_audit = dataset()
        except (OSError, ValueError) as error:
            st.error(f"The bundled market dataset could not be loaded. {error}")
            st.stop()

        if page == "Data & methods":
            render_data(cleaned, raw_preview, cleaning_audit)
        else:
            render_market(cleaned)

st.html('<div class="lab-footer">Volatility Lab <span>·</span> Mathematics for AI-II</div>')
