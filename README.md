# auto-parts-tariffs-final-project
Python final project on U.S. auto parts tariffs, production costs, and new car prices.

## Dashboard

[Open the live dashboard](https://ev-tariff-explorer-2844harper.streamlit.app/)

[Dashboard setup guide](dashboard/README.md) · [Streamlit app source](dashboard/app.py)

EV Tariff Explorer shows monthly U.S. import shares and effective duty rates
for EV parts. The Battery demo estimates how an added tariff could affect
automaker costs and the price a buyer pays over time. It uses national trade
data and illustrative assumptions for a U.S.-assembled EV.

The live Battery demo uses the CSV included in the repository and is open
to anyone with the link.

### Run the Battery demo locally

Use Python 3.11. If you already cloned the repository, update your local
`main` and skip the clone step.

```bash
git clone https://github.com/2844harper/auto-parts-tariffs-final-project.git
cd auto-parts-tariffs-final-project
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r dashboard/requirements.txt
python -m streamlit run dashboard/app.py
```

On Windows PowerShell, use `py -3.11 -m venv .venv` to create the environment
and `.\.venv\Scripts\Activate.ps1` to activate it.

Open [http://localhost:8501](http://localhost:8501), or use the local URL
printed in the terminal. The default setup reads the CSV included in the
repository and needs no Neo4j connection.

1. Select **Battery**, **Traction lithium-ion batteries**, and **China** to
   view the monthly import chart and the Battery tariff scenario.
2. Set **Added tariff** to **10 percentage points** and **Share of automaker
   cost passed to buyers** to **50%**. With the default assumptions, the
   estimated cost rises by **$419.08 per vehicle** for the automaker and
   the buyer eventually pays **$209.54 more**.
3. In **Cost and price over time**, compare the two curves. Set the buyer
   pass-through slider to **0%** to see the estimated buyer increase drop
   to **$0** while the automaker cost stays at **$419.08**.

For the graph-backed version, see the
[Neo4j setup and data-loading instructions](dashboard/README.md#run-from-the-repository-root).

## Trade data

See [the trade data guide](data/README.md) for the original USITC exports,
the cleaned DuckDB database and CSVs, and rebuild instructions.

## Historical tariff exposure

See the [2022–2025 analysis](analysis/tariff_history/README.md) for the
monthly chart, annual duty rates, and 2024 sourcing weights.

## Finished EV imports and Model Y prices

See the [finished EV data guide](data/finished_ev/README.md) for monthly
import values and duties, Model Y Performance price observations, and a
worked example using the dashboard's pass-through model.
