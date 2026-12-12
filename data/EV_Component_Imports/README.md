# EV tariff components, 2022–2025

Source: USITC DataWeb, Imports for Consumption, monthly actual US dollars. The country export (all.xlsx) and the World export (allone.xlsx) use the same product selection, dates, and measures. Each preserves the original DataWeb query parameters.

## Rebuild

From the repository root:

```bash
python -m pip install openpyxl duckdb
python data/EV_Component_Imports/prepare_data.py data/EV_Component_Imports/raw/all.xlsx data/EV_Component_Imports/raw/allone.xlsx --out data/EV_Component_Imports/output
```

## Dashboard data

Use output/component_monthly.csv or the component_monthly view in output/imports.duckdb. The view uses the 11 codes in component_codes. It sums reported HTS-10 lines by six-digit prefix for broad categories and keeps the exact 10-digit codes for traction batteries and selected traction motors. Each row has a month, origin or World, component code, component label, customs value, and calculated duties. These data describe national imports by product category.

To calculate a country's share, divide its customs value by the World customs value for the same month and component. Exclude World from any sum of countries.

```sql
SELECT c.month, c.component, c.country,
       100.0 * c.customs_value_usd / NULLIF(w.customs_value_usd, 0) AS import_share_pct
FROM component_monthly c
JOIN component_monthly w USING (month, component_code)
WHERE w.country = 'World' AND c.country <> 'World'
ORDER BY c.month, c.component_code, c.country;
```

The imports_monthly table and CSV retain HTS-10 detail. HTS codes are text, the month is the first day of the month, and monetary values are actual US dollars. Quantity and unit are NULL because the exports contain no quantity measure. The products table holds the reported HTS descriptions.

All 5,688 detailed monthly comparisons in reconciliation.csv matched the independent World export exactly across both dollar measures.
