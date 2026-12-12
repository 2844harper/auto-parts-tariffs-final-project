# Project data

Both datasets come from USITC DataWeb imports for consumption and cover January 2022 through December 2025. Each uses a country-level Excel export and an independent World export for reconciliation. [USITC DataWeb](https://dataweb.usitc.gov/)

| Dataset | Role in the project | Documentation |
|---|---|---|
| EV component imports | Monthly U.S. trade data for the 11 component categories | [Component imports](EV_Component_Imports/README.md) |
| Finished EV imports | Supplementary dataset on U.S. imports of battery-electric passenger vehicles (HS 870380) | [Finished EV imports](finished_ev%20%28extra_data_collected_not_included_in_analysis%29/README.md) |

## EV component imports

### Source fields used

`EV_Component_Imports/raw/all.xlsx` provides the country breakdown. `EV_Component_Imports/raw/allone.xlsx` provides the independent World totals.

| DataWeb field or worksheet | What it records | How we use it |
|---|---|---|
| Year and month columns | Reporting period for each amount | Create a monthly date using the first day of each month |
| Country | Country of origin in the country breakdown | Identify suppliers by origin in the national import data and compare them with the World total |
| HTS code | Commodity classification | Match individual trade lines to the 11 project component categories |

#### Original measures

| Source worksheet | Cleaned column | Unit | How we use it |
|---|---|---|---|
| Customs Value | `customs_value_usd` | Actual USD | Records the value of imports for each origin and HTS code. The script reconciles and aggregates these amounts. |
| Calculated Duties | `calculated_duties_usd` | Actual USD | Records the duty amount reported by DataWeb. The script reconciles and aggregates these amounts separately from customs value. |

The component workbooks provide no quantity measure. The detail table retains `quantity` and `quantity_unit` as blank columns.

### Processing

1. **Validate the exports.** `prepare_data.py` reads each workbook's query settings to confirm monthly reporting in actual dollars. It labels the country aggregate `World` and keeps the reported origin for country rows.
2. **Reshape and combine.** Convert each year row with month columns into individual monthly records. The key is `month + country + hts_code`. Match customs value and duties on this key, preserve HTS codes as text, and keep blank amounts as missing values. The rebuild produced **121,656 HTS-level rows**.
3. **Reconcile with World.** For each month and HTS code, sum country rows separately for customs value and duties, excluding the World row. Subtract the independent World value and record the difference and status. All **5,688 comparisons** matched.
4. **Group HTS lines into components.** The DuckDB view sums amounts by month, origin, and component. Broad categories use HTS prefixes, while selected traction batteries and motors use ten-digit codes. If any contributing line is missing an amount, the corresponding component total is left blank. The view has **34,344 rows**.

### Outputs

| Output | Contents |
|---|---|
| `imports_monthly.csv` | Monthly trade records at the reported HTS code level |
| `reconciliation.csv` | Country sums, World amounts, and differences for both dollar measures |
| `component_monthly.csv` | Monthly totals grouped into the 11 project component categories |
| `imports.duckdb` | Database with trade records, the component mapping, and the `component_monthly` view |

These four files are in `EV_Component_Imports/output/`.

## Finished EV imports

We collected U.S. finished EV import data (HS 870380) as a supplement. It was not used in the main analysis. See the [finished EV data README](finished_ev%20%28extra_data_collected_not_included_in_analysis%29/README.md) for the source files, processing steps, and outputs.
