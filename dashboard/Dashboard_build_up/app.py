"""Explore national EV import data and simulate tariff costs per vehicle."""

from dataclasses import asdict

import pandas as pd

import streamlit as st
from neo4j.exceptions import DriverError, Neo4jError

from charts import comparison_figure, origin_trend_figure, scenario_figure
from model import Scenario, estimate
from timeline import monthly_path
from trade import (
    BATTERY,
    FOCUS_COUNTRIES,
    LITHIUM,
    SYSTEMS,
    CsvTrade,
    Neo4jTrade,
    baseline_sourcing,
    connect,
    load_rows,
    settings,
)

IMPORTER_PASS_ON = 1.0
SUPPLIER_PASS_ON = 0.8


def default_spending(code: str) -> float:
    """Return the illustrative input spending per vehicle for a category."""
    return 8000.0 if code == BATTERY else 400.0


def comparison_row(
    label: str, spending: float, share: float, tariff: float, retail: float
) -> dict:
    """Estimate one scenario and return its eventual cost and price changes.

    share, tariff, and retail are fractions. Spending is dollars per vehicle.
    """
    scenario = estimate(
        spending, 1.0, share, tariff, (IMPORTER_PASS_ON, SUPPLIER_PASS_ON, retail)
    )
    duty_formula, automaker_formula, buyer_formula = scenario_formulas(
        scenario, spending, 1.0, share, tariff, (IMPORTER_PASS_ON, SUPPLIER_PASS_ON, retail)
    )
    return {
        "Scenario": label,
        "Automaker cost": scenario.automaker_cost,
        "Buyer price increase": scenario.buyer_increase,
        "Automaker calculation": "<br>".join((duty_formula, automaker_formula)),
        "Buyer calculation": "<br>".join(
            (duty_formula, automaker_formula, buyer_formula)
        ),
    }


def dollars(value: float | None) -> str:
    """Format a reported or simulated dollar amount."""
    return f"${value:,.2f}" if value is not None else "Unavailable"


def scenario_formulas(
    scenario: Scenario,
    spending: float,
    imported: float,
    origin_share: float,
    tariff: float,
    pass_through: tuple[float, float, float],
) -> tuple[str, str, str]:
    """Show the three calculation steps using the scenario's actual inputs."""
    importer, supplier, retail = pass_through
    return (
        f"Added duty: {dollars(spending)} × {imported:.0%} imported × "
        f"{origin_share:.6%} origin share × {tariff:.0%} added tariff "
        f"≈ {dollars(scenario.duty)}",
        f"Automaker cost: {dollars(scenario.duty)} × "
        f"{importer:.0%} importer × {supplier:.0%} supplier "
        f"≈ {dollars(scenario.automaker_cost)}",
        f"Buyer price increase: {dollars(scenario.automaker_cost)} × "
        f"{retail:.0%} buyer pass-through ≈ {dollars(scenario.buyer_increase)}",
    )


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
        "Compare over time",
        ("Import share", "Effective duty rate"),
        horizontal=True,
    )
    dates = sorted({row["month"] for row in rows if row["country"] == "World"})
    available_countries = {row["country"] for row in rows}
    chart_countries = [
        name
        for name in dict.fromkeys((*FOCUS_COUNTRIES, country))
        if name in available_countries and name != "World"
    ]

    if metric == "Import share":
        series_name = "Share of total U.S. imports (%)"
        value_column = "import_share"
        st.caption(
            "Each line is that country's share of U.S. imports for this part "
            "in that month. The denominator includes all origins, including "
            "countries outside the chart."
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
        .reindex(
            pd.MultiIndex.from_product(
                [chart_countries, dates], names=["country", "month"]
            )
        )
        .reset_index()
    )
    if metric == "Import share":
        chart[value_column] *= 100
    chart["month"] = pd.to_datetime(chart["month"])
    if chart[value_column].notna().any():
        figure = origin_trend_figure(chart, value_column, series_name)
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
    cards[2].metric(
        "Effective duty rate", f"{rate:.2f}%" if rate is not None else "Unavailable"
    )
    cards[3].metric("Calculated duties", dollars(selected.get("calculated_duties_usd")))
    st.caption(
        "The team's exports include dollar values. Shipment quantity is unavailable."
    )


def render_comparison(code: str, weights: dict[str, float]):
    """Compare two origins at one tariff, or two pass-through rates for one origin."""
    st.subheader("3. Compare two scenarios")
    origins = sorted(weights, key=weights.get, reverse=True)
    if len(origins) < 2:
        st.info("At least two origins with 2024 sourcing shares are needed.")
        return

    mode = st.radio(
        "Comparison",
        ("Two origins, same tariff", "Two pass-through rates, same tariff"),
        horizontal=True,
        key="compare_mode",
    )
    inputs = st.columns(2)
    spending = inputs[0].number_input(
        "Input spending per vehicle ($)",
        min_value=0.0,
        value=default_spending(code),
        step=50.0,
        key=f"compare_spending_{code}",
    )
    tariff = inputs[1].slider(
        "Added tariff (percentage points)", 0, 25, 10, key="compare_tariff"
    )

    picks = st.columns(3)
    if mode == "Two origins, same tariff":
        first = picks[0].selectbox("Origin A", origins, index=0, key="compare_a")
        second = picks[1].selectbox("Origin B", origins, index=1, key="compare_b")
        retail = picks[2].slider(
            "Pass-through to buyers (%)", 0, 100, 50, key="compare_retail"
        )
        cases = [
            (f"{tag}: {name} ({weights[name]:.1%} share)", weights[name], retail)
            for tag, name in (("A", first), ("B", second))
        ]
    else:
        name = picks[0].selectbox("Origin", origins, key="compare_origin")
        low = picks[1].slider("Pass-through A (%)", 0, 100, 25, key="compare_low")
        high = picks[2].slider("Pass-through B (%)", 0, 100, 75, key="compare_high")
        cases = [
            (f"{tag}: {rate}% pass-through", weights[name], rate)
            for tag, rate in (("A", low), ("B", high))
        ]

    frame = pd.DataFrame(
        comparison_row(label, spending, share, tariff / 100, retail / 100)
        for label, share, retail in cases
    )
    st.plotly_chart(comparison_figure(frame), width="stretch")
    st.dataframe(
        frame[["Scenario", "Automaker cost", "Buyer price increase"]].round(2),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "Hover over a bar to see the calculation. Eventual change per vehicle. "
        "Assumes all of the input is imported, the "
        "importer passes on 100%, and the supplier passes on 80%."
    )


def render_scenario(code: str, weights: dict[str, float], country: str):
    """Show the effect of an added duty on costs and the buyer's price."""
    st.subheader("2. How much more could a buyer pay?")
    if country not in weights:
        st.info("Choose an import origin with a 2024 sourcing share to run a scenario.")
        return

    battery = code == BATTERY
    route = (
        "Imported traction battery"
        if battery
        else "U.S.-made battery using imported lithium"
    )
    supplier = "Battery supplier" if battery else "U.S. battery maker"
    st.write(f"**{route}** · Tariff on imports from **{country}**")
    st.caption(
        f"Illustrative U.S.-assembled EV. {country} supplied {weights[country]:.2%} "
        "of U.S. imports in this category in 2024. The model uses that share "
        "to approximate sourcing."
    )

    inputs = st.columns(2)
    extra = inputs[0].slider("Added tariff (percentage points)", 0, 25, 10)
    retail = inputs[1].slider(
        "Share of automaker cost passed to buyers (%)", 0, 100, 50
    )

    with st.expander("Advanced assumptions"):
        amounts = st.columns(2)
        amount = amounts[0].number_input(
            "Input spending per vehicle ($)",
            min_value=0.0,
            value=default_spending(code),
            step=50.0,
            key=f"spending_{code}",
        )
        imported = amounts[1].slider("Share of spending imported (%)", 0, 100, 100)
        rates = st.columns(2)
        importer_rate = rates[0].slider("Importer passes on (%)", 0, 100, 100)
        supplier_rate = rates[1].slider(f"{supplier} passes on (%)", 0, 100, 80)
        timing = st.columns(3)
        automaker_delay = timing[0].slider(
            "Delay before automaker pays (months)", 0, 3, 1
        )
        retail_delay = timing[1].slider("Additional retail delay (months)", 0, 3, 0)
        phase_in = timing[2].selectbox("Retail phase-in (months)", (0, 3, 6), index=1)
        effective_date = st.date_input(
            "Tariff effective month",
            value=None,
            help=(
                "Optional. Choose any day in the effective month to label "
                "the scenario calendar."
            ),
        )

    pass_through = (importer_rate / 100, supplier_rate / 100, retail / 100)
    scenario = estimate(
        amount,
        imported / 100,
        weights[country],
        extra / 100,
        pass_through,
    )
    duty_formula, automaker_formula, buyer_formula = scenario_formulas(
        scenario, amount, imported / 100, weights[country], extra / 100, pass_through
    )
    metrics = st.columns(3)
    metrics[0].metric(
        "Buyer eventually pays more",
        dollars(scenario.buyer_increase),
        help=buyer_formula.replace("$", r"\$"),
    )
    metrics[1].metric(
        "Extra cost reaching automaker",
        dollars(scenario.automaker_cost),
        help=automaker_formula.replace("$", r"\$"),
    )
    metrics[2].metric(
        "Added duty at the border",
        dollars(scenario.duty),
        help=duty_formula.replace("$", r"\$"),
    )
    st.caption(
        f"Per vehicle. The importer passes on {importer_rate}%, the supplier passes on "
        f"{supplier_rate}%, and the automaker passes on {retail}% of the "
        "costs each receives."
    )

    st.subheader("Cost and price over time")
    path = pd.DataFrame(monthly_path(scenario, automaker_delay, retail_delay, phase_in))
    identifiers = ["Month"]
    start_label = "Month 1 is when the tariff starts."
    if effective_date is not None:
        first_month = pd.Timestamp(effective_date).replace(day=1)
        path.insert(
            1,
            "Calendar month",
            pd.date_range(first_month, periods=len(path), freq="MS").strftime("%Y-%m"),
        )
        identifiers.append("Calendar month")
        start_label = f"Month 1 is {first_month:%B %Y}, when the tariff starts."
    lines = path.melt(
        id_vars=identifiers,
        value_vars=["Automaker cost", "Buyer price increase"],
        var_name="Who sees the increase",
        value_name="Added dollars per vehicle",
    )
    timeline = scenario_figure(lines, identifiers[1:])
    st.plotly_chart(timeline, width="stretch")

    if scenario.buyer_increase > 0:
        first = int(path.loc[path["Buyer price increase"].gt(0), "Month"].iloc[0])
        full = int(
            path.loc[
                path["Buyer price increase"].ge(scenario.buyer_increase), "Month"
            ].iloc[0]
        )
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
            detail.rename(
                columns={
                    "name": "Layer",
                    "incoming": "Received ($)",
                    "absorbed": "Absorbed ($)",
                    "passed_on": "Passed forward ($)",
                }
            ).round(2),
            hide_index=True,
            width="stretch",
        )


def main():
    """Render graph-backed historical metrics and the two procurement scenarios."""
    st.set_page_config(page_title="EV Tariff Explorer", layout="wide")
    st.title("EV Tariff Explorer")
    st.write("2025 Tesla Model Y Performance · U.S.-assembled reference vehicle")
    st.caption(
        "Trade figures cover national U.S. imports by product category. "
        "The vehicle identifies "
        "where components fit, and the scenario estimates a hypothetical cost increase."
    )
    st.markdown(
        "[NHTSA vehicle information]"
        "(https://www.nhtsa.gov/sites/nhtsa.gov/files/2025-04/"
        "MY2025-AALA-Alphabetical%204_7_2025.pdf#page=7)"
    )
    try:
        overrides = dict(st.secrets.get("neo4j", {}))
    except FileNotFoundError:
        overrides = {}
    env = settings(overrides)
    st.caption(
        "Data source: Neo4j" if env["uri"] else "Data source: team CSV · local preview"
    )

    system = st.radio("Vehicle system", list(SYSTEMS), horizontal=True)
    try:
        trade = trade_source(**env)
        categories = trade.categories(system)
        if not categories:
            st.warning(
                "No categories found. Load the project trade data into Neo4j first."
            )
            return

        codes = [code for code in SYSTEMS[system] if code in categories]
        code = st.selectbox("Part category", codes, format_func=categories.__getitem__)
        rows = trade.history(system, code)
    except (DriverError, Neo4jError, OSError, ValueError):
        st.error(
            "Could not load the trade data. "
            "Check the database settings and import step."
        )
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
    month = filters[1].selectbox(
        "Import month", months, format_func=lambda value: value[:7]
    )
    render_history(rows, country, month)
    if code in (BATTERY, LITHIUM):
        st.divider()
        weights = baseline_sourcing(rows)
        render_scenario(code, weights, country)
        render_comparison(code, weights)


if __name__ == "__main__":
    main()
