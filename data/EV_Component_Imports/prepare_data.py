"""Build monthly trade tables from USITC DataWeb XLSX exports."""

import argparse
import calendar
import csv
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

# Map the two worksheet names to the output columns for customs value and duties.
MEASURES = {
    "Customs Value": "customs_value_usd",
    "Calculated Duties": "calculated_duties_usd",
}
# Map English month headers to month numbers, then define the key for each monthly record.
MONTHS = {name: number for number, name in enumerate(calendar.month_name) if number}
KEY = ["month", "country", "hts_code"]
# Keep quantity and unit in the output schema even though the source exports omit them.
FIELDS = KEY + list(MEASURES.values()) + ["quantity", "quantity_unit"]


def parse(path, records, series):
    """Read one DataWeb export and merge its amounts and product metadata into shared records."""
    # Read rows lazily and use cached cell values.
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        # The query parameters describe the commodity codes, time granularity, units, and aggregation.
        settings = dict(workbook["Query Parameters"].values)
        codes = [
            code.strip().replace(".", "")
            for code in settings["Commodity List"].split(",")
        ]
        country_mode = settings["Country Aggregation"]
        # Require monthly data in actual dollars so the exports can be combined and reconciled.
        if (
            settings["Data Format"] != "1"
            or settings["Timeframe Aggregation"] != "Monthly"
        ):
            raise ValueError(f"{path}: export monthly data in actual dollars")
        if country_mode not in {"Aggregate Countries", "Break Out Countries"}:
            raise ValueError(f"{path}: unsupported country aggregation {country_mode}")
        # An export that aggregates multiple commodities provides one series for the whole selection.
        combined = (
            len(codes) > 1
            and settings["Commodity Aggregation"] == "Aggregate Commodities"
        )
        for sheet, field in MEASURES.items():
            # Skip introductory rows and locate the actual header and its column positions.
            rows = iter(workbook[sheet].values)
            header = next(
                row for row in rows if row[0] == "Data Type" and "Year" in row
            )
            columns = {str(label).strip(): i for i, label in enumerate(header)}
            # Recognize the HTS and Commodity column labels used by different exports.
            code_column = next(
                (
                    i
                    for label, i in columns.items()
                    if re.fullmatch(
                        r"(?:HTS|Commodity)(?:[- ]?(?:6|8|10)| Code| Number)?",
                        label,
                        re.I,
                    )
                ),
                None,
            )
            for row in rows:
                # Process rows whose data type matches the current worksheet.
                if row[0] != sheet:
                    continue
                if combined:
                    # Sort the constituent codes so the same combined selection always has the same key.
                    code = "combined:" + "+".join(sorted(codes))
                elif code_column is not None:
                    # Keep the code as text and remove artifacts from Excel's numeric formatting.
                    code = (
                        str(row[code_column])
                        .strip()
                        .removesuffix(".0")
                        .replace(".", "")
                    )
                elif len(codes) == 1:
                    # Use the query's code when a single-commodity export omits the code column.
                    code = codes[0]
                else:
                    raise ValueError(
                        f"{path}: multiple products with no recognizable "
                        f"code column: {header}"
                    )
                # Label the independent aggregate as World and keep the origin on individual rows.
                country = (
                    "World"
                    if country_mode == "Aggregate Countries"
                    else row[columns["Country"]]
                )
                # Save one product description per code for the DuckDB products table.
                series[code] = (
                    (
                        ", ".join(codes)
                        if combined
                        else (
                            row[columns["Description"]]
                            if "Description" in columns
                            else code
                        )
                    ),
                    "Combined query selections" if combined else "Individual commodity",
                    (
                        "Commodity contributions are unavailable"
                        if combined
                        else "USITC DataWeb trade category"
                    ),
                )
                year = int(row[columns["Year"]])
                # Turn month columns into monthly records, using the first day to represent each month.
                for name, month in MONTHS.items():
                    if name not in columns:
                        continue
                    key = date(year, month, 1), country, code
                    # Use the same key to put customs value and duties on the same record.
                    record = records.setdefault(key, {})
                    if field in record:
                        raise ValueError(f"{path}: duplicate {field} for {key}")
                    value = row[columns[name]]
                    # Preserve empty cells as missing values and convert reported amounts to whole dollars.
                    record[field] = (
                        None
                        if value in (None, "")
                        else int(str(value).replace(",", "").removesuffix(".0"))
                    )
    finally:
        # Close the workbook even if parsing fails.
        workbook.close()


def validate(records):
    """Compare country sums with the independent World amounts for each month and HTS code."""
    # Group origins by month and HTS code, then check the two dollar measures separately.
    groups = defaultdict(dict)
    for (month, country, code), record in records.items():
        groups[month, code][country] = record
    for (month, code), countries in sorted(groups.items()):
        world = countries.get("World", {})
        for field in MEASURES.values():
            # Use World as the reference and calculate a country sum only when all its amounts are present.
            values = [r.get(field) for c, r in countries.items() if c != "World"]
            total = (
                sum(values) if values and all(v is not None for v in values) else None
            )
            expected = world.get(field)
            difference = None if total is None or expected is None else total - expected
            # Distinguish missing World rows, incomplete amounts, matches, and mismatches.
            if "World" not in countries:
                status = "world_export_missing"
            elif difference is None:
                status = "incomplete"
            else:
                status = "match" if difference == 0 else "mismatch"
            yield month, code, field, expected, total, difference, status


def write_csv(path, header, rows):
    """Write a UTF-8 CSV with a header and LF line endings."""
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main():
    # Accept one or more workbooks, an output directory, and a CSV-only option.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbooks", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=Path("output"))
    parser.add_argument("--csv-only", action="store_true")
    args = parser.parse_args()
    # Share the records across workbooks so country rows can be reconciled with World.
    records, series = {}, {}
    for path in args.workbooks:
        parse(path, records, series)
    if not records:
        parser.error("No trade records found")
    # Write records in a stable order and leave quantity and unit blank.
    args.out.mkdir(parents=True, exist_ok=True)
    rows = [
        (*key, *(r.get(f) for f in MEASURES.values()), None, None)
        for key, r in sorted(records.items())
    ]
    products = [(code, *info) for code, info in sorted(series.items())]
    # Write the HTS-level records and reconciliation checks before building the database.
    checks = list(validate(records))
    write_csv(args.out / "imports_monthly.csv", FIELDS, rows)
    write_csv(
        args.out / "reconciliation.csv",
        [
            "month",
            "hts_code",
            "measure",
            "world",
            "country_sum",
            "difference",
            "status",
        ],
        checks,
    )
    if not args.csv_only:
        # CSV-only mode can run without importing DuckDB.
        import duckdb

        with duckdb.connect(str(args.out / "imports.duckdb")) as db:
            # Rebuild the detail tables, category mapping, and aggregate view in one transaction.
            db.begin()
            db.execute("""
                CREATE OR REPLACE TABLE imports_monthly (
                    month DATE, country VARCHAR, hts_code VARCHAR,
                    customs_value_usd BIGINT, calculated_duties_usd BIGINT,
                    quantity DOUBLE, quantity_unit VARCHAR,
                    PRIMARY KEY (month, country, hts_code)
                )
            """)
            # Read CSV columns as text so the target schema controls types and HTS codes stay strings.
            db.execute(
                "INSERT INTO imports_monthly "
                "SELECT * FROM read_csv(?, header=true, all_varchar=true)",
                [str(args.out / "imports_monthly.csv")],
            )
            # Store commodity descriptions separately from the monthly amounts and link them by HTS code.
            db.execute("""
                CREATE OR REPLACE TABLE products (
                    hts_code VARCHAR PRIMARY KEY, product_name VARCHAR,
                    production_stage VARCHAR, scope_note VARCHAR
                )
            """)
            db.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", products)
            # Define the 11 project categories and their HTS code prefixes.
            db.execute("""
                CREATE OR REPLACE TABLE component_codes (
                    component_code VARCHAR PRIMARY KEY, component VARCHAR
                )
            """)
            db.executemany(
                "INSERT INTO component_codes VALUES (?, ?)",
                [
                    ("8507600010", "Traction lithium-ion batteries"),
                    ("283691", "Lithium carbonate"),
                    ("8501324500", "Selected traction motors"),
                    ("850440", "Static converters"),
                    ("854129", "Selected transistors"),
                    ("854231", "Processors and controllers"),
                    ("854430", "Wiring harnesses"),
                    ("870880", "Suspension"),
                    ("870830", "Brakes"),
                    ("401110", "Tires"),
                    ("851220", "Vehicle lighting and signaling"),
                ],
            )
            # Pool HTS lines that share a month, origin, and component category.
            # Leave an aggregate amount blank if any contributing line is missing that measure.
            db.execute("""
                CREATE OR REPLACE VIEW component_monthly AS
                SELECT i.month, i.country, c.component_code, c.component,
                       CASE WHEN count(i.customs_value_usd) = count(*)
                            THEN sum(i.customs_value_usd) END AS customs_value_usd,
                       CASE WHEN count(i.calculated_duties_usd) = count(*)
                            THEN sum(i.calculated_duties_usd)
                        END AS calculated_duties_usd
                FROM imports_monthly i
                JOIN component_codes c ON starts_with(i.hts_code, c.component_code)
                GROUP BY i.month, i.country, c.component_code, c.component
            """)
            # Export the view as a CSV for inspection. The analysis script queries the view directly.
            db.execute(
                "COPY (SELECT * FROM component_monthly "
                "ORDER BY month, country, component_code) TO ? (HEADER)",
                [str(args.out / "component_monthly.csv")],
            )
            db.commit()
    # Report the record count and checks with a World reference. The CSV holds every check.
    eligible = [row for row in checks if row[-1] != "world_export_missing"]
    print(f"{len(rows)} trade rows")
    if eligible:
        matched = sum(r[-1] == "match" for r in eligible)
        print(f"{matched}/{len(eligible)} World checks matched")
    else:
        print("World reconciliation pending: no World rows in the input.")


# Run the command-line workflow when this file is executed directly.
if __name__ == "__main__":
    main()
