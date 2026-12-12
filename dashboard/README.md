# EV Tariff Explorer

The app pairs a 2025 Tesla Model Y Performance reference vehicle with national U.S. import data. The historical charts cover the team's eleven categories. The price simulator starts with the traction battery and also offers a separate imported lithium carbonate scenario. The model uses 2024 U.S. sourcing shares as proxies and takes spending, tariff changes, and pass-through rates as assumptions.

## Run from the repository root

Install dependencies and start the app for a local preview using the committed CSV:

```bash
python -m pip install -r dashboard/requirements.txt
python -m streamlit run dashboard/Dashboard_build_up/app.py
```

To use Neo4j, configure these environment variables with your own database details. The URI can be a local `bolt://localhost:7687` or your Aura `neo4j+s://` URI.

| Environment variable | Purpose |
|---|---|
| `NEO4J_URI` | Neo4j server or Aura URI |
| `NEO4J_USERNAME` | Database user, defaults to `neo4j` |
| `NEO4J_PASSWORD` | Database password, supplied privately |
| `NEO4J_DATABASE` | Database name, defaults to `neo4j` |

Load the graph once, then start the app with the same connection settings:

```bash
python dashboard/Dashboard_build_up/load_graph.py
python -m streamlit run dashboard/Dashboard_build_up/app.py
```

Use a dedicated project database. Rerunning the loader upserts records using the product-country-month key. It reads the team's [historical analysis CSV](../analysis/csv_output/monthly_tariff_exposure.csv). The vehicle's system links identify which trade categories to display. They do not represent Tesla purchase records.

## Use the dashboard

1. **Explore historical imports.** Choose a vehicle system, component, origin, and month. Switch the trend chart between import share and effective duty rate.
2. **Run a tariff scenario.** Set the added tariff and the share of automaker costs passed to buyers. Open **Advanced assumptions** to change spending, import share, upstream pass-through, or timing. Hover over the **?** next to each result to see its calculation.
3. **Compare two scenarios.** Hold the tariff fixed and compare two origins or two buyer pass-through rates. Hover over a bar to see the calculation for that result.

See the separate [battery scenario walkthrough](../DEMO.md) for a worked example.

## Verification

```bash
PYTHONPATH=dashboard/Dashboard_build_up python -m unittest discover -s dashboard/tests -v
```

With `NEO4J_URI` set and the graph loaded, the tests also compare the Battery query's country and monthly values with the committed CSV.

## Share the app

Use `dashboard/Dashboard_build_up/app.py` as the Streamlit Community Cloud entrypoint. Put cloud credentials in the deployment's secrets under `[neo4j]` with `uri`, `username`, `password`, and optional `database` values. Keep credentials outside version control. After deployment, the public app URL can be added to the project README.

The Battery, Drivetrain and Chassis, and Power Electronics and Electrical controls are the navigation entry points. The final vehicle illustration can be integrated with these same system selections.
