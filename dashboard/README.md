# EV Tariff Explorer

The app pairs a 2025 Tesla Model Y Performance reference vehicle with national U.S. import data. The historical charts cover the team's eleven categories. The price simulator starts with the traction battery and also offers a separate imported lithium carbonate scenario. The model uses 2024 U.S. sourcing shares as proxies and takes spending, tariff changes, and pass-through rates as assumptions.

## Run from the repository root

Install dependencies and start the app for a local preview using the committed CSV:

```bash
python -m pip install -r dashboard/requirements.txt
python -m streamlit run dashboard/app.py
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
python dashboard/load_graph.py
python -m streamlit run dashboard/app.py
```

Use a dedicated project database. Rerunning the loader upserts records using the product-country-month key. It reads the team's [historical analysis CSV](../analysis/tariff_history/monthly_tariff_exposure.csv). The vehicle's system links identify which trade categories to display. They do not represent Tesla purchase records.

## Verification

```bash
PYTHONPATH=dashboard python -m unittest discover -s dashboard/tests -v
```

With `NEO4J_URI` set and the graph loaded, the tests also compare the Battery query's country and monthly values with the committed CSV.

For the default China Battery scenario, the 2024 share is roughly 65.48%. A $8,000 fully imported battery, a 10-percentage-point tariff increase, and pass-through rates of 100%, 80%, and 50% give $523.86 added duty, $419.08 added automaker cost, and $209.54 eventual buyer price increase. Each path describes an additional cost under the selected assumptions. The lithium and battery cases are presented as distinct sourcing scenarios.

## Share the app

Use `dashboard/app.py` as the Streamlit Community Cloud entrypoint. Put cloud credentials in the deployment's secrets under `[neo4j]` with `uri`, `username`, `password`, and optional `database` values. Keep credentials outside version control. After deployment, the public app URL can be added to the project README.

The Battery, Drivetrain and Chassis, and Power Electronics and Electrical controls are the navigation entry points. The final vehicle illustration can be integrated with these same system selections.
