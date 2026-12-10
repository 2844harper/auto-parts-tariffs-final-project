"""Turn an eventual price increase into monthly scenario results."""

from model import Scenario


def monthly_path(
    scenario: Scenario, automaker_delay: int, retail_delay: int, phase_in: int
) -> list[dict[str, int | float]]:
    """Simulate 12 months from the tariff's effective month.

    The automaker cost starts after its delay. The buyer price starts after the
    additional retail delay and reaches its final value over the phase-in period.
    A zero phase-in applies the full increase in the first price-adjustment month.
    """
    if any(
        not isinstance(months, int) or months < 0
        for months in (automaker_delay, retail_delay, phase_in)
    ):
        raise ValueError("Delays and phase-in must be nonnegative whole months.")

    first_price_month = 1 + automaker_delay + retail_delay
    return [
        {
            "Month": month,
            "Added duty": scenario.duty,
            "Automaker cost": (
                scenario.automaker_cost if month > automaker_delay else 0.0
            ),
            "Buyer price increase": scenario.buyer_increase
            * min(1.0, max(0, month - first_price_month + 1) / max(1, phase_in)),
        }
        for month in range(1, 13)
    ]
