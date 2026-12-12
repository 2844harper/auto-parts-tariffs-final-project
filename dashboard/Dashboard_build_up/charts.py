"""Build the project's Plotly figures with one shared style."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

TEMPLATE = "plotly_white"
COUNTRY_COLORS = {
    "China": "#007E77",
    "Japan": "#4759A1",
    "South Korea": "#B37032",
    "World": "#697789",
}
FALLBACK_COLORS = ("#795083", "#A8473F", "#5C8A3A", "#8C7B2E")
SCENARIO_COLORS = {"Automaker cost": "#B37032", "Buyer price increase": "#007E77"}
HEATMAP_COLORSCALE = "Blues"


def country_color(country: str, position: int = 0) -> str:
    """Return the fixed color for a country, or a fallback by list position."""
    return COUNTRY_COLORS.get(country, FALLBACK_COLORS[position % len(FALLBACK_COLORS)])


def color_map(countries: list[str]) -> dict[str, str]:
    """Map each country in a chart to its color."""
    return {name: country_color(name, i) for i, name in enumerate(countries)}


def origin_trend_figure(
    chart: pd.DataFrame, value_column: str, axis_title: str
) -> go.Figure:
    """Draw one monthly line per origin.

    chart needs the columns month, country, and value_column.
    """
    countries = list(dict.fromkeys(chart["country"]))
    figure = px.line(
        chart,
        x="month",
        y=value_column,
        color="country",
        labels={"month": "Month", value_column: axis_title, "country": "Origin"},
        color_discrete_map=color_map(countries),
        template=TEMPLATE,
    )
    figure.update_layout(
        height=340,
        margin=dict(l=5, r=5, t=70, b=0),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title_text=""),
    )
    figure.update_yaxes(rangemode="tozero", ticksuffix="%")
    return figure


def scenario_figure(lines: pd.DataFrame, hover_columns: list[str]) -> go.Figure:
    """Draw automaker cost and buyer price increase by month.

    lines is long format with Month, Who sees the increase, and
    Added dollars per vehicle.
    """
    figure = px.line(
        lines,
        x="Month",
        y="Added dollars per vehicle",
        color="Who sees the increase",
        line_dash="Who sees the increase",
        markers=True,
        hover_data=hover_columns,
        color_discrete_map=SCENARIO_COLORS,
        template=TEMPLATE,
    )
    figure.update_layout(
        height=380,
        margin=dict(l=8, r=8, t=70, b=8),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title_text=""),
    )
    figure.update_xaxes(dtick=1, title="Months since tariff increase")
    figure.update_yaxes(rangemode="tozero", tickprefix="$")
    return figure


def _product_dropdown_figure(
    data: pd.DataFrame,
    countries_by_code: dict[str, list[str]],
    default_code: str,
    value_column: str,
    axis_title: str,
    title_suffix: str,
    scale: float = 1.0,
) -> go.Figure:
    """Draw one monthly line per country with a dropdown that switches product.

    data holds one row per month, country, and component_code.
    countries_by_code lists the countries to draw for each component_code.
    """
    months = pd.date_range("2022-01-01", "2025-12-01", freq="MS")
    traces = []
    names = {}
    for code, rows in data.groupby("component_code"):
        names[code] = rows.component.iloc[0]
        for position, country in enumerate(countries_by_code[code]):
            observed = rows[rows.country.eq(country)].set_index("month").reindex(months)
            line = dict(
                width=3 if country == "World" else 1.7,
                color=country_color(country, position),
            )
            scatter = go.Scatter(
                x=observed.index,
                y=observed[value_column] * scale,
                name=country,
                mode="lines",
                line=line,
                visible=code == default_code,
            )
            traces.append((code, scatter))

    buttons = [
        dict(
            label=label,
            method="update",
            args=[
                {"visible": [trace_code == code for trace_code, _ in traces]},
                {"title": f"{label} · {title_suffix}"},
            ],
        )
        for code, label in names.items()
    ]
    figure = go.Figure([trace for _, trace in traces])
    figure.update_layout(
        title=f"{names[default_code]} · {title_suffix}",
        xaxis_title="Month",
        yaxis_title=axis_title,
        template=TEMPLATE,
        margin=dict(t=135, l=70, r=40, b=65),
        updatemenus=[
            dict(x=0, y=1.15, active=list(names).index(default_code), buttons=buttons)
        ],
    )
    return figure


def duty_rate_figure(
    data: pd.DataFrame, top_origins: dict[str, list[str]], default_code: str
) -> go.Figure:
    """Draw monthly duty rates for World and the top origins of each product."""
    countries = {code: ["World", *origins] for code, origins in top_origins.items()}
    return _product_dropdown_figure(
        data,
        countries,
        default_code,
        "duty_rate_pct",
        "Calculated duties / customs value (%)",
        "Calculated duties as a share of customs value",
    )


def share_trend_figure(
    data: pd.DataFrame, top_origins: dict[str, list[str]], default_code: str
) -> go.Figure:
    """Draw each top origin's monthly share of U.S. imports for every product."""
    return _product_dropdown_figure(
        data,
        top_origins,
        default_code,
        "import_share",
        "Share of total U.S. imports (%)",
        "Monthly share of U.S. imports",
        scale=100,
    )


def sourcing_heatmap(
    baseline: pd.DataFrame, value_column: str = "customs_value_usd", top_n: int = 10
) -> go.Figure:
    """Draw 2024 sourcing shares for the top origins by import value.

    baseline needs country, component, baseline_share, and value_column.
    """
    top_origins = baseline.groupby("country")[value_column].sum().nlargest(top_n).index
    matrix = baseline.pivot(
        index="country", columns="component", values="baseline_share"
    ).reindex(top_origins)
    figure = go.Figure(
        go.Heatmap(
            z=matrix * 100,
            x=matrix.columns,
            y=matrix.index,
            colorscale=HEATMAP_COLORSCALE,
            colorbar=dict(title="Share (%)"),
        )
    )
    figure.update_layout(
        title=(
            f"2024 sourcing shares · Top {top_n} origins by import value "
            "across these categories"
        ),
        template=TEMPLATE,
        margin=dict(b=200),
    )
    return figure


def comparison_figure(frame: pd.DataFrame) -> go.Figure:
    """Draw grouped bars of automaker cost and buyer price increase per scenario.

    The frame includes a calculation for each of the two metrics.
    """
    lines = frame.melt(
        id_vars=["Scenario", "Automaker calculation", "Buyer calculation"],
        value_vars=["Automaker cost", "Buyer price increase"],
        var_name="Who sees the increase",
        value_name="Added dollars per vehicle",
    )
    lines["Calculation"] = lines["Automaker calculation"].where(
        lines["Who sees the increase"].eq("Automaker cost"), lines["Buyer calculation"]
    )
    figure = px.bar(
        lines,
        x="Scenario",
        y="Added dollars per vehicle",
        color="Who sees the increase",
        barmode="group",
        text_auto="$.2f",
        custom_data=["Calculation"],
        color_discrete_map=SCENARIO_COLORS,
        template=TEMPLATE,
    )
    figure.update_traces(hovertemplate="<b>%{x}</b><br>%{customdata[0]}<extra></extra>")
    figure.update_layout(
        height=380,
        margin=dict(l=8, r=8, t=70, b=8),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title_text=""),
    )
    figure.update_xaxes(title="")
    figure.update_yaxes(rangemode="tozero", tickprefix="$")
    return figure
