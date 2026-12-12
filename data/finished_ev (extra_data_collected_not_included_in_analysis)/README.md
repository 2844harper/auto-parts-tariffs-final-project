# U.S. finished EV imports, 2022–2025

Source: USITC DataWeb Imports for Consumption, HS 870380, actual USD and vehicle counts. imported_ev.xlsx is the country breakout. imported_ev_country.xlsx is the independent World aggregate. The six-digit category includes new and used battery-electric passenger vehicles.

[`output/finished_ev_monthly.csv`](output/finished_ev_monthly.csv) has one row per reported month and origin, including World. [`output/finished_ev_annual_world.csv`](output/finished_ev_annual_world.csv) aggregates the independent World rows. observed_duty_rate_pct is calculated duties divided by customs value times 100. It measures the observed burden in the trade data and can also reflect changes in import mix. Annual rates use annual totals. Both per-vehicle metrics are blank when quantity is zero or flagged for suppression. Annual per-vehicle values are blank if any month in the year is flagged. The source vehicle count and numeric suppression flag are retained. [`output/monthly_country_minus_world.csv`](output/monthly_country_minus_world.csv) contains country sums minus World, all zero for all three measures.

Rebuild from the repository root with pandas and openpyxl installed.

```bash
python "data/finished_ev (extra_data_collected_not_included_in_analysis)/prepare_finished_ev.py" "data/finished_ev (extra_data_collected_not_included_in_analysis)/raw/imported_ev.xlsx" "data/finished_ev (extra_data_collected_not_included_in_analysis)/raw/imported_ev_country.xlsx" --out "data/finished_ev (extra_data_collected_not_included_in_analysis)/output"
```

## Connect the data to the retail price

- Use the World rows of the monthly CSV to chart the historical duty burden on finished EV imports. Use the country rows to explore individual origins.
- Plot `output/model_y_performance_price_events.csv` as dated U.S. advertised-price points before incentives. The first two points come from the supplied timeline. Keep the refresh label visible and leave unobserved months blank. The price points are sparse and can coincide with changes in trim configuration, costs, and demand.
- For a hypothetical tariff on a fully imported finished EV, use its assumed customs value per vehicle as spending in the existing dashboard model. Set imported_fraction to 1, set country_share to 1 for a vehicle known to come from the affected origin, and enter the additional tariff as a fraction. The existing pass-through assumptions translate added duty into an estimated buyer price change. For example, $40,000 in customs value times a 10 percentage point tariff increase gives $4,000 in added duty. With full importer and supplier pass-through and 50% automaker pass-through, the modeled buyer price increase is $2,000.
- The historical data support descriptive comparisons. Use the existing parts model for a U.S.-assembled Model Y scenario. Applying the finished-vehicle tariff to its retail list price would misstate that scenario.
