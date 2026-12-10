"""Build historical duty and sourcing series from the DuckDB trade database."""

import argparse
import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "dashboard"))
from charts import duty_rate_figure, share_trend_figure, sourcing_heatmap  # noqa: E402

DEFAULT_DATABASE = Path(__file__).resolve().parents[2] / "data/output/imports.duckdb"
FIRST_YEAR = 2022
LAST_YEAR = 2025
BASELINE_YEAR = 2024
DEFAULT_CODE = "8507600010"
TOP_ORIGINS_SHOWN = 4
FOCUS_COUNTRIES = ("China", "Japan", "South Korea")

MONTHLY_SQL = """
SELECT c.month,
       c.country,
       c.component_code,
       c.component,
       CAST(c.customs_value_usd AS BIGINT) AS customs_value_usd,
       CAST(c.calculated_duties_usd AS BIGINT) AS calculated_duties_usd,
       CAST(w.customs_value_usd AS BIGINT) AS world_customs_value_usd,
       100.0 * c.calculated_duties_usd
           / NULLIF(c.customs_value_usd, 0) AS duty_rate_pct,
       CASE WHEN c.country <> 'World'
            THEN 1.0 * c.customs_value_usd / w.customs_value_usd
       END AS import_share
FROM component_monthly c
JOIN component_monthly w
  ON w.month = c.month
 AND w.component_code = c.component_code
 AND w.country = 'World'
WHERE year(c.month) BETWEEN ? AND ?
ORDER BY c.month, c.country, c.component_code
"""

ANNUAL_SQL = """
SELECT component_code,
       component,
       year(month) AS year,
       CAST(SUM(customs_value_usd) AS BIGINT) AS customs_value_usd,
       CAST(SUM(calculated_duties_usd) AS BIGINT) AS calculated_duties_usd,
       100.0 * SUM(calculated_duties_usd) / SUM(customs_value_usd) AS duty_rate_pct
FROM component_monthly
WHERE country = 'World' AND year(month) BETWEEN ? AND ?
GROUP BY component_code, component, year(month)
ORDER BY component_code, year
"""

BASELINE_SQL = """
WITH world AS (
    SELECT component_code, SUM(customs_value_usd) AS world_value
    FROM component_monthly
    WHERE country = 'World' AND year(month) = ?
    GROUP BY component_code
)
SELECT c.component_code,
       c.component,
       c.country,
       CAST(SUM(c.customs_value_usd) AS BIGINT) AS customs_value_usd,
       1.0 * SUM(c.customs_value_usd) / w.world_value AS baseline_share
FROM component_monthly c
JOIN world w USING (component_code)
WHERE c.country <> 'World' AND year(c.month) = ?
GROUP BY c.component_code, c.component, c.country, w.world_value
ORDER BY c.component_code, c.component, c.country
"""


def load_tables(database: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Query monthly rows, annual World rates, and fixed baseline shares.

    database is the DuckDB file built by data/prepare_data.py. All joins and
    aggregations run in SQL. Returns the three result tables and validates them.
    """
    with duckdb.connect(str(database), read_only=True) as db:
        monthly = db.execute(MONTHLY_SQL, [FIRST_YEAR, LAST_YEAR]).df()
        annual = db.execute(ANNUAL_SQL, [FIRST_YEAR, LAST_YEAR]).df()
        baseline = db.execute(BASELINE_SQL, [BASELINE_YEAR, BASELINE_YEAR]).df()

    world_months = monthly[monthly.country.eq("World")].groupby("component_code")
    assert world_months.month.nunique().eq(12 * (LAST_YEAR - FIRST_YEAR + 1)).all()
    assert monthly.world_customs_value_usd.gt(0).all()
    share_sums = baseline.groupby("component_code").baseline_share.sum()
    assert share_sums.sub(1).abs().lt(1e-10).all()
    return monthly, annual, baseline


def main():
    """Write the CSV tables and the three HTML charts to the output folder."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, nargs="?", default=DEFAULT_DATABASE)
    parser.add_argument("--out", type=Path, default=Path("."))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    data, annual, baseline = load_tables(args.database)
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
