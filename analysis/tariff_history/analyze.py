"""Build historical duty and sourcing series from component_monthly.csv."""
import argparse
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, default=Path("."))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(args.input, dtype={"component_code": str}, parse_dates=["month"])
    data = data[data.month.dt.year.between(2022, 2025)].copy()
    keys = ["component_code", "component"]
    value = "customs_value_usd"
    duty = "calculated_duties_usd"
    assert not data.duplicated(["month", "country", "component_code"]).any()
    world = data[data.country.eq("World")].copy()
    assert world.groupby("component_code").month.nunique().eq(48).all()
    data = data.merge(world[["month", "component_code", value]].rename(
        columns={value: "world_customs_value_usd"}), on=["month", "component_code"],
        how="left", validate="many_to_one")
    assert data.world_customs_value_usd.gt(0).all()
    data["duty_rate_pct"] = 100 * data[duty] / data[value].where(data[value] > 0)
    data["import_share"] = (data[value] / data.world_customs_value_usd).where(data.country.ne("World"))
    data.to_csv(args.out / "monthly_tariff_exposure.csv", index=False)
    annual = world.assign(year=world.month.dt.year).groupby(keys + ["year"], as_index=False)[[value, duty]].sum()
    annual["duty_rate_pct"] = 100 * annual[duty] / annual[value]
    annual.to_csv(args.out / "annual_world_duty_rates.csv", index=False)
    sources = data[data.month.dt.year.eq(2024) & data.country.ne("World")]
    baseline = sources.groupby(keys + ["country"], as_index=False)[value].sum()
    totals = world[world.month.dt.year.eq(2024)].groupby("component_code")[value].sum()
    baseline["baseline_share"] = baseline[value] / baseline.component_code.map(totals)
    assert baseline.groupby("component_code").baseline_share.sum().sub(1).abs().lt(1e-10).all()
    baseline.to_csv(args.out / "baseline_shares.csv", index=False)

    traces = []
    for code, rows in data.groupby("component_code"):
        top = baseline[baseline.component_code.eq(code)].nlargest(4, "baseline_share").country.tolist()
        for country in ["World", *top]:
            observed = rows[rows.country.eq(country)].sort_values("month").set_index("month").reindex(
                pd.date_range("2022-01-01", "2025-12-01", freq="MS"))
            traces.append((code, rows.component.iloc[0], go.Scatter(
                x=observed.index, y=observed.duty_rate_pct, name=country, mode="lines",
                line=dict(width=3 if country == "World" else 1.7), visible=code == "8507600010")))
    fig = go.Figure([trace for _, _, trace in traces])
    fig.update_layout(
        title="Traction lithium-ion batteries · Calculated duties as a share of customs value",
        xaxis_title="Month", yaxis_title="Calculated duties / customs value (%)",
        template="plotly_white", margin=dict(t=135, l=70, r=40, b=65),
        updatemenus=[dict(x=0, y=1.15, active=list(dict.fromkeys(c for c, _, _ in traces)).index("8507600010"),
                          buttons=[dict(label=label, method="update",
                                        args=[{"visible": [c == code for c, _, _ in traces]},
                                              {"title": f"{label} · Calculated duties as a share of customs value"}])
                                   for code, label in dict((c, n) for c, n, _ in traces).items()])])
    fig.write_html(args.out / "tariff_exposure_2022_2025.html")
    top_origins = baseline.groupby("country")[value].sum().nlargest(10).index
    matrix = baseline.pivot(index="country", columns="component", values="baseline_share").reindex(top_origins)
    heatmap = go.Figure(go.Heatmap(z=matrix * 100, x=matrix.columns, y=matrix.index,
                                   colorscale="Blues", colorbar=dict(title="Share (%)")))
    heatmap.update_layout(title="2024 sourcing shares · Top 10 origins by import value across these categories",
                          template="plotly_white", margin=dict(b=200))
    heatmap.write_html(args.out / "baseline_sourcing_heatmap.html")
    print(annual.pivot(index="component", columns="year", values="duty_rate_pct").round(2).to_string())
    print(baseline[baseline.component_code.eq("8507600010")].nlargest(4, "baseline_share").to_string(index=False))


if __name__ == "__main__":
    main()
