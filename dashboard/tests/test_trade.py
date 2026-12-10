"""Check the Battery baseline and optional Neo4j integration against the CSV."""

import os
import unittest

from trade import (
    BATTERY,
    SYSTEMS,
    CsvTrade,
    Neo4jTrade,
    baseline_sourcing,
    connect,
    load_rows,
    settings,
)


class BatteryTradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.csv = CsvTrade(load_rows())

    def test_all_team_categories_are_reachable(self):
        mapped_codes = {
            code for system in SYSTEMS for code in self.csv.categories(system)
        }
        self.assertEqual(len(mapped_codes), 11)

    def test_battery_coverage_and_2024_baseline(self):
        rows = self.csv.history("Battery", BATTERY)
        world = [row for row in rows if row["country"] == "World"]
        self.assertEqual(len(world), 48)
        weights = baseline_sourcing(rows)
        self.assertAlmostEqual(weights["China"], 0.6548188906425889)
        self.assertAlmostEqual(weights["Japan"], 0.13092480347631025)
        self.assertAlmostEqual(weights["South Korea"], 0.010769533094060008)
        self.assertAlmostEqual(sum(weights.values()), 1)

    @unittest.skipUnless(os.getenv("NEO4J_URI"), "Requires the loaded Neo4j instance")
    def test_graph_battery_matches_the_team_csv(self):
        env = settings()
        with connect(env["uri"], env["username"], env["password"]) as driver:
            graph = Neo4jTrade(driver, env["database"])
            self.assertEqual(
                graph.categories("Battery"), self.csv.categories("Battery")
            )
            actual = graph.history("Battery", BATTERY)
            expected = self.csv.history("Battery", BATTERY)
        self.assertTrue(actual)
        self.assertEqual(len(actual), len(expected))
        for actual_row, expected_row in zip(actual, expected):
            for key in actual_row:
                if isinstance(actual_row[key], float):
                    self.assertAlmostEqual(actual_row[key], expected_row[key])
                else:
                    self.assertEqual(actual_row[key], expected_row[key])
