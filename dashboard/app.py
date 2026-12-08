"""Explore national EV import data and simulate tariff costs per vehicle."""

from dataclasses import asdict

import pandas as pd
import plotly.express as px
import streamlit as st
from neo4j.exceptions import DriverError, Neo4jError

from model import estimate
from timeline import monthly_path
from trade import (
    BATTERY, FOCUS_COUNTRIES, LITHIUM, SYSTEMS, CsvTrade, Neo4jTrade,
    baseline_sourcing, connect, load_rows, settings,
)


def dollars(value: float | None) -> str:
    """Format a reported or simulated dollar amount."""
    return f"${value:,.2f}" if value is not None else "Unavailable"


def share(value: float | None) -> str:
    """Format a fraction as a share or show that no observation exists."""
    return f"{value:.2%}" if value is not None else "Unavailable"


@st.cache_resource
def trade_source(uri: str, username: str, password: str, database: str):
    """Reuse a connection pool or load the committed local trade data."""
    if uri:
        return Neo4jTrade(connect(uri, username, password), database)
    return CsvTrade(load_rows())


def render_history(rows: list[dict], country: str, month: str):
    """Show one month's metrics and a comparable historical duty trend."""
    selected = next(
        (row for row in rows if row["country"] == country and row["month"] == month), {}
    )
    cards = st.columns(4)
    cards[0].metric("Import value", dollars(selected.get("customs_value_usd")))
    cards[1].metric("Calculated duties", dollars(selected.get("calculated_duties_usd")))
    rate = selected.get("duty_rate_pct")
    cards[2].metric("Effective duty rate", f"{rate:.2f}%" if rate is not None else "Unavailable")
    cards[3].metric("U.S. import share", share(selected.get("import_share")))
    st.caption("Import quantity is unavailable in the team's exports.")

    dates = sorted({row["month"] for row in rows if row["country"] == "World"})
    selected_countries = [country] if country == "World" else [country, "World"]
    series = pd.DataFrame(rows)
    graph = (
        series[series["country"].isin(selected_countries)]
        .set_index(["country", "month"])
        .reindex(pd.MultiIndex.from_product(
            [selected_countries, dates], names=["country", "month"]
        ))
        .reset_index()
    )
    graph["month"] = pd.to_datetime(graph["month"])
    figure = px.line(
        graph, x="month", y="duty_rate_pct", color="country",
        labels={"month": "Month", "duty_rate_pct": "Effective duty rate (%)", "country": "Origin"},
        color_discrete_sequence=["#007E77", "#697789"],
    )
    figure.update_layout(margin=dict(l=5, r=5, t=15, b=0), height=280)
    st.plotly_chart(figure, width="stretch")


def render_scenario(code: str, weights: dict[str, float], history_country: str):
    """Render a layer-by-layer scenario for the battery or its upstream material."""
    st.subheader("Tariff pass-through")
    if not weights:
        st.info("This category has no usable 2024 sourcing weights.")
        return

    battery = code == BATTERY
    route = "Imported traction battery" if battery else "U.S.-made battery using imported lithium"
    st.caption(
        f"{route}. Estimates are per vehicle. National import shares proxy sourcing for the "
        "illustrative vehicle. Spending, import exposure and pass-through are adjustable assumptions."
    )
    origins = sorted(weights, key=weights.get, reverse=True)
    country = st.selectbox(
        "Origin affected by the added tariff", origins,
        index=origins.index(history_country) if history_country in weights else 0,
        key=f"scenario_{code}_{history_country}",
    )
    st.caption(f"2024 U.S. import share for {country}: {weights[country]:.2%}.")
    input_cols = st.columns(3)
    amount = input_cols[0].number_input(
        "Input spending per vehicle ($)", min_value=0.0,
        value=8000.0 if battery else 400.0, step=50.0, key=f"spending_{code}",
    )
    imported = input_cols[1].slider("Share of spending imported (%)", 0, 100, 100)
    extra = input_cols[2].slider("Extra tariff (percentage points)", 0, 25, 10)

    with st.expander("Pass-through and timing", expanded=True):
        rates = st.columns(3)
        supplier = "Battery supplier" if battery else "U.S. battery maker"
        pass_through = (
            rates[0].slider("Importer passes on (%)", 0, 100, 100) / 100,
            rates[1].slider(f"{supplier} passes on (%)", 0, 100, 80) / 100,
            rates[2].slider("Automaker passes on (%)", 0, 100, 50) / 100,
        )
        timing = st.columns(3)
        automaker_delay = timing[0].slider("Delay before automaker pays (months)", 0, 3, 1)
        retail_delay = timing[1].slider("Additional retail delay (months)", 0, 3, 0)
        phase_in = timing[2].selectbox("Retail phase-in (months)", (0, 3, 6), index=1)

    scenario = estimate(amount, imported / 100, weights[country], extra / 100, pass_through)
    metrics = st.columns(3)
    metrics[0].metric("Additional duty per vehicle", dollars(scenario.duty))
    metrics[1].metric("Added automaker cost", dollars(scenario.automaker_cost))
    metrics[2].metric("Eventual buyer price increase", dollars(scenario.buyer_increase))

    split = pd.DataFrame([
        {"Who pays": name, "Amount ($)": amount}
        for name, amount in (
            ("Importer", scenario.layers[0].absorbed), (supplier, scenario.layers[1].absorbed),
            ("Automaker", scenario.layers[2].absorbed), ("Buyer", scenario.buyer_increase)
        )
    ])
    path = pd.DataFrame(monthly_path(scenario, automaker_delay, retail_delay, phase_in))
    path = path.melt("Month", var_name="Series", value_name="Amount ($)")
    left, right = st.columns(2)
    with left:
        st.subheader("Who bears the added duty?")
        allocation = px.bar(
            split, x="Amount ($)", y="Who pays", orientation="h",
            color_discrete_sequence=["#007E77"],
        )
        allocation.update_layout(height=255, margin=dict(l=5, r=5, t=10, b=5), yaxis_title=None)
        allocation.update_yaxes(autorange="reversed")
        st.plotly_chart(allocation, width="stretch")
    with right:
        st.subheader("Cost and price over time")
        timeline = px.line(
            path, x="Month", y="Amount ($)", color="Series", line_dash="Series",
            color_discrete_sequence=["#697789", "#B37032", "#007E77"],
        )
        timeline.update_layout(
            height=255, margin=dict(l=5, r=5, t=10, b=5),
            legend=dict(orientation="h", y=-0.3, title_text=""),
        )
        timeline.update_xaxes(dtick=1)
        st.plotly_chart(timeline, width="stretch")
    st.caption("Month 1 is the tariff's effective month. Each amount is per vehicle in that month.")

    with st.expander("See the calculation by layer"):
        detail = pd.DataFrame(asdict(layer) for layer in scenario.layers)
        detail["name"] = ["Importer", supplier, "Automaker"]
        st.dataframe(
            detail.rename(columns={
                "name": "Layer", "incoming": "Received ($)", "absorbed": "Absorbed ($)",
                "passed_on": "Passed forward ($)",
            }).round(2),
            hide_index=True, width="stretch",
        )


def main():
    """Render graph-backed historical metrics and the two procurement scenarios."""
    st.set_page_config(page_title="EV Tariff Explorer", layout="wide")
    st.title("EV Tariff Explorer")
    st.write("2025 Tesla Model Y Performance · U.S.-assembled vehicle illustration")
    st.caption(
        "Trade figures cover national U.S. imports by product category. The vehicle identifies "
        "where components fit, and the scenario estimates a hypothetical cost increase."
    )
    st.markdown(
        "[NHTSA vehicle information]"
        "(https://www.nhtsa.gov/sites/nhtsa.gov/files/2025-04/MY2025-AALA-Alphabetical%204_7_2025.pdf#page=7)"
    )
    try:
        overrides = dict(st.secrets.get("neo4j", {}))
    except FileNotFoundError:
        overrides = {}
    env = settings(overrides)
    st.caption("Data source: Neo4j" if env["uri"] else "Data source: team CSV · local preview")

    system = st.radio("Vehicle system", list(SYSTEMS), horizontal=True)
    try:
        trade = trade_source(**env)
        categories = trade.categories(system)
        if not categories:
            st.warning("No categories found. Load the project trade data into Neo4j first.")
            return

        codes = [code for code in SYSTEMS[system] if code in categories]
        code = st.selectbox("Part category", codes, format_func=categories.__getitem__)
        rows = trade.history(system, code)
    except (DriverError, Neo4jError, OSError, ValueError):
        st.error("Could not load the trade data. Check the database settings and import step.")
        return

    if not rows:
        st.warning("There are no observations for the selected part category.")
        return
    countries = {row["country"] for row in rows}
    origins = [name for name in (*FOCUS_COUNTRIES, "World") if name in countries]
    origins += sorted(countries.difference(origins))
    months = sorted({row["month"] for row in rows}, reverse=True)
    filters = st.columns(2)
    country = filters[0].selectbox("U.S. import origin", origins)
    month = filters[1].selectbox("Import month", months, format_func=lambda value: value[:7])
    st.subheader("U.S. imports for this part category")
    render_history(rows, country, month)
    if code in (BATTERY, LITHIUM):
        st.divider()
        render_scenario(code, baseline_sourcing(rows), country)


if __name__ == "__main__":
    main()
