# EV Parts Tariffs and U.S. Car Prices

How exposed is a U.S.-assembled electric vehicle to tariffs on imported parts, and how much of that cost could reach the buyer? This project measures where the U.S. sources EV parts, how the duties paid on them changed from 2022 to 2025, and simulates the effect of an added tariff on the cost and price of an example vehicle.

[Open the live dashboard](https://ev-tariff-explorer-2844harper.streamlit.app/)

## Research questions

1. **Import exposure.** Which countries supply the largest shares of U.S. imports in 11 EV part categories, and how did those shares and the effective duty rates change from 2022 to 2025?
2. **Cost and price scenarios.** If the tariff on one origin and part rises, how much could the automaker's cost per vehicle increase, and how much might the buyer eventually pay under different pass-through rates and timing?

## Summary of findings

- **Duty rates rose in every category.** All 11 categories had a higher annual effective duty rate in 2025 than in 2024. Traction batteries rose from 9.61% to 23.43% and suspension parts from 6.15% to 20.55%. (Source: `analysis/tariff_history/annual_world_duty_rates.csv`.)
- **Battery sourcing is shifting away from China.** China supplied 65.48% of 2024 U.S. traction battery imports by value, followed by Japan (13.09%), Hungary (12.02%), Mexico (3.38%), and South Korea (1.08%). China's monthly share declined from mid-2024 from 79.7% in 2022 to 33.8% in 2025 while Japan's rose. Hungary and South Korea were near 0% for most of the period, then reached sizable shares, but both fluctuated widely from month to month.
- **Scenario example.** With an $8,000 imported battery, China's 2024 share (65.48%), a 10 percentage point tariff increase, and the default pass-through rates, the border duty is $523.86, the cost reaching the automaker is $419.08, and the buyer's eventual price increase is $209.54 per vehicle. Pass-through rates are assumptions, not estimates.

Charts: open `analysis/tariff_history/share_trends_2022_2025.html`, `tariff_exposure_2022_2025.html`, and `baseline_sourcing_heatmap.html` in a browser. See [the analysis notes](analysis/tariff_history/README.md).
![Share of U.S. traction battery imports by origin](analysis/tariff_history/share_trends.png)

## Data

| Dataset | Source | Folder |
|---|---|---|
| EV part imports, 11 product categories, monthly, 2022–2025 | USITC DataWeb, Imports for Consumption, actual US dollars | `data/raw/`, `data/output/` |
| Finished EV imports (HS 870380) and Model Y price events | USITC DataWeb and the team's price timeline | `data/finished_ev/` |

**Collection.** The country export (`all.xlsx`) and the World export (`allone.xlsx`) use the same products, dates, and measures. `data/prepare_data.py` parses both, checks that the sum of country rows equals the independent World total (5,688 comparisons matched exactly), and writes the tables below.

**Main table (`component_monthly`).**

| Column | Meaning |
|---|---|
| `month` | First day of the month |
| `country` | Country of origin, or `World` for the total |
| `component_code` | HTS prefix of the category, kept as text |
| `component` | Category label |
| `customs_value_usd` | Customs value of imports, actual US dollars |
| `calculated_duties_usd` | Duties USITC calculates from the entered tariff rates |

Derived columns in `analysis/tariff_history/monthly_tariff_exposure.csv`: `import_share` (country value divided by the World value of the same month and category), `duty_rate_pct` (100 × duties ÷ customs value), and in `baseline_shares.csv` the fixed 2024 `baseline_share`.

**Categories.** Traction lithium-ion batteries (8507600010), lithium carbonate (283691), selected traction motors (8501324500), static converters (850440), selected transistors (854129), processors and controllers (854231), wiring harnesses (854430), suspension (870880), brakes (870830), tires (401110), and vehicle lighting and signaling (851220).

**Data limits.** The data are national imports by product category. They are not Tesla purchase records, so shares approximate sourcing for the example vehicle and include imports for other uses. The exports contain no shipment quantities. Effective duty rates mix tariff changes with shifts in country and product mix. Country names and categories follow USITC definitions.

## Methods

1. **Prepare.** `data/prepare_data.py` converts the DataWeb workbooks into tables in DuckDB and CSV.
2. **Analyze.** `analysis/tariff_history/analyze.py` matches each country row to the World total, computes monthly shares, duty rates, annual rates, and fixed 2024 sourcing weights, and writes the charts.
3. **Model.** `dashboard/model.py` estimates the added duty per vehicle:

   `duty = spending × imported share × country 2024 share × tariff increase`

   The duty passes through three layers (importer, supplier, automaker). Each layer forwards a share of what it receives, and the amount leaving the automaker is the buyer's eventual price increase. `dashboard/timeline.py` spreads the result over 12 months using the chosen delays and phase-in.
4. **Explore.** `dashboard/app.py` is the Streamlit app with history charts, one scenario, and a comparison of two scenarios (two origins at one tariff, or two pass-through rates).

## Database and technology

- **DuckDB** stores the trade tables (`imports_monthly`, `products`, `component_codes`) and the view `component_monthly`. Shares can be computed in SQL, for example:

  ```sql
  SELECT c.month, c.component, c.country,
         100.0 * c.customs_value_usd / NULLIF(w.customs_value_usd, 0) AS import_share_pct
  FROM component_monthly c
  JOIN component_monthly w USING (month, component_code)
  WHERE w.country = 'World' AND c.country <> 'World';
  ```
- **Neo4j** (optional) holds the vehicle, system, category, and monthly observation graph that the app can query instead of the CSV. See [dashboard/README.md](dashboard/README.md).
- **Streamlit** provides the interactive dashboard and **Plotly** draws every chart.
analysis/tariff_history/analyze.py computes monthly shares, annual duty rates, and 2024 baseline shares with SQL queries on the DuckDB database.

## Limitations

- Sourcing shares are national import shares, so they only approximate the example vehicle's suppliers.
- The model keeps 2024 sourcing fixed and does not let suppliers or origins change after a tariff.
- Pass-through rates, spending per vehicle, and delays are scenario assumptions, not estimates from data.
- Effective duty rates reflect all tariffs and preferences, such as USMCA exemptions, so the model's "added tariff" is a stylized increase.
- The example vehicle is a 2025 Tesla Model Y Performance. Other vehicles may differ.

## Extensions

- Estimate pass-through from observed vehicle prices instead of assuming it.
- Add origin-specific tariff and USMCA treatment.
- Use vehicle-level bills of materials in place of national shares.
- Add the remaining parts and a second example vehicle.

## Reproduce

Use Python 3.11 and run from the repository root.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# 1. Rebuild the trade tables from the original DataWeb exports
cd data && python prepare_data.py raw/all.xlsx raw/allone.xlsx && cd ..

# 2. Rebuild the historical analysis and charts
python analysis/tariff_history/analyze.py --out analysis/tariff_history

# 3. Run the dashboard
python -m streamlit run dashboard/app.py

# 4. Run the tests
PYTHONPATH=dashboard python -m unittest discover -s dashboard/tests -v
```

The committed CSV is enough to run steps 2 to 4. Step 1 only needs the original DataWeb workbooks in `data/raw/`.

### Battery demo

1. Select **Battery → Traction lithium-ion batteries** and set **U.S. import origin** to **China**.
2. Set **Added tariff** to **10 percentage points** and **Share of automaker cost passed to buyers** to **50%**. With the default assumptions, the automaker's added cost is **$419.08 per vehicle** and the buyer eventually pays **$209.54 more**.
3. Keep the tariff fixed and lower the buyer pass-through rate to **0%**. In **Cost and price over time**, the **Buyer price increase** line drops to **$0** throughout, while the **Automaker cost** line follows the same path and still reaches **$419.08**.


## Repository layout

| Path | Contents |
|---|---|
| `data/` | DataWeb exports, `prepare_data.py`, DuckDB database, CSV outputs |
| `data/finished_ev/` | Finished EV imports and Model Y price events |
| `analysis/tariff_history/` | `analyze.py`, shares, duty rates, charts |
| `dashboard/` | Streamlit app, scenario model, tests, shared charts |
