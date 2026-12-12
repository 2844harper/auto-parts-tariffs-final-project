"""Load the existing repository trade data into a dedicated Neo4j graph."""

from trade import SYSTEMS, VEHICLE, connect, load_rows, settings

IMPORT_ROWS = """
UNWIND $rows AS row
MERGE (category:EVCategory {code: row.code})
SET category.name = row.component
MERGE (origin:EVOrigin {name: row.country})
MERGE (observation:EVObservation {key: row.observation_id})
SET observation.month = row.month,
    observation.value = row.customs_value_usd,
    observation.duties = row.calculated_duties_usd
MERGE (observation)-[:EV_CLASSIFIED_AS]->(category)
MERGE (observation)-[:EV_FROM_ORIGIN]->(origin)
"""

MAP_VEHICLE = """
MERGE (vehicle:EVVehicle {key: $vehicle})
SET vehicle.name = '2025 Tesla Model Y Performance'
WITH vehicle
UNWIND $systems AS system
MERGE (group:EVSystem {key: system.name})
MERGE (vehicle)-[:EV_HAS_SYSTEM]->(group)
WITH group, system
UNWIND system.codes AS code
MATCH (category:EVCategory {code: code})
MERGE (group)-[:EV_SHOWS_CATEGORY]->(category)
"""

CONSTRAINTS = (
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:EVVehicle) REQUIRE n.key IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:EVSystem) REQUIRE n.key IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:EVCategory) REQUIRE n.code IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:EVObservation) REQUIRE n.key IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:EVOrigin) REQUIRE n.name IS UNIQUE",
)


def main():
    """Upsert all observations and associate them with the vehicle diagram."""
    env = settings()
    if not env["uri"]:
        raise SystemExit(
            "Set NEO4J_URI, NEO4J_USERNAME and NEO4J_PASSWORD before importing."
        )
    rows = load_rows()
    if not rows:
        raise SystemExit("The trade CSV contained no observations.")
    uploaded = [
        {
            key: row[key]
            for key in (
                "observation_id",
                "code",
                "component",
                "country",
                "month",
                "customs_value_usd",
                "calculated_duties_usd",
            )
        }
        for row in rows
    ]

    with connect(env["uri"], env["username"], env["password"]) as driver:
        database = env["database"]
        for query in CONSTRAINTS:
            driver.execute_query(query, database_=database)
        for start in range(0, len(uploaded), 1000):
            driver.execute_query(
                IMPORT_ROWS, rows=uploaded[start : start + 1000], database_=database
            )
        driver.execute_query(
            MAP_VEHICLE,
            vehicle=VEHICLE,
            systems=[
                {"name": name, "codes": list(codes)} for name, codes in SYSTEMS.items()
            ],
            database_=database,
        )
    print(f"Loaded {len(rows):,} national trade observations.")


if __name__ == "__main__":
    main()
