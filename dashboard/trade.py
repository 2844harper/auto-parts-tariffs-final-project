"""Read the team's monthly U.S. import data and its Neo4j representation."""

import csv
import os
from pathlib import Path

from neo4j import GraphDatabase, RoutingControl

VEHICLE = "2025-model-y-performance"
BATTERY = "8507600010"
LITHIUM = "283691"
SOURCE = (
    Path(__file__).resolve().parents[1]
    / "analysis"
    / "tariff_history"
    / "monthly_tariff_exposure.csv"
)
SYSTEMS = {
    "Battery": (BATTERY, LITHIUM),
    "Drivetrain and chassis": ("8501324500", "870880", "870830", "401110"),
    "Power electronics and electrical": (
        "850440",
        "854129",
        "854231",
        "854430",
        "851220",
    ),
}
FOCUS_COUNTRIES = ("China", "Japan", "South Korea")


def load_rows(path: Path = SOURCE) -> list[dict]:
    """Return normalized rows from the team's existing historical CSV."""
    with path.open(encoding="utf-8", newline="") as handle:
        return [
            {
                "observation_id": (
                    f"{row['component_code']}|{row['country']}|{row['month']}"
                ),
                "code": row["component_code"],
                "component": row["component"],
                "country": row["country"],
                "month": row["month"],
                "customs_value_usd": int(row["customs_value_usd"]),
                "calculated_duties_usd": int(row["calculated_duties_usd"]),
                "world_customs_value_usd": int(row["world_customs_value_usd"]),
                "duty_rate_pct": (
                    float(row["duty_rate_pct"]) if row["duty_rate_pct"] else None
                ),
                "import_share": (
                    float(row["import_share"]) if row["import_share"] else None
                ),
            }
            for row in csv.DictReader(handle)
        ]


def connect(uri: str, username: str, password: str):
    """Return the Neo4j driver for the configured server."""
    return GraphDatabase.driver(uri, auth=(username, password), connection_timeout=5)


class CsvTrade:
    """Query the team's committed data for local demos without a server."""

    def __init__(self, rows: list[dict]):
        self.rows = rows

    def categories(self, system: str) -> dict[str, str]:
        """Return the trade categories mapped to the selected vehicle system."""
        return {
            row["code"]: row["component"]
            for row in self.rows
            if row["code"] in SYSTEMS[system]
        }

    def history(self, system: str, code: str) -> list[dict]:
        """Return sorted monthly rows for a category displayed by the system."""
        if code not in SYSTEMS[system]:
            return []
        return sorted(
            (row for row in self.rows if row["code"] == code),
            key=lambda row: (row["country"], row["month"]),
        )


class Neo4jTrade:
    """Follow vehicle-system relationships to national trade observations."""

    def __init__(self, driver, database: str):
        self.driver = driver
        self.database = database

    def _read(self, query: str, **parameters) -> list[dict]:
        records, _, _ = self.driver.execute_query(
            query,
            parameters_={"vehicle": VEHICLE, **parameters},
            routing_=RoutingControl.READ,
            database_=self.database,
        )
        return [record.data() for record in records]

    def categories(self, system: str) -> dict[str, str]:
        """Return the categories linked to a system in the vehicle graph."""
        records = self._read(
            """
            MATCH (:EVVehicle {key: $vehicle})-[:EV_HAS_SYSTEM]->
                  (:EVSystem {key: $system})-[:EV_SHOWS_CATEGORY]->(c:EVCategory)
            RETURN c.code AS code, c.name AS component
            ORDER BY component
        """,
            system=system,
        )
        return {row["code"]: row["component"] for row in records}

    def history(self, system: str, code: str) -> list[dict]:
        """Read country metrics and match each record to its World denominator."""
        return self._read(
            """
            MATCH (:EVVehicle {key: $vehicle})-[:EV_HAS_SYSTEM]->
                  (:EVSystem {key: $system})-[:EV_SHOWS_CATEGORY]->
                  (c:EVCategory {code: $code})<-[:EV_CLASSIFIED_AS]-
                  (o:EVObservation)-[:EV_FROM_ORIGIN]->(origin:EVOrigin)
            OPTIONAL MATCH (w:EVObservation {
                key: $code + '|World|' + o.month
            })
            RETURN origin.name AS country, o.month AS month,
                   o.value AS customs_value_usd, o.duties AS calculated_duties_usd,
                   w.value AS world_customs_value_usd,
                   CASE WHEN o.value > 0 
                        THEN 100.0 * o.duties / o.value END AS duty_rate_pct,
                   CASE WHEN origin.name <> 'World' AND w.value > 0
                        THEN 1.0 * o.value / w.value END AS import_share
            ORDER BY country, month
        """,
            system=system,
            code=code,
        )


def baseline_sourcing(rows: list[dict], year: str = "2024") -> dict[str, float]:
    """Compute annual national sourcing shares using the matching World total."""
    totals: dict[str, int] = {}
    for row in rows:
        if row["month"].startswith(year + "-"):
            country = row["country"]
            totals[country] = totals.get(country, 0) + row["customs_value_usd"]
    world = totals.pop("World", 0)
    return (
        {country: value / world for country, value in totals.items()} if world else {}
    )


def settings(overrides: dict | None = None) -> dict[str, str]:
    """Read connection configuration without storing credentials in the repo."""
    overrides = overrides or {}
    return {
        key: overrides.get(key) or os.getenv(f"NEO4J_{key.upper()}", default)
        for key, default in (
            ("uri", ""),
            ("username", "neo4j"),
            ("password", ""),
            ("database", "neo4j"),
        )
    }
