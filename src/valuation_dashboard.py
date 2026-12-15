"""Streamlit workspace for the Shiller-style valuation study."""
import altair as alt
import pandas as pd
import streamlit as st

from valuation import valuation_study


def render_valuation_study() -> None:
    st.subheader("Valuation study")
    st.caption(
        "Two Shiller-style questions about U.S. stocks: did prices move more than the dividends behind them, "
        "and did high valuations come before lower long-run returns?"
    )
    result = valuation_study()
    source = result["data"]
    retrieved = "" if source["synthetic"] else f" · retrieved {source['retrieved']}"
    (st.warning if source["synthetic"] else st.info)(
        f"**{source['label']}**{retrieved} · {source['first_month']} to {source['last_month']}. {source['notice']}"
    )

    pv = result["present_value"]
    st.markdown(f"#### 1 · Dividend present value (illustration), {pv['first_year']}–{pv['last_year']}")
    rate, price_vol, pv_vol = st.columns(3)
    rate.metric("Constant real discount rate", f"{pv['discount_rate']:.2%}", border=True)
    price_vol.metric("Volatility of the price", f"{pv['volatility']['price']:.1%}", border=True)
    pv_vol.metric("Volatility of the present value", f"{pv['volatility']['present_value']:.1%}", border=True)
    series = pd.DataFrame(pv["series"]).rename(columns={
        "price": "Real price (January)", "present_value": "Present value of later dividends"})
    long = series.melt(id_vars="year", var_name="Series", value_name="value")
    st.altair_chart(
        alt.Chart(long).mark_line().encode(
            x=alt.X("year:Q", title=None, axis=alt.Axis(format="d"), scale=alt.Scale(zero=False, nice=False)),
            y=alt.Y("value:Q", title=f"Real value ({source['cpi_base']} dollars, log scale)", scale=alt.Scale(type="log", nice=False)),
            color=alt.Color("Series:N", legend=alt.Legend(title=None, orient="top")),
            strokeDash="Series:N",
        ).properties(height=280),
        alt="Real stock price and dividend present value by year",
    )
    st.caption("Volatility is the standard deviation of annual log changes. " + pv["assumptions"])

    cape = result["cape"]
    st.markdown(f"#### 2 · CAPE and the next {cape['horizon_years']} years")
    observations, decades, slope = st.columns(3)
    observations.metric("Monthly observations", f"{cape['observations']:,}", border=True,
                        help=f"Windows start {cape['first_start']} to {cape['last_start']}; consecutive windows overlap.")
    decades.metric("Non-overlapping decades", cape["independent_windows"], border=True)
    slope.metric("Slope per unit of log CAPE", f"{cape['fit']['slope']:.3f}", border=True,
                 help=f"95% Newey–West interval {cape['fit']['slope_low']:.3f} to {cape['fit']['slope_high']:.3f}")
    points = pd.DataFrame(cape["points"])
    points["Window"] = points.decade_start.map({True: "One window per decade", False: "Overlapping monthly windows"})
    st.altair_chart(
        alt.Chart(points).mark_circle(size=18).encode(
            x=alt.X("cape:Q", title="CAPE (log scale)", scale=alt.Scale(type="log", nice=False)),
            y=alt.Y("future_return:Q", title=f"Next {cape['horizon_years']}-year real return (annualised)", axis=alt.Axis(format="%")),
            color=alt.Color("Window:N", legend=alt.Legend(title=None, orient="top")),
            opacity=alt.condition("datum.decade_start", alt.value(1), alt.value(.35)),
            tooltip=["month:N", alt.Tooltip("cape:Q", format=".1f"), alt.Tooltip("future_return:Q", format=".1%")],
        ).properties(height=300),
        alt="CAPE against the subsequent 10-year annualised real return",
    )
    buckets = pd.DataFrame(cape["buckets"])
    buckets["CAPE range"] = buckets.apply(lambda row: f"{row.cape_low:.1f}–{row.cape_high:.1f}", axis=1)
    st.dataframe(
        buckets[["bucket", "CAPE range", "months", "median_return"]], hide_index=True,
        alt="Median next 10-year real return by CAPE quintile",
        column_config={
            "bucket": "CAPE quintile", "months": st.column_config.NumberColumn("Months"),
            "median_return": st.column_config.NumberColumn("Median next 10-year real return", format="percent"),
        },
    )
    st.info(
        f"**What this supports.** {cape['conclusion']} Non-overlapping check: slope "
        f"{cape['non_overlapping']['slope']:.3f} from {cape['non_overlapping']['windows']} decades. "
        f"Latest CAPE: {cape['latest']['cape']:.1f} ({cape['latest']['month']})."
    )
    st.caption(cape["method"])
    if result["sources"]:
        st.caption("Sources · " + " · ".join(f"[{item['label']}]({item['url']})" for item in result["sources"]))
