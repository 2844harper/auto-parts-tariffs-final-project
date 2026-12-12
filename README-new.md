# EV Parts Tariffs and U.S. Car Prices

How exposed is a U.S.-assembled electric vehicle to tariffs on imported parts, and how much of that cost could reach the buyer? This project measures where the U.S. sources EV parts, how the duties paid on them changed from 2022 to 2025, and simulates the effect of an added tariff on the cost and price of an example vehicle.

[Open the live dashboard](https://ev-tariff-explorer-2844harper.streamlit.app/)

## Research questions

1. **Import exposure.** Which countries supply the largest shares of U.S. imports in 11 EV part categories, and how did those shares and the effective duty rates change from 2022 to 2025?
2. **Cost and price scenarios.** If the tariff on one origin and part rises, how much could the automaker's cost per vehicle increase, and how much might the buyer eventually pay under different pass-through rates and timing?

## Summary of findings

- **Duty rates rose in every category.** All 11 categories had a higher annual effective duty rate in 2025 than in 2024. Traction batteries rose from 9.61% to 23.43% and suspension parts from 6.15% to 20.55%. (Source: `analysis/csv_output/annual_world_duty_rates.csv`.)
  - **Policy background.** In March 2025, the U.S. issued a Section 232 proclamation imposing tariffs on covered automobiles and certain automobile parts. The proclamation cited domestic production capacity and reliance on imports as national security concerns. [Section 232 proclamation](https://www.whitehouse.gov/presidential-actions/2025/03/adjusting-imports-of-automobiles-and-autombile-parts-into-the-united-states/)

  ![Annual effective duty rates for all 11 EV component categories in 2024 and 2025](analysis/relative_graphs/annual_duty_rate_comparison.png)

- **China's share of U.S. traction battery imports fell.** China's share of annual U.S. traction battery import value fell from **79.7% in 2022 to 33.8% in 2025**. In the monthly series, China's share began trending downward around mid-2024 while Japan's rose. In 2024, China supplied 65.48% of annual import value, followed by Japan (13.09%), Hungary (12.02%), Mexico (3.38%), and South Korea (1.08%). Hungary and South Korea reached sizable monthly shares later in the period, with substantial month-to-month variation.
  - **Policy and investment background.** The U.S. Treasury's 2024 clean vehicle credit rules included battery component and critical mineral sourcing requirements under the Inflation Reduction Act. South Korean manufacturers also invested in battery component production in Hungary. These developments provide context for the observed sourcing changes. [U.S. Treasury final rules](https://home.treasury.gov/news/press-releases/jy2323/), [Hungarian Investment Promotion Agency](https://www.hipa.hu/news/local-vibrant-battery-production-ecosystem-further-enriched-by-new-korean-investment/)

  ![Monthly shares of U.S. traction battery imports by origin](analysis/relative_graphs/share_trends.png)

- **Scenario example.** With an $8,000 imported battery, China's 2024 share (65.48%), a 10 percentage point tariff increase, and the default pass-through rates, the border duty is $523.86, the cost reaching the automaker is $419.08, and the buyer's eventual price increase is $209.54 per vehicle. Pass-through rates are assumptions, not estimates.

Charts: open `analysis/html_output/share_trends_2022_2025.html`, `analysis/html_output/tariff_exposure_2022_2025.html`, and `analysis/html_output/baseline_sourcing_heatmap.html` in a browser. See [the analysis notes](analysis/README.md).

## Data

See the [data preparation guide](data/README.md) for the source files, cleaning steps, and outputs.

| Dataset | Source | Folder |
|---|---|---|
| EV part imports, 11 product categories, monthly, 2022–2025 | USITC DataWeb, Imports for Consumption, actual US dollars | [Component imports](data/EV_Component_Imports/) |
| Finished EV imports (HS 870380) and Model Y price events | USITC DataWeb and the team's price timeline | [Supplementary finished EV data](data/finished_ev%20%28extra_data_collected_not_included_in_analysis%29/) |

**Key variables in the original exports.** The country export (`all.xlsx`) and the independent World export (`allone.xlsx`) cover the same products, months, and measures.

| Source variable | Meaning | Use |
|---|---|---|
| Year and month columns | Reporting period | Create the monthly date and order observations over time |
| Country | Country of origin in the country export | Group records by origin and compare country totals with `World` |
| HTS code | Commodity classification | Match the two dollar measures and group trade lines into component categories |
| Customs Value | Import value in actual U.S. dollars | Calculate import shares and effective duty rates |
| Calculated Duties | Duty amount reported by DataWeb in U.S. dollars | Calculate effective duty rates |

**Key variables in the two cleaned outputs.**

| Output | Key variables | Use |
|---|---|---|
| `imports_monthly.csv` | `month`, `country`, `hts_code`, `customs_value_usd`, `calculated_duties_usd` | Retains the reported HTS-level detail and supplies the records loaded into DuckDB |
| `component_monthly.csv` and the matching DuckDB view | `month`, `country`, `component_code`, `component`, `customs_value_usd`, `calculated_duties_usd` | Summarizes imports by month, origin, and component. The historical analysis reads the DuckDB view. |

**Data cleaning.**

1. **Reshape.** `prepare_data.py` converts month columns to rows and combines customs value and duties by month, origin, and HTS code.
2. **Reconcile.** Compare country sums with the independent `World` totals. All 5,688 checks matched.
3. **Aggregate.** Map HTS codes to 11 categories and sum amounts by month, origin, and component.

**Categories.** Traction lithium-ion batteries (8507600010), lithium carbonate (283691), selected traction motors (8501324500), static converters (850440), selected transistors (854129), processors and controllers (854231), wiring harnesses (854430), suspension (870880), brakes (870830), tires (401110), and vehicle lighting and signaling (851220).

## Methods

1. **Prepare.** `data/EV_Component_Imports/prepare_data.py` converts the DataWeb workbooks into tables in DuckDB and CSV.
2. **Analyze.** `analysis/analyze.py` matches each country row to the World total for the same month and component. It computes monthly import shares, monthly and annual effective duty rates, and each origin's share of 2024 U.S. import value.
3. **Model.** `dashboard/Dashboard_build_up/model.py` first estimates the portion of component spending that is imported, then uses the target country's 2024 share of U.S. import value as a proxy for that origin's share of the imported spending. The added tariff applies to that portion.

   ```text
   Added duty = component spending × imported share × 2024 origin share × added tariff rate
   Automaker cost = added duty × importer pass-through × supplier pass-through
   Buyer price increase = automaker cost × automaker pass-through
   ```

   All three results are in dollars per vehicle. Over the 12-month timeline, the selected delays determine when the automaker and buyer first see an increase. The phase-in sets how many months it takes for the buyer price increase to reach its full amount.
4. **Explore.** The Dashboard shows import history alongside the simulation. Hold the added tariff fixed to compare two origins with the same buyer pass-through, or hold the origin and tariff fixed to compare two buyer pass-through rates. See the [battery scenario walkthrough](DEMO.md).

## Database and technology

| Technology | Role in the project |
|---|---|
| DuckDB | Stores the cleaned trade data locally. The analysis script queries it to calculate import shares and effective duty rates, then exports CSV files. |
| Streamlit | Runs the dashboard. By default, it reads the monthly analysis CSV and provides historical filters, tariff simulations, and side-by-side comparisons. |
| Plotly | Draws the dashboard charts and standalone HTML figures, including the comparison bars with hover calculations. |
| Neo4j (optional) | Stores relationships between the reference vehicle, its systems, component categories, and monthly trade records. When configured, it supplies historical records to the dashboard. |

## Limitations

- Sourcing shares come from national import values and include goods for other uses. They serve as a proxy for the example vehicle's sourcing. Countries and product categories follow USITC definitions.
- The component exports lack shipment quantities, so shares measure import value.
- The model keeps 2024 sourcing fixed and does not let suppliers or origins change after a tariff.
- Pass-through rates, spending per vehicle, and delays are scenario assumptions, not estimates from data.
- Effective duty rates reflect applicable tariffs, preferences such as USMCA exemptions, and changes in the mix of countries and products. The model applies a hypothetical increase to the selected source and component.
- The example vehicle is a 2025 Tesla Model Y Performance. Other vehicles may differ.

## Extensions

- Estimate pass-through from observed vehicle prices instead of assuming it.
- Add origin-specific tariff and USMCA treatment.
- Use vehicle-level bills of materials in place of national shares.
- Add the remaining parts and a second example vehicle.

## Reproduce

See [instruction.md](instruction.md) for setup, build, and verification steps.
