# U.S. import duty exposure, 2022–2025

## Input

`analyze.py` reads the `component_monthly` view in `data/EV_Component_Imports/output/imports.duckdb`. The view contains monthly customs value and calculated duties for each component and origin, including the independent `World` totals. See the [data preparation guide](../data/README.md) for source files and reconciliation.

## Calculations and checks

| Query | Calculation | Example or use |
|---|---|---|
| `MONTHLY_SQL` | Match each record to `World` for the same month and component. Import share is origin customs value ÷ matched World customs value. Effective duty rate is 100 × calculated duties ÷ customs value for the record. | Compare sourcing shares and effective duty rates over time. A zero customs value leaves the rate blank. |
| `ANNUAL_SQL` | For each year and component, divide total World calculated duties by total World customs value and multiply by 100. | The traction battery rate rose from **9.61% in 2024** to **23.43% in 2025**. |
| `BASELINE_SQL` | For each component, divide an origin's total 2024 customs value by the component's total 2024 World customs value. | China accounted for **65.48%** of 2024 U.S. traction battery import value. The model uses national import shares as sourcing proxies. |

Before exporting, the script checks that every component's World series covers all 48 months, matched World customs values are positive, and each component's 2024 origin shares sum to approximately 1. The CSV stores shares as fractions and effective duty rates in percentage units.

## Outputs

| File | Contents |
|---|---|
| [`csv_output/monthly_tariff_exposure.csv`](csv_output/monthly_tariff_exposure.csv) | Monthly values, duties, effective rates, and import shares by component and origin. The dashboard reads this file by default. |
| [`csv_output/annual_world_duty_rates.csv`](csv_output/annual_world_duty_rates.csv) | Annual World customs values, duties, and effective rates by component. |
| [`csv_output/baseline_shares.csv`](csv_output/baseline_shares.csv) | 2024 sourcing shares by component and origin. |
| [`html_output/tariff_exposure_2022_2025.html`](html_output/tariff_exposure_2022_2025.html) | Interactive monthly effective duty rate chart by component. |
| [`html_output/share_trends_2022_2025.html`](html_output/share_trends_2022_2025.html) | Interactive monthly import share chart by component. |
| [`html_output/baseline_sourcing_heatmap.html`](html_output/baseline_sourcing_heatmap.html) | Heatmap of 2024 sourcing shares by component and origin. |

Open the HTML files in a browser. The two trend charts include each component's four largest origins by 2024 import value, plus China, Japan, and South Korea when present.

## Rebuild

Run from the repository root.

```bash
python -m pip install -r requirements.txt
python analysis/analyze.py
```

By default, the script writes to `analysis/csv_output/` and `analysis/html_output/`. Use `--out <directory>` to place both subfolders under a different directory.
