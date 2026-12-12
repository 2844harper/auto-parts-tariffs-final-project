# Reproduction instructions

Use Python 3.11 and run from the repository root.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# 1. Rebuild the trade tables from the original DataWeb exports
python data/EV_Component_Imports/prepare_data.py data/EV_Component_Imports/raw/all.xlsx data/EV_Component_Imports/raw/allone.xlsx --out data/EV_Component_Imports/output

# 2. Rebuild the historical analysis and charts
python analysis/analyze.py

# 3. Run the tests
PYTHONPATH=dashboard/Dashboard_build_up python -m unittest discover -s dashboard/tests -v

# 4. Run the dashboard
python -m streamlit run dashboard/Dashboard_build_up/app.py
```

To rebuild from scratch, start with the original Excel files. The repository also includes the DuckDB database for rerunning the analysis and the monthly analysis CSV for running the tests and launching the dashboard.
