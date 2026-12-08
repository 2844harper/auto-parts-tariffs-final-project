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
    """Compare sourcing over time and show the selected country-month metrics."""
    metric = st.radio(
        "Compare over time", ("Import share", "Effective duty rate"), horizontal=True,
    )
    dates = sorted({row["month"] for row in rows if row["country"] == "World"})
    available_countries = {row["country"] for row in rows}
    chart_countries = [
        name for name in dict.fromkeys((*FOCUS_COUNTRIES, country))
        if name in available_countries and name != "World"
    ]

    if metric == "Import share":
        series_name = "Share of total U.S. imports (%)"
        value_column = "import_share"
        st.caption(
            "Each line is that country's share of U.S. imports for this part in that month. "
            "The denominator includes all origins, including countries outside the chart."
        )
    else:
        series_name = "Effective duty rate (%)"
        value_column = "duty_rate_pct"
        if "World" in available_countries:
            chart_countries.append("World")
        st.caption("Effective duty rate is calculated duties divided by customs value.")

    observations = pd.DataFrame(rows)
    chart = (
        observations[observations["country"].isin(chart_countries)]
        .set_index(["country", "month"])
        .reindex(pd.MultiIndex.from_product(
            [chart_countries, dates], names=["country", "month"]
        ))
        .reset_index()
    )
    if metric == "Import share":
        chart[value_column] *= 100
    chart["month"] = pd.to_datetime(chart["month"])
    if chart[value_column].notna().any():
        figure = px.line(
            chart, x="month", y=value_column, color="country",
            labels={"month": "Month", value_column: series_name, "country": "Origin"},
            color_discrete_sequence=["#007E77", "#4759A1", "#B37032", "#795083", "#697789"],
        )
        figure.update_layout(
            height=300, margin=dict(l=5, r=5, t=32, b=0),
            legend=dict(orientation="h", y=1.02, x=0),
        )
        figure.update_yaxes(rangemode="tozero", ticksuffix="%")
        st.plotly_chart(figure, width="stretch")
    else:
        st.info("This category has no observations for the selected comparison.")

    st.markdown(f"**{country} · {month[:7]} snapshot**")
    selected = next(
        (row for row in rows if row["country"] == country and row["month"] == month), {}
    )
    cards = st.columns(4)
    cards[0].metric("Import share", share(selected.get("import_share")))
    cards[1].metric("Import value", dollars(selected.get("customs_value_usd")))
    rate = selected.get("duty_rate_pct")
    cards[2].metric("Effective duty rate", f"{rate:.2f}%" if rate is not None else "Unavailable")
    cards[3].metric("Calculated duties", dollars(selected.get("calculated_duties_usd")))
    st.caption("The team's exports include dollar values. Shipment quantity is unavailable.")


def render_scenario(code: str, weights: dict[str, float], country: str):
    """Show the effect of an added duty on costs and the buyer's price."""
    st.subheader("2. How much more could a buyer pay?")
    if country not in weights:
        st.info("Choose an import origin with a 2024 sourcing share to run a scenario.")
        return

    battery = code == BATTERY
    route = "Imported traction battery" if battery else "U.S.-made battery using imported lithium"
    supplier = "Battery supplier" if battery else "U.S. battery maker"
    st.write(f"**{route}** · Tariff on imports from **{country}**")
    st.caption(
        f"Illustrative U.S.-assembled EV. {country} supplied {weights[country]:.2%} "
        "of U.S. imports in this category in 2024. The model uses that share to approximate sourcing."
    )

    inputs = st.columns(2)
    extra = inputs[0].slider("Added tariff (percentage points)", 0, 25, 10)
    retail = inputs[1].slider("Share of automaker cost passed to buyers (%)", 0, 100, 50)

    with st.expander("Advanced assumptions"):
        amounts = st.columns(2)
        amount = amounts[0].number_input(
            "Input spending per vehicle ($)", min_value=0.0,
            value=8000.0 if battery else 400.0, step=50.0, key=f"spending_{code}",
        )
        imported = amounts[1].slider("Share of spending imported (%)", 0, 100, 100)
        rates = st.columns(2)
        importer_rate = rates[0].slider("Importer passes on (%)", 0, 100, 100)
        supplier_rate = rates[1].slider(f"{supplier} passes on (%)", 0, 100, 80)
        timing = st.columns(3)
        automaker_delay = timing[0].slider("Delay before automaker pays (months)", 0, 3, 1)
        retail_delay = timing[1].slider("Additional retail delay (months)", 0, 3, 0)
        phase_in = timing[2].selectbox("Retail phase-in (months)", (0, 3, 6), index=1)
        effective_date = st.date_input(
            "Tariff effective month", value=None,
            help="Optional. Choose any day in the effective month to label the scenario calendar.",
        )

    scenario = estimate(
        amount, imported / 100, weights[country], extra / 100,
        (importer_rate / 100, supplier_rate / 100, retail / 100),
    )
    metrics = st.columns(3)
    metrics[0].metric("Buyer eventually pays more", dollars(scenario.buyer_increase))
    metrics[1].metric("Extra cost reaching automaker", dollars(scenario.automaker_cost))
    metrics[2].metric("Added duty at the border", dollars(scenario.duty))
    st.caption(
        f"Per vehicle. The importer passes on {importer_rate}%, the supplier passes on "
        f"{supplier_rate}%, and the automaker passes on {retail}% of the costs each receives."
    )

    st.subheader("Cost and price over time")
    path = pd.DataFrame(monthly_path(scenario, automaker_delay, retail_delay, phase_in))
    identifiers = ["Month"]
    start_label = "Month 1 is when the tariff starts."
    if effective_date is not None:
        first_month = pd.Timestamp(effective_date).replace(day=1)
        path.insert(1, "Calendar month", pd.date_range(
            first_month, periods=len(path), freq="MS"
        ).strftime("%Y-%m"))
        identifiers.append("Calendar month")
        start_label = f"Month 1 is {first_month:%B %Y}, when the tariff starts."
    lines = path.melt(
        id_vars=identifiers, value_vars=["Automaker cost", "Buyer price increase"],
        var_name="Who sees the increase", value_name="Added dollars per vehicle",
    )
    timeline = px.line(
        lines, x="Month", y="Added dollars per vehicle",
        color="Who sees the increase", line_dash="Who sees the increase", markers=True,
        hover_data=identifiers[1:], color_discrete_sequence=["#B37032", "#007E77"],
    )
    timeline.update_layout(
        height=340, margin=dict(l=8, r=8, t=32, b=8),
        legend=dict(orientation="h", y=1.02, x=0, title_text=""),
    )
    timeline.update_xaxes(dtick=1, title="Months since tariff increase")
    timeline.update_yaxes(rangemode="tozero", tickprefix="$")
    st.plotly_chart(timeline, width="stretch")

    if scenario.buyer_increase > 0:
        first = int(path.loc[path["Buyer price increase"].gt(0), "Month"].iloc[0])
        full = int(path.loc[path["Buyer price increase"].ge(scenario.buyer_increase), "Month"].iloc[0])
        st.caption(
            f"{start_label} The buyer first sees an increase in month "
            f"{first} and the full {dollars(scenario.buyer_increase)} in month {full}."
        )
    else:
        st.caption(f"{start_label} The buyer price stays at its baseline.")

    with st.expander("See the month-by-month amounts"):
        st.dataframe(path.round(2), hide_index=True, width="stretch")

    with st.expander("See who absorbs the cost"):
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
    st.write("2025 Tesla Model Y Performance · U.S.-assembled reference vehicle")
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
    st.subheader("1. Where do U.S. imports come from?")
    filters = st.columns(2)
    country = filters[0].selectbox("U.S. import origin", origins)
    month = filters[1].selectbox("Import month", months, format_func=lambda value: value[:7])
    render_history(rows, country, month)
    if code in (BATTERY, LITHIUM):
        st.divider()
        render_scenario(code, baseline_sourcing(rows), country)


if __name__ == "__main__":
    main()
