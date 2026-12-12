"""Estimate the direct cost of an incremental EV tariff in dollars per vehicle."""

from dataclasses import dataclass
from math import isfinite

LAYERS = ("Importer", "Supplier", "Automaker")


@dataclass(frozen=True)
class Layer:
    """Record an actor's incoming, absorbed, and passed-on costs."""

    name: str
    incoming: float
    absorbed: float
    passed_on: float


@dataclass(frozen=True)
class Scenario:
    """Hold the added border duty and the sequence of cost transfers."""

    duty: float
    layers: tuple[Layer, ...]

    @property
    def automaker_cost(self) -> float:
        """Return the extra cost reaching the automaker before it sets the price."""
        return self.layers[-1].incoming

    @property
    def buyer_increase(self) -> float:
        """Return the eventual buyer price increase."""
        return self.layers[-1].passed_on


def estimate(
    spending: float,
    imported_fraction: float,
    country_share: float,
    tariff_change: float,
    pass_through: tuple[float, float, float],
) -> Scenario:
    """Apply a tariff to exposed spending and forward costs through three layers.

    Rates are fractions. Spending represents the selected input's value per vehicle.
    The value reaching the end of the third layer is the buyer's price increase.
    """
    if not isfinite(spending) or spending < 0:
        raise ValueError("Spending must be finite and nonnegative.")
    if len(pass_through) != len(LAYERS):
        raise ValueError("Provide one pass-through rate per layer.")
    if not all(
        0 <= rate <= 1
        for rate in (imported_fraction, country_share, tariff_change, *pass_through)
    ):
        raise ValueError("All rates must be fractions between 0 and 1.")

    duty = spending * imported_fraction * country_share * tariff_change
    incoming = duty
    layers = []
    for name, rate in zip(LAYERS, pass_through):
        passed_on = incoming * rate
        layers.append(Layer(name, incoming, incoming - passed_on, passed_on))
        incoming = passed_on
    return Scenario(duty, tuple(layers))
