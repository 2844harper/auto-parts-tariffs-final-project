"""Build finished BEV metrics from two matching DataWeb exports."""

import argparse
import calendar
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

# Map the three DataWeb worksheets to output columns. The quantity is a vehicle count.
MEASURES = {
    "Customs Value": "customs_value_usd",
    "Calculated Duties": "calculated_duties_usd",
    "First Unit of Quantity": "vehicle_count",
}
# All rows cover HS 870380, so month and origin identify each observation.
KEY = ["month", "country"]


def read_export(path):
    """Read one DataWeb workbook into a monthly table by origin."""
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        # Check the query scope and units before combining the two exports.
        settings = dict(wb["Query Parameters"].values)
        expected = {
            "Commodity List": "870380",
            "Data Format": "1",
            "Timeframe Aggregation": "Monthly",
            "Trade Flow": "Imports For Consumption",
        }
        if any(settings[k] != v for k, v in expected.items()):
            raise ValueError(f"Unexpected query settings in {path}")
        parts = []
        for sheet, field in MEASURES.items():
            # Skip the worksheet preamble and process rows for this measure.
            rows = iter(wb[sheet].values)
            header = next(r for r in rows if r[0] == "Data Type")
            result = []
            for raw in rows:
                if raw[0] != sheet:
                    continue
                row = dict(zip(header, raw))
                # Expand month columns to rows. The World export has no Country column.
                for month in range(1, 13):
                    label = calendar.month_name[month]
                    item = {
                        "month": pd.Timestamp(int(row["Year"]), month, 1),
                        "country": row.get("Country", "World"),
                        field: row[label],
                    }
                    if field == "vehicle_count":
                        # Keep the suppression flag alongside the reported count.
                        if row["Quantity Description"] != "number":
                            raise ValueError(f"Unexpected vehicle unit in {path}")
                        item["quantity_suppressed"] = row[f"{label}_Suppressed"]
                    result.append(item)
            # Reject duplicate keys within a sheet before aligning the three measures.
            parts.append(pd.DataFrame(result).set_index(KEY, verify_integrity=True))
        return pd.concat(parts, axis=1).reset_index()
    finally:
        wb.close()


def add_metrics(data):
    """Compute the observed duty rate and average dollar amounts per vehicle."""
    value = data.customs_value_usd
    # Per-vehicle amounts require a positive count with no suppression flag.
    count = data.vehicle_count.where(
        data.vehicle_count.gt(0) & data.quantity_suppressed.eq(0)
    )
    # The duty rate uses customs value as its denominator and does not depend on vehicle counts.
    return data.assign(
        observed_duty_rate_pct=100
        * data.calculated_duties_usd
        / value.where(value.gt(0)),
        customs_value_per_ev_usd=value / count,
        calculated_duty_per_ev_usd=data.calculated_duties_usd / count,
    )


def main():
    # Accept the country breakout and the independent World export.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exports", nargs=2, type=Path)
    parser.add_argument("--out", type=Path, default=Path("."))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    # Stack both exports and require one complete row per month and origin.
    data = pd.concat(
        [read_export(p) for p in args.exports], ignore_index=True
    ).sort_values(KEY)
    fields = list(MEASURES.values())
    if (
        data.duplicated(KEY).any()
        or data[fields + ["quantity_suppressed"]].isna().any().any()
    ):
        raise ValueError("Duplicate rows or missing source measures")
    # Require a World reference for every month in the four-year period.
    world = data[data.country.eq("World")].set_index("month")
    if not world.index.equals(pd.date_range("2022-01-01", "2025-12-01", freq="MS")):
        raise ValueError("Expected one World row for each of the 48 months")
    # Sum countries without the World row, then subtract the independent World totals.
    countries = data[data.country.ne("World")].groupby("month")[fields].sum()
    differences = countries.sub(world[fields])
    differences.to_csv(args.out / "monthly_country_minus_world.csv")
    # Write monthly metrics for each origin and for World.
    add_metrics(data).assign(hs_code="870380").to_csv(
        args.out / "finished_ev_monthly.csv", index=False
    )
    # Sum World amounts and counts before calculating annual ratios.
    # The maximum flag marks the year if any monthly count is suppressed.
    annual = (
        world.groupby(world.index.year.rename("year"))
        .agg({**dict.fromkeys(fields, "sum"), "quantity_suppressed": "max"})
        .reset_index()
    )
    annual = add_metrics(annual)
    annual.to_csv(args.out / "finished_ev_annual_world.csv", index=False)
    # Print the annual metrics and summarize reconciliation and quantity flags.
    print(annual.to_string(index=False))
    print("Nonzero reconciliation differences:", differences.ne(0).sum().to_dict())
    print("Flagged quantity rows:", data.quantity_suppressed.ne(0).sum())


if __name__ == "__main__":
    main()
