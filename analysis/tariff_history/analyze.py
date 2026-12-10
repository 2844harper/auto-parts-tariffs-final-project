"""Build historical duty and sourcing series from component_monthly.csv."""

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "dashboard"))
from charts import duty_rate_figure, share_trend_figure, sourcing_heatmap  # noqa: E402

VALUE = "customs_value_usd"
DUTY = "calculated_duties_usd"
KEYS = ["component_code", "component"]
DEFAULT_CODE = "8507600010"
TOP_ORIGINS_SHOWN = 4
FOCUS_COUNTRIES = ("China", "Japan", "South Korea")


def load_monthly(path: Path) -> pd.DataFrame:
    """Read 2022-2025 rows and add duty_rate_pct and import_share.

    Input is component_monthly.csv. Each row is matched to the World customs
    value of the same month and product.
    """
    data = pd.read_csv(path, dtype={"component_code": str}, parse_dates=["month"])
    data = data[data.month.dt.year.between(2022, 2025)].copy()
    assert not data.duplicated(["month", "country", "component_code"]).any()
    world = data[data.country.eq("World")]
    assert world.groupby("component_code").month.nunique().eq(48).all()
    world_values = world[["month", "component_code", VALUE]].rename(
        columns={VALUE: "world_customs_value_usd"}
    )
    data = data.merge(
        world_values, on=["month", "component_code"], how="left", validate="many_to_one"
    )
    assert data.world_customs_value_usd.gt(0).all()
    data["duty_rate_pct"] = 100 * data[DUTY] / data[VALUE].where(data[VALUE] > 0)
    data["import_share"] = (data[VALUE] / data.world_customs_value_usd).where(
        data.country.ne("World")
    )
    return data


def annual_world_rates(data: pd.DataFrame) -> pd.DataFrame:
    """Return the World duty rate per product and year, weighted by value."""
    annual = (
        data[data.country.eq("World")]
        .assign(year=lambda frame: frame.month.dt.year)
        .groupby(KEYS + ["year"], as_index=False)[[VALUE, DUTY]]
        .sum()
    )
    annual["duty_rate_pct"] = 100 * annual[DUTY] / annual[VALUE]
    return annual


def baseline_shares(data: pd.DataFrame) -> pd.DataFrame:
    """Return each origin's 2024 customs value divided by the World total."""
    in_2024 = data[data.month.dt.year.eq(2024)]
    sources = in_2024[in_2024.country.ne("World")]
    baseline = sources.groupby(KEYS + ["country"], as_index=False)[VALUE].sum()
    totals = in_2024[in_2024.country.eq("World")].groupby("component_code")[VALUE].sum()
    baseline["baseline_share"] = baseline[VALUE] / baseline.component_code.map(totals)
    share_sums = baseline.groupby("component_code").baseline_share.sum()
    assert share_sums.sub(1).abs().lt(1e-10).all()
    return baseline


def main():
    """Write the CSV tables and the two HTML charts to the output folder."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, default=Path("."))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    data = load_monthly(args.input)
    annual = annual_world_rates(data)
    baseline = baseline_shares(data)
    data.to_csv(args.out / "monthly_tariff_exposure.csv", index=False)
    annual.to_csv(args.out / "annual_world_duty_rates.csv", index=False)
    baseline.to_csv(args.out / "baseline_shares.csv", index=False)

    top_origins = {
        code: list(
            dict.fromkeys(
                rows.nlargest(TOP_ORIGINS_SHOWN, "baseline_share").country.tolist()
                + [c for c in FOCUS_COUNTRIES if c in set(rows.country)]
            )
        )
        for code, rows in baseline.groupby("component_code")
    }
    duty_rate_figure(data, top_origins, DEFAULT_CODE).write_html(
        args.out / "tariff_exposure_2022_2025.html"
    )
    share_trend_figure(data, top_origins, DEFAULT_CODE).write_html(
        args.out / "share_trends_2022_2025.html"
    )
    sourcing_heatmap(baseline).write_html(args.out / "baseline_sourcing_heatmap.html")

    print(
        annual.pivot(index="component", columns="year", values="duty_rate_pct")
        .round(2)
        .to_string()
    )
    print(
        baseline[baseline.component_code.eq(DEFAULT_CODE)]
        .nlargest(TOP_ORIGINS_SHOWN, "baseline_share")
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
