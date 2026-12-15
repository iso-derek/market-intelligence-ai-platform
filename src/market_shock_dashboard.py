"""Streamlit workspace for the historical Market Shock Lab."""
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from market_shock import DEFAULT_ANNOUNCEMENT, MAX_WINDOW, market_shock, market_shock_events


def render_market_shock_lab() -> None:
    st.subheader("Market Shock Lab")
    st.caption("Compare how stocks and Treasury bonds moved around Fed rate hikes and cuts.")

    events = {event["date"]: event["change_bps"] for event in market_shock_events()}
    event_dates = list(events)

    def event_label(day: str) -> str:
        bps = events[day]
        action = "hike" if bps > 0 else "cut"
        return f"{date.fromisoformat(day):%b %d, %Y} · {abs(bps)} bp {action}"

    left, right = st.columns([2, 1])
    selected = left.selectbox(
        "Fed announcement", event_dates, index=event_dates.index(DEFAULT_ANNOUNCEMENT),
        format_func=event_label, key="shock_announcement",
    )
    window = right.slider("Trading sessions before and after", 1, MAX_WINDOW, MAX_WINDOW, key="shock_window")
    result = market_shock(selected, window)
    source = result["data"]
    retrieved = "" if source["synthetic"] else f" · retrieved {source['retrieved']}"
    (st.warning if source["synthetic"] else st.info)(f"**{source['label']}**{retrieved}. {source['notice']}")
    st.caption(f"[Read the selected Fed statement]({result['event']['url']})")
    st.caption(result["scope"])

    points = pd.DataFrame(result["points"]).set_index("session")
    assets = result["assets"]
    for column, (asset, label) in zip(st.columns(2), assets.items(), strict=True):
        column.metric(label, f"{points.at[window, asset]:+.2%}")
        column.caption(f"Through day +{window} · Announcement day {points.at[0, asset]:+.2%}")

    long = points.rename(columns=assets).reset_index().melt(
        id_vars=["session", "date"], var_name="ETF", value_name="return",
    )
    lines = alt.Chart(long).mark_line(point=True).encode(
        x=alt.X("session:Q", title="Trading sessions from announcement", axis=alt.Axis(values=list(points.index))),
        y=alt.Y("return:Q", title="Return vs. prior close", axis=alt.Axis(format=".1%")),
        color=alt.Color("ETF:N", legend=alt.Legend(title=None, orient="top"), sort=list(assets.values())),
        tooltip=[alt.Tooltip("date:N", title="Trading date"), "ETF:N", alt.Tooltip("return:Q", format="+.2%")],
    )
    announcement = alt.Chart(pd.DataFrame({"session": [0]})).mark_rule(
        color="#888888", strokeDash=[4, 4],
    ).encode(x="session:Q")
    st.altair_chart(
        (announcement + lines).properties(height=275),
        alt="Stock and Treasury bond returns around the selected Fed announcement. The dashed line marks day zero.",
    )
    st.caption(result["method"])

    st.subheader("Rate hikes vs. rate cuts")
    st.caption(f"Median returns on announcement day and through day +{window}, measured from the prior close.")
    table = pd.DataFrame([
        {
            "Fed decision": group["label"], "Events": group["count"],
            "Stocks · day 0": f"{group['announcement']['ivv']:+.2%}",
            "Bonds · day 0": f"{group['announcement']['ief']:+.2%}",
            f"Stocks · day +{window}": f"{group['through_window']['ivv']:+.2%}",
            f"Bonds · day +{window}": f"{group['through_window']['ief']:+.2%}",
        }
        for group in result["comparison"]
    ])
    st.dataframe(table, hide_index=True, alt="Median stock and Treasury bond returns for Fed hikes and cuts")
    st.caption("Sources · " + " · ".join(f"[{source['label']}]({source['url']})" for source in result["sources"]))
