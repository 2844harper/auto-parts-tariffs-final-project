"""Check the hand calculation, boundary cases, and timing assumptions."""

import unittest

from model import estimate
from timeline import monthly_path


class PassThroughTests(unittest.TestCase):
    def setUp(self):
        self.battery = estimate(8000, 1, 0.4, 0.10, (1, 0.8, 0.5))

    def test_battery_example(self):
        self.assertEqual(self.battery.duty, 320)
        self.assertEqual(self.battery.automaker_cost, 256)
        self.assertEqual(self.battery.buyer_increase, 128)
        self.assertEqual(
            sum(layer.absorbed for layer in self.battery.layers)
            + self.battery.buyer_increase,
            self.battery.duty,
        )

    def test_zero_tariff_and_zero_retail_pass_through(self):
        zero_tariff = estimate(8000, 1, 0.4, 0, (1, 0.8, 0.5))
        zero_retail = estimate(8000, 1, 0.4, 0.10, (1, 0.8, 0))
        self.assertEqual(zero_tariff.duty, 0)
        self.assertEqual(zero_tariff.automaker_cost, 0)
        self.assertEqual(zero_tariff.buyer_increase, 0)
        self.assertEqual(zero_retail.automaker_cost, 256)
        self.assertEqual(zero_retail.buyer_increase, 0)

    def test_delays_and_three_month_retail_phase_in(self):
        path = monthly_path(self.battery, 1, 1, 3)
        self.assertEqual(len(path), 12)
        self.assertEqual(path[0]["Automaker cost"], 0)
        self.assertEqual(path[1]["Automaker cost"], 256)
        for row, expected in zip(path, (0, 0, 128 / 3, 256 / 3, 128)):
            self.assertAlmostEqual(row["Buyer price increase"], expected)
        self.assertEqual(path[-1]["Buyer price increase"], 128)

    def test_immediate_price_increase(self):
        path = monthly_path(self.battery, 0, 0, 0)
        self.assertEqual(path[0]["Buyer price increase"], 128)

    def test_out_of_range_inputs(self):
        with self.assertRaises(ValueError):
            estimate(8000, 1, 0.4, 1.5, (1, 0.8, 0.5))
        with self.assertRaises(ValueError):
            monthly_path(self.battery, -1, 0, 3)
